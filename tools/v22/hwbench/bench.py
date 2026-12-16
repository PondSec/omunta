"""Omunta v0.22 hardware benchmark. See README.md in this directory."""
import argparse
import hashlib
import json
import os
import platform
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen


def sh(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def machine_kind():
    """Conservative: anything that looks virtual counts as virtual."""
    evidence = []
    virt = sh(["systemd-detect-virt"])
    if virt and virt != "none":
        evidence.append("systemd-detect-virt=" + virt)
    if os.path.exists("/.dockerenv") or os.path.exists("/run/.containerenv"):
        evidence.append("container marker file")
    try:
        cg = open("/proc/1/cgroup").read()
        if any(x in cg for x in ("docker", "kubepods", "containerd", "lxc")):
            evidence.append("container cgroup")
    except OSError:
        pass
    try:
        cpu = open("/proc/cpuinfo").read().lower()
        if "qemu" in cpu or "hypervisor" in cpu:
            evidence.append("cpuinfo hypervisor/qemu flag")
    except OSError:
        cpu = ""
    if any("qemu" in e for e in evidence) and platform.machine() not in ("x86_64", "aarch64"):
        return "emulated", evidence
    if any("container" in e for e in evidence) or virt in ("docker", "podman", "lxc", "systemd-nspawn", "wsl"):
        return "container", evidence
    if evidence:
        return "virtual-machine", evidence
    return "physical", evidence


def system():
    info = {"platform": platform.platform(), "machine": platform.machine(), "python": sys.version.split()[0],
            "cpus": os.cpu_count(), "hostname_hash": hashlib.sha3_256(platform.node().encode()).hexdigest()[:12]}
    try:
        for line in open("/proc/cpuinfo"):
            if line.lower().startswith(("model name", "hardware", "model\t")):
                info.setdefault("cpu_model", line.split(":", 1)[1].strip())
        for line in open("/proc/meminfo"):
            if line.startswith("MemTotal"):
                info["ram_bytes"] = int(line.split()[1]) * 1024
        info["cpu_quota"] = open("/sys/fs/cgroup/cpu.max").read().strip() if os.path.exists("/sys/fs/cgroup/cpu.max") else None
    except OSError:
        pass
    st = os.statvfs(tempfile.gettempdir())
    info["tmp_free_bytes"] = st.f_bavail * st.f_frsize
    return info


def source_identity():
    import omunta
    root = os.path.dirname(omunta.__file__)
    h = hashlib.sha3_256()
    for d, _, files in sorted(os.walk(root)):
        for f in sorted(files):
            if f.endswith(".py"):
                p = os.path.join(d, f)
                h.update(os.path.relpath(p, root).encode() + b"\0" + open(p, "rb").read())
    return {"version": omunta.__version__, "path": root, "source_sha3": h.hexdigest()}


def crypto(seconds):
    from omunta.core import pq
    seed = pq.new_seed()
    key = pq.public_key(seed)
    msg = ["bench", 1]
    out = {"provider": pq.info()}
    for name, fn in (("sign", lambda: pq.sign(seed, msg)), ("verify", None)):
        sig = pq.sign(seed, msg)
        f = fn or (lambda: pq.verify(key, msg, sig))
        n, t0 = 0, time.perf_counter()
        while time.perf_counter() - t0 < seconds:
            f()
            n += 1
        out[f"mldsa65_{name}_per_s"] = round(n / (time.perf_counter() - t0), 1)
    data = os.urandom(1 << 20)
    n, t0 = 0, time.perf_counter()
    while time.perf_counter() - t0 < seconds:
        hashlib.sha3_256(data).digest()
        n += 1
    out["sha3_mib_per_s"] = round(n / (time.perf_counter() - t0), 1)
    return out


def sqlite_commit(directory, count):
    db = sqlite3.connect(os.path.join(directory, "bench.sqlite3"), isolation_level=None)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("CREATE TABLE t(k INTEGER PRIMARY KEY, v BLOB)")
    lat = []
    for i in range(count):
        t0 = time.perf_counter()
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT INTO t VALUES(?,?)", (i, os.urandom(3400)))
        db.execute("COMMIT")
        lat.append(time.perf_counter() - t0)
    db.close()
    lat.sort()
    return {"durable_commits": count, "p50_ms": round(lat[len(lat) // 2] * 1e3, 3),
            "p95_ms": round(lat[int(len(lat) * 0.95)] * 1e3, 3), "max_ms": round(lat[-1] * 1e3, 3)}


def codec(seconds):
    from omunta import storage
    from omunta.core import pq
    from omunta.core.codec import encode
    seed = pq.new_seed()
    rec = {"qc": {"sigs": [[f"g{i}", pq.sign(seed, ["x", i])] for i in range(16)]}, "body": {"step": 1}}
    raw = encode(rec)
    n, t0 = 0, time.perf_counter()
    while time.perf_counter() - t0 < seconds:
        storage.unpack(storage.pack(raw))
        n += 1
    return {"record_bytes": len(raw), "packed_bytes": len(storage.pack(raw)),
            "roundtrips_per_s": round(n / (time.perf_counter() - t0), 1)}


def proc_stats(pid):
    out = {}
    try:
        for line in open(f"/proc/{pid}/status"):
            if line.startswith(("VmRSS", "VmHWM")):
                out[line.split(":")[0]] = int(line.split()[1]) * 1024
        f = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()
        out["cpu_s"] = (int(f[11]) + int(f[12])) / os.sysconf("SC_CLK_TCK")
        io = dict(x.split(": ") for x in open(f"/proc/{pid}/io").read().splitlines())
        out["write_bytes"] = int(io["write_bytes"])
    except (OSError, KeyError, ValueError, IndexError):
        pass
    return out


def du(path):
    total = 0
    for d, _, files in os.walk(path):
        for f in files:
            try:
                total += os.stat(os.path.join(d, f)).st_blocks * 512
            except OSError:
                pass
    return total


def network(directory, minutes, round_seconds, base):
    state = json.loads(subprocess.check_output([
        sys.executable, "-m", "omunta.cli", "devnet", "init", "--dir", directory, "--sizes", "4", "--full-nodes", "2",
        "--profile", "v21-custody", "--round-seconds", str(round_seconds), "--full-task-limit", "1", "--delay", "6",
        "--p2p-base", str(base), "--api-base", str(base + 100)]))
    nodes = state["nodes"]
    late = nodes[-1]
    procs = {}

    def start(n):
        procs[n] = subprocess.Popen([sys.executable, "-m", "omunta.node.daemon", "-c",
                                     os.path.join(directory, n, "node.toml")],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def status(i):
        try:
            with urlopen(f"http://127.0.0.1:{base + 100 + i}/v1/status", timeout=5) as f:
                return json.load(f)
        except (OSError, ValueError):
            return None
    for n in nodes[:-1]:
        start(n)
    t0 = time.monotonic()
    samples = []
    try:
        while time.monotonic() - t0 < minutes * 60:
            time.sleep(15)
            row = {"t": round(time.monotonic() - t0, 1)}
            for i, n in enumerate(nodes[:-1]):
                st = status(i)
                row[n] = dict(proc_stats(procs[n].pid), step=None if st is None else st["step"],
                              disk=du(os.path.join(directory, n)))
            samples.append(row)
        target = status(0)["step"]
        start(late)
        s0 = time.monotonic()
        synced = None
        while time.monotonic() - s0 < 600:
            st = status(len(nodes) - 1)
            if st and st["step"] >= target:
                synced = round(time.monotonic() - s0, 2)
                break
            time.sleep(0.5)
        late_stats = proc_stats(procs[late].pid)
    finally:
        for p in procs.values():
            p.terminate()
        for p in procs.values():
            try:
                p.wait(15)
            except subprocess.TimeoutExpired:
                p.kill()
    first, last = samples[0], samples[-1]
    roles = {"guardian": nodes[0], "full_node": nodes[4]}
    summary = {}
    for role, n in roles.items():
        dt = last["t"] - first["t"] or 1
        summary[role] = {"rss_end": last[n].get("VmRSS"), "rss_peak": last[n].get("VmHWM"),
                         "cpu_percent": round(100 * (last[n].get("cpu_s", 0) - first[n].get("cpu_s", 0)) / dt, 2),
                         "disk_bytes_per_hour": round((last[n]["disk"] - first[n]["disk"]) / dt * 3600),
                         "write_bytes_per_hour": round((last[n].get("write_bytes", 0) - first[n].get("write_bytes", 0))
                                                       / dt * 3600),
                         "steps": last[n]["step"]}
    return {"round_seconds": round_seconds, "minutes": minutes, "summary": summary,
            "fresh_full_node_sync": {"target_step": target, "seconds": synced, "process": late_stats},
            "samples": samples}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    ap.add_argument("--minutes", type=float, default=10)
    ap.add_argument("--round-seconds", type=int, default=15)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--kind", choices=("container", "virtual-machine", "emulated"),
                    help="declare a *more* conservative machine kind than detected")
    ap.add_argument("--base", type=int, default=29500)
    a = ap.parse_args()
    kind, evidence = machine_kind()
    if a.kind:
        kind = a.kind
    secs = 1 if a.quick else 3
    report = {"format": "omunta-hwbench-v1", "started_unix": time.time(), "measurement_kind": kind,
              "kind_evidence": evidence, "system": system(), "omunta": source_identity()}
    work = tempfile.mkdtemp(prefix="omunta-hwbench-")
    try:
        report["crypto"] = crypto(secs)
        report["sqlite"] = sqlite_commit(work, 100 if a.quick else 500)
        report["codec"] = codec(secs)
        report["network"] = network(os.path.join(work, "net"), 1.5 if a.quick else a.minutes, a.round_seconds, a.base)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    report["ended_unix"] = time.time()
    with open(a.output, "w") as f:
        json.dump(report, f, indent=1, sort_keys=True)
    print(json.dumps({"kind": kind, "crypto": report["crypto"], "sqlite": report["sqlite"],
                      "network": report["network"]["summary"], "sync": report["network"]["fresh_full_node_sync"]["seconds"]}))


if __name__ == "__main__":
    main()
