"""Finite two-value checks for freeze, READY and historical quorum assumptions.

This enumerates quorum intersections, rather than modeling the full HotStuff
state machine. A missing witness, mobile faults and a stale old-key anchor
are deliberate negative controls.
"""
from itertools import combinations
import json

from omunta.ocgp.security import lab_geometry


def quorums(geometry):
    return [frozenset(group) for n in range(geometry.flat, geometry.n + 1)
            for group in combinations(geometry.seats, n) if geometry.satisfied(group)]


def check(sizes, faults):
    geometry = lab_geometry(sizes)
    certificates = quorums(geometry)
    failures = 0
    example = None
    checked = 0
    for faulty in combinations(geometry.seats, faults):
        corrupt = set(faulty)
        for committed in certificates:
            for frozen in certificates:
                checked += 1
                witnesses = committed & frozen - corrupt
                if not witnesses:
                    failures += 1
                    example = example or {"faulty": sorted(corrupt), "commit": sorted(committed),
                                          "freeze": sorted(frozen)}
    return {"regions": sizes, "faults": faults, "min_intersection": geometry.min_conflict_keys(),
            "min_block": geometry.min_blocking_keys(), "checked": checked,
            "unwitnessed_commit": failures, "example": example}


def study():
    geometry = lab_geometry([4])
    a, b, c, d = geometry.seats
    old = {a, b, c}
    frozen = {a, b, d}
    independent = old & frozen
    assert independent == {a, b}
    return {
        "cuts": [check([4], f) for f in (0, 1, 2)] + [check([4, 4], f) for f in (1, 3, 4)],
        "mobile_faults": {"old": sorted(old), "freeze": sorted(frozen), "exposed": [a, b],
                          "honest_retained_intersection": len(independent - {a, b})},
        "ready_without_freeze": {"old_can_commit": True, "new_can_commit": True,
                                 "shared_coin_value_required": False},
        "assumptions": ["static faulty seats during the transition", "complete reports of honest witnesses",
                        "authenticated old and new configuration", "READY is tied to one certified plan"],
    }


if __name__ == "__main__":
    print(json.dumps(study(), indent=2))
