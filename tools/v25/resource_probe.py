"""Resource cost of v0.25 reserve obligations: v24-open versus v25-secure (MEASUREMENT).

Two kinds of measurement, reported separately:

1. ``process``: real node logic of 4 guardians + 1 observer in the
   discrete-event simulator, one OS process, real ML-DSA signatures and
   SQLite files. Same seed, same duration, only the profile differs.
   Measured: CPU seconds, peak RSS, SQLite bytes, simulated message bytes,
   signature operations, certified rounds, restart (replay) time.
2. ``registry``: ``Registry.apply`` per step for 4/16/64 seats, rounds only
   (signatures pre-made), to isolate the bookkeeping cost.

Both run inside this container. Not a hardware benchmark.

    python tools/v25/resource_probe.py --out research/v25/resources.json
"""
from __future__ import annotations

import argparse
import json
import os
import resource
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "tests", "v23")]

from omunta import devnet, sim  # noqa: E402
from omunta.core import params as P, pq  # noqa: E402
from omunta.core.codec import encode  # noqa: E402
from omunta.ledger import Ledger  # noqa: E402
from omunta.node.logic import NodeLogic  # noqa: E402


def params(profile, round_seconds=1):
    extra = dict(obligation_rounds=6, evidence_window=6, lock_rounds=18) if profile == "v25-secure" else {}
    return P.cooperative(round_seconds, profile=profile, qualification_min_rounds=0, qualification_min_tasks=0,
                         **extra)


def process_run(profile, seconds, seed=7):
    tmp = tempfile.mkdtemp(prefix="v25-res-")
    ops = devnet.make_operators([4])
    roster = [dict(service_key=pq.public_key(pq.new_seed()), payout_key=pq.public_key(pq.new_seed()))]
    g = devnet.make_genesis(ops, params=params(profile), start_unix=1000, full_rewards=roster)
    net = sim.SimNet(seed=seed, start=1000.0)
    sizes = {"bytes": 0, "messages": 0}

    def count(src, dst, msg):
        try:
            sizes["bytes"] += len(encode({k: v for k, v in msg.items() if not k.startswith("_")}))
        except Exception:  # noqa: BLE001  (a few internal messages carry non-wire keys)
            sizes["bytes"] += len(json.dumps(msg, default=str))
        sizes["messages"] += 1
        return msg
    net.filters.append(count)
    names = {o.seat: o.guardian_seed for o in ops}
    names["observer"] = None
    for name, seed_ in names.items():
        net.add(name, NodeLogic(g, db_path=os.path.join(tmp, name + ".db"), guardian_seed=seed_,
                                signer_path=os.path.join(tmp, name + ".signer") if seed_ else ":memory:",
                                clock=net.clock, base_timeout=1.0, name=name))
    for k in pq.STATS:
        pq.STATS[k] = 0
    c0 = time.process_time()
    net.run(1000.0 + seconds)
    cpu = time.process_time() - c0
    led = net.nodes["observer"].ledger
    rounds, step = led.reg.s["rounds"], led.reg.step
    root = led.reg.state_root()
    db_bytes = sum(os.path.getsize(os.path.join(tmp, f)) for f in os.listdir(tmp) if f.startswith("observer.db"))
    obligations = led.reg.s.get("reserve", {}).get("counters", {}).get("created")
    stats = dict(pq.STATS)
    for node in net.nodes.values():
        node.ledger.close()
        if node.signer:
            node.signer.close()
    t0 = time.perf_counter()
    again = Ledger(g, os.path.join(tmp, "observer.db"))
    replay = time.perf_counter() - t0
    same = again.reg.state_root() == root
    again.close()
    return {"profile": profile, "sim_seconds": seconds, "rounds": rounds, "steps": step, "cpu_seconds": round(cpu, 3),
            "cpu_ms_per_step_all_nodes": round(1000 * cpu / max(1, step), 3),
            "observer_sqlite_bytes": db_bytes, "sim_message_bytes": sizes["bytes"], "sim_messages": sizes["messages"],
            "sign_calls": stats["sign_calls"], "verify_calls": stats["verify_calls"],
            "verify_backend": stats["verify_backend"], "obligations_created": obligations,
            "restart_replay_seconds": round(replay, 4), "restart_same_root": same}


def registry_run(profile, seats, steps=200):
    from ocgp_world import World
    sizes = (seats,) if seats <= 16 else (seats // 4,) * 4
    extra = dict(obligation_rounds=6, evidence_window=6, lock_rounds=18) if profile == "v25-secure" else {}
    w = World(sizes, profile=profile, tasks=2 if seats > 32 else 4, **extra)
    bodies = []
    for _ in range(steps):                       # pre-make signed bodies
        body = w.base(rnd=w.round_body())
        w.apply(body)
        bodies.append(body)
    from omunta.core.registry import Registry, step_value
    reg = Registry(w.genesis)
    t0 = time.perf_counter()
    for b in bodies:
        reg.apply(b, step_value(b), None)
    dt = time.perf_counter() - t0
    state = len(json.dumps(reg.s, default=str))
    return {"profile": profile, "seats": seats, "steps": steps, "ms_per_step": round(1000 * dt / steps, 3),
            "state_bytes": state, "reserve_state_bytes": len(json.dumps(reg.s.get("reserve", {})))}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seconds", type=float, default=120)
    a = ap.parse_args(argv)
    rev = subprocess.check_output(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], text=True).strip()
    out = {"version": "0.25", "git_revision": rev, "kind": "MEASUREMENT (container, single process)",
           "cpu": os.cpu_count(), "process": [], "registry": []}
    for profile in ("v24-open", "v25-secure"):
        r = process_run(profile, a.seconds)
        out["process"].append(r)
        print(r, flush=True)
    for seats in (4, 16, 64):
        for profile in ("v24-open", "v25-secure"):
            r = registry_run(profile, seats)
            out["registry"].append(r)
            print(r, flush=True)
    out["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
