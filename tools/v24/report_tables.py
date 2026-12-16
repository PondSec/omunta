"""Markdown tables for docs/v24 from the measured JSON files (no numbers typed by hand).

    python tools/v24/report_tables.py probe research/v24/probe-v23-routing-b77a711.jsonl research/v24/probe-v24-routing-f457273.jsonl
    python tools/v24/report_tables.py native research/v24/native-matrix-v24.jsonl [research/v24/native-v23-64.jsonl]
    python tools/v24/report_tables.py storage research/v24/native-matrix-v24.jsonl
"""
import json
import statistics
import sys

MB = 1e6
STEPS_PER_YEAR = 365 * 24 * 3600 // 300


def rows(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def probe(old, new):
    a = {r["guardians"]: r for r in rows(old)}
    b = {r["guardians"]: r for r in rows(new)}
    print("| Guardians | v23 direkt MB/Schritt | v24 direkt MB/Schritt | Faktor | v23 Flood-Modell MB | v24 Gossip-Modell MB | v24 Empfang je Knoten MB | View-Wechsel v24 | Präfix gleich |")
    print("|---|---|---|---|---|---|---|---|---|")
    for n in sorted(set(a) | set(b)):
        x, y = a.get(n), b.get(n)
        xd = x["per_step"]["direct_bytes"] / MB if x else None
        yd = y["per_step"]["direct_bytes"] / MB if y else None
        f = lambda v, d=2: "–" if v is None else f"{v:,.{d}f}"
        print(f"| {n} | {f(xd)} | {f(yd)} | {f(xd / yd if xd and yd else None, 1)} | "
              f"{f(x['per_step']['flood_bytes_model'] / MB if x else None, 0)} | "
              f"{f(y['per_step'].get('gossip_bytes_model', 0) / MB if y else None, 1)} | "
              f"{f(y['per_step'].get('bytes_per_node_received_v24_gossip', 0) / MB if y else None)} | "
              f"{y['views'] if y else '–'} | {y['prefix_agreement'] if y else '–'} |")


def native(path, extra=None):
    data = rows(path) + (rows(extra) if extra else [])
    groups = {}
    for r in data:
        groups.setdefault((r["routing"], r["guardians"]), []).append(r["summary"])
    print("| Routing | Guardians | Läufe | nachhaltig | s/Schritt (Median) | Schritte nach Warm-up | CPU-Kerne gesamt | CPU je Guardian | RSS MiB je Prozess | Senden KiB/s je Guardian | Empfang KiB/s je Guardian | View-Wechsel | Forks |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for (routing, n), ss in sorted(groups.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        sps = [s["seconds_per_common_step"] for s in ss if s["seconds_per_common_step"]]
        med = lambda k: statistics.median(s[k] for s in ss)
        print(f"| {routing} | {n} | {len(ss)} | {sum(s['sustained'] for s in ss)}/{len(ss)} | "
              f"{statistics.median(sps) if sps else '–'} | {', '.join(str(s['common_steps_gained_after_warmup']) for s in ss)} | "
              f"{med('cpu_cores_used'):.2f} | {med('cpu_per_guardian_cores'):.3f} | {med('rss_mib_per_process_mean'):.1f} | "
              f"{med('send_kib_s_per_guardian'):.1f} | {med('recv_kib_s_per_guardian'):.1f} | "
              f"{', '.join(str(s['view_changes_total']) for s in ss)} | {max(s['forks_seen'] for s in ss)} |")


def storage(path):
    print("| Guardians | Bytes/Schritt Guardian | Bytes/Schritt Full Node | 1 Jahr | 5 Jahre | 10 Jahre | 20 Jahre (Guardian, GiB, 300 s, leeres Netz) |")
    print("|---|---|---|---|---|---|---|")
    groups = {}
    for r in rows(path):
        st = r.get("storage") or {}
        if st.get("guardian_bytes_per_step"):
            groups.setdefault(r["guardians"], []).append(st)
    for n, ss in sorted(groups.items()):
        g = statistics.median(s["guardian_bytes_per_step"] for s in ss)
        fn = statistics.median(s.get("full_node_bytes_per_step", 0) for s in ss)
        years = [g * STEPS_PER_YEAR * y / 2**30 for y in (1, 5, 10, 20)]
        print(f"| {n} | {g:,.0f} | {fn:,.0f} | " + " | ".join(f"{v:,.1f}" for v in years) + " |")


if __name__ == "__main__":
    kind, *args = sys.argv[1:]
    {"probe": probe, "native": native, "storage": storage}[kind](*args)
