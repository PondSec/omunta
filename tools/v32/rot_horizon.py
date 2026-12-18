#!/usr/bin/env python3
"""ROT-001a: diversity horizon of FIFO with a global admission-cohort seat cap.

Facts used (docs/v26/DECENTRALIZATION.md, Satz K1/K2):
* a cohort is W rounds of admissions; at most `cap` seats per cohort at once;
* credentials admitted within D rounds hold at most cap*(ceil(D/W)+1) seats (K1).

Derived here (exact integer arithmetic):
* founders_out_cohorts = ceil(n / cap) if cohort zero contains only founders;
* full_diversity_cohorts = ceil(n / cap) - 1 when cohort zero also counts
  toward the diversified configuration;
* time = cohorts * W * round_seconds (lower bound: assumes at least one
  qualified applicant in every cohort and an election in time);
* k1_one_week = K1 bound for a group admitted within one week (D = 2016 rounds).

Usage: python tools/v32/rot_horizon.py [--out research/v32/rot_horizon.json]
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from omunta.core import aq7
from omunta.core.params import ROUND_SECONDS
from omunta.ocgp.selection import max_seats_for_span

ROUND = ROUND_SECONDS
SIZES = (28, 56, 64, 84, 140, 196, 308)
CAPS = (1, 2, 4, 8)
WINDOWS = (2016, 1008, 288)       # 7 days, 3.5 days, 1 day


def row(n, cap, w):
    out = -(-n // cap)
    full = out - 1
    week = 2016
    k1 = max_seats_for_span(week, w, cap)
    blocking = aq7.min_blocking(n // aq7.REGIONS) if n % aq7.REGIONS == 0 else None
    return {"seats": n, "cap": cap, "cohort_rounds": w,
            "full_diversity_cohorts": full, "full_diversity_weeks": round(full * w * ROUND / 604800, 2),
            "founders_out_cohorts": out, "founders_out_weeks": round(out * w * ROUND / 604800, 2),
            "k1_seats_of_group_admitted_within_one_week": k1,
            "aq7_min_blocking": blocking,
            "one_week_k1_below_aq7_min_blocking": k1 < blocking if blocking is not None else None}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out")
    a = ap.parse_args()
    rows = [row(n, c, w) for n in SIZES for c in CAPS for w in WINDOWS]
    text = json.dumps({"tool": "tools/v32/rot_horizon.py", "round_seconds": ROUND, "rows": rows}, indent=1)
    if a.out:
        open(a.out, "w").write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
