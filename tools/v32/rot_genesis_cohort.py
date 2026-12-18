#!/usr/bin/env python3
"""ROT-001e: separate genesis cohort compared with rule F under identical criteria.

Same arrivals and the same metrics as ``tools/v32/rot_compare.py`` (ROT-001b),
for F and for the unit-weighted lottery with the same cap (capped-weighted,
the rule of profile ``v32-pocc``), each with and without the separate genesis
cohort; plus the early-applicant scenario of tests/v32/test_rot_genesis_cohort.py
and the 308-seat horizon. Run with the project installed:
``python tools/v32/rot_genesis_cohort.py``.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.v32.rot_compare import SEEDS, WEEK, arrivals_for, measure  # noqa: E402
from omunta.research import rotation26 as RS  # noqa: E402

KEYS = ("served", "unelected", "longest_observed_completed_wait_elections", "longest_pending_wait_elections",
        "tenure_gini", "founders_at_end", "first_no_founders_election", "first_within_cohort_cap_election",
        "peak_non_genesis_cohort_seats", "first_time_non_founders_seated")


def early_applicant(model, genesis_cohort):
    sim = RS.Simulator((4, 4), model=model, cap=1, cohort_rounds=200, interval=20, admissions=1,
                       genesis_cohort=genesis_cohort)
    sim.arrive(1, 0)
    sim.step()
    x = sim.members[-1]
    for e in range(2, 400):
        if e % 10 == 0:
            sim.arrive(1, 0)
        sim.step()
    return None if x.first_mandate_election is None else x.first_mandate_election - x.admitted_election


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=Path("research/v32/rot_genesis_cohort.json"))
    ap.add_argument("--weeks", type=int, default=52)
    ap.add_argument("--horizon-weeks", type=int, default=320)
    a = ap.parse_args()
    rows = []
    for seed in SEEDS:
        arrivals = arrivals_for(a.weeks, seed)
        for model in ("F", "capped-weighted"):
            for gc in (False, True):
                r = measure((4,) * 7, a.weeks, seed, arrivals, model, genesis_cohort=gc)
                rows.append({"seed": seed, "model": model, "genesis_cohort": gc, **{k: r[k] for k in KEYS}})
    horizon = []
    if a.horizon_weeks:
        arrivals = arrivals_for(a.horizon_weeks, SEEDS[0])
        for gc in (False, True):
            r = measure((44,) * 7, a.horizon_weeks, SEEDS[0], arrivals, "F", 1, WEEK, genesis_cohort=gc)
            horizon.append({"seats": 308, "genesis_cohort": gc, **{k: r[k] for k in KEYS}})
    early = {f"{m}/{'separate' if gc else 'shared'}": early_applicant(m, gc)
             for m in ("F", "capped-weighted") for gc in (False, True)}
    a.out.write_text(json.dumps({"label": "MODELLED (rotation26, identical arrivals and metrics as ROT-001b)",
                                 "rules_7x4": rows, "horizon_308": horizon,
                                 "early_applicant_wait_elections": early}, indent=1) + "\n")
    print(json.dumps(early))


if __name__ == "__main__":
    main()
