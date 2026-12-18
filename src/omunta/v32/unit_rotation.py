"""SYBIL-001a. Fixed capacity roster experiment, never used by consensus.

An external source must supply a permutation of stable, unique capacity
units fixed before the draw. Credential ownership is deliberately absent.
A unit may carry one independent seat key. This relaxes the current
one-seat-per-credential constraint and does not prove key independence.
"""
from collections import deque
from fractions import Fraction
from functools import lru_cache
from itertools import product
from math import comb, prod

from ..core import aq7


def rotations(permutation, elections):
    """Yield seven regions of four seats, oldest first, with one change each.

    At least six rows keep departing units out for the next election.
    The roster and its order remain frozen for this experiment.
    """
    units = tuple(permutation)
    if type(elections) is not int or elections < 1:
        raise ValueError("positive election count required")
    if len(units) < 42 or len(units) % 7 or len(set(units)) != len(units):
        raise ValueError("need at least six complete rows of distinct units")
    rows = deque(units[i:i + 7] for i in range(0, len(units), 7))
    for _ in range(elections):
        yield tuple(zip(rows[0], rows[1], rows[2], rows[3]))
        rows.rotate(-1)


def assign(permutation, holdings, elections):
    """Attach credential labels only after checking a partition of the roster."""
    units = tuple(permutation)
    owner = {}
    for credential, held in holdings.items():
        for unit in held:
            if unit in owner:
                raise ValueError("unit claimed twice")
            owner[unit] = credential
    if set(owner) != set(units):
        raise ValueError("holdings must cover exactly the frozen roster")
    for plan in rotations(units, elections):
        yield tuple(tuple(owner[u] for u in region) for region in plan)


@lru_cache(maxsize=1)
def _blocking_patterns():
    """Count blocking subsets by size, using the registry's AQ7 predicate."""
    counts = [0] * 29
    for bad in product(range(5), repeat=7):
        if not aq7.accept([4 - b for b in bad], 4):
            counts[sum(bad)] += prod(comb(4, b) for b in bad)
    return tuple(counts)


def risk(total, controlled, elections=157_788):
    """Exact marginal probabilities under one uniform frozen permutation.

    The joint bound covers any bad majority among ANY 15 distinct seats
    or a static AQ7 block. Eight bad seats suffice for the former event.
    Repeated windows are counted once. No independence across elections.
    """
    if type(total) is not int or total < 42 or total % 7:
        raise ValueError("invalid roster size")
    if type(controlled) is not int or not 0 <= controlled <= total:
        raise ValueError("invalid controlled count")
    if type(elections) is not int or elections < 1:
        raise ValueError("invalid election count")
    denominator = comb(total, 28)
    block = exposure = overlap = Fraction()
    for b, patterns in enumerate(_blocking_patterns()):
        mass = Fraction(comb(controlled, b) * comb(total - controlled, 28 - b), denominator)
        block += mass * Fraction(patterns, comb(28, b))
        if b >= 8:
            exposure += mass
        if b >= aq7.global_overlap(4):
            overlap += mass
    return {"block": block, "eight_or_more": exposure, "overlap_count": overlap,
            "horizon_bound": min(Fraction(1), min(elections, total // 7) * exposure)}
