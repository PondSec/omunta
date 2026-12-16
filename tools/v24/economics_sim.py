"""v0.24 economic scenarios for 10 … 100,000 participants (SIMULATION).

Uses the protocol's own integer functions (``params.reward``,
``rewards.budgets``, ``params.shares``, ``params.reserve_part``) and the
v24-open defaults. Nothing here is a measurement of a real network.

Model (stated, not observed):
* participants = guardians + Full Node operators; one identity per operator
  unless ``sybil`` says otherwise;
* guardian seats G = min(64, participants // 4) rounded to the geometry
  (at least 4); every seat serves every round;
* the service pool admits at most ``service_pool_max`` operators, one per
  ``service_admit_interval`` rounds while there is room; the queue is
  bounded by ``service_queue_max``; registrations beyond that are refused;
* ``full_task_limit`` tasks per round go round-robin over the pool and all
  assigned tasks are delivered (best case for Full Nodes);
* yearly churn of the pool frees places (default 20 %).

The exact part (``exact_year``) runs the integer split round by round for
one year and checks issued + unissued == scheduled and the 46 % lock.

    python tools/v24/economics_sim.py --output research/v24/economics.json
"""
import argparse
import json
import math

from omunta.core import params as P
from omunta.core import rewards

ROUNDS_PER_YEAR = 365 * 24 * 3600 // P.ROUND_SECONDS


def seats_for(n):
    g = max(4, min(64, n // 4))
    return 4 * (g // 4)


def split(amount, g, tasks, prm):
    """(guardian budget, full budget). With no tasks the full budget is unissued."""
    if tasks == 0 and prm.reward_model != "split-cursor":
        return amount, 0
    return rewards.budgets(amount, g, tasks, prm.reward_model, prm.guardian_weight, prm.guardian_floor_percent)


def scenario(n, prm, churn=0.20, sybil=1):
    g = seats_for(n)
    operators = max(0, n - g)
    identities = operators * sybil
    pool = min(identities, prm.service_pool_max)
    queue = min(max(0, identities - pool), prm.service_queue_max)
    refused = max(0, identities - pool - queue)
    tasks = min(prm.full_task_limit, rewards.delivery_task_bound(g), pool)
    amount = P.reward(0)
    gb, fb = split(amount, g, tasks, prm)
    per_seat_round = gb / g
    per_pool_round = fb / pool if pool else 0.0
    year = ROUNDS_PER_YEAR
    free_per_year = churn * pool + (prm.service_pool_max - pool)
    wait_years = (queue / free_per_year) if free_per_year else math.inf
    per_operator_year = per_pool_round * year * sybil  # an operator's identities together
    return {
        "participants": n, "guardian_seats": g, "full_operators": operators, "identities_per_operator": sybil,
        "service_pool": pool, "queue": queue, "registrations_refused": refused,
        "tasks_per_round": tasks,
        "emission_per_round_omt": amount / P.ATOMS,
        "guardian_share_percent": round(100 * gb / amount, 3),
        "full_share_percent": round(100 * fb / amount, 3) if tasks else 0.0,
        "unissued_share_percent": 0.0 if tasks else round(100 * fb / amount, 3),
        "per_guardian_seat_year_omt": round(per_seat_round * year / P.ATOMS, 2),
        "per_pool_identity_year_omt": round(per_pool_round * year / P.ATOMS, 4),
        "per_full_operator_year_omt": round(per_operator_year / P.ATOMS, 4),
        "of_which_locked_percent": P.RESERVE_PERCENT,
        "queue_wait_years_estimate": None if math.isinf(wait_years) else round(wait_years, 3),
        "fraction_with_service_income": round(pool / identities, 4) if identities else 0.0,
        "label": "simulated",
    }


def exact_year(n, prm, rounds=ROUNDS_PER_YEAR):
    """Integer split for ``rounds`` rounds with the protocol functions."""
    g = seats_for(n)
    pool = min(max(0, n - g), prm.service_pool_max)
    tasks = min(prm.full_task_limit, rewards.delivery_task_bound(g), pool)
    issued = scheduled = 0
    earned = {}
    locked = {}
    cursor = 0
    for r in range(rounds):
        amount = P.reward(r)
        scheduled += amount
        gb, fb = split(amount, g, tasks, prm)
        for i, share in enumerate(P.shares(gb, r, g)):
            k = ("g", i)
            locked[k] = locked.get(k, 0) + P.reserve_part(earned.get(k, 0), share)
            earned[k] = earned.get(k, 0) + share
            issued += share
        if tasks:
            ids = [(cursor + j) % pool for j in range(tasks)]
            cursor = (cursor + tasks) % pool
            for j, share in zip(ids, P.shares(fb, r, tasks)):
                k = ("f", j)
                locked[k] = locked.get(k, 0) + P.reserve_part(earned.get(k, 0), share)
                earned[k] = earned.get(k, 0) + share
                issued += share
    unissued = scheduled - issued
    total_locked = sum(locked.values())
    exact_lock = all(locked[k] == earned[k] * P.RESERVE_PERCENT // 100 for k in earned)
    return {"participants": n, "rounds": rounds, "scheduled_atoms": scheduled, "issued_atoms": issued,
            "unissued_atoms": unissued, "conserved": issued + unissued == scheduled,
            "locked_atoms": total_locked, "lock_exact_per_account": exact_lock,
            "max_supply_atoms": P.MAX_SUPPLY_ATOMS, "label": "simulated (exact integer arithmetic)"}


def supply_curve():
    out = []
    for years in (1, 4, 8, 12, 20, 40):
        rounds = years * ROUNDS_PER_YEAR
        out.append({"years": years, "scheduled_omt": P.scheduled_between(0, rounds) / P.ATOMS,
                    "percent_of_cap": round(100 * P.scheduled_between(0, rounds) / P.MAX_SUPPLY_ATOMS, 3)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    ap.add_argument("--exact-rounds", type=int, default=ROUNDS_PER_YEAR)
    a = ap.parse_args()
    prm = P.cooperative(profile="v24-open")
    sizes = (10, 100, 1_000, 10_000, 100_000)
    res = {
        "label": "simulated - no real network measured",
        "profile": "v24-open", "rounds_per_year": ROUNDS_PER_YEAR,
        "parameters": {k: getattr(prm, k) for k in ("reward_model", "guardian_weight", "guardian_floor_percent",
                                                   "full_task_limit", "service_pool_max", "service_queue_max",
                                                   "service_admit_interval")},
        "scenarios": [scenario(n, prm) for n in sizes],
        "sybil_10_identities": [scenario(n, prm, sybil=10) for n in sizes],
        "supply_curve": supply_curve(),
        "exact": [exact_year(n, prm, a.exact_rounds) for n in (10, 100, 1_000)],
    }
    with open(a.output, "w") as f:
        json.dump(res, f, indent=1)
    for row in res["scenarios"]:
        print(json.dumps({k: row[k] for k in ("participants", "guardian_seats", "service_pool", "queue",
                                              "registrations_refused", "full_share_percent",
                                              "per_guardian_seat_year_omt", "per_full_operator_year_omt",
                                              "queue_wait_years_estimate")}))
    for row in res["exact"]:
        print(json.dumps(row))


if __name__ == "__main__":
    main()
