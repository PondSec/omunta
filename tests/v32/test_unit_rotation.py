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


def test_exact_risk_at_the_eight_seat_boundary():
    from fractions import Fraction
    from math import comb
    from omunta.v32.unit_rotation import risk

    assert not any(risk(42, 7).values())
    r = risk(42, 8)
    assert r["eight_or_more"] == Fraction(comb(28, 8), comb(42, 8))
    # Eight omissions block iff they fit in five regions with <=3 in each.
    # Enumerate unordered partitions independently of the AQ7 predicate.
    from itertools import combinations_with_replacement
    from math import factorial, prod

    ways = 0
    for pattern in combinations_with_replacement(range(4), 7):
        if sum(pattern) == 8 and pattern.count(0) >= 2:
            orders = factorial(7) // prod(factorial(pattern.count(i)) for i in range(4))
            ways += orders * prod(comb(4, i) for i in pattern)
    assert r["block"] == Fraction(ways, comb(42, 8))
    assert r["overlap_count"] == 0
    assert r["horizon_bound"] == 6 * r["eight_or_more"]
    assert risk(42, 8, 1)["horizon_bound"] == r["eight_or_more"]
    assert all(value == 1 for value in risk(42, 42).values())


def test_bad_risk_inputs():
    from omunta.v32.unit_rotation import risk

    for args in [(41, 1), (43, 1), (42, -1), (42, 43), (42, True), (42, 1, 0)]:
        with pytest.raises(ValueError):
            risk(*args)


def test_cycle_audit_finds_delayed_concentration_and_collusion():
    from omunta.v32.unit_rotation import audit_cycle

    # Last row enters in election 2. A and B have four seats each together then.
    domains = {"A": range(35, 39), "B": range(28, 32)}
    for u in set(range(42)).difference(*domains.values()):
        domains[str(u)] = [u]
    assert audit_cycle(range(42), domains, 1)["within_budget"]
    r = audit_cycle(range(42), domains, 2)
    assert r["limit"] == 7 and not r["within_budget"]
    assert r["worst"] == 8 and r["election"] == 2 and set(r["domains"]) == {"A", "B"}


def test_cycle_audit_requires_complete_coverage():
    from omunta.v32.unit_rotation import audit_cycle

    for roster in [[], range(41), range(43)]:
        with pytest.raises(ValueError):
            audit_cycle(roster, {"group": roster}, 1)
    for domains in [{"": range(42)}, {"a": range(41)}, {"a": range(42), "b": [0]}]:
        with pytest.raises(ValueError):
            audit_cycle(range(42), domains, 1)
    assert not audit_cycle(range(42), {"unknown": range(42)}, 1)["within_budget"]


def test_audit_command(tmp_path):
    import json
    from pathlib import Path
    import subprocess
    import sys

    tool = Path(__file__).resolve().parents[2] / "tools/v32/audit_unit_rotation.py"
    roster = tmp_path / "roster.json"
    rows = [[str(i), f"operator-{i}"] for i in range(42)]
    for records, size, expected in [(rows, 7, 0), (rows, 8, 1), (rows[:-1], 1, 2),
                                    (rows[:-1] + [rows[0]], 1, 2), (rows, 0, 2)]:
        roster.write_text(json.dumps(records))
        proc = subprocess.run([sys.executable, str(tool), str(roster), "--max-colluding", str(size)],
                              capture_output=True, text=True)
        assert proc.returncode == expected, proc.stderr
        if expected != 2:
            result = json.loads(proc.stdout)
            assert result["worst"] == size and result["within_budget"] == (expected == 0)


def test_frozen_horizon_budget_boundaries():
    from fractions import Fraction
    from omunta.v32.unit_rotation import risk

    for denominator, last in [(100, 41), (1000, 31), (10000, 23), (100000, 18)]:
        budget = Fraction(1, denominator)
        assert risk(700, last)["horizon_bound"] <= budget
        assert risk(700, last + 1)["horizon_bound"] > budget
    assert risk(700, 35)["horizon_bound"] == risk(700, 35, 100)["horizon_bound"]
    assert risk(700, 35)["eight_or_more"] * 157_788 > 1
