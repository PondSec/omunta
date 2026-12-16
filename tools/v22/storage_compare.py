"""Compare two storage-lab runs (same lab, same duration) and derive the VM forecast.

    python tools/v22/storage_compare.py research/v22/storage-15s-legacy.json research/v22/storage-15s-compact.json \
        --output research/v22/storage-15s-compare.json

Growth is the slope between the first sample at or after --from seconds and the last sample, so start-up
allocation does not inflate it. Allocated bytes = real disk blocks (st_blocks*512), write_bytes = kernel
I/O counter of the process (cumulative SSD write volume, including WAL and checkpoints)."""
import argparse
import json

GIB = 1024 ** 3


def rates(run, start):
    s = run["samples"]
    a = next(x for x in s if x["t"] >= start)
    b = s[-1]
    hours = (b["t"] - a["t"]) / 3600
    steps = b["nodes"]["r0-g0"]["step"] - a["nodes"]["r0-g0"]["step"]
    out = {}
    for kind, pick in (("guardian", lambda n: n.startswith("r")), ("full", lambda n: n.startswith("full"))):
        names = [n for n in b["nodes"] if pick(n)]
        grow = [(b["nodes"][n]["files"]["total"]["allocated"] - a["nodes"][n]["files"]["total"]["allocated"]) for n in names]
        writes = [(b["nodes"][n]["write_bytes"] - a["nodes"][n]["write_bytes"]) for n in names]
        end = [b["nodes"][n]["files"]["total"]["allocated"] for n in names]
        files = {}
        for n in names:
            for f, v in b["nodes"][n]["files"].items():
                if f != "total":
                    files.setdefault(f, []).append(v["allocated"])
        out[kind] = {"nodes": len(names), "alloc_bytes_per_hour": round(sum(grow) / len(grow) / hours),
                     "alloc_bytes_per_step": round(sum(grow) / len(grow) / steps),
                     "write_bytes_per_hour": round(sum(writes) / len(writes) / hours),
                     "end_alloc_bytes_mean": round(sum(end) / len(end)),
                     "end_files_mean": {f: round(sum(v) / len(v)) for f, v in files.items()},
                     "rss_mean": round(sum(b["nodes"][n]["rss"] for n in names) / len(names))}
    lab = sum(out[k]["alloc_bytes_per_hour"] * out[k]["nodes"] for k in out)
    return {"window_seconds": round(b["t"] - a["t"], 1), "steps": steps, "per_kind": out, "lab_alloc_bytes_per_hour": lab}


def forecast(bytes_per_hour, disk_gib=60, reserve_gib=12):
    usable = (disk_gib - reserve_gib) * GIB
    return {"usable_gib": disk_gib - reserve_gib, "hours": round(usable / bytes_per_hour, 1),
            "days": round(usable / bytes_per_hour / 24, 2)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--from", dest="start", type=float, default=300)
    ap.add_argument("--output", required=True)
    a = ap.parse_args()
    runs = {k: json.load(open(p)) for k, p in (("before", a.before), ("after", a.after))}
    res = {k: dict(mode=r["storage_mode"], round_seconds=r["round_seconds"], **rates(r, a.start)) for k, r in runs.items()}
    cmp = {}
    for kind in ("guardian", "full"):
        x, y = res["before"]["per_kind"][kind], res["after"]["per_kind"][kind]
        cmp[kind] = {m: {"before": x[m], "after": y[m], "saved_percent": round(100 * (1 - y[m] / x[m]), 2)}
                     for m in ("alloc_bytes_per_hour", "write_bytes_per_hour", "end_alloc_bytes_mean")}
    x, y = res["before"]["lab_alloc_bytes_per_hour"], res["after"]["lab_alloc_bytes_per_hour"]
    cmp["lab"] = {"before": x, "after": y, "saved_percent": round(100 * (1 - y / x), 2),
                  "vm_forecast_60gib_reserve_12gib": {"before": forecast(x), "after": forecast(y)}}
    res["comparison"] = cmp
    res["closed_same_history"] = {"note": "see 'closed' in the run files: same history copied and compacted both ways"}
    with open(a.output, "w") as f:
        json.dump(res, f, indent=1, sort_keys=True)
    print(json.dumps(cmp, indent=1))


if __name__ == "__main__":
    main()
