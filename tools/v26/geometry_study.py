"""Quorum geometries of the v0.26 study and alternative geometries (EXACT ANALYSIS).

For the 13 study sizes (4 ... 256) and for alternative equal-region
geometries up to 64 seats: flat/regional/local floors, exact min_conflict
(numpy DP, cross-checked against consensus up to 64 seats in tests),
min_blocking, max_non_quorum, survival of one whole region, and the loss
share bounds V_static (v0.25, static attacker set) and V_dynamic (v0.26,
A1 only, attacker may rotate other credentials in).

    python tools/v26/geometry_study.py --out research/v26/geometry.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))

from omunta.research.geom26 import STUDY_SIZES, Geo, split, study_geometry  # noqa: E402


def region_loss_ok(g: Geo) -> bool:
    """Can the remaining seats certify after losing the largest region?"""
    sizes = sorted(g.sizes, reverse=True)
    per = [0] + [n for n in sorted(g.sizes, reverse=True)[1:]]
    # signer counts per region with the largest region completely missing
    counts = [0] + sizes[1:]
    return g.satisfied_counts(counts)


def row(g: Geo) -> dict:
    r = g.summary()
    r["survives_loss_of_largest_region"] = region_loss_ok(g)
    r["v_static_float"] = round(float(g.v_static()), 4)
    r["v_dynamic_float"] = round(float(g.v_dynamic()), 4)
    r["exact_in_consensus"] = g.n <= 64
    return r


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    study = [row(study_geometry(n)) for n in STUDY_SIZES]
    alternatives = []
    for n in (16, 28, 32, 52, 64):
        for m in (1, 2, 3, 4, 5, 7, 8):
            if n // m >= 1 and m <= n:
                alternatives.append(row(Geo(split(n, m))))
    best16 = sorted((r for r in alternatives if r["n"] == 16), key=lambda r: -r["v_dynamic_float"])
    out = {"version": "0.26", "kind": "EXACT ANALYSIS", "study": study, "alternatives": alternatives,
           "best_v_dynamic_16": best16[:3]}
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)
    for r in study:
        print(r["n"], r["sizes"], "mc", r["min_conflict"], "mb", r["min_blocking"], "mnq", r["max_non_quorum"],
              "Vs", r["v_static"], "Vd", r["v_dynamic"], "region-loss", r["survives_loss_of_largest_region"])
    print("--- alternatives 16")
    for r in alternatives:
        if r["n"] == 16:
            print(r["sizes"], "mc", r["min_conflict"], "mb", r["min_blocking"], "Vs", r["v_static"], "Vd", r["v_dynamic"],
                  "region-loss", r["survives_loss_of_largest_region"])


if __name__ == "__main__":
    main()
