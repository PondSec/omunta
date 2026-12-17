#!/usr/bin/env python3
"""Exhaustive and analytic checks of the AQ7 rule (v0.32).

Usage:  PYTHONPATH=src python3 tools/v32/aq7_math.py [--max-exhaustive 20] [--out research/v32/math]

Writes aq7_math.json (all checks, exact integers) and aq7_table.md (generated
from the JSON). Exhaustive checks enumerate every sorted deficit profile (the
rule is symmetric under region permutation; symmetry itself is checked on
all ordered vectors for n = 4 and 8). Production code: omunta.core.aq7;
reference: tests/v32/aq7_reference.py (independent, all 21 groups).
"""
from __future__ import annotations

import argparse
import hashlib
import itertools as it
import json
import math
import os
import platform
import random
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "tests", "v32"))

from omunta.core import aq7  # noqa: E402
import aq7_reference as R  # noqa: E402

GROUPS = R.GROUPS
STUDY_N = [4, 8, 12, 20, 28, 36, 44, 60, 80, 120, 160, 400, 804]


def g5(m, d):
    return sum(sorted(min(x, d) for x in m)[2:])


def exhaustive(n: int) -> dict:
    """Exact census over all sorted missing-seat profiles of one geometry."""
    t0 = time.time()
    p = R.ref_params(n)
    N, T, d, h, r = p["N"], p["T"], p["d"], p["h"], p["r"]
    accepted_missing = []
    mismatches = 0
    min_block = None
    max_nonq = -1
    min_q = None
    mono_viol = 0
    total_weight = 0
    blocked_weight = {}
    for m in R.sorted_profiles(n):            # m = missing per region, sorted asc
        s = tuple(n - x for x in m)
        ref = R.ref_accept(s, n)
        prod = aq7.accept(s, n)
        if ref != prod:
            mismatches += 1
        k = sum(m)
        w = R.ways(m, n) * R.arrangements(m)
        total_weight += w
        if not ref:
            blocked_weight[k] = blocked_weight.get(k, 0) + w
            min_block = k if min_block is None else min(min_block, k)
            max_nonq = max(max_nonq, N - k)
        else:
            accepted_missing.append(m)
            min_q = N - k if min_q is None else min(min_q, N - k)
            # monotonicity: one more vote in any region (one less missing)
            for i in range(7):
                if m[i] > 0:
                    mm = list(m); mm[i] -= 1
                    if not R.ref_accept(tuple(n - x for x in mm), n):
                        mono_viol += 1
    assert total_weight == 2 ** N
    tol = min_block - 1
    # every set of <= tol missing seats accepted (follows from min_block definition; re-check)
    tol_ok = all(R.ref_accept(tuple(n - x for x in m), n)
                 for m in R.sorted_profiles(n) if sum(m) <= tol)
    # regional overlap: for accepted a and every 5-set S, the cheapest b forcing
    # overlap < r on all of S must be rejected (exact adversary, see Satz 4).
    reg_viol = 0
    worst_regions = 7
    acc_set = set(accepted_missing)
    for a in accepted_missing:
        for S in GROUPS:
            b = [0] * 7
            for i in S:
                b[i] = max(0, d - a[i])
            if R.ref_accept(tuple(n - x for x in b), n):
                reg_viol += 1
        # exact minimum number of regions with forced overlap >= r against any accepted b:
    # global overlap: construction of two quorums with overlap exactly 2T-N
    return {
        "n": n, "N": N, "T": T, "d": d, "h": h, "r": r,
        "sorted_profiles": math.comb(n + 7, 7),
        "production_reference_mismatches": mismatches,
        "monotonicity_violations": mono_viol,
        "min_blocking": min_block, "formula_min_blocking": aq7.min_blocking(n),
        "max_non_quorum": max_nonq, "formula_max_non_quorum": aq7.max_non_quorum(n),
        "min_quorum_size": min_q, "formula_min_quorum_size": aq7.min_quorum_size(n),
        "guaranteed_tolerance": tol, "tolerance_recheck": tol_ok,
        "regional_overlap_violations": reg_viol,
        "blocked_subsets_by_missing": {str(k): v for k, v in sorted(blocked_weight.items()) if k <= tol + 3},
        "seconds": round(time.time() - t0, 2),
    }


def ordered_checks(n: int) -> dict:
    """All (n+1)^7 ordered vectors: production == reference, permutation invariance."""
    mism = perm = 0
    rng = random.Random(1000 + n)
    for s in it.product(range(n + 1), repeat=7):
        a = aq7.accept(s, n)
        if a != R.ref_accept(s, n):
            mism += 1
        t = list(s); rng.shuffle(t)
        if aq7.accept(tuple(t), n) != a:
            perm += 1
    return {"n": n, "vectors": (n + 1) ** 7, "mismatches": mism, "permutation_violations": perm}


def q7_compat() -> dict:
    diff = sum(aq7.accept(s, 4) != R.q7_v28(s) for s in it.product(range(5), repeat=7))
    return {"vectors": 5 ** 7, "differences_to_v28_q7": diff}


def global_overlap_witness(n: int):
    """Two accepted vote sets with forced overlap exactly 2T - N (balanced disjoint deficits)."""
    p = R.ref_params(n)
    N, T = p["N"], p["T"]
    k = N - T
    a = [k // 7 + (1 if i < k % 7 else 0) for i in range(7)]
    b = [k // 7 + (1 if i >= 7 - k % 7 else 0) for i in range(7)]
    sa = tuple(n - x for x in a); sb = tuple(n - x for x in b)
    ok = R.ref_accept(sa, n) and R.ref_accept(sb, n) and all(x + y <= n for x, y in zip(a, b))
    overlap = sum(max(0, n - x - y) for x, y in zip(a, b))
    return {"n": n, "missing_A": a, "missing_B": b, "valid": ok, "overlap": overlap, "2T-N": 2 * T - N}


def regional_witness(n: int):
    """Two accepted vote sets with exactly 3 regions of overlap >= r (tightness of '3')."""
    p = R.ref_params(n)
    d, h, N, T, r = p["d"], p["h"], p["N"], p["T"], p["r"]
    best = None
    # A misses split over regions 0..3 (and B over 1..4) so that 4 regions get overlap < r
    for a4 in it.product(range(d + 1), repeat=2):
        a = [a4[0], a4[1], a4[0], a4[1], 0, 0, 0]
        b = [max(0, d - a[i]) if i < 4 else 0 for i in range(7)]
        sa = tuple(n - x for x in a); sb = tuple(n - x for x in b)
        if R.ref_accept(sa, n) and R.ref_accept(sb, n):
            cnt = sum(n - x - y >= r for x, y in zip(a, b))
            best = {"missing_A": a, "missing_B": b, "regions_with_overlap_ge_r": cnt}
            break
    return {"n": n, "witness": best}


def maximality_q7_bruteforce() -> dict:
    """Q7 maximality (n=4) without using the derived formula: a 19/20-vote count
    vector s is compatible with every 21-vote set iff for every ordered 21-vector
    b the forced overlap max(0, s_i+b_i-4) is >= 2 in >= 3 regions."""
    b21 = [b for b in it.product(range(5), repeat=7) if sum(b) == 21]
    compat_not_q7 = q7_not_compat = 0
    checked = 0
    for s in it.product(range(5), repeat=7):
        if sum(s) not in (19, 20):
            continue
        checked += 1
        compat = all(sum(max(0, x + y - 4) >= 2 for x, y in zip(s, b)) >= 3 for b in b21)
        q = R.q7_v28(s)
        if compat and not q:
            compat_not_q7 += 1
        if q and not compat:
            q7_not_compat += 1
    # pairwise admissibility of Q7 itself (all ordered pairs of minimal quorums by profile)
    mins = [s for s in it.product(range(5), repeat=7) if R.q7_v28(s) and
            all(not (s[i] and R.q7_v28(s[:i] + (s[i] - 1,) + s[i + 1:])) for i in range(7))]
    bad_pairs = 0
    for a in mins:
        for b in mins:
            if sum(max(0, x + y - 4) >= 2 for x, y in zip(a, b)) < 3:
                bad_pairs += 1
    return {"count_vectors_19_20": checked, "compatible_but_not_q7": compat_not_q7,
            "q7_but_not_compatible": q7_not_compat, "minimal_q7_vectors": len(mins),
            "q7_pairs_violating": bad_pairs}


def maximality_general(n: int) -> dict:
    """General maximality under (T, tolerance F' = guaranteed tolerance, r).
    compat(s) [every (N-F')-set B overlaps s by >= r in >= 3 regions] is
    computed with the exact greedy adversary (Satz 9) and compared with the
    AQ7 family. Exhaustive over sorted profiles for small n."""
    p = R.ref_params(n)
    N, T, d, h, r = p["N"], p["T"], p["d"], p["h"], p["r"]
    Fp = aq7.guaranteed_tolerance(n)
    bound = 5 * d - Fp - 1
    aq_not_compat = compat_not_aq = 0
    compat_pairwise_bad = None
    for m in R.sorted_profiles(n):
        s = tuple(n - x for x in m)
        if sum(s) < T:
            continue
        # adversary: two "good" regions get b=n (largest s), others b_i = min(n, n - s_i + r - 1)
        ss = sorted(s)
        maxb = 2 * n + sum(min(n, n - x + r - 1) for x in ss[:5])
        compat = maxb < N - Fp
        a = R.ref_accept(s, n)
        if a and not compat:
            aq_not_compat += 1
        if compat and not a:
            compat_not_aq += 1
    return {"n": n, "T": T, "tolerance": Fp, "r": r, "d": d, "d_odd": d % 2 == 1, "h": h,
            "maximal_family_budget_5d-F'-1": bound, "aq7_budget_h": h,
            "aq7_member_not_compatible": aq_not_compat, "compatible_not_aq7": compat_not_aq,
            "aq7_is_unique_maximum": aq_not_compat == 0 and compat_not_aq == 0,
            "maximal_compatible_family_pairwise_admissible": 2 * bound <= 5 * d - 1}


def analytic_table(limit: int = 804) -> list:
    rows = []
    for n in range(4, limit + 1, 4):
        p = aq7.params(n)
        rows.append({"n": n, "N": p.N, "T": p.T, "F": p.F, "d": p.d, "h": p.h, "r": p.r,
                     "d_le_n": p.d <= p.n, "h_ge_F": p.h >= p.F,
                     "tolerance": aq7.guaranteed_tolerance(n),
                     "tolerance_ge_F": aq7.guaranteed_tolerance(n) >= p.F,
                     "min_blocking": aq7.min_blocking(n), "min_quorum": aq7.min_quorum_size(n),
                     "max_non_quorum": aq7.max_non_quorum(n), "global_overlap": 2 * p.T - p.N,
                     "whole_regions_tolerated": aq7.analysis(n)["whole_regions_tolerated"],
                     "d_odd": p.d % 2 == 1})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-exhaustive", type=int, default=20)
    ap.add_argument("--out", default=os.path.join(ROOT, "research", "v32", "math"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()
    res = {"tool": "tools/v32/aq7_math.py", "python": sys.version.split()[0], "platform": platform.platform()}
    res["q7_compatibility"] = q7_compat()
    res["ordered"] = [ordered_checks(4), ordered_checks(8)]
    res["exhaustive"] = [exhaustive(n) for n in range(4, a.max_exhaustive + 1, 4)]
    res["global_overlap_witness"] = [global_overlap_witness(n) for n in STUDY_N]
    res["regional_witness"] = [regional_witness(n) for n in STUDY_N]
    res["maximality_q7_bruteforce"] = maximality_q7_bruteforce()
    res["maximality_general"] = [maximality_general(n) for n in range(4, a.max_exhaustive + 1, 4)]
    res["analytic"] = analytic_table()
    res["seconds"] = round(time.time() - t0, 1)
    js = json.dumps(res, indent=1, sort_keys=True)
    with open(os.path.join(a.out, "aq7_math.json"), "w") as f:
        f.write(js)
    print(json.dumps({k: res[k] for k in ("q7_compatibility", "ordered", "maximality_q7_bruteforce")}, indent=1))
    for e in res["exhaustive"]:
        print({k: e[k] for k in e if k != "blocked_subsets_by_missing"})
    for e in res["maximality_general"]:
        print(e)
    print("seconds", res["seconds"])


if __name__ == "__main__":
    main()
