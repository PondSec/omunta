"""Byte accounting: full replication vs 5+2 full rebuild vs partial-block (MSR) repair.

Same failure budget for all three: every reachable double quorum of the
7x4 geometry must be able to read the checkpoint with b unreliable
holders per region (Omunta-Heal §2), i.e. c = 2 + b holders per region.
Same hardware: the numbers are bytes, not seconds. Analytic, derived from
the code paths in src/omunta/heal (padding, helper halves, chunk digests);
``--measured`` merges values from a process-probe raw.jsonl. Nothing here
is a speed claim.

    python tools/heal/compare.py [--measured research/heal/process/.../raw.jsonl]
"""
import argparse
import json
import math

REGIONS, SEATS = 7, 4


def row(L: int, b: int, tail: int, audits: int, sample: int = 4096) -> dict:
    c = 2 + b
    w = math.ceil(L / 640)
    frag = 128 * w
    padded = 640 * w
    holders = REGIONS * c
    full = {
        "stored": holders * L,
        "distribute": holders * L,
        "restore_fetch": L,                     # one intact copy suffices
        "single_repair": L,                     # copy the whole snapshot again
        "local_audit_read": audits * holders * L,
        "remote_audit": audits * holders * sample,
        "catch_up": tail,
    }
    rs = {
        "stored": holders * frag,
        "distribute": holders * frag,
        "restore_fetch": 5 * frag,              # five distinct regions
        "single_repair": 5 * frag,              # rebuild from five full fragments
        "local_audit_read": audits * holders * frag,
        "remote_audit": audits * holders * sample,
        "catch_up": tail,
    }
    msr = dict(rs, single_repair=6 * 64 * w)    # six helper halves: 384w instead of 640w
    # Minimal full replication with the same guarantee: at most two regions lack a
    # local majority, so full copies with c holders in any three regions suffice.
    full_min = dict(full, stored=3 * c * L, distribute=3 * c * L, local_audit_read=audits * 3 * c * L,
                    remote_audit=audits * 3 * c * sample)
    return {"snapshot_bytes": L, "padded": padded, "w": w, "budget_b": b, "copies_per_region": c,
            "full_replication": full, "full_replication_min_3_regions": full_min, "rs_5_2_full_rebuild": rs, "msr_partial_block": msr,
            "msr_vs_rs_single_repair_saving": round(1 - msr["single_repair"] / rs["single_repair"], 4),
            "coded_vs_full_storage": round(rs["stored"] / full["stored"], 4),
            "coded_vs_min_full_storage": round(rs["stored"] / full_min["stored"], 4)}


def measured(path):
    out = []
    for line in open(path):
        d = json.loads(line)
        if d.get("case") == 2 and d.get("result") == "restored":
            for n, f in (d.get("fetch") or {}).items():
                out.append({"pair": d["pair"], "node": n, "fetched_bytes": f.get("fetched_bytes"),
                            "fetch_s": f.get("fetch_s"), "staged_s": f.get("staged_s")})
        if d.get("case") == 2 and "heal_bytes" in d:
            out.append({"pair": d["pair"], "case2_heal_bytes": d["heal_bytes"], "wan_bytes": d.get("wan_bytes")})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--measured")
    ap.add_argument("--tail", type=int, default=0, help="bytes of certified records after the checkpoint")
    ap.add_argument("--audits", type=int, default=10)
    a = ap.parse_args()
    sizes = [65_536, 1_198_720, 1_846_400, 4_194_304, 64 * 1024 * 1024]
    rows = [row(L, b, a.tail, a.audits) for L in sizes for b in (0, 1, 2)]
    print(json.dumps({"kind": "analytic", "rows": rows}, indent=1))
    print("\n| Snapshot | b | stored full 7 reg. | stored full 3 reg. | stored 5+2 | restore full | restore 5+2 "
          "| repair full | repair 5+2 | repair MSR |")
    print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in rows:
        f, f3, s, m = r["full_replication"], r["full_replication_min_3_regions"], r["rs_5_2_full_rebuild"], \
            r["msr_partial_block"]
        print(f"| {r['snapshot_bytes']:,} | {r['budget_b']} | {f['stored']:,} | {f3['stored']:,} | {s['stored']:,} | "
              f"{f['restore_fetch']:,} | {s['restore_fetch']:,} | {f['single_repair']:,} | {s['single_repair']:,} | "
              f"{m['single_repair']:,} |")
    if a.measured:
        print(json.dumps({"kind": "measured-local-processes", "rows": measured(a.measured)}, indent=1))


if __name__ == "__main__":
    main()
