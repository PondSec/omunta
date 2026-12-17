"""Independent reference models for the v0.28 Q7 tests (no consensus code).

Written from the task text, not from ``omunta.core.quorum``: the Q7 score is
taken as the minimum over all 21 five-region subsets instead of the sorted
form, and the old rule is the dual floor written out for 7 x 4 seats.
"""
from __future__ import annotations

import itertools as it
import math

FIVE = tuple(it.combinations(range(7), 5))  # the 21 five-region groups


def score_21(v) -> int:
    return min(sum(v[i] - (v[i] > 0) for i in g) for g in FIVE)


def q7_ref(v) -> bool:
    return sum(v) >= 19 and score_21(v) >= 8


def old_ref(v) -> bool:
    return sum(v) >= 19 and sum(x >= 3 for x in v) >= 5


def q6_ref(v) -> bool:
    """Comparison model only (research): old rule without profile 1133344 or >= 22."""
    return (old_ref(v) and sorted(v) != [1, 1, 3, 3, 3, 4, 4]) or sum(v) >= 22


def ways(v) -> int:
    """Seat subsets with exactly these per-region counts."""
    return math.prod(math.comb(4, x) for x in v)


def all_vectors():
    return it.product(range(5), repeat=7)


def arrangements(profile) -> int:
    """Number of distinct orderings of a sorted 7-tuple."""
    n = math.factorial(7)
    for c in set(profile):
        n //= math.factorial(profile.count(c))
    return n


def profiles():
    """All 330 sorted vectors with entries 0..4."""
    return sorted({tuple(sorted(v)) for v in all_vectors()})
