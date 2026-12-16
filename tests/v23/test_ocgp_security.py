"""A2 and section 4: bounds come from the real dual-floor geometry."""
from itertools import combinations

import pytest

from omunta.ocgp.security import (bounds, can_block, capture_series, exhaustive_minority_check, lab_geometry,
                                  reference, unilateral_certificate_possible)

SMALL = [[4], [5], [7], [10], [4, 4], [5, 4], [3, 3, 4], [4, 4, 4], [3, 3, 4, 4]]


@pytest.mark.parametrize("n", range(4, 65))
def test_reference_model(n):
    r = reference(n)
    if n % 3 == 1:
        assert r["q"] == 2 * r["f"] + 1 and r["overlap"] >= r["f"] + 1
    assert r["quorum_exceeds_f"]


@pytest.mark.parametrize("sizes", SMALL)
def test_min_quorum_size_matches_brute_force(sizes):
    g = lab_geometry(sizes)
    brute = min(len(c) for r in range(g.n + 1) for c in combinations(g.seats, r) if g.satisfied(c))
    assert bounds(g)["min_quorum_size"] == brute


@pytest.mark.parametrize("sizes", SMALL)
def test_exhaustive_minorities(sizes):
    exhaustive_minority_check(lab_geometry(sizes))


def test_three_equal_regions_two_refusers_in_one_region_block():
    """Documented property of the dual floor: with 3 regions of 4 every region
    must reach its local threshold, so 2 refusing seats in one region block."""
    g = lab_geometry([4, 4, 4])
    assert bounds(g)["min_blocking_keys"] == 2
    assert can_block(g, {"r0-g0", "r0-g1"})
    assert not can_block(g, {"r0-g0", "r1-g0"})


def test_single_guardian_never_certifies_alone():
    for sizes in SMALL:
        g = lab_geometry(sizes)
        for s in g.seats:
            assert not unilateral_certificate_possible(g, {s})


@pytest.mark.parametrize("sizes", [s for s in SMALL if min(s) >= 4])
def test_single_guardian_cannot_veto_if_every_region_has_4_seats(sizes):
    g = lab_geometry(sizes)
    assert not any(can_block(g, {s}) for s in g.seats)


def test_region_of_three_gives_single_seat_veto():
    """Finding: a region with 3 seats has local threshold 3. If every region is
    required (R = m), one refusing seat there blocks every certificate. OCGP
    therefore requires >= 4 seats per region for admission geometries."""
    g = lab_geometry([3, 3, 4])
    assert bounds(g)["min_blocking_keys"] == 1 and can_block(g, {"r0-g0"})


def test_capture_bound_one_seat_per_election_accumulates():
    """Counterexample: B=1 per election with fooled reviewers and no removal
    reaches the safety threshold of 16 seats (6) after 6 elections."""
    g = lab_geometry([16])
    t = bounds(g)["min_conflict_keys"]
    r = capture_series(0, 20, B=1, threshold=t)
    assert r["first_reaching_threshold"] == t
    assert r["series"][-1] == 20


def test_capture_bound_with_removal_can_be_stationary():
    r = capture_series(3, 50, B=1, removed=1, threshold=6)
    assert r["first_reaching_threshold"] is None and set(r["series"]) == {3}


def test_cut_intersections_with_static_and_mobile_faults():
    import runpy
    from pathlib import Path
    study = runpy.run_path(str(Path(__file__).resolve().parents[2] / "research/v23/handover_model.py"))["study"]
    report = study()
    assert [row["unwitnessed_commit"] > 0 for row in report["cuts"]] == [False, False, True, False, False, True]
    assert report["mobile_faults"]["honest_retained_intersection"] == 0
