"""SYBIL-001 / POCC-002: properties of the attack simulations
(tools/v32/sybil_attacks.py, quick mode) and equivalence of the Monte Carlo
draw with the consensus lottery ``ocgp.pocc.order``."""
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("chiapos")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "v32"))

import sybil_attacks as S  # noqa: E402
from omunta.ocgp import pocc as PO  # noqa: E402


@pytest.fixture(scope="module")
def quick(tmp_path_factory):
    return S.main(["--quick", "--out", str(tmp_path_factory.mktemp("sybil") / "sybil.json")])


def test_first_draw_tracks_capped_weight(quick):
    rows = {r["split"]: r for r in quick["identities"]["rows"]}
    big = rows["1 x 40 (capped to 10)"]
    assert big["counted_units"] == 10
    for r in rows.values():
        assert abs(r["measured_first_seat"] - r["expected_first_seat"]) < 0.06
    assert big["expected_first_seat"] < rows["40 x 1"]["expected_first_seat"]


def test_self_dealing_and_switching_give_nothing(quick):
    assert quick["self_dealing"]["qualified_units"] == 0
    rot = {r["identity_sets_sharing_one_unit"]: r["qualified_units_total"] for r in quick["switching"]["rotation"]}
    assert rot[1] == 1 and rot[2] == rot[3] == rot[5] == 0
    assert quick["switching"]["availability_slack_amplification"] < 1.02


def test_shared_uplink_never_exceeds_honest_units(quick):
    up = quick["uplink"]
    assert up["max_overclaim"] == pytest.approx(0.0309, abs=1e-4)
    for r in up["rows"]:
        assert r["units_declared_group"] <= up["honest_units_for_uplink"]
        assert r["units_separate_groups"] <= up["honest_units_for_uplink"]


def test_lottery_seat_share_is_proportional(quick):
    for r in quick["lottery"]["rows"]:
        ratio = r["spread_over_7"]["seat_share"] / r["attacker_share"]
        assert 0.75 < ratio < 1.25


def test_replot_deadline_report(quick):
    rp = quick["replot"]
    assert rp["rows"][0]["k"] == 18 and rp["rows"][0]["proofs"] >= 4
    assert rp["k32_cpu_single_thread_seconds_extrapolated"] > rp["deadline_seconds_normative"]
    assert rp["fake_plots_per_gpu_per_epoch"] >= 1          # honest finding: a GPU can recompute plots


def test_numpy_draw_matches_consensus_order():
    w = {"a": 1, "b": 2, "c": 3, "d": 6}
    trials = 3000
    cons = Counter()
    for t in range(trials):
        cons.update(PO.order("c", f"s{t}", 1, "r", w, limit=2))
    rng = np.random.default_rng(3)
    arr = np.array([1, 2, 3, 6], dtype=float)
    mc = Counter()
    for _ in range(trials):
        keys = np.log(rng.random(4)) / arr
        for i in np.argsort(-keys)[:2]:
            mc["abcd"[i]] += 1
    for k in w:
        assert abs(cons[k] - mc[k]) / trials < 0.06


def test_split_changes_multiple_places_at_equal_total_weight():
    """SYBIL-001: raw order before cohort filtering, fixed total weight 2 vs 2."""
    trials = 6000
    for attacker, expected in [({"a": 2}, 1), ({"a": 1, "b": 1}, 7 / 6)]:
        first = places = 0
        for i in range(trials):
            top = PO.order("c", f"split{i}", 1, "r0", {"honest": 2, **attacker}, limit=2)
            first += top[0] in attacker
            places += sum(cid in attacker for cid in top)
        print(attacker, first, places)
        assert abs(first / trials - 0.5) < 0.03
        assert abs(places / trials - expected) < 0.02


def test_two_vacancies_after_cohort_filter():
    from omunta.ocgp import selection

    for cohorts, expected in [({"a": 1}, 6000), ({"a": 1, "b": 1}, 6000),
                              ({"a": 1, "b": 2}, 7002)]:
        weights = {"honest": 2, **{c: 2 // len(cohorts) for c in cohorts}}
        group = {"honest": 3, **cohorts}
        total = 0
        for i in range(6000):
            order = PO.order("c", f"split{i}", 1, "r0", weights)
            picked, missing = selection.select([("x", None), ("y", None)], order, group.get, {}, 1)
            assert not missing
            total += sum(row[2] in cohorts for row in picked)
        assert total == expected


def test_one_rotation_per_election():
    """Four seats, six honest units, two adversarial units. One election cooldown, no churn."""
    from omunta.ocgp import selection

    for attack, same in [({"a": 2}, False), ({"a": 1, "b": 1}, True),
                         ({"a": 1, "b": 1}, False)]:
        weights = {**{str(i): 1 for i in range(6)}, **attack}
        group = lambda c: "a" if same and c in attack else c
        seats = list("0123")
        cooling = None
        doubles = 0
        for e in range(1, 2001):
            order = PO.order("c", f"rotate{e}", e, "r0",
                             {c: w for c, w in weights.items() if c not in seats and c != cooling})
            counts = selection.cohort_counts(seats, group)
            picked, missing = selection.select([("due", seats[0])], order, group, counts, 1)
            assert not missing
            cooling = seats[0]
            seats = seats[1:] + [picked[0][2]]
            doubles += len(set(seats).intersection(attack)) == 2
        assert doubles == (430 if len(attack) == 2 and not same else 0)


def test_full_occupancy_and_one_seat_per_credential_preclude_split_neutrality():
    """Three identical units in separate cohorts, two vacancies. Enumerate all orders."""
    from fractions import Fraction
    from itertools import permutations
    from omunta.ocgp import selection

    def mean(owners):
        totals = Counter()
        for order in permutations(owners):
            chosen, missing = selection.select([("x", None), ("y", None)], order,
                                               lambda c: c, {}, 1)
            assert not missing
            totals[sum(owners[row[2]] == "A" for row in chosen)] += 1
        return Fraction(sum(n * count for n, count in totals.items()), totals.total())

    # With two credentials all orders fill both seats, regardless of weights.
    assert mean({"a": "A", "h": "H"}) == 1
    # Splitting 2 into 1+1 makes all three weights equal and orders equiprobable.
    assert mean({"a": "A", "b": "A", "h": "H"}) == Fraction(4, 3)
