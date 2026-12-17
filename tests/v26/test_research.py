"""v0.26 research modules: unbounded geometry analysis agrees with the
consensus geometry, historical sortition figures reproduce, joint committee
events agree with brute force, trust-capacity reference and the ESI
reconciliation of the v0.25 long-term figures."""
import itertools
import os
import sys
from fractions import Fraction

import pytest

from omunta.core import quorum as Q
from omunta.ocgp import selection as SEL
from omunta.research import geom26 as G
from omunta.research import sortition26 as S
from omunta.research import trustcap26 as T
from omunta.core.codec import Reject as ProtocolError

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def core(sizes):
    regions = {f"r{i}": [f"s{i}_{j:02d}" for j in range(n)] for i, n in enumerate(sizes)}
    return Q.geometry(regions)


GEOMS = [(n,) for n in range(4, 17)] + [G.split(n, m) for n in range(8, 65, 3) for m in (2, 3, 4)] \
    + [(4, 4, 4, 4), (16, 16, 16, 16), (5, 3, 3), (7, 7, 2)]


@pytest.mark.parametrize("sizes", GEOMS)
def test_geom26_equals_consensus_geometry(sizes):
    g, c = G.Geo(tuple(sizes)), core(sizes)
    assert (g.flat, g.regional, g.local) == (c.flat, c.regional, tuple(c.local))
    assert g.min_blocking == c.min_blocking_keys()
    assert g.min_conflict == c.min_conflict_keys()


def test_geometries_beyond_max_seats():
    """Exact values for the study geometries above MAX_SEATS (research only,
    MAX_SEATS stays 64 in consensus)."""
    exp = {100: ((25, 25, 25, 25), 34, 18), 151: (None, 51, 26), 202: ((51, 51, 50, 50), 68, 34),
           256: (None, 86, 44)}
    for n, (sizes, mc, mb) in exp.items():
        g = G.study_geometry(n)
        if sizes:
            assert g.sizes == sizes
        assert (g.min_conflict, g.min_blocking) == (mc, mb)
    assert G.study_geometry(202).max_non_quorum == 168


def test_v_bounds_v16():
    g = G.study_geometry(16)
    assert g.v_static() == Fraction(5, 8)
    assert g.v_dynamic() == 1 - Fraction(g.max_non_quorum, 16)
    assert G.Geo((4,)).v_dynamic() == Fraction(1, 2)
    assert G.Geo((4, 4, 4, 4)).v_dynamic() == Fraction(1, 4)
    assert G.Geo((16,)).v_dynamic() == Fraction(3, 8)


def test_historical_figures_reproduce():
    rows = S.historical()
    assert f"{rows[0]['union_bound_percent']:.10f}".startswith("0.0000000176") or \
        abs(rows[0]["union_bound_percent"] - 1.77e-8) < 0.02e-8
    assert round(rows[1]["union_bound_percent"], 5) == 0.18397


def test_exact_fraction_matches_float():
    f = S.exact_fraction_block_flat(1000, 200, 202, 68)
    assert float(f) == pytest.approx(S.tail(S.hyper_pmf(1000, 200, 202), 68), rel=1e-9)


@pytest.mark.parametrize("sizes", [(4,), (3, 3), (4, 4, 4, 4), (5, 4, 3)])
@pytest.mark.parametrize("p", [0.1, 0.3])
def test_joint_events_match_brute_force(sizes, p):
    g = G.Geo(sizes)
    ev = S.joint_events(g, S.region_dists(g, p))
    brute = {k: 0.0 for k in ev}
    for bad in itertools.product(*[range(n + 1) for n in sizes]):
        pr = 1.0
        for b, n in zip(bad, sizes):
            pr *= S.binom_pmf(n, p)[b]
        tot = sum(bad)
        fb = tot >= g.n - g.flat + 1
        rb = sum(b >= n - q + 1 for b, n, q in zip(bad, sizes, g.local)) >= g.m - g.regional + 1
        brute["block_flat"] += pr * fb
        brute["block"] += pr * (fb or rb)
        brute["conflict_nc"] += pr * (tot >= g.min_conflict)
        brute["control"] += pr * (tot >= g.flat and sum(b >= q for b, q in zip(bad, g.local)) >= g.regional)
        # blocking predicate agrees with the consensus capacity check
        c = core(sizes)
        avail = set()
        for (_, seats), b in zip(c.regions, bad):
            avail |= set(seats[b:])
        assert (not c.capacity(avail)) == (fb or rb)
    for k in ev:
        assert ev[k] == pytest.approx(brute[k], abs=1e-12)


def test_horizon_and_rule_of_three():
    assert S.elections_in(30) == 157_788
    assert S.horizon(1e-3, 10 ** 4) == 1.0
    assert S.rule_of_three(1000) == pytest.approx(3 / 1000, rel=0.01)


def test_trust_capacity_reference():
    r = T.reference()
    assert r["seats"] == 202 and r["g_max"] == 33 and r["guests_within_capacity"]
    assert r["core_overlap"] == 35
    assert r["max_faulty_core_both"] == 34


def test_vouchbook_f5_f6():
    core_ids = [f"c{i}" for i in range(10)]
    vb = T.VouchBook(core_ids, K=5)
    vb.open("g1", core_ids[:5])
    vb.open("g2", core_ids[5:])
    vb.check()
    assert vb.active() == T.g_max(10, 5) == 2
    with pytest.raises(ProtocolError):
        vb.open("g3", core_ids[:5])                      # capacity exhausted
    with pytest.raises(ProtocolError):
        vb.open("g4", ["g1"] + core_ids[1:5])            # no onward delegation
    with pytest.raises(ProtocolError):
        vb.open("g5", core_ids[:4] + core_ids[:1])       # K distinct guarantors
    vb.close("g1")
    vb.open("g3", core_ids[:5])                          # capacity returns after the mandate ends
    vb.check()


def test_cohort_bound_k1_and_inverse():
    for W in (1, 7, 40, 2016):
        for cap in (1, 2, 5):
            for seats in range(1, 30):
                span = SEL.min_span_for_seats(seats, W, cap)
                assert SEL.max_seats_for_span(span, W, cap) >= seats
                if span > 0:
                    assert SEL.max_seats_for_span(span - 1, W, cap) < seats
    for mb in range(2, 70):
        cap = SEL.recommended_cap(mb)
        assert cap >= 1 and cap < mb
        if mb >= 4:
            assert -(-mb // cap) >= 4


def test_esi_reconciliation_headline_and_recursion():
    sys.path.insert(0, os.path.join(ROOT, "tools", "v26"))
    try:
        import esi_reconcile as R
    finally:
        sys.path.pop(0)
    h = R.headline()
    assert h["arithmetic_consistent"]
    assert h["X_locked_total"] == 286156.8 and h["current_epoch_bound"] == 95385.6
    rec = R.recursion()
    assert rec["sum_tail_equals_X"]
    # b_e + b_(e-1) + b_(e-2) = X  =>  b_e = b_(e-3) once X is constant:
    # period 3 in general; with a 180-day linear ramp (180 = 0 mod 3) the
    # three phases coincide and every epoch binds exactly X/3
    tail = rec["period3_tail"]
    assert tail == [95385.6] * 3
    ramp = [r["ratio"] for r in rec["rows"] if r["day"] <= 6]
    assert ramp[:3] == [1.0, 0.5, 0.333333]          # oscillates during the ramp
