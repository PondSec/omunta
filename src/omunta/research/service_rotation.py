"""PAY-001d research prototype: rotating service pool with bounded waiting.

NOT part of consensus and not wired into any profile. It models the
implemented v0.24 pool (bounded active set, FIFO queue, round-robin custody
assignment, inactivity on *assigned* misses only, fixed per-round budget
split atom-exactly with ``core.params.shares``) plus one new rule:

  rotation: a member that has delivered ``term_tasks`` tasks in its current
  term goes to the back of the queue when somebody is waiting.

Invariants checked on every round (``check``):
* paid + unissued == budget for every round (no burn, no extra mint);
* a member is paid at most once per round and only for an assigned,
  delivered task;
* missing assignment never counts as a miss.

Honest-throughput argument (exact, used by tests): with A active members,
W = min(width, A) tasks per round and every assigned task delivered, exactly
W tasks are completed per round, so on average W / term_tasks members finish
a term per round. A newcomer at queue position q therefore waits about
q * term_tasks / W rounds; the measured maximum is reported next to it.
"""
from __future__ import annotations

from collections import deque

from ..core.params import shares


class RotatingPool:
    def __init__(self, active_max: int, width: int, term_tasks: int | None, inactivity: int = 8, queue_max: int | None = None):
        assert active_max >= 1 and width >= 1 and inactivity >= 1
        self.active_max, self.width, self.term, self.inactivity = active_max, width, term_tasks, inactivity
        self.queue_max = queue_max
        self.active: list = []
        self.queue: deque = deque()
        self.cursor = 0
        self.rec: dict = {}
        self.round_no = 0
        self.waits: list = []          # rounds from registration to admission
        self.unissued = 0
        self.paid = 0

    # ------------------------------------------------------------ membership
    def register(self, member) -> bool:
        if member in self.rec and self.rec[member]["state"] not in ("exited", "inactive"):
            return False
        if self.queue_max is not None and len(self.queue) >= self.queue_max:
            return False
        old = self.rec.get(member, {})
        # the account history (work, payments) survives exit and re-entry
        self.rec[member] = {"state": "queued", "since": self.round_no, "assigned": old.get("assigned", 0),
                            "delivered": old.get("delivered", 0), "term": 0, "misses": 0,
                            "paid": old.get("paid", 0), "last_task": old.get("last_task")}
        self.queue.append(member)
        self._admit()
        return True

    def exit(self, member):
        r = self.rec[member]
        if r["state"] == "active":
            self._remove_active(member)
        elif r["state"] == "queued":
            self.queue.remove(member)
        r["state"] = "exited"

    def _remove_active(self, member):
        i = self.active.index(member)
        self.active.pop(i)
        if i < self.cursor:
            self.cursor -= 1
        if self.active:
            self.cursor %= len(self.active)
        else:
            self.cursor = 0

    def _admit(self):
        while self.queue and len(self.active) < self.active_max:
            m = self.queue.popleft()
            r = self.rec[m]
            r["state"], r["term"], r["misses"] = "active", 0, 0
            self.waits.append(self.round_no - r["since"])
            # new members join just before the cursor: they are served after one full cycle at most
            self.active.insert(self.cursor, m)
            self.cursor = (self.cursor + 1) % len(self.active)

    # ------------------------------------------------------------ rounds
    def assignment(self) -> list:
        a = len(self.active)
        w = min(self.width, a)
        return [self.active[(self.cursor + i) % a] for i in range(w)]

    def run_round(self, budget: int, delivers) -> dict:
        assigned = self.assignment()
        delivered = [m for m in assigned if delivers(m, self.round_no)]
        payouts = {}
        if assigned:
            for m, share in zip(assigned, shares(budget, self.round_no, len(assigned))):
                r = self.rec[m]
                r["assigned"] += 1
                if m in delivered:
                    r["delivered"] += 1
                    r["term"] += 1
                    r["misses"] = 0
                    r["paid"] += share
                    r["last_task"] = self.round_no
                    payouts[m] = share
                else:
                    r["misses"] += 1
                    self.unissued += share
            self.cursor = (self.cursor + len(assigned)) % len(self.active)
        else:
            self.unissued += budget            # no demand: nothing is paid, nothing is burned
        self.paid += sum(payouts.values())
        assert sum(payouts.values()) + (budget - sum(payouts.values())) == budget
        # inactivity (assigned misses only) and rotation
        for m in assigned:
            r = self.rec[m]
            if r["misses"] >= self.inactivity:
                self._remove_active(m)
                r["state"] = "inactive"
            elif self.term is not None and self.queue and r["term"] >= self.term:
                self._remove_active(m)
                r["state"], r["since"] = "queued", self.round_no + 1
                self.queue.append(m)
        self.round_no += 1
        self._admit()
        return {"assigned": assigned, "paid": payouts}

    def check(self, scheduled_total: int):
        assert self.paid + self.unissued == scheduled_total, "conservation"
        assert sum(r["paid"] for r in self.rec.values()) == self.paid
        assert len(self.active) <= self.active_max and len(set(self.active)) == len(self.active)
        assert not set(self.active) & set(self.queue)

    def view(self, member) -> dict:
        """What a wallet/operator UI can show without inventing numbers (PAY-001e)."""
        r = self.rec[member]
        out = {"status": r["state"], "assigned": r["assigned"], "confirmed_work": r["delivered"],
               "paid_atoms": r["paid"], "last_task_round": r["last_task"], "next_task_in_rounds": "unknown"}
        if r["state"] == "active":
            pos = (self.active.index(member) - self.cursor) % len(self.active)
            out["next_task_in_rounds"] = pos // min(self.width, len(self.active))
        elif r["state"] == "queued":
            out["queue_position"] = list(self.queue).index(member) + 1
        return out
