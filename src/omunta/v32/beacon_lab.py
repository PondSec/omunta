"""POCC-002e research only. No consensus or network activation."""
from itertools import combinations

N = 28
F = 7


def _groups():
    """Cover every possible set of 21 honest seats by an eight-seat subset."""
    triples = [tuple(range(i, i + 3)) for i in range(0, 24, 3)]
    buckets = triples + [(24, 25), (26, 27)]
    for a, b, c in combinations(buckets, 3):
        clean = a + b + c
        if len(clean) >= 8:
            yield clean[:8]
        else:
            # One triple and both pairs are clean. The seven other triples
            # then have at most seven faults. If all are hit, each has one.
            # If some are clean, another combination above already works.
            other = next(t for t in triples if t != a)
            for x in other:
                yield tuple(sorted((*clean, x)))


GROUPS = tuple(_groups())
