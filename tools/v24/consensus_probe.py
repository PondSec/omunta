"""Instrumented protocol probe for the consensus message load (v0.24).

Runs unmodified ``NodeLogic`` instances (real ML-DSA-65, real SQLite ledgers
and signers on disk) in the deterministic simulator and measures, per
certified registry step and per node:

* delivered consensus messages by type and phase, and their encoded bytes
* ML-DSA sign calls, verify calls, backend verifications (cache misses)
* process CPU time spent inside ``handle``/``tick``
* SQLite statements issued by ledger and signer
* Python heap growth (tracemalloc, optional)

Two transport models are reported for the same run:

``direct``  every broadcast is delivered exactly once to every node (what the
            simulator does). This isolates the protocol-inherent cost.
``flood``   the v0.23 daemon overlay: every consensus message, including
            leader-bound votes when targeted routing is off, is flooded over a
            full guardian mesh with hash deduplication. Frames and duplicate
            bytes are derived from the unique messages counted in the run:
            a unique message of size b crosses (N-1)^2 links.

The simulator contains no host overload: the numbers are protocol costs.
Host effects are measured separately with native processes (tools/v22/scale.py).

    python tools/v24/consensus_probe.py --sizes 4 7 10 16 --steps 6 --output research/v24/probe.jsonl
    python tools/v24/consensus_probe.py --sizes 64 --steps 4 --routing v24
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
import tracemalloc

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "src"))

from omunta import devnet, sim  # noqa: E402
from omunta.core import params as P, pq  # noqa: E402
from omunta.core.codec import encode  # noqa: E402
from omunta.node.logic import NodeLogic  # noqa: E402


def kind(msg: dict) -> str:
    t = msg.get("t", "?")
    if t == "vote":
        return "vote." + str(msg.get("vote", {}).get("phase"))
    if t == "qc":
        return "qc." + str(msg.get("qc", {}).get("phase"))
    return str(t)


class ProbeNet(sim.SimNet):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.rows = {}            # kind -> [count, bytes]
        self.unique = {}          # kind -> [count, bytes] of distinct broadcast/unicast messages
        self.unique_bcast = [0, 0]   # consensus messages addressed to all guardians
        self.unique_ucast = [0, 0]   # consensus messages addressed to one seat
        self.cpu = {}
        self.sizes = {}

    def _size(self, msg):
        key = id(msg)
        s = self.sizes.get(key)
        if s is None:
            try:
                s = len(encode({k: v for k, v in msg.items() if k != "_to"}))
            except Exception:
                s = 0
            self.sizes[key] = s
        return s

    def route(self, src, outs):
        for dest, msg in outs:
            k = kind(msg)
            u = self.unique.setdefault(k, [0, 0])
            u[0] += 1
            u[1] += self._size(msg)
            if k.split(".")[0] in ("proposal", "vote", "qc", "newview"):
                tgt = self.unique_bcast if dest in ("all", "guardians") else self.unique_ucast
                tgt[0] += 1
                tgt[1] += self._size(msg)
        super().route(src, outs)

    def _send(self, src, dst, msg):
        if dst == src or dst in self.crashed or (src, dst) in self.blocked:
            return
        r = self.rows.setdefault(kind(msg), [0, 0])
        r[0] += 1
        r[1] += self._size(msg)
        super()._send(src, dst, msg)


def build(n, routing, tmp, round_seconds, seed=7):
    ops = devnet.make_operators([n] if n <= 16 else _regions(n))
    params = P.accelerated(round_seconds=round_seconds)
    g = devnet.make_genesis(ops, params=params, start_unix=1000)
    net = ProbeNet(seed=seed, start=1000.0, latency=(0.005, 0.02))
    stmts = {}

    def make(name, s):
        node = NodeLogic(g, db_path=os.path.join(tmp, name + ".ledger"), guardian_seed=s,
                         signer_path=os.path.join(tmp, name + ".signer"), clock=net.clock,
                         base_timeout=max(2.0, round_seconds / 2), name=name)
        stmts[name] = [0]
        cnt = stmts[name]

        def trace(_sql):
            cnt[0] += 1
        node.ledger.db.set_trace_callback(trace)
        node.ledger.aux.set_trace_callback(trace)
        if node.signer is not None:
            node.signer.db.set_trace_callback(trace)
        if routing == "v24":
            node.engine.routing = "v24"
        return node
    for o in ops:
        net.add(o.seat, make(o.seat, o.guardian_seed))
    net.add("full0", make("full0", None))
    return net, stmts


def _regions(n):
    r = 4 if n <= 64 else 8
    base, extra = divmod(n, r)
    return [base + (1 if i < extra else 0) for i in range(r)]


def instrument(net):
    for name, node in net.nodes.items():
        net.cpu[name] = 0.0

        def wrap(fn, name=name):
            def inner(*a, **kw):
                t = time.process_time()
                try:
                    return fn(*a, **kw)
                finally:
                    net.cpu[name] += time.process_time() - t
            return inner
        node.handle = wrap(node.handle)
        node.tick = wrap(node.tick)


def probe(n, steps, routing, round_seconds, heap=False, budget=900.0, fanout=4):
    tmp = tempfile.mkdtemp(prefix=f"omunta-probe-{n}-")
    pq.STATS.update(verify_calls=0, verify_backend=0, verify_seconds=0.0, sign_calls=0, sign_seconds=0.0)
    if heap:
        tracemalloc.start()
    net, stmts = build(n, routing, tmp, round_seconds)
    instrument(net)
    full = net.nodes["full0"]
    t_wall = time.monotonic()
    start_step = 0
    # Warm up: genesis acceptance and first certified step are not measured.
    while full.ledger.reg.step < 1 and time.monotonic() - t_wall < budget:
        net.run(net.t + 1.0)
    base_rows = {k: list(v) for k, v in net.rows.items()}
    base_unique = {k: list(v) for k, v in net.unique.items()}
    base_cpu = dict(net.cpu)
    base_b, base_u = list(net.unique_bcast), list(net.unique_ucast)
    base_stmts = {k: v[0] for k, v in stmts.items()}
    base_stats = dict(pq.STATS)
    start_step = min(nd.ledger.reg.step for nd in net.nodes.values())
    t0 = net.t
    w0 = time.monotonic()
    while (min(nd.ledger.reg.step for nd in net.nodes.values()) < start_step + steps
           and time.monotonic() - w0 < budget):
        net.run(net.t + 0.5)
    done = min(nd.ledger.reg.step for nd in net.nodes.values()) - start_step
    wall = time.monotonic() - w0
    d = lambda a, b: {k: [v[0] - b.get(k, [0, 0])[0], v[1] - b.get(k, [0, 0])[1]] for k, v in a.items()}
    rows, uniq = d(net.rows, base_rows), d(net.unique, base_unique)
    steps_done = max(done, 1)
    nodes = len(net.nodes)
    cpu = {k: net.cpu[k] - base_cpu[k] for k in net.cpu}
    st = {k: pq.STATS[k] - base_stats[k] for k in ("verify_calls", "verify_backend", "sign_calls")}
    consensus = {k for k in rows if k.split(".")[0] in ("proposal", "vote", "qc", "newview")}
    direct_msgs = sum(rows[k][0] for k in consensus)
    direct_bytes = sum(rows[k][1] for k in consensus)
    # Flood overlay of the v0.23 daemon: every distinct message crosses (N-1)^2 links,
    # each receiver decodes and hashes N-2 duplicates.
    flood_frames = sum(uniq[k][0] for k in consensus) * (nodes - 1) ** 2
    flood_bytes = sum(uniq[k][1] for k in consensus) * (nodes - 1) ** 2
    # v0.24 overlay: broadcasts reach every direct peer once plus `fanout`
    # redundant relays per node; seat-addressed messages use one direct session.
    bc = [net.unique_bcast[0] - base_b[0], net.unique_bcast[1] - base_b[1]]
    uc = [net.unique_ucast[0] - base_u[0], net.unique_ucast[1] - base_u[1]]
    links = (nodes - 1) + (nodes - 1) * min(fanout, max(nodes - 2, 0))
    gossip_frames = bc[0] * links + uc[0]
    gossip_bytes = bc[1] * links + uc[1]
    agree = len({tuple(r["qc"]["value"] for r in nd.ledger.records[:start_step + done])
                 for nd in net.nodes.values()}) == 1
    out = {
        "guardians": n, "nodes": nodes, "routing": routing, "round_seconds": round_seconds,
        "steps_target": steps, "steps_common": done, "sim_seconds": round(net.t - t0, 2),
        "host_wall_seconds": round(wall, 2), "prefix_agreement": agree,
        "per_step": {
            "direct_messages": round(direct_msgs / steps_done, 1),
            "direct_bytes": round(direct_bytes / steps_done),
            "flood_frames_model": round(flood_frames / steps_done),
            "flood_bytes_model": round(flood_bytes / steps_done),
            "gossip_frames_model": round(gossip_frames / steps_done),
            "gossip_bytes_model": round(gossip_bytes / steps_done),
            "bytes_per_node_received_v23_flood": round(flood_bytes / steps_done / nodes),
            "bytes_per_node_received_v24_gossip": round(gossip_bytes / steps_done / nodes),
            "unique_messages": {k: [round(v[0] / steps_done, 2), round(v[1] / max(v[0], 1))] for k, v in sorted(uniq.items()) if k in consensus},
            "delivered": {k: [round(v[0] / steps_done, 1), round(v[1] / steps_done)] for k, v in sorted(rows.items()) if k in consensus},
            "sign_calls": round(st["sign_calls"] / steps_done, 1),
            "verify_calls": round(st["verify_calls"] / steps_done, 1),
            "verify_backend": round(st["verify_backend"] / steps_done, 1),
            "cpu_seconds_all_nodes": round(sum(cpu.values()) / steps_done, 3),
            "cpu_seconds_max_node": round(max(cpu.values()) / steps_done, 3),
            "sqlite_statements_all_nodes": round(sum(stmts[k][0] - base_stmts[k] for k in stmts) / steps_done),
        },
        "views": sum(nd.engine.stats["views"] for nd in net.nodes.values()),
    }
    # Steady-state storage growth per certified step (compact stored rows),
    # separate from bounded one-time costs (WAL, observed_votes cap, signer).
    lo, hi = start_step, start_step + done
    growth = {}
    for name in ("full0", next(k for k in net.nodes if k != "full0")):
        db = net.nodes[name].ledger.db
        reg_b = db.execute("SELECT COALESCE(SUM(LENGTH(record)),0) FROM registry WHERE step>=? AND step<?",
                           (lo, hi)).fetchone()[0]
        svc_b = db.execute("SELECT COALESCE(SUM(LENGTH(vote)),0) FROM registry_service WHERE step>=? AND step<?",
                           (lo, hi)).fetchone()[0]
        growth[name] = {"registry_bytes_per_step": round(reg_b / steps_done),
                        "registry_service_bytes_per_step": round(svc_b / steps_done)}
    out["storage_growth"] = growth
    if heap:
        cur, peak = tracemalloc.get_traced_memory()
        out["heap_mib"] = {"current": round(cur / 2**20, 1), "peak": round(peak / 2**20, 1),
                           "per_node_current": round(cur / 2**20 / nodes, 2)}
        tracemalloc.stop()
    for nd in net.nodes.values():
        nd.ledger.close()
        if nd.signer:
            nd.signer.close()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sizes", type=int, nargs="+", default=[4, 7, 10, 16])
    ap.add_argument("--steps", type=int, default=5)
    ap.add_argument("--round-seconds", type=int, default=15)
    ap.add_argument("--routing", choices=["v23", "v24"], default="v23")
    ap.add_argument("--heap", action="store_true")
    ap.add_argument("--budget", type=float, default=900.0, help="host seconds per size")
    ap.add_argument("--research-max-seats", type=int, default=0,
                    help="raise the protocol seat limit (64) for this process only; research, not a profile")
    ap.add_argument("--research-max-wire", type=int, default=0,
                    help="raise the 2 MiB canonical message limit for this process only (research)")
    ap.add_argument("--output")
    a = ap.parse_args(argv)
    if a.research_max_seats:
        from omunta.core import quorum
        quorum.MAX_SEATS = a.research_max_seats
    if a.research_max_wire:
        from omunta.core import codec
        codec.MAX_WIRE = a.research_max_wire
        from omunta import storage
        storage.MAX_WIRE = a.research_max_wire
    for n in a.sizes:
        r = probe(n, a.steps, a.routing, a.round_seconds, heap=a.heap, budget=a.budget)
        line = json.dumps(r, sort_keys=True)
        print(line, flush=True)
        if a.output:
            with open(a.output, "a") as f:
                f.write(line + "\n")


if __name__ == "__main__":
    main()
