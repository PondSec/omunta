#!/usr/bin/env python3
"""Checker for the single authoritative task list TODO.md (standard library only).

Subcommands
  check     content check of TODO.md (fields, status, ids, dependencies,
            cycles, evidence paths, open subtasks, generated summary)
  generate  rewrite only the generated summary block (idempotent); hand
            written entries stay byte-identical
  diff      change check against a git base: if anything outside TODO.md
            changed, at least one task entry and one change-log row must be
            substantively updated; ids must never disappear
  ci        diff with automatic base detection for GitHub Actions
            (pull_request: merge base, push: before-SHA, new branch:
            merge base with origin/dev or origin/main); without a base the
            content check runs and the skipped comparison is reported

Exit codes: 0 ok, 1 check failed, 2 usage or git error.
See CONTRIBUTING.md ("TODO.md") for the rules this enforces.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import os
import re
import subprocess
import sys
from pathlib import Path

TODO = "TODO.md"
STATUSES = ("OFFEN", "IN_ARBEIT", "IN_PRUEFUNG", "BLOCKIERT", "EXTERN",
            "ERLEDIGT", "VERSCHOBEN", "VERWORFEN")
PRIORITIES = ("P0", "P1", "P2", "P3")
REQUIRED = ("Status", "Priorität", "Bereich", "Abhängigkeiten", "Abnahme", "Stand",
            "Beleg", "Restarbeit", "Verantwortlich", "Aktualisiert")
STATUS_FIELDS = {
    "BLOCKIERT": ("Fehlende Voraussetzung", "Nächster Schritt"),
    "EXTERN": ("Rolle", "Verfahren", "Erwarteter Beleg"),
    "VERSCHOBEN": ("Begründung",),
    "VERWORFEN": ("Begründung",),
    "ERLEDIGT": ("Abnahmenachweis",),
}
# fields that do not make an entry update "substantive"
NON_SUBSTANTIVE = {"Aktualisiert"}
# files whose change alone never requires TODO maintenance: generated
# manifests (regenerated after every change; listing them avoids a cycle
# TODO -> SHA256SUMS -> TODO). Keep this list short and explicit.
GENERATED_EXEMPT = ("SHA256SUMS", "HEAL-SHA256SUMS")
NONE_WORDS = {"-", "—", "keine", "none"}
PENDING_WORDS = {"ausstehend", "-", "—", "keiner", "keine"}

ID_RE = re.compile(r"^[A-Z][A-Z0-9]*-\d{3}[a-z]?$")
HEAD_RE = re.compile(r"^### ([A-Z][A-Z0-9]*-\d{3}[a-z]?) [–-] (.+?)\s*$")
FIELD_RE = re.compile(r"^- ([^:]+?):\s?(.*)$")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
GEN_BEGIN = "<!-- BEGIN GENERATED: todo-summary (make todo-update) -->"
GEN_END = "<!-- END GENERATED: todo-summary -->"
LOG_HEADER = "## Änderungsprotokoll"
TASKS_HEADER = "## Aufgaben"


class Problem(Exception):
    pass


# ------------------------------------------------------------------ parsing
def parse(text: str) -> dict:
    """Return {'tasks': {id: entry}, 'order': [...], 'log': [rows], 'errors': [...]}.

    An entry is {'title', 'fields' (ordered dict), 'line', 'raw'}; continuation
    lines (indented or not starting with '- ') belong to the previous field."""
    lines = text.splitlines()
    tasks, order, errors, log = {}, [], [], []
    section = None
    cur = None
    field = None
    for no, line in enumerate(lines, 1):
        if line.startswith("## "):
            section = line.strip()
            cur = field = None
            continue
        if section == TASKS_HEADER:
            m = HEAD_RE.match(line)
            if line.startswith("### "):
                if not m:
                    errors.append(f"Zeile {no}: Überschrift ohne gültige ID: {line!r}")
                    cur = field = None
                    continue
                tid = m.group(1)
                if tid in tasks:
                    errors.append(f"Zeile {no}: doppelte ID {tid}")
                cur = {"title": m.group(2), "fields": {}, "line": no, "raw": []}
                tasks[tid] = cur
                order.append(tid)
                field = None
                continue
            if cur is None:
                continue
            cur["raw"].append(line)
            fm = FIELD_RE.match(line)
            if fm and fm.group(1).strip() in _known_fields():
                field = fm.group(1).strip()
                if field in cur["fields"]:
                    errors.append(f"Zeile {no}: Feld {field!r} doppelt in {order[-1]}")
                cur["fields"][field] = fm.group(2).strip()
            elif line.strip() and field is not None:
                cur["fields"][field] = (cur["fields"][field] + " " + line.strip()).strip()
        elif section == LOG_HEADER:
            if line.startswith("|") and not re.match(r"^\|\s*-", line) and "Datum" not in line.split("|")[1]:
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                log.append({"cells": cells, "line": no, "raw": " ".join(line.split())})
    return {"tasks": tasks, "order": order, "log": log, "errors": errors}


def _known_fields():
    s = set(REQUIRED)
    for v in STATUS_FIELDS.values():
        s.update(v)
    return s


def norm(s: str) -> str:
    return " ".join(s.split())


def dep_ids(value: str) -> list:
    if norm(value).lower() in NONE_WORDS:
        return []
    return [x.strip() for x in re.split(r"[,;\s]+", value) if x.strip()]


def parent_of(tid: str):
    return tid[:-1] if tid[-1].isalpha() else None


# ------------------------------------------------------------------ summary
def counts(doc: dict) -> dict:
    tasks = doc["tasks"]
    by = {p: {s: 0 for s in STATUSES} for p in PRIORITIES}
    for t in tasks.values():
        p, s = t["fields"].get("Priorität"), t["fields"].get("Status")
        if p in by and s in by[p]:
            by[p][s] += 1
    return by


def summary_block(doc: dict) -> str:
    by = counts(doc)
    tasks = doc["tasks"]
    out = [GEN_BEGIN, "", "| Priorität | " + " | ".join(STATUSES) + " | Summe |",
           "|---|" + "---:|" * (len(STATUSES) + 1)]
    tot = {s: 0 for s in STATUSES}
    for p in PRIORITIES:
        row = by[p]
        for s in STATUSES:
            tot[s] += row[s]
        out.append(f"| {p} | " + " | ".join(str(row[s]) for s in STATUSES) + f" | {sum(row.values())} |")
    out.append("| **Summe** | " + " | ".join(f"**{tot[s]}**" for s in STATUSES) + f" | **{sum(tot.values())}** |")
    out.append("")
    p0 = [tid for tid in doc["order"] if tasks[tid]["fields"].get("Priorität") == "P0"
          and tasks[tid]["fields"].get("Status") not in ("ERLEDIGT", "VERWORFEN")]
    out.append(f"Offene P0-Einträge ({len(p0)}): " + (", ".join(f"[{t}](#{anchor(t, tasks[t]['title'])})" for t in p0) or "keine"))
    ext = [tid for tid in doc["order"] if tasks[tid]["fields"].get("Status") == "EXTERN"]
    out.append("")
    out.append(f"Offene externe Abnahmen ({len(ext)}): " + (", ".join(f"[{t}](#{anchor(t, tasks[t]['title'])})" for t in ext) or "keine"))
    blk = [tid for tid in doc["order"] if tasks[tid]["fields"].get("Status") == "BLOCKIERT"]
    out.append("")
    out.append(f"Blockiert ({len(blk)}): " + (", ".join(blk) or "keine"))
    out += ["", GEN_END]
    return "\n".join(out)


def anchor(tid: str, title: str) -> str:
    s = f"{tid} – {title}".lower()
    s = re.sub(r"[^\w\- ]", "", s, flags=re.UNICODE)
    return s.replace(" ", "-")


def regenerate(text: str) -> str:
    doc = parse(text)
    if GEN_BEGIN not in text or GEN_END not in text:
        raise Problem("generierter Block fehlt (Marker GEN_BEGIN/GEN_END)")
    a = text.index(GEN_BEGIN)
    b = text.index(GEN_END) + len(GEN_END)
    return text[:a] + summary_block(doc) + text[b:]


# ------------------------------------------------------------------ content check
def check_text(text: str, root: Path | None, today: _dt.date | None = None) -> list:
    doc = parse(text)
    errs = list(doc["errors"])
    tasks = doc["tasks"]
    if not tasks:
        errs.append("keine Aufgaben im Abschnitt '## Aufgaben'")
    for tid, t in tasks.items():
        f = t["fields"]
        where = f"{tid} (Zeile {t['line']})"
        if not ID_RE.match(tid):
            errs.append(f"{where}: ungültige ID")
        for name in REQUIRED:
            if not f.get(name, "").strip():
                errs.append(f"{where}: Pflichtfeld {name!r} fehlt oder ist leer")
        st = f.get("Status", "")
        if st and st not in STATUSES:
            errs.append(f"{where}: unbekannter Status {st!r}")
        pr = f.get("Priorität", "")
        if pr and pr not in PRIORITIES:
            errs.append(f"{where}: unbekannte Priorität {pr!r}")
        for extra in STATUS_FIELDS.get(st, ()):
            if not f.get(extra, "").strip():
                errs.append(f"{where}: Status {st} verlangt Feld {extra!r}")
        d = f.get("Aktualisiert", "")
        try:
            day = _dt.date.fromisoformat(d)
            if today and day > today:
                errs.append(f"{where}: Datum {d} liegt in der Zukunft")
        except ValueError:
            if d:
                errs.append(f"{where}: Aktualisiert {d!r} ist kein Datum JJJJ-MM-TT")
        for dep in dep_ids(f.get("Abhängigkeiten", "")):
            if dep not in tasks:
                errs.append(f"{where}: unbekannte Abhängigkeit {dep!r}")
            elif dep == tid:
                errs.append(f"{where}: hängt von sich selbst ab")
        par = parent_of(tid)
        if par and par not in tasks:
            errs.append(f"{where}: Oberaufgabe {par} fehlt")
        # evidence links must resolve (relative to repo root)
        links = []
        for key in ("Beleg", "Abnahmenachweis"):
            for target in LINK_RE.findall(f.get(key, "")):
                if re.match(r"^[a-z]+://", target) or target.startswith("#"):
                    continue
                path = target.split("#", 1)[0]
                links.append(path)
                if root is not None and not (root / path).exists():
                    errs.append(f"{where}: Belegpfad {path!r} existiert nicht")
        if st == "ERLEDIGT":
            if norm(f.get("Beleg", "")).lower() in PENDING_WORDS or not links:
                errs.append(f"{where}: ERLEDIGT ohne relativen Beleglink (Test, Bericht, Resultat)")
            kids = [k for k in tasks if parent_of(k) == tid]
            for k in kids:
                if tasks[k]["fields"].get("Status") not in ("ERLEDIGT", "VERWORFEN"):
                    errs.append(f"{where}: ERLEDIGT, aber Unterpunkt {k} ist {tasks[k]['fields'].get('Status')}")
    errs += cycle_errors(tasks)
    # change log
    if not doc["log"]:
        errs.append("Änderungsprotokoll ohne Einträge")
    for row in doc["log"]:
        c = row["cells"]
        if len(c) < 5:
            errs.append(f"Protokoll Zeile {row['line']}: erwartet 5 Spalten (Datum | ID | Status | Ergebnis | Rest)")
            continue
        try:
            _dt.date.fromisoformat(c[0])
        except ValueError:
            errs.append(f"Protokoll Zeile {row['line']}: ungültiges Datum {c[0]!r}")
        for i in dep_ids(c[1]):
            if i not in tasks:
                errs.append(f"Protokoll Zeile {row['line']}: unbekannte ID {i!r}")
    # generated block consistent
    try:
        if regenerate(text) != text:
            errs.append("generierte Übersicht veraltet: 'make todo-update' ausführen")
    except Problem as e:
        errs.append(str(e))
    return errs


def cycle_errors(tasks: dict) -> list:
    graph = {t: [d for d in dep_ids(v["fields"].get("Abhängigkeiten", "")) if d in tasks] for t, v in tasks.items()}
    state, errs = {}, []

    def visit(n, stack):
        state[n] = 1
        stack.append(n)
        for d in graph[n]:
            if state.get(d) == 1:
                cyc = stack[stack.index(d):] + [d]
                errs.append("Abhängigkeitszyklus: " + " -> ".join(cyc))
            elif d not in state:
                visit(d, stack)
        stack.pop()
        state[n] = 2

    for n in sorted(graph):
        if n not in state:
            visit(n, [])
    return errs


# ------------------------------------------------------------------ git helpers
def git(root: Path, *args, check=True) -> str:
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise Problem(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout if r.returncode == 0 else None


def has_commit(root: Path, ref: str) -> bool:
    return bool(ref) and set(ref) != {"0"} and git(root, "cat-file", "-e", f"{ref}^{{commit}}", check=False) is not None


def show(root: Path, spec: str):
    return git(root, "show", spec, check=False)


def changed_files(root: Path, base: str, head: str | None, staged: bool) -> list:
    if staged:
        out = git(root, "diff", "--cached", "--name-status", "-M", base)
    else:
        out = git(root, "diff", "--name-status", "-M", base, head)
    files = []
    for line in out.splitlines():
        parts = line.split("\t")
        files.extend(parts[1:])  # renames contribute old and new name
    return sorted(set(files))


def entry_signature(entry: dict) -> dict:
    return {k: norm(v) for k, v in entry["fields"].items() if k not in NON_SUBSTANTIVE} | {"__title": norm(entry["title"])}


def diff_errors(old_text, new_text: str, files: list) -> tuple:
    """Return (errors, notes) for the change check."""
    errs, notes = [], []
    relevant = [f for f in files if f != TODO and f not in GENERATED_EXEMPT]
    new = parse(new_text)
    old = parse(old_text) if old_text is not None else {"tasks": {}, "log": []}
    lost = sorted(set(old["tasks"]) - set(new["tasks"]))
    for tid in lost:
        errs.append(f"ID {tid} wurde entfernt (IDs nie löschen oder recyceln; Duplikate mit Verweis konsolidieren)")
    if old_text is None:
        notes.append("TODO.md ist im Basisstand nicht vorhanden: Einführung, nur Inhaltsprüfung")
        return errs, notes
    if not relevant:
        notes.append("nur TODO.md bzw. generierte Manifeste geändert: reine Aufgabenpflege")
        return errs, notes
    changed_entries = [tid for tid, e in new["tasks"].items()
                       if tid not in old["tasks"] or entry_signature(e) != entry_signature(old["tasks"][tid])]
    old_rows = {r["raw"] for r in old["log"]}
    new_rows = [r for r in new["log"] if r["raw"] not in old_rows and len(r["cells"]) >= 5
                and norm(r["cells"][3]) not in ("", "-", "—")]
    if TODO not in files:
        errs.append(f"{len(relevant)} Datei(en) geändert ({', '.join(relevant[:5])}{' …' if len(relevant) > 5 else ''}), aber TODO.md nicht")
        return errs, notes
    if not changed_entries:
        errs.append("kein Aufgabeneintrag substanziell aktualisiert (Datum, Leerzeichen oder Zähler allein zählen nicht)")
    if not new_rows:
        errs.append("kein neuer Eintrag im Änderungsprotokoll mit Ergebnis")
    else:
        ids = {i for r in new_rows for i in dep_ids(r["cells"][1])}
        if changed_entries and not ids & set(changed_entries):
            errs.append("neue Protokollzeilen nennen keine der aktualisierten IDs: " + ", ".join(changed_entries[:8]))
    if not errs:
        notes.append("aktualisierte Einträge: " + ", ".join(changed_entries))
    return errs, notes


# ------------------------------------------------------------------ commands
def repo_root(start: Path) -> Path:
    out = git(start, "rev-parse", "--show-toplevel", check=False)
    return Path(out.strip()) if out else start


def cmd_check(args) -> int:
    root = Path(args.root).resolve()
    text = (root / TODO).read_text(encoding="utf-8")
    errs = check_text(text, root, _dt.date.today() + _dt.timedelta(days=1))
    return report("Inhaltsprüfung", errs, [])


def cmd_generate(args) -> int:
    root = Path(args.root).resolve()
    p = root / TODO
    text = p.read_text(encoding="utf-8")
    new = regenerate(text)
    if new != text:
        p.write_text(new, encoding="utf-8")
        print("TODO.md: Übersicht aktualisiert")
    else:
        print("TODO.md: Übersicht unverändert")
    return 0


def run_diff(root: Path, base: str, head: str | None, staged: bool) -> int:
    if staged:
        new_text = show(root, f":{TODO}")
        if new_text is None:
            return report("Änderungsprüfung (Index)", ["TODO.md ist nicht im Index"], [])
    else:
        new_text = show(root, f"{head}:{TODO}")
        if new_text is None:
            return report("Änderungsprüfung", [f"TODO.md fehlt in {head}"], [])
    errs = check_text(new_text, _tree_root(root, staged, head), None)
    files = changed_files(root, base, head, staged)
    old_text = show(root, f"{base}:{TODO}")
    d_errs, notes = diff_errors(old_text, new_text, files)
    notes.insert(0, f"Basis {base[:12]}, {len(files)} geänderte Datei(en)")
    return report("Inhalts- und Änderungsprüfung", errs + d_errs, notes)


def _tree_root(root: Path, staged: bool, head):
    # evidence paths are checked against the working tree; for a staged or
    # historical comparison this is the best available approximation and
    # CI always checks out the head commit itself.
    return root


def cmd_diff(args) -> int:
    root = repo_root(Path(args.root).resolve())
    if not has_commit(root, args.base):
        return skipped(root, f"Basis {args.base!r} nicht verfügbar")
    head = None if args.staged else (args.head or "HEAD")
    return run_diff(root, git(root, "rev-parse", args.base).strip(), head, args.staged)


def cmd_ci(args) -> int:
    root = repo_root(Path(args.root).resolve())
    event = os.environ.get("GITHUB_EVENT_NAME", "")
    base = None
    if event == "pull_request":
        b = os.environ.get("TODO_BASE_SHA", "")
        if has_commit(root, b):
            mb = git(root, "merge-base", b, "HEAD", check=False)
            base = mb.strip() if mb else None
    elif event == "push":
        b = os.environ.get("TODO_BEFORE_SHA", "")
        if has_commit(root, b):
            base = b
        else:
            for ref in ("origin/dev", "origin/main"):
                if has_commit(root, ref):
                    mb = git(root, "merge-base", ref, "HEAD", check=False)
                    if mb and mb.strip() != git(root, "rev-parse", "HEAD").strip():
                        base = mb.strip()
                        break
    else:
        b = args.base or ""
        if has_commit(root, b):
            base = git(root, "rev-parse", b).strip()
    if base is None:
        return skipped(root, f"keine verlässliche Basis (Ereignis {event or 'lokal'}, flacher Klon oder neue Historie)")
    return run_diff(root, base, "HEAD", False)


def skipped(root: Path, why: str) -> int:
    text = (root / TODO).read_text(encoding="utf-8")
    errs = check_text(text, root, None)
    msg = f"ÄNDERUNGSVERGLEICH NICHT AUSGEFÜHRT: {why}. Nur die Inhaltsprüfung lief."
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::warning title=TODO-Änderungsvergleich übersprungen::{msg}")
    return report("Inhaltsprüfung", errs, [msg])


def report(what: str, errs: list, notes: list) -> int:
    for n in notes:
        print(f"Hinweis: {n}")
    if errs:
        print(f"{what}: FEHLER ({len(errs)})")
        for e in errs:
            print(f"  - {e}")
            if os.environ.get("GITHUB_ACTIONS"):
                print(f"::error file={TODO}::{e}")
        return 1
    print(f"{what}: OK")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=".", help="Repository-Wurzel (Standard: .)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("generate")
    d = sub.add_parser("diff")
    d.add_argument("--base", required=True)
    g = d.add_mutually_exclusive_group()
    g.add_argument("--head")
    g.add_argument("--staged", action="store_true", help="vorgemerkten Index statt HEAD prüfen")
    c = sub.add_parser("ci")
    c.add_argument("--base", default="", help="nur ohne GITHUB_EVENT_NAME")
    args = ap.parse_args(argv)
    try:
        return {"check": cmd_check, "generate": cmd_generate, "diff": cmd_diff, "ci": cmd_ci}[args.cmd](args)
    except Problem as e:
        print(f"Fehler: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
