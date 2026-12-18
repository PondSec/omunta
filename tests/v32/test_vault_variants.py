"""VAULT-001c: vault fragment variants 5/7, 8/14, 20/50, 34/85."""
import random

import pytest

from omunta.research import storage_market as SM
from omunta.research import vault as V
from omunta.research import vault_variants as VV


@pytest.mark.parametrize("k,n", [(5, 7), (8, 14), (4, 9)])
@pytest.mark.parametrize("d,r", [(0.003, 7), (0.01, 2)])
def test_matrix_chain_equals_v31_loss_model(k, n, d, r):
    assert VV.loss_probability(k, n, d, r, days=60) == pytest.approx(V.loss_probability(k, n, d, r, days=60),
                                                                     rel=1e-9, abs=1e-15)


@pytest.mark.parametrize("k,n", VV.VARIANTS)
def test_codec_rebuilds_after_losing_exactly_n_minus_k(k, n):
    rng = random.Random(n)
    data = rng.randbytes(k * 257)
    frags = SM.rs_encode(data, k, n)
    assert len(frags) == n and {len(f) for f in frags} == {257}
    keep = rng.sample(range(n), k)
    assert SM.rs_decode({i: frags[i] for i in keep}, k, n) == data
    with pytest.raises(Exception):
        SM.rs_decode({i: frags[i] for i in keep[:-1]}, k, n)


def test_region_placement_with_more_fragments_than_regions():
    assert [VV.regions_survivable(k, n) for k, n in VV.VARIANTS] == [2, 3, 4, 4]
    assert VV.region_loads(85) == [13] + [12] * 6
    assert sum(VV.region_loads(50)) == 50


def test_correlated_region_outage_dominates_independent_model():
    """For the wide codes the independent unavailability is negligible, the
    region-outage term is many orders of magnitude larger."""
    for k, n in ((20, 50), (34, 85)):
        indep = VV.unavailable(k, n, 0.98)
        region = VV.unreachable_with_regions(k, n, 0.01, 0.98)
        assert indep < 1e-30 and region > 1e-9
    # without region outages the combined model reduces to the independent one
    assert VV.unreachable_with_regions(8, 14, 0.0, 0.98) == pytest.approx(VV.unavailable(8, 14, 0.98))


def test_repair_downloads_one_file_per_fragment_and_storage_factor():
    for k, n in VV.VARIANTS:
        t = VV.repair_traffic(k, n, 4 * 2 ** 20)
        assert 4 * 2 ** 20 <= t["download_per_repaired_fragment"] < 4 * 2 ** 20 + k
        assert t["stored_bytes"] / (4 * 2 ** 20) == pytest.approx(n / k, rel=1e-3)
