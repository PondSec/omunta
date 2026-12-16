"""Independent accounting across changing configurations (v0.22).

Extends the static v21 reference accounting (accounting.py) without using
registry credit code:

* retirements and evictions of guardian seats, with the exit liability tail
  (reserves of retired or evicted operators stay locked until exit_until);
* operator lineages: balances follow the operator id, not the signing key, so
  a key rotation does not move or duplicate money (rotation consent and key
  history are checked by the registry; here only the lineage is followed);
* authenticated snapshots / pruned histories: an attested registry state can
  be the starting point instead of genesis (``from_snapshot``);
* dynamic reward participants: the Full Node roster can be supplied per round
  by a caller that verified it (``participants`` hook) for experimental
  open-participation profiles.

Assumption that remains explicit: starting from a snapshot trusts the quorum
that attested it. An auditor who needs independence from that quorum must
start at genesis (archive history).
"""
from collections import Counter

from ..core import coins, pq
from ..core.codec import require
from .accounting import Accounts, divide


class DynamicAccounts(Accounts):
    def __init__(self, genesis, participants=None):
        super().__init__(genesis)
        self.transitional = set()
        self.lock_rounds = self.p["lock_rounds"]
        self.recycle_rounds = self.p["recycle_rounds"]
        self.status = {op: "active" for op in self.ids.values()}
        self.exit_until = {op: 0 for op in self.balances}
        self.occupant = dict(self.ids)
        self.lineage = {op: [d["guardian_key"]] for d, op in
                        ((d, pq.key_id(d["guardian_key"])) for d in genesis["operators"])}
        self.participants = participants
        self.history = []       # (step, kind, op) of applied membership changes

    # ------------------------------------------------------------ snapshot
    @classmethod
    def from_snapshot(cls, genesis, state, participants=None):
        """Start from an attested registry state (see omunta.snapshot)."""
        a = cls(genesis, participants)
        s = state
        for op, o in s["ops"].items():
            if op not in a.balances:
                a.balances[op], a.locks[op] = Counter(), Counter()
            b = a.balances[op]
            for k in "available locked earned claimed claim_nonce penalty minted fees recycled".split():
                b[k] = o[k]
            a.locks[op] = Counter(o["maturities"])
            a.exit_until[op] = o["exit_until"]
            if o["seat"] is not None:
                a.status[op] = o["status"]
                a.lineage[op] = [k[0] for k in o["keys"]]
            if o["status"] == "banned":
                a.banned.add(op)
        a.occupant = {seat: st["occupant"] for seat, st in s["seats"].items()}
        a.pending_fees = Counter({seat: st["fee_ready"] for seat, st in s["seats"].items() if st["fee_ready"]})
        a.recycle = Counter({seat: st["recycle_ready"] for seat, st in s["seats"].items() if st["recycle_ready"]})
        n = len(a.seats)
        a.tranches = [(start, divide(total, n, start)) for start, total, _ in s["tranches"]]
        a.pool, a.round, a.step, a.scheduled, a.fees = s["pool"], s["rounds"], s["step"], s["scheduled"], s["absorbed_fees"]
        return a

    # --------------------------------------------------------------- apply
    def apply(self, body):
        require(body["step"] == self.step, "gap in the audited history")
        change = body["change"]
        super().apply(dict(body, change=None))
        if change is not None:
            self._change(change, body["step"])

    def _change(self, ch, step):
        kind = ch.get("kind")
        require(kind in ("retire", "evict", "rotate"), "membership change not supported by the auditor")
        op = ch["op"]
        require(self.status.get(op) == "active" or kind in ("retire", "rotate") and self.status.get(op) == "candidate",
                "change for an inactive operator")
        if kind == "rotate":
            self.lineage[op].append(ch["new_key"])     # same operator id, same balances
        else:
            seat = next(s for s, o in self.occupant.items() if o == op)
            self.occupant[seat] = None
            self.status[op] = "retired" if kind == "retire" else "evicted"
            self.exit_until[op] = self.round + self.lock_rounds
        self.history.append((step, kind, op))

    # ---------------------------------------------------------------- round
    def _release(self, op, buckets, r):
        """Matured reserve buckets become available (v0.25 overrides this)."""
        for k in [k for k in buckets if int(k) <= r]:
            value = buckets.pop(k)
            self.balances[op]["available"] += value
            self.balances[op]["locked"] -= value

    def issue(self, rnd):
        r, slot, n = self.round, rnd["slot"], len(self.seats)
        for op, buckets in self.locks.items():
            if op in self.banned:
                continue
            if self.status.get(op) in ("retired", "evicted") and r < self.exit_until[op]:
                continue
            self._release(op, buckets, r)
        keep = []
        for start, quotas in self.tranches:
            age = r - start
            if age < self.recycle_rounds:
                for seat, q in zip(self.seats, quotas):
                    self.recycle[seat] += (age + 1) * q // self.recycle_rounds - age * q // self.recycle_rounds
                keep.append((start, quotas))
        self.tranches = keep
        full = self.participants(r) if self.participants else self.full
        count = min(self.p["full_task_limit"], len(full)) if self.step else 0
        selected = sorted(full[(r * count + i) % len(full)] for i in range(count))
        amount = 2000000000 >> min(32, slot // 420420)
        self.scheduled += amount
        mass = n * self.p["guardian_weight"]
        g = max(amount * mass // (mass + count), (amount * self.p["guardian_floor_percent"] + 99) // 100)
        if self.p["reward_model"] == "fixed-70-30":
            g = amount * 7 // 10
        if self.p["reward_model"] == "split-cursor":
            g = amount * self.p["guardian_floor_percent"] // 100
        serving = {entry[0] for entry in rnd["service"]}
        for seat, share, cap in zip(self.seats, divide(g, n, slot), divide(2000000000, n, r)):
            op = self.occupant.get(seat)
            if op is None or self.status.get(op) != "active" or op in self.banned or seat not in serving:
                continue
            if op in self.transitional:
                # v0.24 transitional mandate: pinned part, the rest stays unissued
                share = share * self.p["transitional_reward_percent"] // 100
            self.credit(op, "minted", share)
            self.credit(op, "fees", self.pending_fees.pop(seat, 0))
            paid = min(self.recycle[seat], cap)
            self.credit(op, "recycled", paid)
            self.pool -= paid
            self.recycle[seat] -= paid
        if count:
            delivered = {v["op"] for v in rnd["full_service"]}
            offset = slot
            if self.p["reward_model"] in ("weighted-cursor", "split-cursor"):
                period = next(i for i in range(1, len(full) + 1) if i * count % len(full) == 0)
                offset = (r // period) * (amount - g)
            for op, value in zip(selected, divide(amount - g, count, offset)):
                if op in delivered:
                    if op not in self.balances:
                        self.balances[op], self.locks[op] = Counter(), Counter()
                    self.credit(op, "minted", value)
        self.round += 1

    def compare(self, state):
        super().compare(state)
        for op, st in self.status.items():
            require(state["ops"][op]["status"] == st, "membership status mismatch")
        for seat, op in self.occupant.items():
            require(state["seats"][seat]["occupant"] == op, "seat occupant mismatch")


def coin_supply(ledger) -> dict:
    """Coin-side reconciliation including historical pending (in-flight) payments."""
    sup = ledger.supply()
    inflight = [t for t in {v["txid"] for v in ledger.spent.values()}
                if t not in ledger.completed and t not in ledger.failed]
    for t in inflight:
        coins.check_tx(ledger.txs[t], ledger.chain)
    return {"conserved": sup["conserved"], "in_flight_transactions": len(inflight), "in_flight_atoms": sup["in_flight"]}
