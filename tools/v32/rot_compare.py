#!/usr/bin/env python3
"""Paired rotation experiments for ROT-001a/b. Run with the project installed."""
import argparse
import hashlib
import json
import random
from pathlib import Path
from statistics import mean

from omunta.core import aq7
from omunta.ocgp.selection import max_seats_for_span
from omunta.research.rotation26 import Simulator, gini

INTERVAL = 20
WEEK = 2016
DAY = 288
SEEDS = (11, 29)
RULES = ("A", "B", "C", "D", "F", "weighted", "capped-sortition", "capped-weighted")
HORIZON_CASES = ((1, WEEK), (2, WEEK), (4, WEEK), (1, DAY), (8, DAY))


def arrivals_for(weeks, seed):
    """Fixed submissions (election, region, nominal capacity) for every rule."""
    rng = random.Random(seed)
    arrivals = []
    for day in range(weeks * 7):
        first = day * DAY // INTERVAL + 1
        last = (day + 1) * DAY // INTERVAL
        arrivals.append((rng.randint(first, last), day % 7, rng.choice((1, 1, 2, 4))))
        if day % 7 == 0:
            # One burst through the same admission queue as ordinary submissions.
            for _ in range(2):
                arrivals.append((first, rng.randrange(7), rng.choice((1, 2, 4))))
    return sorted(arrivals, key=lambda a: a[0])


def measure(sizes, weeks, seed, arrivals, model, cap=1, window=WEEK, genesis_cohort=False):
    sim = Simulator(sizes, model=model, cap=cap, cohort_rounds=window, interval=INTERVAL, seed=seed,
                    genesis_cohort=genesis_cohort)
    arrivals_at = iter(arrivals)
    next_arrival = next(arrivals_at, None)
    founders_replaced = set()
    completed_terms = []
    first_without_founders = first_within_cap = None
    peak_cohort = 0
    handovers = 0
    for e in range(1, weeks * WEEK // INTERVAL + 1):
        while next_arrival is not None and next_arrival[0] == e:
            _, region, units = next_arrival
            sim.arrive(region, capacity_units=units)
            next_arrival = next(arrivals_at, None)
        # Capture start dates for outgoing members before step changes them.
        starts = {cid: sim.members[cid].mandate_since for cid in sim.active()}
        changes = sim.step()
        if not changes:
            continue
        handovers += len(changes)
        for _, outgoing, _ in changes:
            if outgoing is not None:
                completed_terms.append(e - starts[outgoing])
            if outgoing in sim.founders:
                founders_replaced.add(outgoing)
        if first_without_founders is None and not sim.founder_seats():
            first_without_founders = e
        if first_within_cap is None and sim.max_cohort_seats(False) <= cap:
            first_within_cap = e
        peak_cohort = max(peak_cohort, sim.max_cohort_seats())

    # Simulation admissions are FIFO per region even when seat selection differs.
    # Match each admitted member to its submission, including the admission backlog.
    submissions = [[] for _ in sizes]
    for e, region, _ in arrivals:
        submissions[region].append(e)
    region_offset = [0] * len(sizes)
    waits, censored = [], []
    served_by_capacity = {}
    members = sim.members[sim.n:]
    for member in members:
        offset = region_offset[member.region]
        submitted = submissions[member.region][offset]
        region_offset[member.region] += 1
        capacity = served_by_capacity.setdefault(member.capacity_units, {"admitted": 0, "served": 0})
        capacity["admitted"] += 1
        if member.first_mandate_election is None:
            censored.append(sim.e - submitted)
        else:
            waits.append(member.first_mandate_election - submitted)
            capacity["served"] += 1
    for region, offset in enumerate(region_offset):
        censored.extend(sim.e - submitted for submitted in submissions[region][offset:])
    max_open_term = max(sim.e - sim.members[cid].mandate_since for cid in sim.active())
    n = sizes[0]
    blocking = aq7.min_blocking(n)
    fixed_cap = model in ("F", "capped-sortition", "capped-weighted")
    k1 = max_seats_for_span(WEEK, window, cap) if fixed_cap else None
    return {
        "model": model, "seed": seed, "weeks": weeks, "regions": list(sizes),
        "arrival_sha256": hashlib.sha256(json.dumps(arrivals).encode()).hexdigest(),
        "submitted": len(arrivals), "admitted": len(members), "served": len(waits),
        "unelected": len(censored), "longest_observed_completed_wait_elections": max(waits, default=None),
        "longest_pending_wait_elections": max(censored, default=None),
        "tenure_gini": round(gini(sim.tenure(m.cid) for m in members), 6),
        "completed_mandates": len(completed_terms),
        "mean_completed_mandate_elections": round(mean(completed_terms), 2) if completed_terms else None,
        "max_completed_mandate_elections": max(completed_terms, default=None),
        "max_open_mandate_elections_at_end": max_open_term,
        "founders_replaced_once": len(founders_replaced), "founders_at_end": sim.founder_seats(),
        "first_no_founders_election": first_without_founders,
        "first_within_cohort_cap_election": first_within_cap if fixed_cap else None,
        "peak_non_genesis_cohort_seats": peak_cohort,
        "first_time_non_founders_seated": len(waits),
        "subsequent_non_founder_mandates": sum(m.mandates for m in members) - len(waits),
        "distinct_new_generations_of_n_seats": len(waits) // sim.n,
        "handovers": handovers, "admitted_and_served_by_capacity": served_by_capacity,
        "cohort_rounds": window, "cap": cap if fixed_cap else None, "genesis_cohort": genesis_cohort,
        "aq7_min_blocking": blocking, "one_week_k1_bound": k1,
        "one_week_k1_below_aq7_min_blocking": k1 < blocking if k1 is not None else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("research/v32/rotation_comparison.json"))
    args = parser.parse_args()
    rules = []
    for seed in SEEDS:
        arrivals = arrivals_for(52, seed)
        rules.extend(measure((4,) * 7, 52, seed, arrivals, model) for model in RULES)
    arrivals = arrivals_for(320, SEEDS[0])
    horizon = [
        measure((44,) * 7, 320, SEEDS[0], arrivals, "F", cap, window)
        for cap, window in HORIZON_CASES
    ]
    args.out.write_text(json.dumps({"election_interval_rounds": INTERVAL,
                                    "rule_comparison": rules, "horizon_comparison": horizon}, indent=2) + "\n")


if __name__ == "__main__":
    main()
