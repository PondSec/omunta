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
