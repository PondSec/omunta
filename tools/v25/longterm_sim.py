"""Long-horizon reserve economics for v0.25 (exact integer SIMULATION, not a forecast).

Runs the protocol's monetary rules day by day (one day = one obligation
epoch of 288 rounds at 300 s) from genesis until after the last non-zero
emission (about 124 years), for every fee scenario:

* emission per round ``params.reward`` (20 OMT, halving every 420,420
  rounds), split ``split-cursor`` 60 % guardians / 40 % Full Node tasks;
* guardian credits and fees are locked 46 % (cumulative floor, aggregate
  over all seats) for ``LOCK_ROUNDS`` = 51,840 rounds (180 days);
* v0.25 obligations: at each epoch start the whole unallocated reserve is
  bound until the epoch end plus ``evidence_window`` (288 rounds); matured
  buckets are released only as far as ``locked - bound`` allows;
* no conviction happens (recycling pool stays 0) unless ``--confiscate``.

Aggregates are exact; per-seat values divide by the seat count (the real
registry rounds per operator, a difference of at most a few atoms per seat
and round). Fee volumes are ASSUMPTIONS stated per scenario, in OMT per
day; no market price is assumed anywhere.

    python tools/v25/longterm_sim.py --out research/v25/longterm.json
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from fractions import Fraction

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))

from omunta.core import params as P  # noqa: E402
from omunta.core.rewards import delivery_task_bound  # noqa: E402
from omunta.econ import esi as E  # noqa: E402
from omunta.econ.concentration import analytic_geometry  # noqa: E402

L = 288                    # rounds per obligation epoch (one day at 300 s)
W = 288                    # evidence window (v25-secure default)
DAYS_PER_YEAR = Fraction(36525, 100)
ROUNDS_PER_YEAR = DAYS_PER_YEAR * L
LOCK_DAYS = P.LOCK_ROUNDS // L          # 180
GUARDIAN_SHARE = 60
LAST_SLOT = P.last_rewarded_slot()
GUARDIANS = (4, 7, 16, 28, 52, 100, 202)
FULL_NODES = (10, 100, 1_000, 10_000, 100_000, 1_000_000)
POOL_MAX = P.V24_DEFAULTS["service_pool_max"]


def fee_per_day(scenario: str, year: Fraction) -> int:
    """Assumed fee income in atoms per day (not a forecast)."""
    y = float(year)
    omt = {
        "none": 0.0,
        "very_low": 1.0,
        "moderate": 100.0,
        "strong_growth": min(10.0 * 1.5 ** y, 10_000.0),
        "stagnation": min(20.0 * y, 100.0),
        "decline": 1_000.0 * 0.8 ** y,
    }[scenario]
    return int(round(omt * 100)) * (P.ATOMS // 100)


SCENARIOS = ("none", "very_low", "moderate", "strong_growth", "stagnation", "decline")


def guardian_budget(start: int, end: int) -> tuple[int, int]:
    """Exact guardian and Full Node budgets for slots [start, end)."""
    g = f = 0
    s = start
    while s < end:
        r = P.reward(s)
        stop = min(end, (s // P.HALVING_INTERVAL + 1) * P.HALVING_INTERVAL)
        if r == 0:
            break
        part = r * GUARDIAN_SHARE // 100
        g += (stop - s) * part
        f += (stop - s) * (r - part)
        s = stop
    return g, f


def simulate(scenario: str, days: int, *, delivered_percent=100, confiscate_day=None, sample_every=365) -> dict:
    earned = locked = available = 0
    buckets = {}                     # maturity day -> atoms
    obligations = []                 # [deadline_day_exclusive, amount]
    issued = unissued = scheduled = fees_total = matured = deferred = 0
    pool = 0
    rows = []
    for d in range(days):
        # release obligations whose deadline passed (epoch d-2 ends its window at day d)
        obligations = [ob for ob in obligations if ob[0] > d]
        bound = sum(a for _, a in obligations)
        # mature buckets, but never into bound reserve
        due = [k for k in buckets if k <= d]
        for k in sorted(due):
            amt = buckets[k]
            free = max(0, min(amt, locked - bound))
            if free < amt:
                deferred += 1
                buckets[k] = amt - free
            else:
                del buckets[k]
            locked -= free
            available += free
            matured += free
        # one day of rounds
        s0, s1 = d * L, (d + 1) * L
        g, f = guardian_budget(s0, s1)
        sched = P.scheduled_between(s0, s1)
        scheduled += sched
        f_paid = f * delivered_percent // 100
        issued += g + f_paid
        unissued += sched - g - f_paid
        fee = fee_per_day(scenario, Fraction(d) / DAYS_PER_YEAR)
        fees_total += fee
        credit = g + fee
        held = (earned + credit) * 46 // 100 - earned * 46 // 100
        earned += credit
        locked += held
        available += credit - held
        if held:
            buckets[d + LOCK_DAYS] = buckets.get(d + LOCK_DAYS, 0) + held
        if confiscate_day is not None and d == confiscate_day:
            pool += locked
            locked = 0
            buckets.clear()
            obligations.clear()
        # new epoch: bind the unallocated reserve until the end of the next epoch + window
        bound = sum(a for _, a in obligations)
        new = locked - bound
        obligations.append([d + 1 + 1 + W // L, new])
        current = new
        assert issued + unissued == scheduled and issued <= P.MAX_SUPPLY_ATOMS
        assert locked == sum(buckets.values()) and locked >= sum(a for _, a in obligations)
        if d % sample_every == 0 or d == days - 1:
            rows.append({"day": d, "year": round(d / float(DAYS_PER_YEAR), 3), "slot_end": s1,
                         "reward_atoms": P.reward(s0), "scheduled": scheduled, "issued": issued, "unissued": unissued,
                         "guardian_locked": locked, "guardian_available_cum": available, "earned": earned,
                         "bound": sum(a for _, a in obligations), "current_epoch_bound": current,
                         "matured": matured, "fees_total": fees_total, "fee_per_day": fee,
                         "full_budget_day": f, "guardian_budget_day": g,
                         "locked_share_of_issued": None if not issued else round(locked / issued, 6)})
    return {"scenario": scenario, "days": days, "deferred_releases": deferred, "rows": rows,
            "final": rows[-1], "confiscated_pool": pool}


def coverage(current_epoch_bound: int, seats: int, P_c: Fraction, V: Fraction) -> dict:
    """Coverable gain per epoch for the smallest conflicting coalition,
    assuming symmetric seats (every guardian binds the same slice)."""
    geo = analytic_geometry([seats]) if seats > 64 else None
    if seats <= 64:
        from omunta.core.quorum import geometry
        g = geometry({"r0": [f"g{i}" for i in range(seats)]})
        mc = g.min_conflict_keys()
    else:
        mc = geo["flat_only_overlap"]          # upper bound only, flagged
    per = current_epoch_bound // seats
    R = per * mc
    cov = E.maximum_covered_gain(R=min(R, E.MAX_AMOUNT), C=0, P=P_c, V=V, target=10).atoms
    return {"seats": seats, "min_conflict": mc, "per_seat_bound": per, "coalition_reserve": R,
            "covered_gain_atoms": cov, "exact_geometry": seats <= 64}


def full_node_income(full_budget_day: int, population: int, seats: int) -> dict:
    pool = min(population, POOL_MAX)
    tasks = min(4, delivery_task_bound(min(seats, 64)), pool)
    return {"population": population, "in_pool": pool, "share_with_income": str(Fraction(pool, population)),
            "atoms_per_pool_member_day": full_budget_day // pool if pool else 0, "tasks_per_round": tasks}


def git_revision():
    try:
        return subprocess.check_output(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--p-conservative", default="900924/1000000",
                    help="probability used for coverage tables (default: 42/42 Clopper-Pearson bound)")
    a = ap.parse_args(argv)
    p_c = Fraction(a.p_conservative)
    last_day = LAST_SLOT // L + 2
    total_days = last_day + 365 * 2
    thirty = int(30 * DAYS_PER_YEAR)
    out = {"version": "0.25", "kind": "SIMULATION", "git_revision": git_revision(),
           "assumptions": {"round_seconds": P.ROUND_SECONDS, "epoch_rounds": L, "evidence_window": W,
                           "lock_days": LOCK_DAYS, "guardian_share_percent": GUARDIAN_SHARE,
                           "full_tasks_delivered_percent": 100, "convictions": 0,
                           "fees": "assumed OMT/day per scenario, credited to guardian seats (protocol rule)",
                           "P_for_coverage": str(p_c), "V_for_coverage": "1 (no recapture; 1 attacker identity)",
                           "last_rewarded_slot": LAST_SLOT, "last_emission_day": LAST_SLOT // L},
           "scenarios": {}}
    for sc in SCENARIOS:
        r = simulate(sc, total_days)
        rows = r["rows"]
        y30 = next(x for x in rows if x["day"] >= thirty)
        tail = rows[-1]
        r["year30"] = y30
        r["after_last_emission"] = tail
        r["coverage_year1"] = [coverage(rows[1]["current_epoch_bound"], n, p_c, Fraction(1)) for n in GUARDIANS]
        r["coverage_year30"] = [coverage(y30["current_epoch_bound"], n, p_c, Fraction(1)) for n in GUARDIANS]
        r["coverage_after_emission"] = [coverage(tail["current_epoch_bound"], n, p_c, Fraction(1)) for n in GUARDIANS]
        out["scenarios"][sc] = r
        print(sc, "year30 locked", P.fmt(y30["guardian_locked"]), "after emission locked", P.fmt(tail["guardian_locked"]))
    base = out["scenarios"]["none"]["rows"]
    assert base[-1]["issued"] == P.MAX_SUPPLY_ATOMS, "full emission must reach the cap"
    out["full_nodes"] = {str(y): [full_node_income(next(x for x in base if x["year"] >= y)["full_budget_day"], pop, 16)
                                  for pop in FULL_NODES] for y in (0, 4, 30)}
    # break-even: fees per day so that the post-emission reserve equals the
    # year-1 reserve of the no-fee scenario (46 % locked for 180 days)
    target = out["scenarios"]["none"]["rows"][1]["guardian_locked"]
    per_day = -(-target * 100 // (46 * LOCK_DAYS))
    out["break_even"] = {"target_locked_atoms": target, "fees_per_day_atoms": per_day,
                         "fees_per_day_omt": P.fmt(per_day),
                         "meaning": "after the last emission the locked reserve is 46 % of the last 180 days of "
                                    "guardian fee income; this fee rate restores the year-1 reserve level"}
    # sensitivity of the coverable gain per epoch (year 1, 16 seats) to P and V
    b1 = out["scenarios"]["none"]["rows"][1]["current_epoch_bound"]
    sens = []
    for pv in ("1/2", "9/10", "900924/1000000", "99/100", "1"):
        for v in ("1/2", "4/5", "5/8", "1"):
            c = coverage(b1, 16, Fraction(pv), Fraction(v))
            sens.append({"P": pv, "V": v, "covered_gain_atoms": c["covered_gain_atoms"]})
    out["sensitivity_16_seats_year1"] = sens
    out["supply_check"] = {"issued_final": base[-1]["issued"], "max_supply": P.MAX_SUPPLY_ATOMS,
                           "equal": base[-1]["issued"] == P.MAX_SUPPLY_ATOMS}
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1, default=str)
    print("break-even fees/day", out["break_even"]["fees_per_day_omt"])



if __name__ == "__main__":
    main()
