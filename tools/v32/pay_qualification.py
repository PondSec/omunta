#!/usr/bin/env python3
"""PAY-001c: can an always-correct service member reach the guardian qualification?

Model = the implemented rules, no assumptions beyond "member is active the
whole time and delivers every assigned task":

* assignment: core.rewards.assignment_ids -- per round a window of
  W = min(full_task_limit, P) consecutive members of the sorted pool,
  offset slot*W mod P (exact round robin);
* qualification (ocgp/state.py::service_record_ok): delivered >= 100 and
  delivered*100 >= assigned*95; guardian candidates additionally need
  qualification_min_rounds = 51,840 rounds since admission;
* rounds of 300 s; 51,840 rounds = 180 days.

The per-member assignment count is computed exactly (closed form, checked
against assignment_ids in tests/v32/test_pay_qualification.py). A member that
is never assigned has assigned = delivered = 0: the rate test passes but the
100-task minimum fails -- missing assignment is *not* a refusal, it only
delays qualification.

Usage: PYTHONPATH=src python tools/v32/pay_qualification.py --out research/v32/pay_qualification.json
"""
from __future__ import annotations

import argparse
import json
import math
import sys

ROUND_SECONDS = 300
QUAL_ROUNDS = 51_840
MIN_TASKS = 100
POOLS = (100, 500, 1_000, 1_024, 2_048, 2_073, 2_074, 4_096, 4_147, 4_148, 10_000, 65_536, 100_000, 1_000_000)


def assignments(index: int, pool: int, width: int, first_slot: int, rounds: int) -> int:
    """Exact number of slots s in [first_slot, first_slot+rounds) in which the
    member at sorted position ``index`` is in the window [(s*W) mod P, +W)."""
    w = min(width, pool)
    if w == pool:
        return rounds
    # window start advances by w each slot (mod P); member covered iff (index - s*w) mod P < w
    g = math.gcd(pool, w)
    period = pool // g             # slots until the window start repeats
    per_period = w // g            # each residue class of index is hit w/g times per period
    full, rest = divmod(rounds, period)
    count = full * per_period
    for s in range(first_slot + full * period, first_slot + full * period + rest):
        if (index - s * w) % pool < w:
            count += 1
    return count


def rounds_to_qualify(pool: int, width: int) -> tuple:
    """(lower, upper) bound on the rounds the worst-placed member needs for
    MIN_TASKS assignments. Every member is hit exactly w/g times in each
    period of P/g consecutive slots (g = gcd(P, w)), so k = ceil(MIN_TASKS/(w/g))
    periods always suffice and k-1 periods plus one slot are always needed."""
    w = min(width, pool)
    g = math.gcd(pool, w)
    period, per_period = pool // g, w // g
    k = math.ceil(MIN_TASKS / per_period)
    return (k - 1) * period + 1, k * period


def row(pool: int, width: int) -> dict:
    w = min(width, pool)
    lo, r = rounds_to_qualify(pool, width)
    avg = QUAL_ROUNDS * w / pool
    return {
        "pool": pool, "tasks_per_round": width, "effective_width": w,
        "assignments_per_member_in_51840_rounds": round(avg, 3),
        "rounds_to_100_deliveries_lower": lo,
        "rounds_to_100_deliveries_upper": r,
        "days_to_100_deliveries_upper": round(r * ROUND_SECONDS / 86400, 1),
        "qualifies_within_51840_rounds": "ja" if r <= QUAL_ROUNDS else ("nein" if lo > QUAL_ROUNDS else "grenzwertig"),
        "max_wait_rounds_between_assignments": math.ceil(pool / w),
        "max_wait_hours_between_assignments": round(math.ceil(pool / w) * ROUND_SECONDS / 3600, 2),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    res = {
        "tool": "tools/v32/pay_qualification.py",
        "assumptions": "member active all the time, delivers every assigned task; implemented round-robin assignment; 300 s rounds",
        "constants": {"qualification_min_rounds": QUAL_ROUNDS, "qualification_min_tasks": MIN_TASKS,
                      "qualification_percent": 95, "round_seconds": ROUND_SECONDS,
                      "service_pool_max_default": 1024, "service_pool_max_limit": 65_536,
                      "service_queue_max": 256, "registration_ttl_max_rounds": 200},
        "assignment_capacity_in_51840_rounds": {str(w): QUAL_ROUNDS * w for w in (4, 8)},
        "largest_pool_that_can_qualify_in_51840_rounds": {str(w): QUAL_ROUNDS * w // MIN_TASKS for w in (4, 8)},
        "rows": [row(p, w) for w in (4, 8) for p in POOLS],
    }
    text = json.dumps(res, indent=1, sort_keys=True)
    if a.out:
        open(a.out, "w").write(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
