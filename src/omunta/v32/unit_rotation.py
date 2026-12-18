"""SYBIL-001a. Fixed capacity roster experiment, never used by consensus.

An external source must supply a permutation of stable, unique capacity
units fixed before the draw. Credential ownership is deliberately absent.
A unit may carry one independent seat key. This relaxes the current
one-seat-per-credential constraint and does not prove key independence.
"""
from collections import deque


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
