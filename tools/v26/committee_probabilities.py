"""Committee composition probabilities over 30 years (EXACT ANALYSIS, union bounds).

1. Reproduces the historical simplified model (1,000 candidates, 202
   guardians, 135 votes, 10,958 daily draws, 15 % / 20 % problematic
   candidates).
2. Transfers it to the real Omunta geometry: dual floor with 4 regions
   ([51,51,50,50]), events block / conflict (necessary condition) / control,
   per committee exactly (DP over regions), and over the real number of
   elections (every 20 rounds of 300 s: 157,788 in 30 years).
3. Label-oblivious lemma: for any selection rule that does not look at the
   adversary label (A, B, D, F; C with an unbiased beacon) and i.i.d.
   labels, each committee is exactly Binomial per region. The models
   therefore differ only against *coordinated* (non-i.i.d.) adversaries.

All horizon values are Boole (union) upper bounds and need no independence
between consecutive committees. They are not network security guarantees.

    python tools/v26/committee_probabilities.py --out research/v26/committee-probabilities.json
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))

from omunta.research import sortition26 as S  # noqa: E402
from omunta.research.geom26 import STUDY_SIZES, Geo, study_geometry  # noqa: E402

SHARES = (0.05, 0.10, 0.15, 0.20, 0.25, 0.30)
TARGET_BLOCK = 0.01          # 1 % over 30 years
TARGET_CONTROL = 1e-8        # 0.000001 % over 30 years


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--csv")
    a = ap.parse_args(argv)
    E30 = S.elections_in(30)
    hist = S.historical()
    rows = []
    for n in STUDY_SIZES:
        for geo_kind in ("regional", "flat"):
            g = study_geometry(n) if geo_kind == "regional" else Geo((n,))
            if geo_kind == "flat" and g.sizes == study_geometry(n).sizes:
                continue
            for sh in SHARES:
                ev = S.joint_events(g, S.region_dists(g, sh))
                r = {"seats": n, "geometry": geo_kind, "sizes": list(g.sizes), "share": sh,
                     "min_blocking": g.min_blocking, "min_conflict": g.min_conflict,
                     "per_committee": ev,
                     "horizon_daily_10958": {k: S.horizon(v, 10958) for k, v in ev.items()},
                     "horizon_elections_30y": {k: S.horizon(v, E30) for k, v in ev.items()}}
                r["meets_block_target_30y"] = r["horizon_elections_30y"]["block"] < TARGET_BLOCK
                r["meets_control_target_30y"] = r["horizon_elections_30y"]["control"] < TARGET_CONTROL
                rows.append(r)
    # finite regional pools (hypergeometric) for 202 seats and 1,000 candidates
    finite = []
    g202 = study_geometry(202)
    for sh in (0.15, 0.20):
        for pool_per_seat in (1000 / 202,):
            ev = S.joint_events(g202, [S.hyper_pmf(round(n_r * 1000 / 202), round(sh * round(n_r * 1000 / 202)), n_r)
                                       for n_r in g202.sizes])
            finite.append({"seats": 202, "candidates": 1000, "share": sh, "per_committee": ev,
                           "horizon_daily_10958": {k: S.horizon(v, 10958) for k, v in ev.items()},
                           "horizon_elections_30y": {k: S.horizon(v, E30) for k, v in ev.items()}})
    out = {"version": "0.26", "kind": "EXACT ANALYSIS (binomial/hypergeometric, Boole bounds)",
           "elections_30y": E30, "historical": hist, "rows": rows, "finite_pool_202_of_1000": finite,
           "targets": {"block_30y": TARGET_BLOCK, "control_30y": TARGET_CONTROL},
           "zero_failure_note": {"trials": 168, "upper_95": S.rule_of_three(168),
                                 "text": "0 events in N trials bounds the event rate only by about 3/N"}}
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)
    if a.csv:
        with open(a.csv, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["seats", "geometry", "share", "block_per_committee", "block_30y_bound", "control_per_committee",
                        "control_30y_bound", "conflict_nc_per_committee", "meets_block", "meets_control"])
            for r in rows:
                pc, hz = r["per_committee"], r["horizon_elections_30y"]
                w.writerow([r["seats"], r["geometry"], r["share"], f"{pc['block']:.3e}", f"{hz['block']:.3e}",
                            f"{pc['control']:.3e}", f"{hz['control']:.3e}", f"{pc['conflict_nc']:.3e}",
                            r["meets_block_target_30y"], r["meets_control_target_30y"]])
    for h in hist:
        print("historical", h["share"], "%.10g %%" % h["union_bound_percent"])
    for r in rows:
        if r["share"] in (0.10, 0.15, 0.20) and r["seats"] in (16, 64, 100, 202, 256):
            print(r["seats"], r["geometry"], r["share"], "block/committee %.2e" % r["per_committee"]["block"],
                  "30y %.2e" % r["horizon_elections_30y"]["block"], "control 30y %.2e" % r["horizon_elections_30y"]["control"])


if __name__ == "__main__":
    main()
