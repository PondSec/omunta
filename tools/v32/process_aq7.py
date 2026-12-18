"""v0.32 multi-process probe for AQ7 (derived from tools/v28/process_q7.py):
7 x n guardian ``omuntad`` processes plus one Full Node, profile
``v32-adaptive-q7``. Phases: all up; stop an adversarial deficit pattern at
the guaranteed tolerance (h seats: progress expected); one more seat in the
same five regions (load h+1: safe halt expected); restart one seat (resume).
Records per-process CPU seconds and RSS from /proc.
Use ``--trials`` to repeat the halt and restart with the same keys and disks.
Each sample measures from process start until all live nodes have advanced
beyond the common halted step, polling at one-second intervals.

    PYTHONPATH=src python tools/v32/process_aq7.py --n 8 --round-seconds 30 --out research/v32/scaling/process-aq7-56.json

--- original v0.28 description ---
v0.28 multi-process probe: 28 guardian ``omuntad`` processes (7 x 4) plus
one Full Node, each with its own keys, SQLite data directory, loopback
address (127.<10+i>.0.1, separate network group) and TLS P2P. Disposable
keys only; nothing leaves loopback.

Phases (observed through every live node's /v1/status):

1. all up: certified steps advance;
2. stop 2+2+2 guardians (r0..r2 g0,g1): under v28-q7 steps keep advancing,
   under the dual floor (control, ``--profile v26-decentralized``) they stop;
3. additionally stop r3-g0 (2+2+2+1): v28-q7 keeps advancing;
4. additionally stop r4-g0 (2+2+2+1+1, 20 signers, score 7): no quorum,
   every live node must stop at one common head (safe wait);
5. restart r4-g0 with its intact data directory: progress resumes and all
   live nodes agree on every certified step.

This shows consensus progress of real processes under failures. It does not
run a guardian change (that is covered by tests/v28/test_q7_network.py on
the simulator) and is not a WAN test.

    PYTHONPATH=src python tools/v28/process_q7.py --profile v28-q7 --out research/v28/process-q7.json
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from urllib.request import urlopen

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "src"))

from omunta import devnet, keys as K  # noqa: E402
from omunta.core import params as P, pq  # noqa: E402
from omunta.core import genesis as G  # noqa: E402


def loopback_addresses(layout, full_nodes, base, p2p_listen_offset=0):
    first_full_port = max(95, len(layout))
    api_offset = max(100, first_full_port + len(full_nodes))
    last_port = base + max(p2p_listen_offset, api_offset) + first_full_port + len(full_nodes) - 1
    if base < 1 or last_port > 65535:
        raise ValueError("process probe ports outside the TCP port range")
    ips, ports = {}, {}
    for i, (_, seat) in enumerate(layout):
        group, host = divmod(i, 240)
        ips[seat] = f"127.{10 + host}.{group}.1"
        ports[seat] = (base + i, base + api_offset + i)
    for i, node in enumerate(full_nodes):
        port = base + first_full_port + i
        ips[node], ports[node] = f"127.250.{i}.1", (port, port + api_offset)
    return ips, ports


class Net:
    def __init__(self, root, profile, base, round_seconds, n=4, *, p2p_listen_offset=0, full_nodes=1):
        self.root, self.base = root, base
        sizes = [n] * 7
        layout = devnet.layout(sizes)
        self.full_nodes = [f"full{i}" for i in range(full_nodes)]
        self.ips, self.ports = loopback_addresses(layout, self.full_nodes, base, p2p_listen_offset)
        endpoints = {seat: {"host": self.ips[seat], "port": self.ports[seat][0]} for _, seat in layout}
        ops = devnet.make_operators(sizes, endpoints=endpoints)
        from omunta.core.rewards import delivery_task_bound
        tasks = min(4, delivery_task_bound(7 * n))
        params = P.cooperative(round_seconds, profile=profile, qualification_min_rounds=0, qualification_min_tasks=0,
                               tasks=tasks)
        roster = []
        for node in self.full_nodes:
            roster.append({kind + "_key": K.write_key(os.path.join(root, node, "keys", kind + ".key"), kind, pq.new_seed())
                           for kind in ("service", "payout")})
        g = devnet.make_genesis(ops, network="omunta-aq7-lab", params=params, start_unix=int(time.time()) + 20,
                                full_rewards=roster)
        self.chain = G.fingerprint(g)
        self.nodes = [o.seat for o in ops] + self.full_nodes
        for o in ops:
            d = os.path.join(root, o.seat)
            os.makedirs(os.path.join(d, "keys"), mode=0o700, exist_ok=True)
            K.write_key(os.path.join(d, "keys", "guardian.key"), "guardian", o.guardian_seed)
            K.write_key(os.path.join(d, "keys", "payout.key"), "payout", o.payout_seed)
            K.write_key(os.path.join(d, "keys", "p2p.key"), "p2p", o.p2p_seed)
        boot = json.dumps([f"{self.ips[s]}:{self.ports[s][0]}" for s in self.nodes[:7 * n:n]])
        genesis_path = os.path.join(root, "genesis.json")
        with open(genesis_path, "wb") as f:
            G.write_file(g, f)
        for n in self.nodes:
            d = os.path.join(root, n)
            os.makedirs(d, exist_ok=True)
            os.link(genesis_path, os.path.join(d, "genesis.json"))
            ip, (p2p, api) = self.ips[n], self.ports[n]
            with open(os.path.join(d, "node.toml"), "w") as f:
                f.write(f'''[node]
data_dir = "{d}"
genesis = "genesis.json"
fingerprint = "{self.chain}"
name = "{n}"

[p2p]
listen_host = "{ip}"
listen_port = {p2p + p2p_listen_offset}
bootstrap = {boot if n in self.full_nodes else "[]"}
allow_private = true
allow_loopback = true
advertise_host = "{ip}"
advertise_port = {p2p}
source_host = "{ip}"

[api]
listen_host = "127.0.0.1"
listen_port = {api}
''')
        self.procs = {}
        self.engine_stats = {}

    def start(self, n):
        log = open(os.path.join(self.root, n + ".log"), "a")
        self.procs[n] = subprocess.Popen([sys.executable, "-m", "omunta.node.daemon", "-c",
                                          os.path.join(self.root, n, "node.toml")], stdout=log, stderr=log,
                                         env=dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src")))

    def stop(self, *ns):
        running = []
        for n in ns:
            p = self.procs.pop(n, None)
            if p and p.poll() is None:
                p.terminate()
                running.append(p)
        deadline = time.monotonic() + 15
        for p in running:
            try:
                p.wait(max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()

    def status(self, n):
        with urlopen(f"http://127.0.0.1:{self.ports[n][1]}/v1/status", timeout=5) as f:
            return json.load(f)

    def signer_gate(self, n):
        with urlopen(f"http://127.0.0.1:{self.ports[n][1]}/v1/heal", timeout=5) as f:
            state = json.load(f)
        return {key: state[key] for key in ("gate", "signer_locked")}

    def steps(self):
        def sample(n):
            try:
                s = self.status(n)
                return (s["step"], s.get("head")), s.get("engine", {})
            except (OSError, ValueError, KeyError):
                return None, {}

        with ThreadPoolExecutor(max_workers=16) as pool:
            measured = dict(zip(self.procs, pool.map(sample, self.procs)))
        self.engine_stats = {node: stats for node, (_, stats) in measured.items()}
        return {node: step for node, (step, _) in measured.items()}

    def heads(self, n, start, end):
        history = []
        for offset in range(start, end, 50):
            count = min(50, end - offset)
            with urlopen(f"http://127.0.0.1:{self.ports[n][1]}/v1/registry/steps?from={offset}&limit={count}",
                         timeout=10) as f:
                records = json.load(f)["records"]
            if [r["step"] for r in records] != list(range(offset, offset + count)):
                raise ValueError(f"{n}: incomplete certified history at {offset}")
            history.extend(r["value"] for r in records)
        return history


def proc_usage(net):
    """CPU seconds (user+sys) and RSS (KiB) per live process from /proc."""
    tick = os.sysconf("SC_CLK_TCK")
    out = {}
    for n, p in net.procs.items():
        try:
            with open(f"/proc/{p.pid}/stat") as f:
                parts = f.read().split(") ")[1].split()
            cpu = (int(parts[11]) + int(parts[12])) / tick
            with open(f"/proc/{p.pid}/status") as f:
                rss = next(int(l.split()[1]) for l in f if l.startswith("VmRSS"))
            out[n] = (cpu, rss)
        except (OSError, StopIteration, IndexError, ValueError):
            pass
    return out


def observe(net, seconds, label, log):
    t0 = time.monotonic()
    first = active_steps(net, label)
    u0 = proc_usage(net)
    time.sleep(seconds)
    last = active_steps(net, label)
    u1 = proc_usage(net)
    adv = {n: last[n][0] - first[n][0] for n in last}
    row = {"phase": label, "seconds": round(time.monotonic() - t0, 1), "live": len(net.procs),
           "min_step": min(s[0] for s in last.values()), "max_step": max(s[0] for s in last.values()),
           "advanced_min": min(adv.values()), "advanced_max": max(adv.values())}
    guardian_stats = [stats for n, stats in net.engine_stats.items() if n not in net.full_nodes]
    if guardian_stats and all("future_buffer_peak" in stats for stats in guardian_stats):
        row["guardian_future_buffer_peak_max"] = max(stats["future_buffer_peak"] for stats in guardian_stats)
        row["guardian_future_buffer_dropped_total"] = sum(stats["future_buffer_dropped"] for stats in guardian_stats)
    common = [n for n in u1 if n in u0 and n not in net.full_nodes]
    if common:
        el = time.monotonic() - t0
        cpu = [(u1[n][0] - u0[n][0]) / el for n in common]
        row["guardian_cpu_share_mean"] = round(sum(cpu) / len(cpu), 4)
        row["guardian_cpu_share_max"] = round(max(cpu), 4)
        row["guardian_rss_kib_mean"] = int(sum(u1[n][1] for n in common) / len(common))
        row["guardian_rss_kib_max"] = max(u1[n][1] for n in common)
    log.append(row)
    print(json.dumps(row), flush=True)
    return row


def agree(net, upto):
    if not net.procs or upto <= 0:
        return False
    ref = None
    for n in net.procs:
        try:
            h = net.heads(n, 0, upto)
        except (OSError, ValueError, KeyError):
            return False
        if ref is None:
            ref = h
        elif h != ref:
            return False
    return True


def active_steps(net, label, timeout=20):
    deadline = time.monotonic() + timeout
    while True:
        samples = net.steps()
        missing = [n for n in net.procs if samples.get(n) is None]
        if not missing:
            return samples
        if time.monotonic() >= deadline:
            raise RuntimeError(f"{label}: missing API samples from {sorted(missing)}")
        time.sleep(1)


def wait_for_resume(net, halted_step, deadline):
    while time.monotonic() < deadline:
        cur = net.steps()
        observed_at = time.monotonic()
        if observed_at > deadline:
            break
        if cur and all(sample is not None and sample[0] > halted_step for sample in cur.values()):
            return observed_at
        time.sleep(1)
    return None


def pattern(n):
    """Adversarial deficit at the guaranteed tolerance (h seats) and one beyond."""
    from omunta.core import aq7
    p = aq7.params(n)
    # fill regions with d missing seats each until h is reached (five-group load = h)
    m, left = [0] * 7, p.h
    for i in range(5):
        m[i] = min(p.d, left)
        left -= m[i]
    assert sum(m) == p.h and aq7.accept(tuple(n - x for x in m), n)
    beyond = list(m)
    j = next(i for i in range(5) if beyond[i] < p.d) if any(beyond[i] < p.d for i in range(5)) else 0
    beyond[j] += 1
    assert not aq7.accept(tuple(n - x for x in beyond), n)
    return m, beyond, j


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default="v32-adaptive-q7")
    ap.add_argument("--n", type=int, default=4)
    ap.add_argument("--round-seconds", type=int, default=15)
    ap.add_argument("--base", type=int, default=32000)
    ap.add_argument("--observe", type=int, default=90)
    ap.add_argument("--trials", type=int, default=1)
    ap.add_argument("--resume-deadline", type=int, help="maximum observation time per restart, in seconds")
    ap.add_argument("--out")
    ap.add_argument("--keep-logs", help="copy node logs here before the temp dir is removed")
    a = ap.parse_args()
    if a.trials < 1 or a.observe < 1 or (a.resume_deadline is not None and a.resume_deadline < 1):
        ap.error("trials and observation durations must be positive")
    t0 = time.time()
    log = []
    n = a.n
    m, beyond, j = pattern(n)
    with tempfile.TemporaryDirectory(prefix="aq7proc-") as root:
        net = Net(root, a.profile, a.base, a.round_seconds, n)
        res = {}
        try:
            for x in net.nodes:
                net.start(x)
            deadline = time.monotonic() + 600
            boot_ok = wait_for_resume(net, 2, deadline) is not None
            if not boot_ok:
                raise RuntimeError("network did not certify three steps on every node within the startup deadline")
            start_s = round(time.time() - t0, 1)
            r0 = observe(net, a.observe, "all up", log)
            down = [f"r{r}-g{i}" for r in range(7) for i in range(m[r])]
            net.stop(*down)
            observe(net, 2 * a.round_seconds, f"settle tolerance h={sum(m)}", log)
            r1 = observe(net, a.observe, f"{sum(m)} down {m}", log)
            extra = f"r{j}-g{m[j]}"
            trials = []
            for trial in range(1, a.trials + 1):
                net.stop(extra)
                observe(net, 2 * a.round_seconds, "settle h+1", log)
                halted = observe(net, a.observe, f"{sum(beyond)} down {beyond}", log)
                halted_step = halted["max_step"]
                halt_ok = (halted["advanced_max"] == 0 and halted["min_step"] == halted_step
                           and agree(net, halted_step))
                t_restart = time.monotonic()
                net.start(extra)
                deadline = t_restart + (a.resume_deadline or 300 + 4 * a.round_seconds)
                resumed_at = wait_for_resume(net, halted_step, deadline)
                latency = None if resumed_at is None else round(resumed_at - t_restart, 1)
                continued = observe(net, a.observe, "one seat back", log)
                upto = continued["min_step"]
                result = {"trial": trial, "halted": halt_ok, "halted_step": halted_step,
                          "seconds_to_resume": latency, "progress_after_restart": continued["advanced_min"] > 0,
                          "agree_on_all_steps": agree(net, upto), "checked_steps": upto,
                          "restart_signer": net.signer_gate(extra)}
                trials.append(result)
                print(json.dumps(result), flush=True)
            samples = [r["seconds_to_resume"] for r in trials if r["seconds_to_resume"] is not None]
            res = {"profile": a.profile, "n": n, "guardians": 7 * n, "round_seconds": a.round_seconds,
                   "processes": len(net.nodes), "boot_ok": boot_ok, "seconds_to_step3": start_s,
                   "phases": log, "trials": trials, "checked_steps": trials[-1]["checked_steps"],
                   "agree_on_all_steps": all(r["agree_on_all_steps"] for r in trials),
                   "progress_all_up": r0["advanced_min"] > 0, "progress_at_tolerance": r1["advanced_min"] > 0,
                   "halt_beyond_tolerance": all(r["halted"] for r in trials),
                   "resumed": all(r["seconds_to_resume"] is not None and r["progress_after_restart"] for r in trials),
                   "seconds_to_resume": trials[0]["seconds_to_resume"], "median_resume_seconds": median(samples) if samples else None,
                   "wall_seconds": round(time.time() - t0, 1),
                   "cpus": os.cpu_count()}
        finally:
            net.stop(*list(net.procs))
            if a.keep_logs:
                import shutil
                os.makedirs(a.keep_logs, exist_ok=True)
                for fn in os.listdir(root):
                    if fn.endswith(".log"):
                        shutil.copy(os.path.join(root, fn), a.keep_logs)
    print(json.dumps(res, indent=1))
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w") as f:
            json.dump(res, f, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
