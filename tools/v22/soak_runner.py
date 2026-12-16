#!/usr/bin/env python3
"""Resumable long-run observer for a private lab (v0.22). Observes only; never starts, stops or edits nodes.

    python tools/v22/soak_runner.py run    --state soak/ --api http://127.0.0.1:8745 [--api ...] \
            --data /var/lib/docker/volumes --min-free-gib 8 --days 7
    python tools/v22/soak_runner.py report --state soak/

* Resumable: the run id, start time and planned end are kept in soak/state.json. Restarting the
  command continues the same run; every pause is recorded as a gap.
* Health per sample: certified step and head of every API, agreement at equal steps, halts,
  local conservation, peers, storage forecast of the node and free space of the data medium.
* Capacity limit: the runner stops observing (exit code 3) and writes a final record when free space
  falls below --min-free-gib. It never deletes data.
* Rotating logs: soak/samples-NNNN.jsonl, each at most --rotate-mib, at most --keep files.
* Report: version(s), start, end, actual duration, gaps, node restarts (changed process start time), halts,
  forks at equal steps, conservation failures and growth per hour. Samples of different software
  versions are reported separately and never added up.
"""
import argparse
import glob
import json
import os
import shutil
import sys
import time
import urllib.request

GIB = 1024 ** 3


def get(url, timeout=8):
    with urllib.request.urlopen(url, timeout=timeout) as f:
        return json.load(f)


def load_state(d):
    p = os.path.join(d, "state.json")
    return json.load(open(p)) if os.path.exists(p) else None


def save_state(d, st):
    p = os.path.join(d, "state.json")
    with open(p + ".tmp", "w") as f:
        json.dump(st, f, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(p + ".tmp", p)


class Log:
    def __init__(self, d, rotate_bytes, keep):
        self.d, self.rotate, self.keep = d, rotate_bytes, keep
        files = sorted(glob.glob(os.path.join(d, "samples-*.jsonl")))
        self.n = int(files[-1][-10:-6]) if files else 0
        self.path = os.path.join(d, f"samples-{self.n:04d}.jsonl")

    def write(self, rec):
        if os.path.exists(self.path) and os.path.getsize(self.path) >= self.rotate:
            self.n += 1
            self.path = os.path.join(self.d, f"samples-{self.n:04d}.jsonl")
            files = sorted(glob.glob(os.path.join(self.d, "samples-*.jsonl")))
            for old in files[:-(self.keep - 1)] if self.keep > 1 else files:
                os.remove(old)
        with open(self.path, "a") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")


def sample(apis, data):
    rec = {"unix": time.time(), "nodes": {}}
    for api in apis:
        try:
            s = get(api + "/v1/status")
            rec["nodes"][api] = {k: s.get(k) for k in ("step", "head", "halted", "software", "started_unix",
                                                       "peers_connected")}
            rec["nodes"][api]["conserved"] = (s.get("supply") or {}).get("conserved")
        except (OSError, ValueError) as e:
            rec["nodes"][api] = {"error": type(e).__name__}
    if data:
        u = shutil.disk_usage(data)
        rec["disk"] = {"free": u.free, "total": u.total}
    return rec


def run(a):
    os.makedirs(a.state, exist_ok=True)
    st = load_state(a.state)
    now = time.time()
    if st is None:
        st = {"run": f"soak-{int(now)}", "start": now, "planned_end": now + a.days * 86400, "apis": a.api,
              "gaps": [], "last": None, "finished": None}
    elif st.get("finished"):
        print("run already finished; use a new --state directory for a new run", file=sys.stderr)
        return 2
    if st["last"] and now - st["last"] > 3 * a.interval:
        st["gaps"].append([st["last"], now])
    save_state(a.state, st)
    log = Log(a.state, a.rotate_mib * 1024 * 1024, a.keep)
    while time.time() < st["planned_end"]:
        rec = sample(st["apis"], a.data)
        log.write(rec)
        st["last"] = rec["unix"]
        save_state(a.state, st)
        if a.data and rec["disk"]["free"] < a.min_free_gib * GIB:
            st["finished"] = {"unix": time.time(), "reason": "capacity limit reached"}
            save_state(a.state, st)
            print("capacity limit reached; observation stopped, nothing deleted", file=sys.stderr)
            return 3
        time.sleep(a.interval)
    st["finished"] = {"unix": time.time(), "reason": "planned end"}
    save_state(a.state, st)
    return 0


def report(a):
    st = load_state(a.state)
    rows = []
    for p in sorted(glob.glob(os.path.join(a.state, "samples-*.jsonl"))):
        rows += [json.loads(x) for x in open(p) if x.strip()]
    if not rows:
        print(json.dumps({"run": st and st["run"], "samples": 0}))
        return 0
    by_version = {}
    for r in rows:
        vs = {n.get("software") for n in r["nodes"].values() if "software" in n}
        by_version.setdefault(",".join(sorted(v for v in vs if v)) or "unknown", []).append(r)
    out = {"run": st["run"], "start": st["start"], "end": rows[-1]["unix"], "planned_end": st["planned_end"],
           "finished": st.get("finished"), "gaps": st["gaps"],
           "gap_seconds": round(sum(b - x for x, b in st["gaps"]), 1), "versions": {}}
    for v, rs in by_version.items():
        restarts, forks, halts, nonconserved, errors = 0, 0, 0, 0, 0
        last_up = {}
        for r in rs:
            heads = {}
            for api, n in r["nodes"].items():
                if "error" in n:
                    errors += 1
                    continue
                if api in last_up and n.get("started_unix") != last_up[api]:
                    restarts += 1
                last_up[api] = n.get("started_unix")
                heads.setdefault(n["step"], set()).add(n["head"])
                halts += bool(n.get("halted"))
                nonconserved += n.get("conserved") is False
            forks += sum(len(h) > 1 for h in heads.values())
        first, last = rs[0], rs[-1]
        hours = (last["unix"] - first["unix"]) / 3600 or 1
        disk = None
        if "disk" in first and "disk" in last:
            disk = {"used_growth_bytes_per_hour": round((first["disk"]["free"] - last["disk"]["free"]) / hours),
                    "free_end_gib": round(last["disk"]["free"] / GIB, 2)}
            rate = disk["used_growth_bytes_per_hour"]
            disk["hours_until_full"] = round(last["disk"]["free"] / rate, 1) if rate > 0 else None
        out["versions"][v] = {"samples": len(rs), "from": first["unix"], "to": last["unix"],
                              "duration_hours": round(hours, 2), "restarts": restarts,
                              "forks_at_equal_step": forks, "halt_samples": halts,
                              "conservation_failures": nonconserved, "unreachable_samples": errors, "disk": disk}
    print(json.dumps(out, indent=1))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--state", required=True)
    r.add_argument("--api", action="append", required=True)
    r.add_argument("--data", help="path on the data medium of the lab (for free space)")
    r.add_argument("--min-free-gib", type=float, default=8)
    r.add_argument("--days", type=float, default=7)
    r.add_argument("--interval", type=int, default=60)
    r.add_argument("--rotate-mib", type=int, default=16)
    r.add_argument("--keep", type=int, default=64)
    p = sub.add_parser("report")
    p.add_argument("--state", required=True)
    a = ap.parse_args()
    return run(a) if a.cmd == "run" else report(a)


if __name__ == "__main__":
    sys.exit(main())
