"""v0.28 multi-process probe: 28 guardian ``omuntad`` processes (7 x 4) plus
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
from urllib.request import urlopen

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "src"))

from omunta import devnet, keys as K  # noqa: E402
from omunta.core import params as P, pq  # noqa: E402
from omunta.core.codec import encode  # noqa: E402
from omunta.core import genesis as G  # noqa: E402


class Net:
    def __init__(self, root, profile, base, round_seconds):
        self.root, self.base = root, base
        sizes = [4] * 7
        layout = devnet.layout(sizes)
        self.ips, self.ports = {}, {}
        endpoints = {}
        for i, (_, seat) in enumerate(layout):
            self.ips[seat] = f"127.{10 + i}.0.1"
            self.ports[seat] = (base + i, base + 100 + i)
            endpoints[seat] = {"host": self.ips[seat], "port": base + i}
        ops = devnet.make_operators(sizes, endpoints=endpoints)
        params = P.cooperative(round_seconds, profile=profile, qualification_min_rounds=0, qualification_min_tasks=0)
        roster = [{k + "_key": K.write_key(os.path.join(root, "full0", "keys", k + ".key"), k, pq.new_seed())
                   for k in ("service", "payout")}]
        g = devnet.make_genesis(ops, network="omunta-q7-lab", params=params, start_unix=int(time.time()) + 20,
                                full_rewards=roster)
        self.chain = G.fingerprint(g)
        self.nodes = [o.seat for o in ops] + ["full0"]
        self.ips["full0"], self.ports["full0"] = "127.60.0.1", (base + 50, base + 150)
        for o in ops:
            d = os.path.join(root, o.seat)
            os.makedirs(os.path.join(d, "keys"), mode=0o700, exist_ok=True)
            K.write_key(os.path.join(d, "keys", "guardian.key"), "guardian", o.guardian_seed)
            K.write_key(os.path.join(d, "keys", "payout.key"), "payout", o.payout_seed)
            K.write_key(os.path.join(d, "keys", "p2p.key"), "p2p", o.p2p_seed)
        boot = json.dumps([f"{self.ips[s]}:{self.ports[s][0]}" for s in self.nodes[:28:4]])
        for n in self.nodes:
            d = os.path.join(root, n)
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "genesis.json"), "wb") as f:
                f.write(encode(g))
            ip, (p2p, api) = self.ips[n], self.ports[n]
            with open(os.path.join(d, "node.toml"), "w") as f:
                f.write(f'''[node]
data_dir = "{d}"
genesis = "genesis.json"
fingerprint = "{self.chain}"
name = "{n}"

[p2p]
listen_host = "{ip}"
listen_port = {p2p}
bootstrap = {boot if n == "full0" else "[]"}
allow_private = true
allow_loopback = true
advertise_host = "{ip}"
source_host = "{ip}"

[api]
listen_host = "127.0.0.1"
listen_port = {api}
''')
        self.procs = {}

    def start(self, n):
        log = open(os.path.join(self.root, n + ".log"), "a")
        self.procs[n] = subprocess.Popen([sys.executable, "-m", "omunta.node.daemon", "-c",
                                          os.path.join(self.root, n, "node.toml")], stdout=log, stderr=log,
                                         env=dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src")))

    def stop(self, *ns):
        for n in ns:
            p = self.procs.pop(n, None)
            if p and p.poll() is None:
                p.terminate()
                try:
                    p.wait(15)
                except subprocess.TimeoutExpired:
                    p.kill()

    def status(self, n):
        with urlopen(f"http://127.0.0.1:{self.ports[n][1]}/v1/status", timeout=5) as f:
            return json.load(f)

    def steps(self):
        out = {}
        for n in self.procs:
            try:
                s = self.status(n)
                out[n] = (s["step"], s.get("head"))
            except (OSError, ValueError, KeyError):
                out[n] = None
        return out

    def heads(self, n, start, end):
        with urlopen(f"http://127.0.0.1:{self.ports[n][1]}/v1/registry/steps?from={start}&limit={end - start}",
                     timeout=10) as f:
            return [r["value"] for r in json.load(f)["records"]]


def observe(net, seconds, label, log):
    t0 = time.monotonic()
    first = net.steps()
    time.sleep(seconds)
    last = net.steps()
    live = [n for n in last if last[n] is not None and first.get(n) is not None]
    adv = {n: last[n][0] - first[n][0] for n in live}
    row = {"phase": label, "seconds": round(time.monotonic() - t0, 1), "live": len(net.procs),
           "min_step": min(last[n][0] for n in live), "max_step": max(last[n][0] for n in live),
           "advanced_min": min(adv.values()), "advanced_max": max(adv.values())}
    log.append(row)
    print(json.dumps(row), flush=True)
    return row


def agree(net, upto):
    ref = None
    for n in net.procs:
        try:
            h = net.heads(n, 0, upto)
        except OSError:
            continue
        if ref is None:
            ref = h
        elif h[: len(ref)] != ref[: len(h)]:
            return False
    return ref is not None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default="v28-q7")
    ap.add_argument("--round-seconds", type=int, default=15)
    ap.add_argument("--base", type=int, default=31000)
    ap.add_argument("--observe", type=int, default=75)
    ap.add_argument("--out")
    a = ap.parse_args()
    t0 = time.time()
    log = []
    with tempfile.TemporaryDirectory(prefix="q7proc-") as root:
        net = Net(root, a.profile, a.base, a.round_seconds)
        try:
            for n in net.nodes:
                net.start(n)
            deadline = time.monotonic() + 300
            while time.monotonic() < deadline:
                st = net.steps()
                if all(v is not None and v[0] >= 3 for v in st.values()):
                    break
                time.sleep(3)
            observe(net, a.observe, "all up", log)
            net.stop(*[f"r{r}-g{i}" for r in range(3) for i in (0, 1)])
            observe(net, 20, "settle 2+2+2", log)
            r1 = observe(net, a.observe, "2+2+2 down", log)
            net.stop("r3-g0")
            observe(net, 20, "settle 2+2+2+1", log)
            r2 = observe(net, a.observe, "2+2+2+1 down", log)
            net.stop("r4-g0")
            observe(net, 30, "settle 2+2+2+1+1", log)
            r3 = observe(net, a.observe, "2+2+2+1+1 down (score 7)", log)
            net.start("r4-g0")
            observe(net, 30, "settle r4-g0 back", log)
            r4 = observe(net, a.observe, "r4-g0 back (2+2+2+1)", log)
            final = net.steps()
            upto = min(v[0] for v in final.values() if v is not None)
            res = {"profile": a.profile, "round_seconds": a.round_seconds, "processes": len(net.nodes),
                   "phases": log, "agree_on_all_steps": agree(net, upto), "checked_steps": upto,
                   "progress_222": r1["advanced_min"] > 0, "progress_2221": r2["advanced_min"] > 0,
                   "halt_22211": r3["advanced_max"] == 0 and r3["min_step"] == r3["max_step"],
                   "resumed": r4["advanced_min"] > 0, "wall_seconds": round(time.time() - t0, 1)}
        finally:
            net.stop(*list(net.procs))
    print(json.dumps(res, indent=1))
    if a.out:
        with open(a.out, "w") as f:
            json.dump(res, f, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
