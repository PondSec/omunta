"""Summarise a process-probe output directory (raw.jsonl + payments-*.jsonl)
into Markdown tables. Reads only local files written by process_probe.py.

    python tools/heal/summarize.py research/heal/process/all-pairs > summary.md
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path


def pct(v, p):
    if not v:
        return None
    v = sorted(v)
    return round(v[min(len(v) - 1, max(0, int(round(p / 100 * len(v) + 0.5)) - 1))], 2)


def f(x):
    return "–" if x is None else (f"{x:,.2f}".replace(",", " ") if isinstance(x, float) else f"{x:,}".replace(",", " "))


def load(d: Path):
    rows = [json.loads(l) for l in (d / "raw.jsonl").read_text().splitlines() if l.startswith("{")]
    pays = {}
    for p in sorted(d.glob("payments-*.jsonl")):
        pays[p.stem.split("-", 1)[1]] = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    return rows, pays


def main(d: Path):
    rows, pays = load(d)
    meta = next((r["meta"] for r in rows if "meta" in r), {})
    summary = next((r for r in rows if "summary" in r), None)
    out = []
    out.append(f"Commit `{meta.get('commit')}` · Version {meta.get('version')} · Profil {meta.get('profile')}  ")
    out.append(f"Topologie: {meta.get('topology')}  ")
    out.append(f"Art: {meta.get('kind')}  ")
    hw = meta.get("hardware", {})
    out.append(f"Hardware: {hw.get('cpus')} CPUs, {hw.get('machine')}, {hw.get('system')}, Python {hw.get('python')}  ")
    if summary:
        out.append(f"Ergebnis: **{summary['passed']} von {summary['total']} Paaren PASS**")
    out.append("")

    # per pair
    res = {}
    for r in rows:
        if "pair" in r and r.get("result") in ("PASS", "FAIL") and "case" not in r:
            res["%d-%d" % tuple(r["pair"])] = r
    c1 = {"%d-%d" % tuple(r["pair"]): r for r in rows if r.get("case") == 1 and r.get("result") == "returned"}
    c2 = {"%d-%d" % tuple(r["pair"]): r for r in rows if r.get("case") == 2 and r.get("result") == "restored"}
    c5 = {"%d-%d" % tuple(r["pair"]): r for r in rows if r.get("case") == 5 and "signers" in r}
    c7 = {"%d-%d" % tuple(r["pair"]): r for r in rows if r.get("case") == 7 and "repairs" in r}
    out.append("| Paar | Ergebnis | F1 Neustart→Gate offen s | F2 Holen s (max) | F2 Staging s (max) | F2 Neustart→Gate s | "
               "F2 →volle Redundanz s | F2 →Ledgerübereinstimmung s | F2 geholt MB je Knoten | F5 Signaturen | "
               "F7 Reparaturen | WAN gesamt GB |")
    out.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for k in sorted(res):
        r = res[k]
        a, b = c1.get(k, {}), c2.get(k, {})
        fe = b.get("fetch", {})
        fs = max((v.get("fetch_s") or 0 for v in fe.values()), default=None) if fe else None
        st = max((v.get("staged_s") or 0 for v in fe.values()), default=None) if fe else None
        mb = max((v.get("fetched_bytes") or 0 for v in fe.values()), default=0) / 1e6 if fe else None
        rep = c7.get(k, {}).get("repairs", {})
        meth = defaultdict(int)
        for v in rep.values():
            m = (v.get("last_repair") or {}).get("method")
            if m:
                meth[m] += 1
        f7 = ", ".join(f"{m} ×{n}" for m, n in sorted(meth.items())) or "–"
        if k in c7 and c7[k].get("result") != "repaired":
            f7 += f" ({c7[k]['result']})"
        out.append(f"| {k} | {r['result']}{(' ' + r.get('reason', '')[:80]) if r['result'] == 'FAIL' else ''} | "
                   f"{f(a.get('restart_to_open_s'))} | {f(fs)} | {f(st)} | {f(b.get('restart_to_open_s'))} | "
                   f"{f(b.get('restart_to_redundant_s'))} | {f(b.get('restart_to_ledger_agreement_s'))} | {f(mb)} | "
                   f"{f(c5.get(k, {}).get('signers'))} | {f7} | "
                   f"{f(round(r.get('total_wan_bytes', 0) / 1e9, 2)) if r.get('total_wan_bytes') else '–'} |")
    out.append("")

    # payments per phase across all pairs
    by = defaultdict(list)
    errs = defaultdict(lambda: defaultdict(int))
    for k, ps in pays.items():
        for p in ps:
            if p.get("cancelled"):
                continue
            by[(p.get("case"), p.get("phase"))].append((k, p))
            if p.get("latency") is None:
                e = (p.get("error") or "not finalised within 120 s")[-90:].replace("`", "")
                errs[(p.get("case"), p.get("phase"))][e] += 1
    out.append("| Fall | Phase | Zahlungen | ok | Fehlerquote | p50 s | p95 s | p99 s | max. Lücke s |")
    out.append("|---|---|---|---|---|---|---|---|---|")
    for key in sorted(by, key=lambda x: (x[0] or 0, x[1] or "")):
        items = by[key]
        lat = [p["latency"] for _, p in items if p.get("latency") is not None]
        gaps = []
        per = defaultdict(list)
        for k, p in items:
            if "final" in p:
                per[k].append(p["final"])
        for v in per.values():
            v.sort()
            gaps += [b - a for a, b in zip(v, v[1:])]
        out.append(f"| {key[0]} | {key[1]} | {len(items)} | {len(lat)} | {f(round(1 - len(lat) / len(items), 3))} | "
                   f"{f(pct(lat, 50))} | {f(pct(lat, 95))} | {f(pct(lat, 99))} | {f(round(max(gaps), 2) if gaps else None)} |")
    out.append("")
    if errs:
        out.append("Fehlerursachen (Zählung über alle Paare):")
        out.append("")
        for key in sorted(errs, key=lambda x: (x[0] or 0, x[1] or "")):
            for e, n in sorted(errs[key].items(), key=lambda x: -x[1]):
                out.append(f"- Fall {key[0]}, {key[1]}: {n}× `{e}`")
        out.append("")

    # agreement
    ags = [r["agreement"] for r in rows if "agreement" in r and "case" not in r]
    if ags:
        out.append(f"Ledgerübereinstimmung am Ende: {sum(1 for a in ags if a['values'] == 1 and a['conserved'])} von "
                   f"{len(ags)} Paaren mit genau einem Zustandswert über alle {ags[0]['nodes']} Knoten und erhaltener Geldmenge.")
    print("\n".join(out))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
