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
