"""Q7-001a: Z3 proofs of the AQ7 statements for every admissible n.

The SMT encoding is first tied to the production predicate on concrete
vectors, then every universal claim must be proved and every mutation refuted.
Skipped when z3-solver is not installed (`pip install z3-solver`)."""
import importlib.util
import os
import random

import pytest

z3 = pytest.importorskip("z3")

from omunta.core import aq7  # noqa: E402

HERE = os.path.dirname(__file__)
_spec = importlib.util.spec_from_file_location(
    "aq7_smt", os.path.join(HERE, "..", "..", "tools", "v32", "aq7_smt.py"))
S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S)


def _params_in_z3(n):
    s = z3.Solver()
    g = S.Geometry(s, n == 4, fixed=n)
    assert s.check() == z3.sat
    m = s.model()
    return s, g, m


@pytest.mark.parametrize("n", [4, 8, 12, 20, 44, 120, 804])
def test_symbolic_parameters_match_production(n):
    _, g, m = _params_in_z3(n)
    p = aq7.params(n)
    got = tuple(m.eval(v).as_long() for v in (g.N, g.T, g.F, g.d, g.h))
    assert got == (p.N, p.T, p.F, p.d, p.h)
    assert m.eval(g.r).as_long() == p.r


@pytest.mark.parametrize("n", [4, 8, 12, 20])
def test_encoded_rule_equals_production_on_random_vectors(n):
    s, g, m = _params_in_z3(n)
    rnd = random.Random(n)
    for _ in range(400):
        # bias towards the boundary: few missing seats per region
        counts = [n - min(n, int(rnd.expovariate(1 / max(1, n // 3)))) for _ in range(7)]
        xs = [n - c for c in counts]
        val = m.eval(g.quorum(xs), model_completion=True)
        val2 = m.eval(g.quorum_sorted(xs), model_completion=True)
        assert z3.is_true(val) == aq7.accept(counts, n) == z3.is_true(val2)


@pytest.mark.parametrize("name,fn", S.UNIVERSAL)
@pytest.mark.parametrize("small", [True, False], ids=["n4", "n8plus"])
def test_claim(name, fn, small):
    r = S.check_universal(fn, small, 120_000)
    refuted = name.startswith("mut_") or (small and name in S.EXPECTED_FALSE_SMALL)
    assert r["result"] == ("counterexample" if refuted else "proved"), r


@pytest.mark.parametrize("small", [True, False], ids=["n4", "n8plus"])
def test_tolerance_sharp(small):
    assert S.check_sharpness(small, 120_000)["result"] == "proved"


def test_n4_counterexample_is_the_documented_exception():
    r = S.check_universal(S.c_h_ge_F, True, 120_000)
    assert r["model"]["h"] == 7 and r["model"]["F"] == 8
