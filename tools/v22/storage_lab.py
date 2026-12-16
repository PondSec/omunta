"""Measure real disk usage of an isolated loopback network (v0.22).

Starts fresh processes with their own throw-away keys, data directories and
ports, samples every node's files and kernel write counters, stops the
network, and then compares the *same* closed history in compact and in
canonical (legacy) row form on isolated copies. Nothing outside the new
temporary directory is touched.

    python tools/v22/storage_lab.py --guardians 4 --full 28 --round-seconds 15 \
        --minutes 20 --output research/v22/storage-15s.json

Laboratory deviation: all processes share 127.0.0.1, so the public per-IP
inbound limit (8) would lock most Full Nodes out of the guardians. The lab
raises max_per_ip in its own node.toml files only; the default stays 8.
"""
import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "migrate_storage.py")


def alloc(path):
    try:
        st = os.stat(path)
        return st.st_blocks * 512, st.st_size
    except FileNotFoundError:
        return 0, 0


def node_files(d):
    out = {}
    for name in ("ledger.sqlite3", "ledger.sqlite3-wal", "ledger.sqlite3-shm", "signer.sqlite3",
                 "signer.sqlite3-wal", "payout.sqlite3", "payout.sqlite3-wal"):
        a, s = alloc(os.path.join(d, name))
        if s:
            out[name] = {"allocated": a, "logical": s}
    total_a = total_s = 0
    for root, _, files in os.walk(d):
        for f in files:
            a, s = alloc(os.path.join(root, f))
            total_a += a
            total_s += s
    out["total"] = {"allocated": total_a, "logical": total_s}
    return out


def io_bytes(pid):
    try:
        with open(f"/proc/{pid}/io") as f:
            d = dict(line.split(": ") for line in f.read().splitlines())
        return int(d["write_bytes"]), int(d["rchar"])
    except (OSError, KeyError, ValueError):
        return None, None


def rss(pid):
    try:
        with open(f"/proc/{pid}/status") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) * 1024
    except OSError:
        return None


def status(port):
    try:
        with urlopen(f"http://127.0.0.1:{port}/v1/status", timeout=4) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def table_stats(path):
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        rows = db.execute("SELECT name, SUM(pgsize), SUM(unused), COUNT(*) FROM dbstat GROUP BY name").fetchall()
        free = db.execute("PRAGMA freelist_count").fetchone()[0] * db.execute("PRAGMA page_size").fetchone()[0]
    finally:
        db.close()
    return {"tables": {n: {"bytes": b, "unused": u, "pages": p} for n, b, u, p in rows}, "free_page_bytes": free}


def compare(path, scratch):
    """Same closed history: compact copy vs canonical copy, both checkpointed and vacuumed."""
    out = {}
    for mode in ("compact", "legacy"):
        copy = os.path.join(scratch, f"{mode}.sqlite3")
        src = sqlite3.connect(path)
        dst = sqlite3.connect(copy)
        src.backup(dst)                     # consistent snapshot of a closed database
        src.close()
        dst.execute("PRAGMA journal_mode=DELETE")
        dst.close()
        env = dict(os.environ, OMUNTA_STORAGE="legacy" if mode == "legacy" else "compact")
        r = subprocess.run([sys.executable, TOOLS, mode, copy, "--vacuum"], capture_output=True, text=True, env=env)
        info = json.loads(r.stdout)
        out[mode] = {"file_bytes": os.path.getsize(copy), "unchanged": info["canonical_bytes_unchanged"],
                     "rows": {t: v["rows"] for t, v in info["after"].items()},
                     "stored": {t: v["stored_bytes"] for t, v in info["after"].items()},
                     "sha3": {t: v["canonical_sha3"] for t, v in info["after"].items()}}
        os.unlink(copy)
    out["identical_history"] = out["compact"]["sha3"] == out["legacy"]["sha3"]
    out["saved_bytes"] = out["legacy"]["file_bytes"] - out["compact"]["file_bytes"]
    out["saved_percent"] = round(100 * out["saved_bytes"] / out["legacy"]["file_bytes"], 2)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--guardians", type=int, default=4)
    ap.add_argument("--full", type=int, default=28)
    ap.add_argument("--round-seconds", type=int, default=15)
    ap.add_argument("--tasks", type=int, default=4)
    ap.add_argument("--profile", default="v21-custody")
    ap.add_argument("--minutes", type=float, default=20)
    ap.add_argument("--sample", type=int, default=60)
    ap.add_argument("--storage", choices=("compact", "legacy"), default="compact")
    ap.add_argument("--base", type=int, default=23600)
    ap.add_argument("--output", required=True)
    a = ap.parse_args()
    root = tempfile.mkdtemp(prefix="omunta-v22-storage-")
    cmd = [sys.executable, "-m", "omunta.cli", "devnet", "init", "--dir", root, "--sizes", str(a.guardians),
           "--full-nodes", str(a.full), "--profile", a.profile, "--round-seconds", str(a.round_seconds),
           "--delay", "8", "--p2p-base", str(a.base), "--api-base", str(a.base + 200)]
    if a.profile in ("v21-custody", "v20-weighted-experiment"):
        cmd += ["--full-task-limit", str(a.tasks)]
    state = json.loads(subprocess.check_output(cmd))
    nodes = state["nodes"]
    for n in nodes:
        p = os.path.join(root, n, "node.toml")
        text = open(p).read().replace("allow_private = true", "allow_private = true\nmax_per_ip = 64")
        open(p, "w").write(text)
    env = dict(os.environ, OMUNTA_STORAGE=a.storage)
    procs = {n: subprocess.Popen([sys.executable, "-m", "omunta.node.daemon", "-c", os.path.join(root, n, "node.toml")],
                                 stdout=subprocess.DEVNULL, stderr=open(os.path.join(root, n + ".log"), "w"), env=env)
             for n in nodes}
    result = {"started_unix": time.time(), "guardians": a.guardians, "full_nodes": a.full, "profile": a.profile,
              "round_seconds": a.round_seconds, "tasks": a.tasks, "storage_mode": a.storage,
              "host": {"cpus": os.cpu_count()}, "samples": []}
    t0 = time.monotonic()
    try:
        while time.monotonic() - t0 < a.minutes * 60:
            time.sleep(a.sample)
            row = {"t": round(time.monotonic() - t0, 1), "nodes": {}}
            for i, n in enumerate(nodes):
                st = status(a.base + 200 + i)
                wb, _ = io_bytes(procs[n].pid)
                row["nodes"][n] = {"step": None if st is None else st["step"],
                                   "peers": None if st is None else st.get("peers"),
                                   "files": node_files(os.path.join(root, n)), "write_bytes": wb,
                                   "rss": rss(procs[n].pid), "alive": procs[n].poll() is None}
            result["samples"].append(row)
            steps = [v["step"] for v in row["nodes"].values() if v["step"] is not None]
            print(json.dumps({"t": row["t"], "min_step": min(steps, default=None), "max_step": max(steps, default=None),
                              "total_alloc": sum(v["files"]["total"]["allocated"] for v in row["nodes"].values())}),
                  flush=True)
    finally:
        for p in procs.values():
            p.terminate()
        for p in procs.values():
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                p.kill()
    result["ended_unix"] = time.time()
    result["closed"] = {}
    scratch = tempfile.mkdtemp(prefix="omunta-v22-cmp-")
    for n in nodes:
        path = os.path.join(root, n, "ledger.sqlite3")
        entry = {"files": node_files(os.path.join(root, n)), "dbstat": table_stats(path)}
        if n in (nodes[0], nodes[a.guardians]) or n == nodes[-1]:
            entry["same_history"] = compare(path, scratch)
        result["closed"][n] = entry
    shutil.rmtree(scratch)
    os.makedirs(os.path.dirname(os.path.abspath(a.output)), exist_ok=True)
    with open(a.output, "w") as f:
        json.dump(result, f, indent=1, sort_keys=True)
    shutil.rmtree(root)     # throw-away keys and data
    print(json.dumps({"output": a.output, "compare": {n: v.get("same_history") and
                      {k: v["same_history"][k] for k in ("saved_bytes", "saved_percent", "identical_history")}
                      for n, v in result["closed"].items() if "same_history" in v}}))


if __name__ == "__main__":
    main()
