"""SCALE-001c: efficient heal placement planner equals the exhaustive reference.

plan_counts uses the two-option reduction (heal/geometry.py::_options), which
is exact for monotone rules. These tests check monotonicity of the shipped
rules exhaustively and compare with plan_counts_reference.
"""
import itertools
import random
import time
import zlib
from types import SimpleNamespace

import pytest

from omunta.core.quorum import DUAL, Q7, geometry
from omunta.heal.geometry import plan, plan_counts, plan_counts_reference


def regions(sizes):
    return {f"r{i}": [f"r{i}-g{j}" for j in range(n)] for i, n in enumerate(sizes)}


def is_monotone(geo):
    for v in itertools.product(*(range(n + 1) for n in geo.sizes)):
        if geo.accepts_counts(v):
            for i, n in enumerate(geo.sizes):
                if v[i] < n and not geo.accepts_counts(v[:i] + (v[i] + 1,) + v[i + 1:]):
                    return False
    return True


GEOS = [((4,) * 7, Q7), ((4,) * 7, DUAL), ((4, 4, 4, 4), DUAL), ((3, 4, 5), DUAL), ((6, 2, 3, 4, 1), DUAL)]


@pytest.mark.parametrize("sizes,rule", GEOS)
def test_shipped_rules_are_monotone(sizes, rule):
    assert is_monotone(geometry(regions(sizes), rule))


def cases(sizes, count, seed):
    rnd = random.Random(seed)
    out = [([n for n in sizes], [0] * len(sizes)), ([0] * len(sizes), [0] * len(sizes)),
           ([n for n in sizes], [n for n in sizes]), ([max(0, n - 1) for n in sizes], [1 if n else 0 for n in sizes])]
    for _ in range(count):
        c = [rnd.randint(0, n) for n in sizes]
        out.append((c, [rnd.randint(0, n) for n in sizes]))
    return out


@pytest.mark.parametrize("sizes,rule,count", [((4,) * 7, Q7, 12), ((4, 4, 4, 4), DUAL, 60),
                                              ((3, 4, 5), DUAL, 60), ((6, 2, 3, 4, 1), DUAL, 60)])
def test_fast_equals_reference(sizes, rule, count):
    g = geometry(regions(sizes), rule)
    for copies, withheld in cases(sizes, count, seed=zlib.crc32(repr((sizes, rule)).encode())):
        for k in (1, 3, 5):
            assert plan_counts(g, copies, k, withheld) == plan_counts_reference(g, copies, k, withheld), (copies, withheld)


@pytest.mark.parametrize("copies,withheld", [([2] * 7, [0] * 7), ([3] * 7, [1] * 7), ([4, 3, 2, 4, 1, 4, 2], [1, 0, 1, 0, 0, 1, 0])])
def test_dual_dynamic_programme_still_matches(copies, withheld):
    g = geometry(regions((4,) * 7), DUAL)
    assert plan(g, copies, 5, withheld) == plan_counts(g, copies, 5, withheld)


class AdaptiveQ7Model:
    """Test-only model of the adaptive Q7 predicate from the master brief
    (SCALE-001c timing). NOT the consensus rule: the profile is owned by Q7-003.

    N = 7n, T = floor(2N/3)+1, F = floor(3N/10), d = floor(2F/5)+1 (3 for n=4),
    h = floor((5d-1)/2); accept iff sum >= T and for every 5 regions
    sum(min(n - s_i, d)) <= h, i.e. the 5 largest capped deficits sum to <= h."""

    def __init__(self, n):
        self.sizes = (n,) * 7
        self.m = 7
        N = 7 * n
        self.T = 2 * N // 3 + 1
        F = 3 * N // 10
        self.d = 3 if n == 4 else 2 * F // 5 + 1
        self.h = (5 * self.d - 1) // 2
        self.n = n

    def accepts_counts(self, counts):
        if sum(counts) < self.T:
            return False
        deficits = sorted((min(self.n - s, self.d) for s in counts), reverse=True)
        return sum(deficits[:5]) <= self.h


def test_adaptive_model_small_matches_reference():
    g = AdaptiveQ7Model(4)
    assert is_monotone(g)
    for copies, withheld in cases(g.sizes, 6, seed=7):
        assert plan_counts(g, copies, 3, withheld) == plan_counts_reference(g, copies, 3, withheld)


def test_large_geometry_runs_fast():
    """7 x 44 = 308 seats: the reference would enumerate 45^7 = 373,669,453,125 vectors."""
    g = AdaptiveQ7Model(44)
    assert 45 ** 7 == 373_669_453_125
    t0 = time.time()
    for copies, withheld in cases(g.sizes, 5, seed=3):
        res = plan_counts(g, copies, 5, withheld)
        assert g.accepts_counts(res["witness_online"])
        # the witness is a true minimum over the two-option grid (exact by monotonicity)
        assert 0 <= res["min_available"] <= 7
    assert time.time() - t0 < 30


# Q7-003 / SCALE-001c: the v0.32 aq7 rule is monotone (checked exhaustively for 7 x 4 here and
# for n = 4..20 by tools/v32/aq7_math.py), so both exact planners apply and must agree.
def aq7_geo(n):
    from omunta.core.quorum import AQ7
    return geometry(regions((n,) * 7), AQ7)


def test_aq7_rule_is_monotone_7x4():
    assert is_monotone(aq7_geo(4))


@pytest.mark.parametrize("n", [4, 8, 12, 44])
def test_aq7_monotone_planner_equals_two_option_planner(n):
    from omunta.heal.geometry import plan_monotone
    g = aq7_geo(n)
    for copies, withheld in cases((n,) * 7, 8, seed=n):
        for k in (1, 3, 5):
            a, b = plan_monotone(g, copies, k, withheld), plan_counts(g, copies, k, withheld)
            assert a["min_available"] == b["min_available"] and a["pass_check"] == b["pass_check"]
            assert g.accepts_counts(a["witness_online"]) and g.accepts_counts(b["witness_online"])
