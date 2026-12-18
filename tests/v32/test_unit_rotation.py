"""SYBIL-001a: fixed unit assignments and their limits."""
from itertools import product

import pytest

from omunta.v32.unit_rotation import assign, rotations


@pytest.mark.parametrize("roster", [range(35), range(43), [1] * 42])
def test_bad_rosters(roster):
    with pytest.raises(ValueError):
        next(rotations(roster, 1))


def test_turnover_cooldown_and_full_cycle():
    plans = list(rotations(range(42), 8))
    assert plans[0] == plans[6]
    for current, following, later in zip(plans, plans[1:], plans[2:]):
        assert len(set().union(*current)) == 28
        for a, b, c in zip(current, following, later):
            assert a[1:] == b[:-1] and a[0] not in b + c
    for unit in range(42):
        assert sum(unit in region for plan in plans[:6] for region in plan) == 4


def test_all_relabellings_of_four_units_preserve_every_seat():
    controlled = (0, 7, 15, 29)
    baseline = list(assign(range(42), {"A": controlled, "H": set(range(42)) - set(controlled)}, 6))
    for labels in product(range(4), repeat=4):
        holdings = {"H": set(range(42)) - set(controlled)}
        for unit, label in zip(controlled, labels):
            holdings.setdefault(label, []).append(unit)
        for expected, actual in zip(baseline, assign(range(42), holdings, 6), strict=True):
            grouped = tuple(tuple("A" if c in labels else c for c in r) for r in actual)
            assert grouped == expected


def test_duplicate_missing_and_extra_claims_fail_closed():
    for claims in [{"a": range(42), "b": [0]}, {"a": range(41)}, {"a": range(43)}]:
        with pytest.raises(ValueError):
            next(assign(range(42), claims, 1))
