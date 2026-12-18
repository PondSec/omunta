"""Q7-002: correlated failures by zone, region, provider and operator
(tools/v32/correlated_risk.py). Checks the vectorised rule, the sampler
against exact enumeration, the closed-form floors and the stored results."""
import importlib.util
import itertools as it
import json
import math
import os

import numpy as np
import pytest

from omunta.core import aq7

pytest.importorskip("scipy")

HERE = os.path.dirname(__file__)
ROOT = os.path.join(HERE, "..", "..")
_spec = importlib.util.spec_from_file_location("correlated_risk", os.path.join(ROOT, "tools", "v32", "correlated_risk.py"))
CR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CR)
DATA = os.path.join(ROOT, "research", "v32", "risk", "correlated.json")


@pytest.mark.parametrize("n", [4, 8, 120])
def test_vectorised_rule_equals_production(n):
    rng = np.random.default_rng(n)
    cnt = n - np.minimum(n, rng.geometric(0.3, size=(3000, 7)) - 1)
    got = CR.accept_vec(cnt, n)
    assert all(bool(g) == aq7.accept(list(map(int, c)), n) for g, c in zip(got, cnt))


def test_sampler_matches_exact_enumeration():
    prm = dict(CR.BASE, q_zone=0.0, q_region=0.0, q_provider=0.0, q_operator=0.0, q_seat=0.1)
    mc = CR.simulate_availability(4, prm, 100_000, np.random.default_rng(1))
    ex = CR.exact_iid_unavailability(4, 0.1)
    assert mc["ci95"][0] <= ex <= mc["ci95"][1]


def test_region_floor_by_enumeration():
    prm = dict(CR.BASE, q_zone=0.01, q_region=0.05)
    tot = 0.0
    for z in it.product((0, 1), repeat=3):
        for r in it.product((0, 1), repeat=7):
            w = math.prod(prm["q_zone"] if b else 1 - prm["q_zone"] for b in z)
            w *= math.prod(prm["q_region"] if b else 1 - prm["q_region"] for b in r)
            down = set(i for i, b in enumerate(r) if b)
            for zi, b in enumerate(z):
                if b:
                    down |= set(CR.ZONES[zi])
            if len(down) >= 3:
                tot += w
    assert CR.region_floor(prm) == pytest.approx(tot, rel=1e-12)


@pytest.mark.parametrize("n", [4, 8, 120])
def test_three_lost_regions_always_block(n):
    assert not aq7.accept([0, 0, 0, n, n, n, n], n)


def test_uniform_loss_limit_below_one_third():
    for n in CR.GEOMETRIES:
        lim = CR.uniform_loss_limit(n)
        assert aq7.accept([n - lim["seats_per_region"]] * 7, n)
        assert not aq7.accept([n - lim["seats_per_region"] - 1] * 7, n)
        assert lim["share"] < 1 / 3


def test_safety_risk_monotone_and_exact_without_providers():
    from scipy import stats
    prm = dict(CR.BASE, p_provider=0.0, block=1)
    for n in (4, 44, 120):
        p = aq7.params(n)
        r = CR.safety_risk(n, prm)["p_byz_ge_overlap"]
        assert r == pytest.approx(stats.binom.sf(2 * p.T - p.N - 1, p.N, prm["p_operator"]), rel=1e-12)
    vals = [CR.safety_risk(120, dict(prm, p_operator=x))["p_byz_ge_overlap"] for x in (0.05, 0.1, 0.2, 0.3)]
    assert vals == sorted(vals)


def test_stored_results():
    d = json.load(open(DATA))
    assert d["checks"]["iid_n4_q10"]["inside_ci"]
    assert set(d["availability"]) == set(CR.SWEEPS) and set(d["safety"]) == set(CR.SAFETY_SWEEPS)
    # a provider holding more than the uniform loss limit dominates: unavailability ~ q_provider
    row = d["availability"]["q_provider"]["0.01"]
    assert all(r["unavailability"] > 0.005 for r in row.values())
    row = d["availability"]["top_share"]["0.2"]
    assert all(r["upper95"] < 1e-3 for r in row.values())
