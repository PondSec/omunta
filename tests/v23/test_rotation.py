"""R1 (arithmetic part): staggered round-robin reference model."""
import pytest
from hypothesis import given, settings, strategies as st

from omunta.core.codec import Reject
from omunta.ocgp.rotation import Rotation, cluster_exposure, configurations, sweep


def test_reference_example_32_16_2():
    r = Rotation(32, 16, 2)
    assert (r.cycle, r.term, r.active_per_cycle) == (16, 8, 8)
    r.check_cycle()


def test_sweep_reproduces_10062_configurations_and_460635_periods():
    assert sweep(80) == {"max_M": 80, "configurations": 10062, "election_periods": 460635}


@pytest.mark.parametrize("M,n,k", [(5, 4, 1), (2, 1, 1), (6, 3, 3), (8, 4, 4), (9, 6, 3), (80, 40, 40)])
def test_boundary_cases(M, n, k):
    r = Rotation(M, n, k)
    r.check_cycle()
    assert len(r.transition(0)[0]) == k


@pytest.mark.parametrize("M,n,k", [(4, 4, 1), (5, 4, 2), (10, 4, 3), (10, 0, 1), (10, 4, 0), (10, 4, 5)])
def test_invalid_parameters_rejected(M, n, k):
    with pytest.raises(Reject):
        Rotation(M, n, k)


def test_negative_election_rejected():
    with pytest.raises(Reject):
        Rotation(10, 4, 2).active(-1)


@settings(max_examples=200, deadline=None)
@given(st.integers(1, 200), st.integers(1, 40), st.integers(1, 40), st.integers(0, 10_000))
def test_property_each_election_k_out_k_in(M, n, k, e):
    if not (k <= n and n % k == 0 and M >= n + k):
        return
    r = Rotation(M, n, k)
    out, inc = r.transition(e)
    assert len(out) == len(inc) == k
    assert set(r.active(e + r.cycle)) == set(r.active(e))


def test_cluster_counterexample_20_4_1():
    """A 20 % global adversary can hold a whole deterministic committee."""
    x = cluster_exposure(Rotation(20, 4, 1), {0, 1, 2, 3})
    assert x["global_share"] == 0.2 and x["worst_committee_bad"] == 4


def test_configurations_generator_bounds():
    assert all(M >= n + k and n % k == 0 for M, n, k in configurations(30))
