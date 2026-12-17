#!/usr/bin/env python3
"""Comparison of guardian selection procedures A-F under one model (v0.32).

Usage:  PYTHONPATH=src python3 tools/v32/selection.py [--seed 3207] [--elections 1500] [--out research/v32/selection]

Procedures (same population, same seeds, same metrics):
  A  FIFO rotation (v0.23 queue): longest-serving seat per region rotates to the queue head
  B  FIFO with cohort cap (v0.26): at most `cap` seats per admission cohort
  C  uniform random over registered keys (commit-reveal beacon modelled as uniform)
  D  capacity-weighted random (weight = declared capacity units, unverified)
  E  PoCC: one entry per *qualified* unit (continuous capacity, probation) + cohort cap
  F  E + adaptive AQ7 geometry (controller grows n with the qualified pool)

Population (ASSUMED, explicit): entities (people/companies) join over time; each
entity has capacity units drawn from a household/professional mix and may run
several keys. Entity identity is invisible to the protocol and used only to
measure concentration. Terms: every election rotates `k` seats per region; a
seat holder serves until rotated out (A/B/E/F) or redrawn (C/D: full redraw
each term of `term` elections).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import random
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))

from omunta.core import aq7  # noqa: E402
from omunta.v32 import controller as C  # noqa: E402

REGIONS = 7


def gini(xs):
    xs = sorted(xs)
    n = len(xs)
    s = sum(xs)
    if n == 0 or s == 0:
        return 0.0
    cum = sum((i + 1) * x for i, x in enumerate(xs))
    return (2 * cum) / (n * s) - (n + 1) / n


class Population:
    def __init__(self, rng, elections, arrivals_per_election, pro_share, keys_per_pro, probation):
        self.entities = []          # {"id", "region", "units", "keys", "joined", "pro"}
        self.keys = []              # {"key", "entity", "region", "joined", "units", "qualified_at"}
        eid = 0
        # founders: 28 entities, one key each, region-balanced
        for i in range(28):
            self._add(eid, i % REGIONS, 1, 1, 0, False, probation, founder=True)
            eid += 1
        for e in range(1, elections + 1):
            k = rng.poisson(arrivals_per_election) if hasattr(rng, "poisson") else _poisson(rng, arrivals_per_election)
            for _ in range(k):
                pro = rng.random() < pro_share
                units = rng.choice([20, 50, 100]) if pro else rng.choice([1, 1, 1, 2, 2, 4])
                keys = keys_per_pro if pro else 1
                self._add(eid, rng.randrange(REGIONS), units, keys, e, pro, probation)
                eid += 1

    def _add(self, eid, region, units, nkeys, joined, pro, probation, founder=False):
        self.entities.append({"id": eid, "region": region, "units": units, "keys": nkeys, "joined": joined,
                              "pro": pro, "founder": founder})
        per = max(1, units // nkeys)
        for j in range(nkeys):
            self.keys.append({"key": f"e{eid}k{j}", "entity": eid, "region": region, "joined": joined,
                              "units": per, "qualified_at": 0 if founder else joined + probation,
                              "founder": founder})


def _poisson(rng, lam):
    L, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= L:
            return k
        k += 1


def run(method, pop, rng, elections, n0, k_rot, cap, cohort_len, term, pol):
    n = n0
    seats = {r: [] for r in range(REGIONS)}          # list of [key, since]
    founders = [k for k in pop.keys if k["founder"]]
    for kk in founders:
        seats[kk["region"]].append([kk["key"], 0])
    keyinfo = {k["key"]: k for k in pop.keys}
    queue_since = {k["key"]: (k["qualified_at"] if method in ("E", "F") else k["joined"]) for k in pop.keys}
    first_term = {}
    tenure_done = []
    seat_time = {}
    founder_out = None
    gen_out = []                                     # election at which each "generation" fully left
    gen_members = [set(k["key"] for k in founders)]
    max_entity_share = 0.0
    entity_block = 0
    history = []
    last_change = 0
    nhist = []
    for e in range(1, elections + 1):
        avail = [k for k in pop.keys if k["joined"] <= e]
        if method in ("E", "F"):
            avail = [k for k in avail if k["qualified_at"] <= e]
        sitting = {s[0] for r in seats for s in seats[r]}
        if method == "F" and e % 10 == 0:
            qual = [sum(k["units"] for k in avail if k["region"] == r) for r in range(REGIONS)]
            history.append(C.measurement(e // 10, qual, "x"))
            dec = C.decide(n, last_change, history[-max(pol.k_up, pol.k_down):], pol) if len(history) else None
            if dec and dec["action"] == "grow":
                n = dec["target_n"]
                last_change = dec["period"]
        for r in range(REGIONS):
            pool = [k for k in avail if k["region"] == r and k["key"] not in sitting]
            cohort_count = {}
            for key, _ in seats[r]:
                c = keyinfo[key]["joined"] // cohort_len
                cohort_count[c] = cohort_count.get(c, 0) + 1

            def pick(cands):
                if not cands:
                    return None
                if method in ("A", "B"):
                    cands = sorted(cands, key=lambda k: (queue_since[k["key"]], k["key"]))
                    for k in cands:
                        if method == "A" or cohort_count.get(k["joined"] // cohort_len, 0) < cap:
                            return k
                    return None
                if method == "C":
                    return rng.choice(cands)
                if method == "D":
                    tot = sum(k["units"] for k in cands)
                    x = rng.random() * tot
                    for k in cands:
                        x -= k["units"]
                        if x < 0:
                            return k
                    return cands[-1]
                # E/F: one entry per qualified unit, cohort cap
                ok = [k for k in cands if cohort_count.get(k["joined"] // cohort_len, 0) < cap]
                if not ok:
                    return None
                tot = sum(k["units"] for k in ok)
                x = rng.random() * tot
                for k in ok:
                    x -= k["units"]
                    if x < 0:
                        return k
                return ok[-1]

            # fill vacancies (growth) then rotate
            if method in ("C", "D") and e % term == 0:
                outgoing = list(seats[r])
                seats[r] = []
                for key, since in outgoing:
                    tenure_done.append(e - since)
                pool = [k for k in avail if k["region"] == r]
                chosen = set()
                while len(seats[r]) < n and pool:
                    k = pick(pool)
                    pool = [x for x in pool if x["key"] != k["key"]]
                    seats[r].append([k["key"], e])
                    chosen.add(k["key"])
            else:
                while len(seats[r]) < n:
                    k = pick(pool)
                    if k is None:
                        break
                    pool = [x for x in pool if x["key"] != k["key"]]
                    seats[r].append([k["key"], e])
                if method not in ("C", "D"):
                    for _ in range(k_rot):
                        seats[r].sort(key=lambda s: (s[1], s[0]))
                        k = pick(pool)
                        if k is None or not seats[r]:
                            break
                        key, since = seats[r].pop(0)
                        tenure_done.append(e - since)
                        queue_since[key] = e          # back to the end of the queue
                        pool = [x for x in pool if x["key"] != k["key"]]
                        seats[r].append([k["key"], e])
            for key, since in seats[r]:
                first_term.setdefault(key, e)
        # metrics
        holders = [s[0] for r in seats for s in seats[r]]
        N = len(holders)
        by_entity = {}
        for key in holders:
            ent = keyinfo[key]["entity"]
            by_entity[ent] = by_entity.get(ent, 0) + 1
            seat_time[ent] = seat_time.get(ent, 0) + 1
        top = max(by_entity.values())
        max_entity_share = max(max_entity_share, top / N)
        if N == 7 * n:
            nn = n
            if top >= aq7.min_blocking(nn):
                entity_block += 1
        hs = set(holders)
        if founder_out is None and not (hs & gen_members[0]):
            founder_out = e
        nhist.append(N)
    waits = [first_term[k["key"]] - max(k["joined"], k["qualified_at"] if method in ("E", "F") else k["joined"])
             for k in pop.keys if k["key"] in first_term and not k["founder"]]
    never = sum(1 for k in pop.keys if k["key"] not in first_term and not k["founder"]
                and k["joined"] <= elections - 50)
    ents = [seat_time.get(x["id"], 0) for x in pop.entities if x["joined"] <= elections - 50]
    return {"method": method, "final_guardians": nhist[-1],
            "wait_mean": round(sum(waits) / len(waits), 2) if waits else None,
            "wait_max": max(waits) if waits else None, "never_seated_eligible": never,
            "tenure_mean": round(sum(tenure_done) / len(tenure_done), 2) if tenure_done else None,
            "tenure_max": max(tenure_done) if tenure_done else None,
            "founders_fully_replaced_at": founder_out,
            "max_single_entity_seat_share": round(max_entity_share, 4),
            "elections_with_entity_at_blocking_size": entity_block,
            "gini_seat_time_entities": round(gini(ents), 4)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=3207)
    ap.add_argument("--elections", type=int, default=1500)
    ap.add_argument("--out", default=os.path.join(ROOT, "research", "v32", "selection"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()
    scenarios = {
        "households_only": dict(arrivals_per_election=2.0, pro_share=0.0, keys_per_pro=1),
        "with_professionals": dict(arrivals_per_election=2.0, pro_share=0.05, keys_per_pro=10),
    }
    out = {"tool": "tools/v32/selection.py", "seed": a.seed, "elections": a.elections, "python": sys.version.split()[0],
           "platform": platform.platform(),
           "assumptions": {"regions": 7, "n0": 4, "rotation_per_region_per_election": 1, "cohort_cap": 1,
                           "cohort_len_elections": 10, "redraw_term_elections": 28, "probation_elections": 30,
                           "policy": C.Policy(min_periods=6, k_up=3, k_down=6, max_n=44).wire()},
           "results": {}}
    pol = C.Policy(min_periods=6, k_up=3, k_down=6, max_n=44)
    for name, sc in scenarios.items():
        rows = []
        for method in "ABCDEF":
            rng = random.Random(a.seed)
            pop = Population(random.Random(a.seed + 1), a.elections, probation=30, **sc)
            rows.append(run(method, pop, rng, a.elections, 4, 1, 1, 10, 28, pol))
            print(name, json.dumps(rows[-1]), flush=True)
        out["results"][name] = rows
    out["seconds"] = round(time.time() - t0, 1)
    with open(os.path.join(a.out, "selection.json"), "w") as f:
        json.dump(out, f, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
