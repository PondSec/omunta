"""Native multi-process scaling runs with sustained-progress criteria (v0.24).

One fresh devnet per run, strictly sequential, every process a separate
``omuntad`` with its own keys and SQLite files on loopback addresses in
distinct /16 groups. Every ``--sample`` seconds the runner reads, per process:

* ``/v1/status`` (certified step and head) and ``/v1/metrics`` (P2P bytes,
  per-type counters, duplicates, drops, loop lag, signature counters)
* ``/proc/<pid>/stat`` CPU seconds and ``/proc/<pid>/status`` VmRSS

A run counts as *sustained* only if the step common to **all** processes
advanced by at least ``--require-steps`` certified steps after warm-up, with
no fork observed. Reaching step 2 is not enough.

This runner measures the host it runs on. A container with a cgroup CPU
limit is not a Raspberry Pi or the i5-9500 lab.

    python tools/v24/scale_native.py --sizes 4 7 10 --repeats 3 --window 300 --output research/v24/native.jsonl
    python tools/v24/scale_native.py --sizes 64 --routing v23 --window 420 ...
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CLK = os.sysconf("SC_CLK_TCK")


def patch(path, p2p):
    text = open(path).read()
    head, _, rest = text.partition("[p2p]\n")
    body, _, tail = rest.partition("\n[api]")
    lines = [ln for ln in body.splitlines() if ln.split("=")[0].strip() not in p2p]
    lines += [f"{k} = {v}" for k, v in p2p.items()]
    open(path, "w").write(head + "[p2p]\n" + "\n".join(lines) + "\n\n[api]" + tail)


def get(port, route, timeout=8):
    with urlopen(f"http://127.0.0.1:{port}/v1/{route}", timeout=timeout) as f:
        return json.load(f)


def proc_sample(pid):
    try:
        with open(f"/proc/{pid}/stat") as f:
            fs = f.read().rsplit(")", 1)[1].split()
        cpu = (int(fs[11]) + int(fs[12])) / CLK
        rss = None
        with open(f"/proc/{pid}/status") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    rss = int(line.split()[1]) * 1024
        return cpu, rss
    except (OSError, ValueError, IndexError):
        return None, None


def run(n, *, base, window, sample, routing, profile, round_seconds, require_steps, warmup, full_nodes, env,
        stop_guardians=0, stop_at=0):
    root = tempfile.mkdtemp(prefix=f"omunta-v24-native-{n}-")
    prof = ["--profile", profile]
    if profile == "v21-custody":
        prof += ["--full-task-limit", "1"]
    state = json.loads(subprocess.check_output([
        sys.executable, "-m", "omunta.cli", "devnet", "init", "--dir", root, "--sizes", str(n),
        "--full-nodes", str(full_nodes), *prof, "--round-seconds", str(round_seconds), "--delay", "15",
        "--p2p-base", str(base), "--api-base", str(base + 400)], env=env))
    nodes = state["nodes"]
    for i, node in enumerate(nodes):
        conf = os.path.join(root, node, "node.toml")
        addr = f"127.{10 + i // 200}.{i % 200}.1"
        patch(conf, {"listen_host": '"0.0.0.0"' if node.startswith("r") else f'"{addr}"',
                     "source_host": f'"{addr}"', "allow_loopback": "true", "routing": f'"{routing}"',
                     "max_inbound": max(64, n + full_nodes + 8)})
    t_start = time.monotonic()
    procs = [subprocess.Popen([sys.executable, "-m", "omunta.node.daemon", "-c", os.path.join(root, node, "node.toml")],
                              stdout=subprocess.DEVNULL, stderr=open(os.path.join(root, node + ".log"), "w"), env=env)
             for node in nodes]
    api = [base + 400 + i for i in range(len(nodes))]
    out = {"kind": "measured-native", "guardians": n, "full_nodes": full_nodes, "routing": routing,
           "profile": profile, "round_seconds": round_seconds, "window": window, "cpus": os.cpu_count(),
           "require_steps": require_steps, "warmup": warmup, "samples": []}

    def one(i):
        try:
            return get(api[i], "status"), get(api[i], "metrics")
        except (OSError, ValueError):
            return None, None
    stopped = set()
    try:
        with ThreadPoolExecutor(max_workers=min(64, len(nodes))) as pool:
            while time.monotonic() - t_start < window:
                time.sleep(sample)
                t = round(time.monotonic() - t_start, 1)
                if stop_guardians and not stopped and t >= stop_at:
                    # failure scenario: the last k guardian processes stop for good
                    for i in range(n - stop_guardians, n):
                        procs[i].terminate()
                        stopped.add(i)
                    out["stopped"] = {"guardians": [nodes[i] for i in sorted(stopped)], "at": t}
                rows = list(pool.map(one, range(len(nodes))))
                ps = [proc_sample(p.pid) for p in procs]
                heads = {}
                for st, _ in rows:
                    if st:
                        heads.setdefault(st["step"], set()).add(st["head"])
                steps = [None if st is None else st["step"] for st, _ in rows]
                answered = [x for i, x in enumerate(steps) if x is not None and i not in stopped]
                out["samples"].append({
                    "t": t, "steps": steps, "answered": len(answered),
                    "common": min(answered) if len(answered) == len(nodes) - len(stopped) else None,
                    "min_answered": min(answered) if answered else None,
                    "max_answered": max(answered) if answered else None,
                    "forks": sum(len(v) > 1 for v in heads.values()),
                    "cpu": [c for c, _ in ps], "rss": [r for _, r in ps],
                    "net": [None if m is None else [m["p2p"].get("sent_bytes"), m["p2p"].get("received_bytes"),
                                                    m["p2p"]["stats"].get("dropped"), m["p2p"].get("throttled_seconds"),
                                                    m["p2p"]["stats"].get("partial_relays", 0), m["p2p"].get("connections")]
                            for _, m in rows],
                    "lag": [None if m is None else m["loop"].get("max") for _, m in rows],
                    "views": [None if m is None else m["engine"].get("views") for _, m in rows],
                    "verify_backend": [None if m is None else m["pq"].get("verify_backend") for _, m in rows],
                })
        out["storage"] = storage(root, nodes, out["samples"])
    finally:
        crashed = [nodes[i] for i, p in enumerate(procs) if p.poll() is not None and i not in stopped]
        out["exited_during_run"] = crashed
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(15)
            except subprocess.TimeoutExpired:
                p.kill()
        out["early_exits"] = sum(p.returncode not in (0, -15) for p in procs)
        logs = {}
        for node in crashed[:3] + nodes[:2]:
            try:
                with open(os.path.join(root, node + ".log")) as f:
                    logs[node] = f.read()[-4000:]
            except OSError:
                pass
        out["log_tail"] = logs
        shutil.rmtree(root, ignore_errors=True)
    return summarize(out)


def du(path):
    total = 0
    for dirpath, _, files in os.walk(path):
        for f in files:
            if f.endswith((".key", ".toml", ".json", ".sock", ".token")):
                continue
            try:
                total += os.lstat(os.path.join(dirpath, f)).st_blocks * 512
            except OSError:
                pass
    return total


def storage(root, nodes, samples):
    """Allocated bytes of the data directories at the end (measured)."""
    step = next((s["common"] for s in reversed(samples) if s["common"] is not None), None)
    guardian = next(n for n in nodes if n.startswith("r"))
    full = next((n for n in nodes if not n.startswith("r")), None)
    res = {"common_step": step, "guardian_bytes": du(os.path.join(root, guardian))}
    if full:
        res["full_node_bytes"] = du(os.path.join(root, full))
    if step:
        res["guardian_bytes_per_step"] = round(res["guardian_bytes"] / step)
        if full:
            res["full_node_bytes_per_step"] = round(res["full_node_bytes"] / step)
    return res


def summarize(r):
    ss = r["samples"]
    after = [s for s in ss if s["t"] >= r["warmup"]]
    commons = [s["common"] for s in after if s["common"] is not None]
    first = next((s for s in after if s["common"] is not None), None)
    last = next((s for s in reversed(after) if s["common"] is not None), None)
    gained = (last["common"] - first["common"]) if first and last else 0
    span = (last["t"] - first["t"]) if first and last else 0
    s0, s1 = (after[0] if after else ss[0]), ss[-1]
    dt = max(1e-9, s1["t"] - s0["t"])
    cpu = [(b - a) / dt for a, b in zip(s0["cpu"], s1["cpu"]) if a is not None and b is not None]
    rss = [x for x in s1["rss"] if x]
    sent = [(b[0] - a[0]) / dt for a, b in zip(s0["net"], s1["net"]) if a and b and a[0] is not None and b[0] is not None]
    recv = [(b[1] - a[1]) / dt for a, b in zip(s0["net"], s1["net"]) if a and b and a[1] is not None and b[1] is not None]
    g = r["guardians"]
    r["summary"] = {
        "sustained": bool(gained >= r["require_steps"] and max(s["forks"] for s in ss) == 0),
        "common_steps_gained_after_warmup": gained,
        "common_step_final": last["common"] if last else None,
        "seconds_per_common_step": round(span / gained, 2) if gained else None,
        "answered_final": s1["answered"], "processes": len(s1["steps"]),
        "spread_final": (s1["max_answered"] - s1["min_answered"]) if s1["answered"] else None,
        "forks_seen": max(s["forks"] for s in ss),
        "cpu_cores_used": round(sum(cpu), 2), "cpu_saturation": round(sum(cpu) / r["cpus"], 3),
        "cpu_per_guardian_cores": round(sum(cpu[:g]) / max(1, len(cpu[:g])), 4),
        "rss_mib_per_process_mean": round(sum(rss) / max(1, len(rss)) / 2**20, 1),
        "rss_mib_per_process_max": round(max(rss, default=0) / 2**20, 1),
        "send_kib_s_per_guardian": round(sum(sent[:g]) / max(1, len(sent[:g])) / 1024, 1),
        "recv_kib_s_per_guardian": round(sum(recv[:g]) / max(1, len(recv[:g])) / 1024, 1),
        "loop_lag_max": max((x for x in s1["lag"] if x is not None), default=None),
        "view_changes_total": sum(x for x in s1["views"] if x is not None),
        "dropped_total": sum(x[2] for x in s1["net"] if x and x[2] is not None),
        "partial_mesh_relays_total": sum(x[4] for x in s1["net"] if x and len(x) > 4 and x[4]),
        "connections_min_guardian": min((x[5] for x in s1["net"][:g] if x and len(x) > 5 and x[5] is not None),
                                        default=None),
        "exited_during_run": r.get("exited_during_run", []),
    }
    r["timeline"] = [[s["t"], s["common"], s["min_answered"], s["max_answered"], s["answered"]] for s in ss]
    del r["samples"]
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sizes", nargs="+", type=int, default=[4, 7, 10, 16, 25, 32, 64])
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--window", type=int, default=300)
    ap.add_argument("--warmup", type=int, default=60)
    ap.add_argument("--sample", type=int, default=10)
    ap.add_argument("--routing", choices=("v23", "v24"), default="v24")
    ap.add_argument("--profile", default="v21-custody")
    ap.add_argument("--round-seconds", type=int, default=15)
    ap.add_argument("--require-steps", type=int, default=10)
    ap.add_argument("--full-nodes", type=int, default=1)
    ap.add_argument("--base", type=int, default=21000)
    ap.add_argument("--stop-guardians", type=int, default=0, help="failure scenario: stop k guardians")
    ap.add_argument("--stop-at", type=int, default=0, help="seconds after start")
    ap.add_argument("--output", required=True)
    a = ap.parse_args()
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
    k = 0
    for n in a.sizes:
        for rep in range(a.repeats):
            r = run(n, base=a.base + 600 * (k % 8), window=a.window, sample=a.sample, routing=a.routing,
                    profile=a.profile, round_seconds=a.round_seconds, require_steps=a.require_steps,
                    warmup=a.warmup, full_nodes=a.full_nodes, env=env,
                    stop_guardians=a.stop_guardians, stop_at=a.stop_at)
            r["repeat"] = rep
            k += 1
            with open(a.output, "a") as f:
                f.write(json.dumps(r, sort_keys=True) + "\n")
            print(json.dumps({"n": n, "rep": rep, "routing": a.routing, **r["summary"]}), flush=True)
            time.sleep(3)


if __name__ == "__main__":
    main()
