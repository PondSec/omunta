"""POCC-002g. Thirteen simultaneous pairings for a single lab beacon."""

from ..core.codec import H
from .beacon_lab import GROUPS

DOMAIN = "OMUNTA/POCC-002g/lab/3"


def _pairs(r):
    # Round-robin tournament within each half. Position 13 is the pivot.
    for offset in (0, 14):
        yield (offset + 13, offset + r)
        for i in range(1, 7):
            yield (offset + (r + i) % 13, offset + (r - i) % 13)


PAIRINGS = tuple(tuple(_pairs(r)) for r in range(13))
ORDERS = tuple(tuple(s for pair in pairs for s in pair) for pairs in PAIRINGS)
FAMILIES = tuple(tuple(tuple(order[s] for s in g) for g in GROUPS) for order in ORDERS)


def instance(chain, epoch, previous, roster, r):
    """Reuse the v2 receipt format, with a separate context per pairing."""
    return H([DOMAIN, chain, r]), epoch, previous, [roster[s] for s in ORDERS[r]]
