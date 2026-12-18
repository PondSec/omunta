#!/usr/bin/env python3
"""Machine-checked AQ7 statements for every admissible n (Q7-001a).

Usage:  python3 tools/v32/aq7_smt.py [--out research/v32/formal/aq7_smt.json]

The AQ7 parameters are linear in n with integer division by constants, so
every statement below lies in linear integer arithmetic (Presburger
arithmetic), which is decidable. Each claim is checked by asserting its
negation and asking Z3 for a counterexample; ``unsat`` means the claim holds
for *all* n in the stated range, not only for sampled sizes.

Two ranges are checked separately, because d is defined differently:

* ``n = 4``  (d = 3 fixed, identical to v0.28 Q7)
* ``n >= 8, n % 4 == 0``  without an upper bound (production caps n at 804).

Vote sets are described by the missing seats x_i = n - s_i per region, which
is exact because the rule only looks at counts per region (Satz 2).
The trusted base is Z3 and this encoding; the encoding of the rule is
cross-checked against ``omunta.core.aq7.accept`` on random vectors in
tests/v32/test_aq7_smt.py.
"""
from __future__ import annotations

import argparse
import itertools as it
import json
import os
import platform
import sys
import time

import z3

R = 7
GROUPS = list(it.combinations(range(R), 5))      # all 21 five-region groups
PAIRS = list(it.combinations(range(R), 2))


class Geometry:
    """Symbolic AQ7 parameters for one range of n."""

    def __init__(self, s: z3.Solver, small: bool, fixed: int | None = None):
        self.n, self.N, self.T, self.F, self.d, self.h = z3.Ints("n N T F d h")
        n, N, T, F, d, h = self.n, self.N, self.T, self.F, self.d, self.h
        if small:
            s.add(n == 4)
        else:
            s.add(n >= 8, n % 4 == 0)
        if fixed is not None:
            s.add(n == fixed)
        s.add(N == 7 * n)
        # T = floor(2N/3) + 1
        s.add(3 * (T - 1) <= 2 * N, 2 * N < 3 * (T - 1) + 3)
        # F = floor(3N/10)
        s.add(10 * F <= 3 * N, 3 * N < 10 * F + 10)
        if small:
            s.add(d == 3)
        else:
            # d = floor(2F/5) + 1
            s.add(5 * (d - 1) <= 2 * F, 2 * F < 5 * (d - 1) + 5)
        # h = floor((5d - 1)/2)
        s.add(2 * h <= 5 * d - 1, 5 * d - 1 < 2 * h + 2)
        self.r = n - d + 1
        self.tau = z3.If(N - T < h, N - T, h)

    def deficits(self, s: z3.Solver, name: str):
        xs = z3.Ints(" ".join(f"{name}{i}" for i in range(R)))
        for x in xs:
            s.add(x >= 0, x <= self.n)
        return xs

    def cap(self, x):
        return z3.If(x < self.d, x, self.d)

    def quorum(self, xs):
        """AQ7 with all 21 groups (reference form)."""
        m = [self.cap(x) for x in xs]
        return z3.And(z3.Sum(xs) <= self.N - self.T,
                      *[z3.Sum([m[i] for i in g]) <= self.h for g in GROUPS])

    def quorum_sorted(self, xs):
        """Production form: sum of the five largest capped deficits <= h,
        written as total minus the two smallest (the two smallest form the
        pair with the least sum)."""
        m = [self.cap(x) for x in xs]
        least_pair = m[0] + m[1]
        for i, j in PAIRS[1:]:
            least_pair = z3.If(m[i] + m[j] < least_pair, m[i] + m[j], least_pair)
        return z3.And(z3.Sum(xs) <= self.N - self.T, z3.Sum(m) - least_pair <= self.h)


def overlap(g: Geometry, xa, xb):
    """Guaranteed common seats per region (identities chosen adversarially)."""
    return [z3.If(g.n - a - b > 0, g.n - a - b, 0) for a, b in zip(xa, xb)]


def verdict(res) -> str:
    if res == z3.unsat:
        return "proved"
    if res == z3.sat:
        return "counterexample"
    return "unknown"


# ------------------------------------------------------------------ claims
def c_params(s, g):
    """d <= n, r >= 1, 5d >= h + 1, h >= 2d, N - T >= 2n."""
    return z3.And(g.d <= g.n, g.r >= 1, 5 * g.d >= g.h + 1, g.h >= 2 * g.d, g.N - g.T >= 2 * g.n)


def c_h_le_slack(s, g):
    """h <= N - T, so the tolerance is h (Satz 4, previously only checked up to 804)."""
    return g.h <= g.N - g.T


def c_h_ge_F(s, g):
    """h >= F (Satz 4)."""
    return g.h >= g.F


def c_monotone(s, g):
    """Satz 1: fewer missing seats never turn a quorum into a non-quorum."""
    x, y = g.deficits(s, "x"), g.deficits(s, "y")
    return z3.Implies(z3.And(g.quorum(x), *[b <= a for a, b in zip(x, y)]), g.quorum(y))


def c_sorted_equiv(s, g):
    """Satz 9: production (five largest) and reference (21 groups) agree."""
    x = g.deficits(s, "x")
    return g.quorum(x) == g.quorum_sorted(x)


def c_global_overlap(s, g):
    """Satz 5: any two quorums share at least 2T - N seats."""
    a, b = g.deficits(s, "a"), g.deficits(s, "b")
    return z3.Implies(z3.And(g.quorum(a), g.quorum(b)), z3.Sum(overlap(g, a, b)) >= 2 * g.T - g.N)


def c_regional_overlap(s, g):
    """Satz 6: any two quorums share at least r seats in at least three regions."""
    a, b = g.deficits(s, "a"), g.deficits(s, "b")
    strong = z3.Sum([z3.If(o >= g.r, 1, 0) for o in overlap(g, a, b)])
    return z3.Implies(z3.And(g.quorum(a), g.quorum(b)), strong >= 3)


def c_tolerance(s, g):
    """Satz 3, lower bound: any placement of at most tau missing seats is a quorum."""
    x = g.deficits(s, "x")
    return z3.Implies(z3.Sum(x) <= g.tau, g.quorum(x))


def c_two_regions(s, g):
    """Satz 7: two completely missing regions are tolerated."""
    x = [g.n, g.n, 0, 0, 0, 0, 0]
    return g.quorum(x)


def c_three_regions_block(s, g):
    """Three completely missing regions always block (3n > N - T), so a side of
    a partition with at most four regions never forms a quorum."""
    return z3.Not(g.quorum([g.n, g.n, g.n, 0, 0, 0, 0]))


def c_byz_global(s, g):
    """Safety corollary: with at most 2T - N - 1 Byzantine seats anywhere, two
    quorums always share an honest seat."""
    a, b, z = g.deficits(s, "a"), g.deficits(s, "b"), g.deficits(s, "z")
    ov = overlap(g, a, b)
    # z_i Byzantine seats in region i; every common seat Byzantine means ov_i <= z_i
    all_byz = z3.And(*[o <= zz for o, zz in zip(ov, z)])
    return z3.Implies(z3.And(g.quorum(a), g.quorum(b), z3.Sum(z) <= 2 * g.T - g.N - 1), z3.Not(all_byz))


def c_byz_two_regions(s, g):
    """Regional safety: Byzantine seats confined to at most two regions (any
    number there, up to 2n) can never cover the intersection of two quorums."""
    a, b, z = g.deficits(s, "a"), g.deficits(s, "b"), g.deficits(s, "z")
    ov = overlap(g, a, b)
    in_two = z3.Sum([z3.If(zz > 0, 1, 0) for zz in z]) <= 2
    all_byz = z3.And(*[o <= zz for o, zz in zip(ov, z)])
    return z3.Implies(z3.And(g.quorum(a), g.quorum(b), in_two), z3.Not(all_byz))


# ------------------------------------------------- sharpness / non-vacuity
def m_global_plus_one(s, g):
    """Mutation: overlap >= 2T - N + 1 must fail (Satz 5 is sharp)."""
    a, b = g.deficits(s, "a"), g.deficits(s, "b")
    return z3.Implies(z3.And(g.quorum(a), g.quorum(b)), z3.Sum(overlap(g, a, b)) >= 2 * g.T - g.N + 1)


def m_four_regions(s, g):
    """Mutation: overlap >= r in four regions must fail ("three" is sharp)."""
    a, b = g.deficits(s, "a"), g.deficits(s, "b")
    strong = z3.Sum([z3.If(o >= g.r, 1, 0) for o in overlap(g, a, b)])
    return z3.Implies(z3.And(g.quorum(a), g.quorum(b)), strong >= 4)


def m_r_plus_one(s, g):
    """Mutation: overlap >= r + 1 in three regions must fail (r is sharp)."""
    a, b = g.deficits(s, "a"), g.deficits(s, "b")
    strong = z3.Sum([z3.If(o >= g.r + 1, 1, 0) for o in overlap(g, a, b)])
    return z3.Implies(z3.And(g.quorum(a), g.quorum(b)), strong >= 3)


def m_byz_three_regions(s, g):
    """Mutation: Byzantine seats in three regions can cover an intersection
    when their number is not bounded by 2T - N - 1."""
    a, b, z = g.deficits(s, "a"), g.deficits(s, "b"), g.deficits(s, "z")
    ov = overlap(g, a, b)
    in_three = z3.Sum([z3.If(zz > 0, 1, 0) for zz in z]) <= 3
    all_byz = z3.And(*[o <= zz for o, zz in zip(ov, z)])
    return z3.Implies(z3.And(g.quorum(a), g.quorum(b), in_three), z3.Not(all_byz))


def m_no_two_quorums(s, g):
    """Non-vacuity: 'no two quorums exist' must fail, otherwise all overlap claims are vacuous."""
    a, b = g.deficits(s, "a"), g.deficits(s, "b")
    return z3.Not(z3.And(g.quorum(a), g.quorum(b), z3.Sum(a) == g.N - g.T, z3.Sum(b) == g.N - g.T))


UNIVERSAL = [
    ("params", c_params),
    ("h_le_slack", c_h_le_slack),
    ("h_ge_F", c_h_ge_F),
    ("monotone", c_monotone),
    ("sorted_equiv", c_sorted_equiv),
    ("global_overlap", c_global_overlap),
    ("regional_overlap", c_regional_overlap),
    ("tolerance", c_tolerance),
    ("two_regions", c_two_regions),
    ("three_regions_block", c_three_regions_block),
    ("byz_global", c_byz_global),
    ("byz_two_regions", c_byz_two_regions),
    ("mut_global_plus_one", m_global_plus_one),
    ("mut_four_regions", m_four_regions),
    ("mut_r_plus_one", m_r_plus_one),
    ("mut_byz_three_regions", m_byz_three_regions),
    ("mut_no_two_quorums", m_no_two_quorums),
]
# claims whose expected truth differs at n = 4 (documented exception)
EXPECTED_FALSE_SMALL = {"h_ge_F"}


# planned growth path 28 -> 56 -> 84 -> 140 -> 196 -> 308 -> 420 -> 560 -> 840 seats
GEOMETRIES = [4, 8, 12, 20, 28, 44, 60, 80, 120]


def check_universal(fn, small: bool, timeout_ms: int, fixed: int | None = None):
    s = z3.Solver()
    s.set("timeout", timeout_ms)
    g = Geometry(s, small, fixed)
    s.add(z3.Not(fn(s, g)))
    t = time.perf_counter()
    res = s.check()
    out = {"result": verdict(res),
           "seconds": round(time.perf_counter() - t, 3)}
    if res == z3.sat:
        m = s.model()
        out["model"] = {str(d): m[d].as_long() for d in m.decls() if m[d].sort() == z3.IntSort()}
    return out


def check_sharpness(small: bool, timeout_ms: int):
    """Satz 3, sharpness, for all n: tau + 1 missing seats can block.

    Since h <= N - T holds in both ranges (claim h_le_slack), tau = h. The
    witness puts d missing seats in k = (h + 1) div d regions and the remainder
    in the next one; k <= 4 because 5d >= h + 1. k is enumerated (0 .. 4) so the
    query stays linear. Claimed: the witness is a valid deficit vector with
    tau + 1 missing seats and no quorum. The negation must be unsat."""
    s = z3.Solver()
    s.set("timeout", timeout_ms)
    g = Geometry(s, small)
    cases = []
    for k in range(5):
        rem = g.h + 1 - k * g.d
        x = [g.d] * k + [rem] + [0] * (R - k - 1)
        ok = z3.And(rem >= 0, rem < g.d, *[z3.And(v >= 0, v <= g.n) for v in x],
                    z3.Sum(x) == g.tau + 1, z3.Not(g.quorum(x)))
        cases.append(z3.And(rem >= 0, rem < g.d, ok))
    s.add(g.h <= g.N - g.T, z3.Not(z3.Or(*cases)))
    t = time.perf_counter()
    res = s.check()
    return {"result": verdict(res),
            "seconds": round(time.perf_counter() - t, 3),
            "witness": "d missing seats in (h+1) div d regions, (h+1) mod d in the next region"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join("research", "v32", "formal", "aq7_smt.json"))
    ap.add_argument("--timeout-ms", type=int, default=600_000)
    args = ap.parse_args()
    report = {"tool": "z3", "z3_version": z3.get_version_string(), "python": platform.python_version(),
              "ranges": {"n4": "n = 4, d = 3", "n8plus": "n >= 8, n % 4 == 0, unbounded"},
              "claims": {}}
    ok = True
    for name, fn in UNIVERSAL:
        report["claims"][name] = {"doc": (fn.__doc__ or "").strip().splitlines()[0]}
        for key, small in (("n4", True), ("n8plus", False)):
            r = check_universal(fn, small, args.timeout_ms)
            refuted = name.startswith("mut_") or (small and name in EXPECTED_FALSE_SMALL)
            expect = "counterexample" if refuted else "proved"
            r["expected"] = expect
            ok &= r["result"] == expect
            report["claims"][name][key] = r
            print(f"{name:22s} {key:7s} {r['result']:15s} {r['seconds']:8.3f}s", flush=True)
    report["claims"]["tolerance_sharp"] = {"doc": "Satz 3, sharpness: tau + 1 missing seats can block."}
    for key, small in (("n4", True), ("n8plus", False)):
        r = check_sharpness(small, args.timeout_ms)
        r["expected"] = "proved"
        ok &= r["result"] == "proved"
        report["claims"]["tolerance_sharp"][key] = r
        print(f"{'tolerance_sharp':22s} {key:7s} {r['result']:15s} {r['seconds']:8.3f}s", flush=True)
    # sharpness and non-vacuity for every planned geometry individually
    report["per_geometry_sharpness"] = {}
    for n in GEOMETRIES:
        row = {}
        for name, fn in UNIVERSAL:
            if not name.startswith("mut_"):
                continue
            r = check_universal(fn, n == 4, args.timeout_ms, fixed=n)
            ok &= r["result"] == "counterexample"
            row[name] = r["result"]
        report["per_geometry_sharpness"][str(7 * n)] = row
        print(f"sharpness N = {7 * n:4d}: {sorted(set(row.values()))}", flush=True)
    report["all_as_expected"] = ok
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w") as fh:
        json.dump(report, fh, indent=2, sort_keys=True)
        fh.write("\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
