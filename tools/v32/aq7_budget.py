#!/usr/bin/env python3
"""Quorum intersection and fault budget of the planned AQ7 geometries (Q7-001).

Usage:  python3 tools/v32/aq7_budget.py [--out research/v32/formal/aq7_budget.json]

For every step of the growth path 28 -> 56 -> 84 -> 140 -> 196 -> 308 -> 420
-> 560 -> 840 seats the script derives, with exact integers:

* T, 2T - N (guaranteed overlap), tau = min(N - T, h) (guaranteed crash
  tolerance), r (overlap per strong region);
* the combined budget: b Byzantine and c crashed or unreachable seats with
  b <= 2T - N - 1 and b + c <= tau keep safety and liveness for every
  placement (Z3 proofs for all n in aq7_smt.py: byz_global, tolerance);
* g_k: how many further seats may fail anywhere when k whole regions are
  already down (k = 1, 2). Closed form min(N - T - k n, h - k d); Z3 proves
  per geometry that every placement within g_k is a quorum and finds a
  blocking placement with g_k + 1 (exact);
* B_k: the least number of Byzantine seats *outside* k fully Byzantine
  regions that can cover the intersection of two quorums (k = 0, 1, 2),
  computed with Z3 Optimize (exact minimum). Byzantine seats confined to k
  whole regions plus fewer than B_k elsewhere cannot cause two conflicting
  certificates.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys

import z3

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "src"))
_spec = importlib.util.spec_from_file_location("aq7_smt", os.path.join(HERE, "aq7_smt.py"))
S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S)

from omunta.core import aq7  # noqa: E402

GEOMETRIES = S.GEOMETRIES


def _solver(n):
    s = z3.Solver()
    g = S.Geometry(s, n == 4, fixed=n)
    return s, g


def g_k(n: int, k: int) -> dict:
    p = aq7.params(n)
    closed = min(p.N - p.T - k * n, p.h - k * p.d)
    # every placement of closed further missing seats is a quorum
    s, g = _solver(n)
    x = g.deficits(s, "x")
    s.add(*[x[i] == n for i in range(k)])
    extra = z3.Sum(x[k:])
    s.add(extra <= closed, z3.Not(g.quorum(x)))
    holds = s.check() == z3.unsat
    # some placement of closed + 1 blocks
    s, g = _solver(n)
    x = g.deficits(s, "x")
    s.add(*[x[i] == n for i in range(k)])
    s.add(z3.Sum(x[k:]) == closed + 1, z3.Not(g.quorum(x)))
    sharp = s.check() == z3.sat
    witness = [s.model()[v].as_long() for v in x] if sharp else None
    return {"value": closed, "proved_tolerated": holds, "sharp": sharp, "blocking_witness": witness}


def b_k(n: int, k: int) -> dict:
    """Exact minimum by bisection over 'some quorum pair has <= t common seats
    outside regions 1..k'. Deficits inside those regions are set to 0 without
    loss (monotonicity keeps both quorums valid and the outside overlap is
    unchanged), overlaps are lower-bounded variables instead of max terms."""
    def feasible(t):
        s, g = _solver(n)
        a, b = g.deficits(s, "a"), g.deficits(s, "b")
        s.add(*[a[i] == 0 for i in range(k)], *[b[i] == 0 for i in range(k)])
        s.add(g.quorum(a), g.quorum(b))
        ov = z3.Ints(" ".join(f"o{i}" for i in range(S.R)))
        for i in range(S.R):
            s.add(ov[i] >= 0, ov[i] >= n - a[i] - b[i])
        s.add(z3.Sum(ov[k:]) <= t)
        if s.check() == z3.sat:
            m = s.model()
            return [m[v].as_long() for v in a], [m[v].as_long() for v in b]
        return None
    lo, hi = 0, 2 * aq7.params(n).T - aq7.params(n).N     # B_0 = 2T - N is the upper end
    best = feasible(hi)
    assert best is not None
    while lo < hi:
        mid = (lo + hi) // 2
        w = feasible(mid)
        if w is None:
            lo = mid + 1
        else:
            hi, best = mid, w
    return {"value": lo, "witness_missing_a": best[0], "witness_missing_b": best[1]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "research", "v32", "formal", "aq7_budget.json"))
    args = ap.parse_args()
    rows = []
    for n in GEOMETRIES:
        p = aq7.params(n)
        tau = min(p.N - p.T, p.h)
        row = {"n": n, "N": p.N, "T": p.T, "F": p.F, "d": p.d, "h": p.h, "r": p.r,
               "overlap": 2 * p.T - p.N, "byz_max": 2 * p.T - p.N - 1, "tau": tau,
               "tau_share": round(tau / p.N, 4), "byz_share": round((2 * p.T - p.N - 1) / p.N, 4),
               "g": {str(k): g_k(n, k) for k in (1, 2)},
               "B": {str(k): b_k(n, k) for k in (0, 1, 2)}}
        assert row["B"]["0"]["value"] == row["overlap"]
        rows.append(row)
        print(f"N={p.N:4d} T={p.T:4d} 2T-N={row['overlap']:3d} tau={tau:3d} "
              f"g1={row['g']['1']['value']:3d} g2={row['g']['2']['value']:3d} "
              f"B1={row['B']['1']['value']:3d} B2={row['B']['2']['value']:3d}", flush=True)
    ok = all(r["g"][k]["proved_tolerated"] and r["g"][k]["sharp"] for r in rows for k in r["g"])
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w") as fh:
        json.dump({"tool": "z3 " + z3.get_version_string(), "geometries": rows, "all_exact": ok},
                  fh, indent=2, sort_keys=True)
        fh.write("\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
