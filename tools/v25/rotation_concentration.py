"""Seat concentration under the implemented deterministic OCGP rotation (SIMULATION).

Runs the real registry (``Registry`` with the ``v25-secure`` profile, the
v0.23/v0.24 plan rule: per region fill vacancies, then replace the
``rotation_k`` longest-serving guardians by the longest-waiting qualified
members, ties by admission order) at registry level, without network.

Question: how many seats can one party hold *at the same time* if it owns
``b`` admitted credentials, depending on where they sit in the queue?
Placements: ``block`` (b consecutive admissions) and ``spread`` (evenly
interleaved with honest members). The rotation is not replaced by random
selection; it is the protocol's own deterministic rule.

    python tools/v25/rotation_concentration.py --out research/v25/rotation-concentration.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "tests", "v23")]

from ocgp_world import World  # noqa: E402
from omunta.econ.concentration import hhi  # noqa: E402


def run(sizes, honest_per_region, attacker_per_region, placement, elections):
    w = World(tuple(sizes), profile="v25-secure", admissions_per_election=16, obligation_rounds=20,
              evidence_window=20, lock_rounds=200)
    regions = [name for name, _ in w.reg.geometry.regions]
    attacker = set()
    for region in regions:
        total = honest_per_region + attacker_per_region
        if placement == "block":
            marks = [False] * honest_per_region + [True] * attacker_per_region
        else:
            marks = [False] * total
            if attacker_per_region:
                step = total / attacker_per_region
                for i in range(attacker_per_region):
                    marks[int(i * step)] = True
        for is_attacker in marks:
            a = w.new_applicant(region)
            ch, h = w.application(a)
            w.step(ch, with_round=False)
            w.step({"kind": "admit", "app": h, "endorsements": w.endorse(h, a["cid"])}, with_round=False)
            if is_attacker:
                attacker.add(a["cid"])
    mc = w.reg.geometry.min_conflict_keys()
    history = []
    mandates = {}
    for _ in range(elections):
        w.until_round((w.reg.s["ocgp"]["election"] + 1) * 20)
        if w.reg.s["ocgp"]["plan"] is not None:
            w.execute_plan()
        seats = [w.reg.s["seats"][s]["occupant"] for s in w.reg.geometry.seats]
        for op in seats:
            mandates[op] = mandates.get(op, 0) + 1
        history.append(sum(op in attacker for op in seats))
    first = next((i + 1 for i, k in enumerate(history) if k >= mc), None)
    att = sum(v for k, v in mandates.items() if k in attacker)
    return {"sizes": sizes, "placement": placement, "honest_per_region": honest_per_region,
            "attacker_per_region": attacker_per_region, "attacker_credentials": len(attacker),
            "seats": w.reg.geometry.n, "min_conflict": mc, "elections": elections,
            "attacker_seats_per_election": history, "max_concurrent": max(history),
            "first_election_reaching_conflict": first,
            "attacker_share_of_seat_elections": f"{att}/{sum(mandates.values())}",
            "hhi_seat_elections_by_credential": str(hhi(mandates))}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    rows = []
    for sizes in ([4], [7], [4, 4, 4, 4]):
        n_r = sizes[0]
        for att in sorted({1, max(1, n_r // 2), n_r}):
            for placement in ("block", "spread"):
                r = run(sizes, honest_per_region=min(2 * n_r, 16 - att), attacker_per_region=att, placement=placement,
                        elections=4 * (3 * n_r + att))
                rows.append(r)
                print(sizes, placement, att, "max", r["max_concurrent"], "mc", r["min_conflict"],
                      "first", r["first_election_reaching_conflict"], flush=True)
    with open(a.out, "w") as f:
        json.dump({"version": "0.25", "kind": "SIMULATION (registry level, deterministic plan rule)",
                   "rotation_k": 1, "rows": rows}, f, indent=1)


if __name__ == "__main__":
    main()
