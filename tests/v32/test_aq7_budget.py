"""Q7-001: fault budget of the planned AQ7 geometries (tools/v32/aq7_budget.py).

g_k (further failures tolerated with k whole regions down) is checked by
enumeration for small n; the Z3 results for all planned geometries must be
exact and match the closed forms."""
import importlib.util
import itertools as it
import json
import os

import pytest

from omunta.core import aq7

HERE = os.path.dirname(__file__)
ROOT = os.path.join(HERE, "..", "..")
DATA = os.path.join(ROOT, "research", "v32", "formal", "aq7_budget.json")


def _g_brute(n, k):
    p = aq7.params(n)
    best = None
    for rest in it.product(range(n + 1), repeat=7 - k):
        counts = [0] * k + [n - x for x in rest]
        if not aq7.accept(counts, n):
            s = sum(rest)
            best = s if best is None else min(best, s)
    return best - 1          # largest extra that is always tolerated


@pytest.mark.parametrize("n,k", [(4, 1), (4, 2), (8, 2)])
def test_g_closed_form_matches_enumeration(n, k):
    p = aq7.params(n)
    assert _g_brute(n, k) == min(p.N - p.T - k * n, p.h - k * p.d)


def test_budget_json_exact_and_closed_forms():
    d = json.load(open(DATA))
    assert d["all_exact"]
    assert [r["N"] for r in d["geometries"]] == [28, 56, 84, 140, 196, 308, 420, 560, 840]
    for r in d["geometries"]:
        p = aq7.params(r["n"])
        assert r["overlap"] == 2 * p.T - p.N and r["tau"] == min(p.N - p.T, p.h)
        for k in ("1", "2"):
            g = r["g"][k]
            assert g["proved_tolerated"] and g["sharp"]
            w = g["blocking_witness"]
            assert sum(w[int(k):]) == g["value"] + 1 and not aq7.accept([p.n - x for x in w], p.n)
        for k in ("0", "1", "2"):
            b = r["B"][k]
            assert b["value"] == r["overlap"] - int(k) * r["n"]
            a_, b_ = b["witness_missing_a"], b["witness_missing_b"]
            assert aq7.accept([p.n - x for x in a_], p.n) and aq7.accept([p.n - x for x in b_], p.n)
            outside = sum(max(0, p.n - x - y) for x, y in list(zip(a_, b_))[int(k):])
            assert outside == b["value"]


def test_budget_reproducible_for_56_seats():
    pytest.importorskip("z3")
    spec = importlib.util.spec_from_file_location("aq7_budget", os.path.join(ROOT, "tools", "v32", "aq7_budget.py"))
    B = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(B)
    assert B.g_k(8, 1)["value"] == 10 and B.b_k(8, 2)["value"] == 4
