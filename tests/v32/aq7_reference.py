"""Independent reference model for AQ7 (v0.32). Shares no code with
``omunta.core.aq7``: parameters are re-derived with Fraction arithmetic and
acceptance is evaluated over all 21 five-region groups explicitly."""
from __future__ import annotations

import itertools as it
import math
from fractions import Fraction

GROUPS = tuple(it.combinations(range(7), 5))
assert len(GROUPS) == 21


def ref_params(n: int) -> dict:
    N = 7 * n
    T = math.floor(Fraction(2 * N, 3)) + 1
    F = math.floor(Fraction(30, 100) * N)
    d = 3 if n == 4 else math.floor(Fraction(2 * F, 5)) + 1
    h = math.floor(Fraction(5 * d - 1, 2))
    return {"N": N, "T": T, "F": F, "d": d, "h": h, "r": n - d + 1}


def ref_accept(s, n: int) -> bool:
    p = ref_params(n)
    if sum(s) < p["T"]:
        return False
    for g in GROUPS:
        if sum(min(n - s[i], p["d"]) for i in g) > p["h"]:
            return False
    return True


def q7_v28(s) -> bool:
    """The v0.28 rule as written in docs/v028/Q7.md."""
    return sum(s) >= 19 and sum(max(0, x - 1) for x in sorted(s)[:5]) >= 8


def ways(v, n: int) -> int:
    return math.prod(math.comb(n, x) for x in v)


def arrangements(profile) -> int:
    k = math.factorial(7)
    for c in set(profile):
        k //= math.factorial(profile.count(c))
    return k


def sorted_profiles(n: int):
    return it.combinations_with_replacement(range(n + 1), 7)
