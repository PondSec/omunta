"""Summaries of research/v26/rotation-study.json (or its JSONL part files).

* ``--data``: writes ``src/omunta/econ/data/decentralization-research.json``,
  the compact SIMULATED rows shown by /v1/decentralization (rows per seat
  count: model, population, largest campaign group seats, mean wait,
  never-elected share), with the git revision of the study.
* ``--tables``: prints the Markdown tables used in docs/v26/THIRTY_YEAR_MODEL.md.

    python tools/v26/summarize_study.py --study research/v26/rotation-study.json --data --tables
"""
from __future__ import annotations

import argparse
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "src", "omunta", "econ", "data", "decentralization-research.json")


def load(study):
    if os.path.exists(study):
        with open(study) as f:
            return json.load(f)
    out = {}
    for kind in ("block", "thirty", "dynamics"):
        part = f"{study}.{kind}.jsonl"
        if os.path.exists(part):
            with open(part) as f:
                out[kind] = [json.loads(line)["result"] for line in f]
    return out


def data_rows(s):
    rows = []
    # FIFO (v0.25 rule) against the v26 rule, 30-year runs only
    for r in sorted(s.get("thirty", []), key=lambda r: (r["seats"], -r["population"], r["model"])):
        if r["model"] not in ("A", "F") or r["years"] != 30 or r["population"] > 10_000:
            continue
        rows.append({"seats": r["seats"], "model": r["model"], "population": r["population"], "years": r["years"],
                     "max_group_seats": r["campaign"]["max_concurrent"],
                     "mean_wait": r["waiting"]["mean"], "never_share": r["waiting"]["never_share"]})
    return rows


def fmt(x, nd=2):
    if x is None:
        return "–"
    if isinstance(x, float):
        return f"{x:.{nd}f}".replace(".", ",")
    return f"{x:,}".replace(",", " ")


def tables(s):
    th = s.get("thirty", [])
    print("| Sitze | Pool | Modell | Jahre | Kampagne max. Sitze (mb) | Kampagne Wahlen mit mögl. Blockade | 15 %-Gruppe max. Sitze | 15 %-Gruppe Anteil Wahlen mit mögl. Blockade | mittl. Wartezeit (Wahlen) | p99 | nie gewählt | Gini Amtszeit |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in sorted(th, key=lambda r: (r["seats"], r["population"], r["model"])):
        c, q, w, t = r["campaign"], r["random15"], r["waiting"], r["tenure_per_present_election"]
        print(f"| {r['seats']} | {fmt(r['population'])} | {r['model']} | {r['years']} | {c['max_concurrent']} ({r['min_blocking']}) | "
              f"{c['elections_block_possible']} | {q['max_concurrent']} | {fmt(q['share_block'], 5)} | {fmt(w['mean'], 1)} | "
              f"{fmt(w['p99'])} | {fmt(w['never_share'], 4)} | {fmt(t['gini'], 3)} |")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--study", default=os.path.join(ROOT, "research", "v26", "rotation-study.json"))
    ap.add_argument("--data", action="store_true")
    ap.add_argument("--tables", action="store_true")
    a = ap.parse_args(argv)
    s = load(a.study)
    if a.data:
        out = {"kind": "SIMULATION (research model tools/v26/rotation_study.py, not a network measurement)",
               "git_revision": s.get("git_revision"), "rows": data_rows(s)}
        with open(DATA, "w") as f:
            json.dump(out, f, indent=0)
    if a.tables:
        tables(s)


if __name__ == "__main__":
    main()
