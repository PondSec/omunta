"""Why do 32 and 64 guardians fail? Instrumented loopback runs (v0.22).

One fresh network per run, strictly sequential. Every process is sampled
in parallel through /v1/metrics (P2P counters per message type, duplicate
floods, signature verifications and their CPU time, loop lag, registry write
time, process CPU) plus /v1/status for certified progress.

    python tools/v22/scale.py --sizes 4 7 10 16 25 32 --window 150 --output research/v22/scale.jsonl
    python tools/v22/scale.py --sizes 32 --ip shared ...   # v0.21 layout: one loopback IP for all

--ip shared   all processes use 127.0.0.1 (the v0.21 layout). The public per-IP
              inbound limit (8) then rejects most guardian-to-guardian links.
--ip distinct every process has its own 127.x.0.1 address (separate /16 groups)
              and binds outbound connections to it; limits stay at their defaults.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen


def patch(path, p2p):
    text = open(path).read()
    head, _, rest = text.partition("[p2p]\n")
    body, _, tail = rest.partition("\n[api]")
    lines = [ln for ln in body.splitlines() if ln.split("=")[0].strip() not in p2p]
    lines += [f"{k} = {v}" for k, v in p2p.items()]
    open(path, "w").write(head + "[p2p]\n" + "\n".join(lines) + "\n\n[api]" + tail)


def get(port, route, timeout=10):
    with urlopen(f"http://127.0.0.1:{port}/v1/{route}", timeout=timeout) as f:
        return json.load(f)


def run(n, *, base, window, tasks, ip, sparse, targeted=False):
    root = tempfile.mkdtemp(prefix=f"omunta-v22-scale-{n}-")
    profile = ["--profile", "v20-experiment"] if tasks == 0 else ["--profile", "v21-custody", "--full-task-limit", str(tasks)]
    full = max(1, tasks)
    state = json.loads(subprocess.check_output([
        sys.executable, "-m", "omunta.cli", "devnet", "init", "--dir", root, "--sizes", str(n), "--full-nodes", str(full),
        *profile, "--round-seconds", "15", "--delay", "10", "--p2p-base", str(base), "--api-base", str(base + 200)]))
    nodes = state["nodes"]
    for i, node in enumerate(nodes):
        conf = os.path.join(root, node, "node.toml")
        if ip == "distinct":
            addr = f"127.{10 + i // 200}.{i % 200}.1"
            patch(conf, {"listen_host": '"0.0.0.0"' if node.startswith("r") else f'"{addr}"',
                         "source_host": f'"{addr}"', "allow_loopback": "true"})
        if targeted:
            patch(conf, {"targeted_votes": "true"})
        if sparse and node.startswith("r"):
            targets = [f"127.0.0.1:{base + (i + j) % n}" for j in (1, 4, 11, 16) if j < n]
            patch(conf, {"connect_guardians": "false", "bootstrap": json.dumps(targets)})
    procs = [subprocess.Popen([sys.executable, "-m", "omunta.node.daemon", "-c", os.path.join(root, node, "node.toml")],
                              stdout=subprocess.DEVNULL, stderr=open(os.path.join(root, node + ".log"), "w"))
             for node in nodes]
    api = [base + 200 + i for i in range(len(nodes))]
    result = {"guardians": n, "full_nodes": full, "tasks": tasks, "ip": ip, "sparse": sparse, "window": window, "targeted_votes": targeted,
              "cpus": os.cpu_count(), "samples": []}
    t0 = time.monotonic()

    def sample(port):
        try:
            return get(port, "metrics"), get(port, "status")
        except (OSError, ValueError):
            return None, None
    try:
        first_common = None
        with ThreadPoolExecutor(max_workers=min(64, len(nodes))) as pool:
            while time.monotonic() - t0 < window:
                time.sleep(10)
                rows = list(pool.map(sample, api))
                t = round(time.monotonic() - t0, 1)
                steps = [s["step"] if s else None for _, s in rows]
                heads = {}
                for _, s in rows:
                    if s:
                        heads.setdefault(s["step"], set()).add(s["head"])
                answered = [x for x in steps if x is not None]
                common = min(answered) if len(answered) == len(nodes) else None
                if first_common is None and common is not None and common >= 2:
                    first_common = t
                result["samples"].append({"t": t, "steps": steps, "answered": len(answered),
                                          "forks": sum(len(v) > 1 for v in heads.values()),
                                          "metrics": [m for m, _ in rows]})
        result["first_common_step2_seconds"] = first_common
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
        result["early_exits"] = sum(p.returncode not in (0, -15) for p in procs)
        shutil.rmtree(root, ignore_errors=True)
    return summarize(result)


def summarize(r):
    last = r["samples"][-1]
    first = r["samples"][0]
    dt = last["t"] - first["t"] or 1
    ms = [m for m in last["metrics"] if m]
    m0 = {i: m for i, m in enumerate(first["metrics"]) if m}
    cpu = []
    for i, m in enumerate(last["metrics"]):
        if m and i in m0 and m["cpu_seconds"] is not None and m0[i]["cpu_seconds"] is not None:
            cpu.append((m["cpu_seconds"] - m0[i]["cpu_seconds"]) / dt)
    g = [m for m in ms if True][: r["guardians"]]

    def tot(key, sub):
        return sum(m["p2p"]["types"].get(key, {}).get(sub, 0) for m in g)
    types = sorted({k for m in g for k in m["p2p"]["types"]})
    r["summary"] = {
        "steps_min": min((s for s in last["steps"] if s is not None), default=None),
        "steps_max": max((s for s in last["steps"] if s is not None), default=None),
        "answered_last": last["answered"], "processes": len(last["steps"]),
        "forks_seen": max(s["forks"] for s in r["samples"]),
        "cpu_cores_used": round(sum(cpu), 2), "cpu_saturation": round(sum(cpu) / r["cpus"], 3),
        "cpu_max_process": round(max(cpu, default=0), 3),
        "verify_backend_per_guardian": round(sum(m["pq"]["verify_backend"] for m in g) / max(1, len(g))),
        "verify_seconds_per_guardian": round(sum(m["pq"]["verify_seconds"] for m in g) / max(1, len(g)), 2),
        "verify_calls_per_guardian": round(sum(m["pq"]["verify_calls"] for m in g) / max(1, len(g))),
        "loop_lag_max": round(max(m["loop"].get("max", 0) for m in g), 3),
        "tick_max": round(max(m["loop"].get("tick_max", 0) for m in g), 3),
        "connections_min": min(m["p2p"]["connections"] for m in g),
        "connections_mean": round(sum(m["p2p"]["connections"] for m in g) / len(g), 1),
        "handshake_fail": sum(m["p2p"]["stats"]["handshake_fail"] for m in g),
        "queue_max": max(m["p2p"]["queue_max"] for m in g),
        "dropped": sum(m["p2p"]["stats"]["dropped"] for m in g),
        "engine": {k: sum(m["engine"].get(k, 0) for m in g) for k in ("views", "decided", "rejected", "evidence")},
        "per_type": {k: {"rx": tot(k, "rx"), "dup": tot(k, "rx_dup"), "tx": tot(k, "tx"), "tx_drop": tot(k, "tx_drop")}
                     for k in types},
        "registry_write_max": round(max(m["store"].get("registry_write_max", 0) for m in g), 4),
    }
    r["samples"] = [{k: v for k, v in s.items() if k != "metrics"} for s in r["samples"]]
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", nargs="+", type=int, default=[4, 7, 10, 16, 25, 32])
    ap.add_argument("--window", type=int, default=150)
    ap.add_argument("--tasks", type=int, default=1)
    ap.add_argument("--ip", choices=("shared", "distinct"), default="distinct")
    ap.add_argument("--sparse", action="store_true")
    ap.add_argument("--targeted-votes", action="store_true")
    ap.add_argument("--base", type=int, default=31000)
    ap.add_argument("--output", required=True)
    a = ap.parse_args()
    for k, n in enumerate(a.sizes):
        r = run(n, base=a.base + 400 * k, window=a.window, tasks=a.tasks, ip=a.ip, sparse=a.sparse, targeted=a.targeted_votes)
        with open(a.output, "a") as f:
            f.write(json.dumps(r, sort_keys=True) + "\n")
        s = r["summary"]
        print(json.dumps({"n": n, "ip": a.ip, "tasks": a.tasks, "common2": r["first_common_step2_seconds"],
                          "steps": [s["steps_min"], s["steps_max"]], "answered": s["answered_last"],
                          "cpu_sat": s["cpu_saturation"], "conn_min": s["connections_min"],
                          "verify_s": s["verify_seconds_per_guardian"], "lag": s["loop_lag_max"],
                          "forks": s["forks_seen"]}), flush=True)


if __name__ == "__main__":
    main()
