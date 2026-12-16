"""Deterministic staggered round-robin rotation (OCGP section 5).

Reference model
---------------
* ``M`` admitted, qualified credentials in a fixed cyclic order (the frozen
  pool of the rotation period, index 0..M-1).
* ``n`` active mandates, ``k`` seat changes per election, ``1 <= k <= n``,
  ``k | n`` and ``M >= n + k`` (a full due cohort can leave without being
  re-elected immediately).
* Election ``e`` activates the indices ``(e*k + j) mod M`` for ``j = 0..n-1``.

Facts (proved in docs/v23/MATHEMATICAL_SECURITY.md, checked exhaustively by
``sweep``):

* exactly ``k`` mandates leave and ``k`` enter per election;
* a continuous term lasts ``n/k`` elections;
* with ``g = gcd(M, k)`` the full cycle lasts ``L = M/g`` elections and every
  credential is active in exactly ``n/g`` of them.

This module is pure arithmetic. It says nothing about Byzantine safety of any
individual committee; see ``cluster_exposure`` for the counterexample.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import gcd

from ..core.codec import require

ELECTION_INTERVAL = 20  # certified emission rounds between regular elections


@dataclass(frozen=True)
class Rotation:
    M: int  # frozen pool size
    n: int  # active mandates
    k: int  # changes per election

    def __post_init__(self):
        require(all(type(x) is int for x in (self.M, self.n, self.k)), "rotation integers")
        require(1 <= self.k <= self.n, "1 <= k <= n")
        require(self.n % self.k == 0, "k must divide n")
        require(self.M >= self.n + self.k, "M >= n + k (no immediate re-election of the due cohort)")

    @property
    def g(self) -> int:
        return gcd(self.M, self.k)

    @property
    def cycle(self) -> int:
        """Elections until the active set repeats: L = M / gcd(M, k)."""
        return self.M // self.g

    @property
    def term(self) -> int:
        """Elections one continuous mandate lasts."""
        return self.n // self.k

    @property
    def active_per_cycle(self) -> int:
        """Elections per cycle in which each credential is active: n / g."""
        return self.n // self.g

    def active(self, e: int) -> tuple:
        require(type(e) is int and e >= 0, "election index")
        return tuple((e * self.k + j) % self.M for j in range(self.n))

    def transition(self, e: int) -> tuple:
        """(outgoing, incoming) index sets between election e and e+1."""
        a, b = set(self.active(e)), set(self.active(e + 1))
        return tuple(sorted(a - b)), tuple(sorted(b - a))

    def check_cycle(self) -> dict:
        """Exhaustively verify the reference facts for one full cycle."""
        sets = [frozenset(self.active(e)) for e in range(self.cycle + 1)]
        counts = [0] * self.M
        for e in range(self.cycle):
            require(len(sets[e]) == self.n, "active set has duplicates")
            for i in sets[e]:
                counts[i] += 1
            nxt = sets[e + 1]
            require(len(sets[e] - nxt) == self.k and len(nxt - sets[e]) == self.k,
                    "exactly k leave and k enter")
            require(e == 0 or sets[e] != sets[0], "cycle is minimal")
        require(sets[self.cycle] == sets[0], "cycle length")
        require(all(c == self.active_per_cycle for c in counts), "equal tenure per cycle")
        # continuous term: an index entering before election e+1 stays exactly n/k elections
        for e in range(self.cycle):
            for i in sets[(e + 1) % self.cycle] - sets[e]:
                stay = 0
                while i in sets[(e + 1 + stay) % self.cycle]:
                    stay += 1
                    require(stay <= self.cycle, "term bound")
                require(stay == self.term, "continuous term is n/k")
        return {"M": self.M, "n": self.n, "k": self.k, "cycle": self.cycle, "term": self.term,
                "active_per_cycle": self.active_per_cycle}


def configurations(max_M: int):
    for M in range(1, max_M + 1):
        for n in range(1, M + 1):
            for k in range(1, n + 1):
                if n % k == 0 and M >= n + k:
                    yield M, n, k


def sweep(max_M: int = 80) -> dict:
    """Verify every valid (M, n, k) up to ``max_M``; count election periods."""
    configs = periods = 0
    for M, n, k in configurations(max_M):
        r = Rotation(M, n, k)
        r.check_cycle()
        configs += 1
        periods += r.cycle
    return {"max_M": max_M, "configurations": configs, "election_periods": periods}


def cluster_exposure(rot: Rotation, bad: set) -> dict:
    """Worst committee over one cycle for a given set of adversarial indices.

    Demonstrates that a global adversarial share says nothing about every
    deterministic committee (e.g. M=20, n=4, k=1 with 4 contiguous indices).
    """
    worst, worst_e = -1, None
    for e in range(rot.cycle):
        b = sum(i in bad for i in rot.active(e))
        if b > worst:
            worst, worst_e = b, e
    return {"global_share": len(bad) / rot.M, "worst_committee_bad": worst, "election": worst_e,
            "committee_size": rot.n}
