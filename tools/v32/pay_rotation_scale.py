#!/usr/bin/env python3
"""PAY-001f: rotating service pool prototype at 100 ... 1,000,000 participants.

Two separate things, never mixed:
* measured: wall-clock cost per round of the prototype
  (src/omunta/research/service_rotation.py) with N registered members,
  active_max = min(N, 1024), W = 4, term = 100; real Python run, bounded rounds;
* analytic: steady-state facts that follow from the fixed work volume
  (W tasks per round, all delivered): average tasks per member and round W/N,
  rounds a member waits between two terms (N - A) * term / W, and the days
  until a newcomer at the end of the queue starts working.

Usage: PYTHONPATH=src python tools/v32/pay_rotation_scale.py --out research/v32/pay_rotation_scale.json
"""
import argparse
import json
import platform
import sys
import time

from omunta.research.service_rotation import RotatingPool

W, TERM, A_MAX, ROUND = 4, 100, 1024, 300
SIZES = (100, 1_000, 10_000, 100_000, 1_000_000)


def measure(n, rounds):
    p = RotatingPool(active_max=min(n, A_MAX), width=W, term_tasks=TERM, queue_max=None)
    t0 = time.perf_counter()
    for i in range(n):
        p.register(i)
    t_reg = time.perf_counter() - t0
    t0 = time.perf_counter()
    for _ in range(rounds):
        p.run_round(20 * 10**8, lambda m, r: True)
    t_round = (time.perf_counter() - t0) / rounds
    p.check(20 * 10**8 * rounds)
    return {"registration_seconds": round(t_reg, 3), "rounds_measured": rounds,
            "ms_per_round": round(t_round * 1000, 4)}


def analytic(n):
    a = min(n, A_MAX)
    gap = max(0, n - a) * TERM / W
    return {"active": a, "avg_tasks_per_member_per_round": W / n,
            "avg_days_between_tasks": round(n / W * ROUND / 86400, 3),
            "rounds_between_terms": gap, "days_between_terms": round(gap * ROUND / 86400, 1),
            "days_until_last_newcomer_works": round(gap * ROUND / 86400, 1),
            "term_duration_days": round(TERM * a / W * ROUND / 86400, 1)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out")
    ap.add_argument("--rounds", type=int, default=2000)
    a = ap.parse_args()
    rows = []
    for n in SIZES:
        rows.append({"participants": n, "measured": measure(n, a.rounds), "analytic": analytic(n)})
    res = {"tool": "tools/v32/pay_rotation_scale.py", "width": W, "term_tasks": TERM, "active_max": A_MAX,
           "environment": {"python": sys.version.split()[0], "platform": platform.platform()}, "rows": rows}
    text = json.dumps(res, indent=1)
    if a.out:
        open(a.out, "w").write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
