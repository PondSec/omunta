"""Open Full Node participation without a genesis roster (model).

A Full Node becomes reward-eligible through a deterministic, certified
procedure instead of a genesis list or an approval key:

1. ``register``: lock an existing coin amount >= BOND as a bond in a
   certified step (no issuance, no burning: the atoms move from the coin set
   into the bond escrow and back on exit). The bond prices identities: k
   identities need k bonds. That is economic Sybil resistance, not identity.
2. ``observe``: availability periods classified by availability.py.
3. ``qualify`` once the observation window is long enough and the thresholds
   are met (no extra waiting period on top).
4. eligible nodes enter the beacon assignment (beacon.py) from the next epoch;
   only delivered tasks earn their share of the Full Node budget.
5. ``claim`` moves available rewards to a coin (same 54/46 rule as genesis
   members, reserve part locked).
6. ``exit`` stops assignments; the bond returns after LOCK rounds. Missing
   messages never confiscate a bond; only a certified fraud proof could (not
   modelled here, the runtime has none for Full Nodes).

Capacity: at most CAPACITY nodes are assignment-eligible at once; further
qualified nodes wait in a queue ordered by qualification time (FIFO, ties by
id). Assignment selection itself is by the beacon, so a guardian cannot steer
which eligible node gets work beyond the bounded withholding bias.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import availability as A, beacon as Bc

BOND = 1_000 * 10**8
LOCK = 51_840
CAPACITY = 256
WINDOW = 12                 # observation periods before qualification (model scale)


@dataclass
class Node:
    nid: str
    bond: int
    registered: int
    state: str = "registered"           # registered -> qualified -> eligible | waiting -> exited
    periods: list = field(default_factory=list)
    tasks: list = field(default_factory=list)
    qualified_at: int | None = None
    available: int = 0
    locked: int = 0
    earned: int = 0
    claimed: int = 0
    exit_at: int | None = None


class Participation:
    def __init__(self, capacity: int = CAPACITY, bond: int = BOND):
        self.capacity, self.bond = capacity, bond
        self.nodes: dict[str, Node] = {}
        self.escrow = 0
        self.coins_out = 0           # atoms returned to coins (bonds released, claims)
        self.issued = 0
        self.unissued = 0
        self.log = []

    # ---------------------------------------------------------------- steps
    def register(self, nid: str, coin_amount: int, step: int) -> None:
        if nid in self.nodes:
            raise ValueError("identity already registered")
        if coin_amount < self.bond:
            raise ValueError("bond below the minimum")
        self.nodes[nid] = Node(nid, coin_amount, step)
        self.escrow += coin_amount
        self.log.append((step, "register", nid))

    def observe(self, nid: str, period_class: str, assigned: int = 0, delivered: int = 0) -> None:
        n = self.nodes[nid]
        n.periods.append(period_class)
        n.tasks.append((assigned, delivered))

    def eligible(self) -> list:
        return sorted(n.nid for n in self.nodes.values() if n.state == "eligible")

    def update(self, step: int) -> None:
        for n in sorted(self.nodes.values(), key=lambda x: x.nid):
            if n.state == "registered" and len(n.periods) >= WINDOW:
                verdict = A.qualification(n.periods[-WINDOW:], [(1, 1)] if not any(a for a, _ in n.tasks)
                                          else n.tasks[-WINDOW:])
                # newcomers have no tasks yet: probe tasks by observers count as demand in the model
                if verdict["coverage"] >= 0.9 and (verdict["availability"] or 0) >= 0.98:
                    n.state, n.qualified_at = "waiting", step
                    self.log.append((step, "qualified", n.nid))
        active = sum(1 for n in self.nodes.values() if n.state == "eligible")
        waiting = sorted((n for n in self.nodes.values() if n.state == "waiting"), key=lambda x: (x.qualified_at, x.nid))
        for n in waiting[: max(0, self.capacity - active)]:
            n.state = "eligible"
            self.log.append((step, "eligible", n.nid))
        for n in self.nodes.values():
            if n.state == "exited" and n.exit_at is not None and step >= n.exit_at and n.bond:
                self.escrow -= n.bond
                self.coins_out += n.bond
                n.bond = 0
                self.log.append((step, "bond-released", n.nid))

    def round(self, step: int, value: bytes, budget: int, k: int, delivered: set) -> list:
        chosen = Bc.assign(value, step, self.eligible(), k)
        if not chosen:
            self.unissued += budget
            return []
        q, r = divmod(budget, len(chosen))
        for i, nid in enumerate(chosen):
            share = q + (1 if (i - step) % len(chosen) < r else 0)
            if nid in delivered:
                n = self.nodes[nid]
                before = n.earned
                n.earned += share
                lock = n.earned * 46 // 100 - before * 46 // 100
                n.locked += lock
                n.available += share - lock
                self.issued += share
            else:
                self.unissued += share
        return chosen

    def claim(self, nid: str) -> int:
        n = self.nodes[nid]
        amount, n.available = n.available, 0
        n.claimed += amount
        self.coins_out += amount
        return amount

    def exit(self, nid: str, step: int) -> None:
        n = self.nodes[nid]
        n.state, n.exit_at = "exited", step + LOCK
        self.log.append((step, "exit", nid))

    def conserved(self, bonds_in: int) -> bool:
        held = sum(n.available + n.locked for n in self.nodes.values())
        claimed = sum(n.claimed for n in self.nodes.values())
        released = self.coins_out - claimed
        return bonds_in == self.escrow + released and self.issued == held + claimed
