#!/usr/bin/env python3
"""DOC-001a: acceptance matrix of the TODO list, generated from TODO.md only.

Every row repeats an entry's status and evidence links as written in
TODO.md; nothing is added or judged here. Links are rewritten relative to
docs/v32/. The snapshot carries the commit it was generated from.

Usage: python tools/v32/acceptance_matrix.py [--out docs/v32/ABNAHMEMATRIX.md]
"""
import argparse
import os
import re
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "todo"))
import todo_check as TC  # noqa: E402

DONE = {"ERLEDIGT"}
REVIEW = {"IN_PRUEFUNG"}


def relink(text: str) -> str:
    """Make repository-relative links work from docs/v32/."""
    def fix(m):
        label, target = m.group(1), m.group(2)
        if re.match(r"^[a-z]+://", target) or target.startswith("#"):
            return m.group(0)
        return f"[{label}](../../{target})"
    return re.sub(r"\[([^\]]*)\]\(([^)\s]+)\)", fix, text)


def cell(text: str) -> str:
    return relink(text).replace("|", "\\|")


def build(text: str, commit: str) -> str:
    doc = TC.parse(text)
    tasks = doc["tasks"]
    prio = {p: [t for t in doc["order"] if tasks[t]["fields"].get("Priorität") == p] for p in TC.PRIORITIES}
    out = ["# Abnahmematrix der Gesamtliste (DOC-001a)", "",
           f"Erzeugt aus [TODO.md](../../TODO.md) auf Commit `{commit}` mit "
           "[tools/v32/acceptance_matrix.py](../../tools/v32/acceptance_matrix.py). "
           "Maßgeblich bleibt TODO.md; diese Datei ist eine Momentaufnahme und bewertet nichts selbst. "
           "**ERLEDIGT** heißt: Abnahme laut Eintrag erfüllt und mit `Abnahmenachweis` belegt. "
           "**IN_PRUEFUNG** heißt: umgesetzt, Abnahme noch nicht bestätigt.", ""]
    total = {s: 0 for s in TC.STATUSES}
    for t in doc["order"]:
        total[tasks[t]["fields"].get("Status", "")] = total.get(tasks[t]["fields"].get("Status", ""), 0) + 1
    out += ["| " + " | ".join(TC.STATUSES) + " | Summe |", "|" + "---:|" * (len(TC.STATUSES) + 1),
            "| " + " | ".join(str(total[s]) for s in TC.STATUSES) + f" | {len(doc['order'])} |", ""]
    for p in TC.PRIORITIES:
        if not prio[p]:
            continue
        out += [f"## {p}", "", "| ID | Aufgabe | Status | Beleg | Abnahmenachweis / Restarbeit |", "|---|---|---|---|---|"]
        for t in prio[p]:
            f = tasks[t]["fields"]
            st = f.get("Status", "")
            mark = f"**{st}**" if st in DONE else st
            proof = f.get("Abnahmenachweis") if st in DONE else f.get("Restarbeit", "")
            out.append(f"| [{t}](../../TODO.md#{TC.anchor(t, tasks[t]['title'])}) | {cell(tasks[t]['title'])} | {mark} | "
                       f"{cell(f.get('Beleg', ''))} | {cell(proof or '')} |")
        out.append("")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out")
    a = ap.parse_args()
    with open(os.path.join(ROOT, "TODO.md"), encoding="utf-8") as f:
        text = f.read()
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    md = build(text, commit or "unbekannt")
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(md)
    else:
        print(md)


if __name__ == "__main__":
    main()
