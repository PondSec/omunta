"""Model E: bounded, non-transferable trust capacity (v0.26 research model).

A *core* of ``A`` eligible guarantors may vouch for temporary guest seats.
Every guarantor owns at most ``capacity`` (default 1) simultaneously active
vouches. A guest mandate needs ``K`` vouches from pairwise different
guarantors. A vouch is bound to one guest mandate for its whole duration,
cannot be sold, transferred or reused, and becomes free again at the end of
that mandate. Guests never vouch (no automatic onward delegation).

Bounds (docs/v26/ROTATION_CANDIDATES.md §E):

* ``G_max = floor(A * capacity / K)`` simultaneous guests;
* with ``Q`` votes required among ``A + G`` seats, ``B`` faulty core seats,
  every guest counted as faulty and ``O`` further outages:
  - safety  : two quorums share at least ``2(Q - G) - A`` core seats;
    safe iff ``2(Q - G) - A > B``;
  - liveness: ``Q <= A - B - O``.

The model only moves the problem: it is safe if and only if the core is.
Who forms the core, and how the core itself rotates, is the original
question; see ROTATION_DECISION.md.
"""
from __future__ import annotations

from ..core.codec import require


def g_max(A: int, K: int, capacity: int = 1) -> int:
    require(A >= 0 and K >= 1 and capacity >= 1, "trust capacity inputs")
    return (A * capacity) // K


def core_overlap(Q: int, G: int, A: int) -> int:
    return 2 * (Q - G) - A


def max_faulty_core_safe(Q: int, G: int, A: int) -> int:
    """Largest B with 2(Q-G) - A > B."""
    return core_overlap(Q, G, A) - 1


def max_faulty_core_live(Q: int, A: int, O: int = 0) -> int:
    """Largest B with Q <= A - B - O."""
    return A - O - Q


def reference(A=169, G=33, K=5, Q=135, O=0) -> dict:
    n = A + G
    return {"core": A, "guests": G, "vouches_per_guest": K, "seats": n, "quorum": Q,
            "g_max": g_max(A, K), "guests_within_capacity": G <= g_max(A, K),
            "core_overlap": core_overlap(Q, G, A),
            "max_faulty_core_safety": max_faulty_core_safe(Q, G, A),
            "max_faulty_core_liveness": max_faulty_core_live(Q, A, O),
            "max_faulty_core_both": min(max_faulty_core_safe(Q, G, A), max_faulty_core_live(Q, A, O)),
            "flat_bft_quorum_for_n": n - (n - 1) // 3,
            "faulty_share_of_core_tolerated": f"{min(max_faulty_core_safe(Q, G, A), max_faulty_core_live(Q, A, O))}/{A}"}


class VouchBook:
    """Executable reference of the vouching rules (used by tests F5/F6)."""

    def __init__(self, core, K: int, capacity: int = 1):
        self.core = set(core)
        self.K = K
        self.capacity = capacity
        self.bound = {}          # guarantor -> set(guest mandate ids)
        self.mandates = {}       # mandate id -> tuple(guarantors)

    def free(self, g) -> int:
        return self.capacity - len(self.bound.get(g, ()))

    def open(self, mandate: str, guarantors) -> None:
        gs = tuple(guarantors)
        require(mandate not in self.mandates, "mandate already exists")
        require(len(gs) == self.K and len(set(gs)) == self.K, "K distinct guarantors")
        require(all(g in self.core for g in gs), "only core members vouch (no onward delegation)")
        require(all(self.free(g) > 0 for g in gs), "vouch capacity exhausted")
        for g in gs:
            self.bound.setdefault(g, set()).add(mandate)
        self.mandates[mandate] = gs

    def close(self, mandate: str) -> None:
        gs = self.mandates.pop(mandate)
        for g in gs:
            self.bound[g].discard(mandate)

    def active(self) -> int:
        return len(self.mandates)

    def check(self) -> None:
        require(self.active() <= g_max(len(self.core), self.K, self.capacity), "G_max")
        for g, ms in self.bound.items():
            require(len(ms) <= self.capacity, "capacity")
