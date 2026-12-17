"""Resource cost of the v0.26 cohort cap: v25-secure versus v26-decentralized (MEASUREMENT).

Registry level, one process, inside this container (not a hardware benchmark):

1. ``apply``: ``Registry.apply`` per step for 4/16/64 seats (signed bodies
   pre-made), rounds only, to isolate bookkeeping cost.
2. ``plan``: cost of one election plan (``Cooperative.plan``) for 4/16/64
   seats with a candidate pool of 16/64/256 admitted credentials, the
   consensus function that the cohort cap changes. Median of repeats.

    python tools/v26/resource_probe.py --out research/v26/resources.json
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import resource
import statistics
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "tests", "v23")]

from ocgp_world import World  # noqa: E402
from omunta.core.registry import Registry, step_value  # noqa: E402
from omunta.ocgp import selection as SEL  # noqa: E402
from omunta.research.geom26 import study_geometry  # noqa: E402

COMMON = dict(obligation_rounds=20, evidence_window=20, lock_rounds=200, admissions_per_election=16)


def sizes_of(seats):
    return (seats,) if seats <= 16 else (seats // 4,) * 4


def world(profile, seats, **kw):
    cap = SEL.recommended_cap(study_geometry(seats).min_blocking)
    extra = dict(cohort_rounds=40, cohort_seat_cap=cap) if profile == "v26-decentralized" else {}
    return World(sizes_of(seats), profile=profile, tasks=2 if seats > 32 else 4, **COMMON, **extra, **kw)


def apply_run(profile, seats, steps=200):
    w = world(profile, seats)
    bodies = []
    for _ in range(steps):
        body = w.base(rnd=w.round_body())
        w.apply(body)
        bodies.append(body)
    reg = Registry(w.genesis)
    t0 = time.perf_counter()
    for b in bodies:
        reg.apply(b, step_value(b), None)
    dt = time.perf_counter() - t0
    return {"profile": profile, "seats": seats, "steps": steps, "ms_per_step": round(1000 * dt / steps, 3),
            "state_bytes": len(json.dumps(reg.s, default=str))}


def admit(w, region):
    a = w.new_applicant(region)
    ch, h = w.application(a)
    w.step(ch, with_round=False)
    w.step({"kind": "admit", "app": h, "endorsements": w.endorse(h, a["cid"])}, with_round=False)


def plan_run(profile, seats, pool, repeats=15):
    w = world(profile, seats)
    regions = [r for r, _ in w.reg.geometry.regions]
    w.rounds(45)                               # leave the genesis cohort
    for i in range(pool):
        admit(w, regions[i % len(regions)])
        if i % 8 == 7:
            w.rounds(20)                       # spread admissions over several cohorts
    w.rounds(40)
    e = w.reg.s["ocgp"]["election"] + 1
    w.until_round(e * 20 - 1)                  # snapshot of election e taken (lead 4)
    s = copy.deepcopy(w.reg.s)
    assert s["ocgp"]["snapshot"] and s["ocgp"]["snapshot"]["election"] == e
    times = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        plan = w.reg.ocgp.plan(s, e)
        times.append(time.perf_counter() - t0)
    return {"profile": profile, "seats": seats, "pool": pool, "repeats": repeats,
            "ms_plan_median": round(1000 * statistics.median(times), 3),
            "pool_in_snapshot": len(s["ocgp"]["snapshot"]["pool"]),
            "changes": len(plan["changes"]) if plan else None,
            "cohort_blocked": plan.get("cohort_blocked") if plan else None}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    rev = subprocess.check_output(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], text=True).strip()
    out = {"version": "0.26", "git_revision": rev, "kind": "MEASUREMENT (container, single process)",
           "cpu": os.cpu_count(), "apply": [], "plan": []}
    for seats in (4, 16, 64):
        for profile in ("v25-secure", "v26-decentralized"):
            r = apply_run(profile, seats)
            out["apply"].append(r)
            print(r, flush=True)
    for seats in (4, 16, 64):
        for pool in (16, 64, 256):
            for profile in ("v25-secure", "v26-decentralized"):
                r = plan_run(profile, seats, pool)
                out["plan"].append(r)
                print(r, flush=True)
    out["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
