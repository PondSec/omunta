"""POCC-002a: exercise the lab lower bound independently of consensus."""
from itertools import combinations, product

import pytest

from omunta.v32.pocc_accounting import supported_bps


@pytest.mark.parametrize("k", range(1, 6))
def test_no_overcredit_with_honest_majority(k):
    # Missing reports, deflation, honest unequal rates and arbitrary inflation.
    quorum = k // 2 + 1
    for reports in product((None, 0, k, 2 * k, 10**12), repeat=k):
        present = [v for v in reports if v is not None]
        if len(present) < quorum:
            with pytest.raises(ValueError):
                supported_bps(present, k)
            continue
        bound = supported_bps(present, k)
        for honest in combinations(reports, quorum):
            assert bound <= sum(v or 0 for v in honest) // k


def test_asymmetric_and_balanced_costs():
    assert supported_bps([4_950_000, 4_950_000, 0], 3) == 1_650_000
    assert supported_bps([5_000_000] * 3, 3) == 3_333_333
    assert supported_bps([7_275_000] * 3, 3) == 4_850_000
    assert supported_bps([7_275_000, 7_275_000], 3) == 2_425_000
    assert supported_bps([7_275_000, 7_275_000, 10**12], 3) == 4_850_000


def test_strict_default_payload_budget():
    """Lower bound assumes disjoint honest payloads. Balanced case includes lead-in."""
    from omunta.core.params import STRICT_POCC_PROFILE, cooperative

    p = cooperative(profile=STRICT_POCC_PROFILE)
    k = p.pocc_probers
    m = k // 2 + 1
    needed = (p.pocc_probation_epochs * p.pocc_availability_permille + 999) // 1000
    assert needed == 177
    assert needed * p.pocc_b0_bps * p.pocc_probe_seconds // 8 == 2_212_500_000
    rate = (p.pocc_b0_bps * k + m - 1) // m
    assert supported_bps([rate] * k, k) >= p.pocc_b0_bps
    assert supported_bps([rate - 1] * k, k) < p.pocc_b0_bps
    seconds = p.pocc_probe_seconds + p.pocc_probe_lead_seconds
    assert p.pocc_probation_epochs * rate * seconds // 8 == 4_050_000_000


def test_strict_receiver_capacity_and_assignment_skew():
    from omunta.core.params import STRICT_POCC_PROFILE, cooperative
    from omunta.v32.pocc_accounting import strict_window_plan

    downloads = dict.fromkeys(range(28), 10**9)
    for k, shares in [(3, 400), (15, 1600)]:
        p = cooperative(profile=STRICT_POCC_PROFILE, pocc_probers=k)
        seats = list(range(k))
        groups = {i: (1, seats) for i in range(shares)}
        plan = strict_window_plan(p, downloads, groups)
        assert not plan["overload_bytes"]
        assert plan["bytes"][0] == 2_500_000_000
        groups[shares] = (1, seats)
        excess = strict_window_plan(p, downloads, groups)["overload_bytes"]
        assert excess == dict.fromkeys(seats, 2_500_000_000 // shares)
        for invalid in [seats[:-1], [0] * k, seats[:-1] + [28]]:
            with pytest.raises(ValueError):
                strict_window_plan(p, downloads, {"g": (1, invalid)})


def test_strict_plan_rounds_up_to_actual_byte_boundary():
    from omunta.core.params import STRICT_POCC_PROFILE, cooperative
    from omunta.v32.pocc_accounting import strict_window_plan

    for k in range(1, 16):
        p = cooperative(profile=STRICT_POCC_PROFILE, pocc_probers=15, pocc_probe_seconds=7)
        seats = list(range(k))
        plan = strict_window_plan(p, dict.fromkeys(seats, 10**9), {"g": (1, seats)})
        size = plan["bytes"][0]
        for n in (size - 1, size):
            reports = [k * (8 * n // 7)] * k
            assert (supported_bps(reports, k) >= p.pocc_b0_bps) == (n == size)


def test_strict_window_with_silent_receivers():
    from omunta.core.params import STRICT_POCC_PROFILE, cooperative
    from omunta.v32.pocc_accounting import strict_window_plan

    p = cooperative(profile=STRICT_POCC_PROFILE, pocc_probers=15, pocc_probe_seconds=7)
    for k in range(1, 16):
        seats = list(range(k))
        args = p, dict.fromkeys(seats, 10**9), {"g": (1, seats)}
        for silent in range((k - 1) // 2 + 1):
            size = strict_window_plan(*args, silent=silent)["bytes"][0]
            for n in (size - 1, size):
                reports = [k * (8 * n // 7)] * (k - silent)
                assert (supported_bps(reports, k) >= p.pocc_b0_bps) == (n == size)
        for invalid in [True, -1, 0.5, (k + 1) // 2]:
            with pytest.raises(ValueError, match="majority"):
                strict_window_plan(*args, silent=invalid)


@pytest.mark.parametrize("k,silent,total_bps", [
    (3, 0, 7_500_000), (3, 1, 15_000_000),
    (15, 0, 9_375_000), (15, 7, 75_000_000),
])
def test_strict_balanced_sender_cost(k, silent, total_bps):
    from omunta.core.params import STRICT_POCC_PROFILE, cooperative
    from omunta.v32.pocc_accounting import strict_window_plan

    p = cooperative(profile=STRICT_POCC_PROFILE, pocc_probers=k)
    seats = list(range(k))
    plan = strict_window_plan(p, dict.fromkeys(seats, 10**9), {"g": (1, seats)}, silent=silent)
    assert sum(plan["bytes"].values()) * 8 == total_bps * p.pocc_probe_seconds
    reports = [total_bps] * (k - silent)
    assert supported_bps(reports, k) == p.pocc_b0_bps
