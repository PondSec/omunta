"""Adaptive Q7 (AQ7) quorum rule, v0.32 research profile ``v32-adaptive-q7``.

Geometry: exactly seven regions, each with ``n`` fixed guardian seats,
``N = 7 n``. ``n`` must be a positive multiple of four (the studied family).

Parameters (all integers, derived only from ``n``)::

    T = floor(2 N / 3) + 1           global minimum of valid signatures
    F = floor(3 N / 10)              targeted static fault tolerance (target only)
    d = floor(2 F / 5) + 1           regional cap, except d = 3 for n = 4
    h = floor((5 d - 1) / 2)         five-group budget
    r = n - d + 1                    regional overlap guarantee

With ``s_i`` the distinct valid signing seats of region ``i`` and the missing
count ``m_i = n - s_i`` a vote set is accepted iff

    1. sum(s_i) >= T, and
    2. for every five-region group G:  sum(min(m_i, d) for i in G) <= h.

The production check uses that the worst five-region group consists of the five
largest capped deficits: ``sum(sorted(min(m_i, d))[2:]) <= h``. The independent
reference in ``tests/v32/aq7_reference.py`` checks all 21 groups.

For n = 4 the rule is identical to v0.28 Q7 (``max(0, s-1) = 3 - min(4-s, 3)``):
``sum(min(m,3) over G) <= 7  <=>  sum(max(0, s-1) over G) >= 8``.

All consensus decisions use integer arithmetic only. The analysis helpers
return exact values; their proofs are in docs/v32/MATHEMATICAL_PROOFS.md and
they are re-checked by enumeration in tests/v32 and tools/v32/aq7_math.py.
Seat counts are not proven independent operators.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from .codec import require

AQ7 = "aq7"
REGIONS = 7
GROUP = 5
MIN_N = 4
MAX_N = 804          # 5628 guardians, the largest geometry studied in v0.32
N_STEP = 4


def valid_n(n: object) -> bool:
    return type(n) is int and MIN_N <= n <= MAX_N and n % N_STEP == 0


@dataclass(frozen=True)
class AQ7Params:
    n: int
    N: int
    T: int
    F: int
    d: int
    h: int
    r: int

    def wire(self) -> dict:
        return {"n": self.n, "N": self.N, "T": self.T, "F": self.F, "d": self.d, "h": self.h, "r": self.r}


@lru_cache(maxsize=None)
def params(n: int) -> AQ7Params:
    require(valid_n(n), "aq7 needs n = 4, 8, 12, ... seats per region (at most 804)")
    N = REGIONS * n
    T = (2 * N) // 3 + 1
    F = (3 * N) // 10
    d = 3 if n == 4 else (2 * F) // 5 + 1
    h = (5 * d - 1) // 2
    r = n - d + 1
    return AQ7Params(n, N, T, F, d, h, r)


def capped_deficits(counts, n: int) -> list:
    d = params(n).d
    return [min(n - s, d) for s in counts]


def worst_group_load(counts, n: int) -> int:
    """max over the 21 five-region groups of sum(min(n - s_i, d)) (sorted form)."""
    c = sorted(capped_deficits(counts, n))
    return sum(c[REGIONS - GROUP:])


def accept(counts, n: int) -> bool:
    """The only AQ7 predicate (production form). ``counts`` are distinct
    eligible signing seats per region, seven integers in 0..n."""
    counts = tuple(counts)
    require(len(counts) == REGIONS and all(type(x) is int and 0 <= x <= n for x in counts),
            "aq7 counts need seven regions with 0..n seats")
    p = params(n)
    return sum(counts) >= p.T and worst_group_load(counts, n) <= p.h


# ----------------------------------------------------------------- analysis
@lru_cache(maxsize=None)
def max_tolerable_missing(n: int) -> int:
    """Largest total number of missing seats in some accepted configuration
    (the deficits may be placed adversarially-favourably). Exact, see
    MATHEMATICAL_PROOFS.md, Satz 7."""
    p = params(n)
    best = 0
    for k in range(0, GROUP):          # k regions with capped deficit d (fully missing)
        rest = p.h - k * p.d
        if rest < 0:
            break
        slots = GROUP - k
        top = min(rest, slots * (p.d - 1))
        c5 = min(rest // slots, p.d - 1)
        best = max(best, k * n + top + 2 * c5)
    return best


def min_blocking(n: int) -> int:
    """Smallest number of missing seats that can prevent every certificate."""
    p = params(n)
    return min(p.N - p.T + 1, p.h + 1)


def guaranteed_tolerance(n: int) -> int:
    """Every set of at most this many missing seats leaves an accepted set."""
    return min_blocking(n) - 1


def max_non_quorum(n: int) -> int:
    return params(n).N - min_blocking(n)


def min_quorum_size(n: int) -> int:
    p = params(n)
    return max(p.T, p.N - max_tolerable_missing(n))


def global_overlap(n: int) -> int:
    p = params(n)
    return 2 * p.T - p.N


def analysis(n: int) -> dict:
    p = params(n)
    tol = guaranteed_tolerance(n)
    return {
        "quorum_rule": AQ7, "regions": REGIONS, "seats_per_region": n, **p.wire(),
        "rule": "sum(s) >= T and max over 21 five-region groups of sum(min(n - s_i, d)) <= h",
        "global_overlap": global_overlap(n),
        "regional_overlap": {"regions": 3, "seats": p.r},
        "min_quorum_size": min_quorum_size(n),
        "max_non_quorum": max_non_quorum(n),
        "min_blocking": min_blocking(n),
        "guaranteed_static_tolerance": tol,
        "target_F_met": tol >= p.F,
        "whole_regions_tolerated": max(k for k in range(0, REGIONS + 1)
                                       if k * n <= p.N - p.T and min(k, GROUP) * p.d <= p.h),
        "interpretation": "Seat counts, not proven independent operators. Intersection guarantees are "
                          "combinatorial; they are not a full BFT safety or liveness proof.",
    }
