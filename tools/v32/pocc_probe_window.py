#!/usr/bin/env python3
"""POCC-001: windowed upload probe (lead-in L, measured window T) - measurement.

Rule measured here (chosen for v32-pocc-lab, see docs/v32/aq7/POCC.md):
the prober sends a fresh nonce to every member of an uplink group at the
same instant t0. Each prover streams SHAKE-256(domain | nonce | id). The
prober verifies every byte and credits only the bytes that ARRIVE in
[t0 + L, t0 + L + T]: credited_bps = 8 * bytes_in_window / T. The lead-in L
absorbs RTT and TCP slow start, so no grace on the result is needed. The
arrival rate at the prober is bounded by the group's bottleneck uplink, so
all members together can never be credited more than that uplink plus edge
effects (no over-claim from the lead-in). A unit passes if credited_bps >=
B0 * (1 - tolerance).

Scenarios (EMULATED on loopback: RTT, slow start and the shared uplink as in
tools/v32/pocc_probe_tolerance.py):
* honest: n provers, uplink exactly n * B0, RTT 20 ... 600 ms;
* sybil: 2n identities behind n * B0;
* staggered: n identities behind n * B0 / 2 that take turns (each sends at
  the full uplink for an equal slice, the others idle).

Usage: python tools/v32/pocc_probe_window.py [--out research/v32/pocc_probe_window.json]
"""
import argparse
import json
import os
import socket
import struct
import sys
import threading
import time
from multiprocessing import Process

sys.path.insert(0, os.path.dirname(__file__))
import pocc_probe as PP  # noqa: E402
from pocc_probe_tolerance import IW  # noqa: E402
from omunta.v32 import pocc as POCC  # noqa: E402

_P = POCC.PoCCParams()
B0 = _P.b0_bps
LEAD, WINDOW = float(_P.probe_lead_seconds), float(_P.probe_seconds)


def prover_group(port, pids, uplink_bps, total_bytes, rtt, staggered):
    bucket = PP.Bucket(uplink_bps / 8)
    per_flow_bdp = uplink_bps / len(pids) / 8 * rtt
    slice_s = (LEAD + WINDOW) / len(pids)

    def run(pid):
        with socket.create_connection(("127.0.0.1", port)) as s:
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            s.sendall(struct.pack(">I", pid))
            nonce = PP._recv_exact(s, 32)
            t0 = time.monotonic()
            time.sleep(rtt)
            data = PP.expected(nonce, pid, total_bytes)
            sent, cwnd = 0, IW
            while sent < len(data):
                if staggered:                       # send only during the own time slice
                    me = int((time.monotonic() - t0) // slice_s) % len(pids)
                    if me != pid:
                        time.sleep(0.01)
                        continue
                start = time.monotonic()
                budget = PP.CHUNK if cwnd >= per_flow_bdp else min(cwnd, len(data) - sent)
                end = min(len(data), sent + budget)
                while sent < end:
                    part = data[sent:min(end, sent + PP.CHUNK)]
                    bucket.take(len(part))
                    try:
                        s.sendall(part)
                    except OSError:
                        return
                    sent += len(part)
                if cwnd < per_flow_bdp:
                    rest = rtt - (time.monotonic() - start)
                    if rest > 0:
                        time.sleep(rest)
                    cwnd *= 2
    ts = [threading.Thread(target=run, args=(p,)) for p in pids]
    for t in ts:
        t.start()
    for t in ts:
        t.join()


def measure(conns, pids, total_bytes):
    """Credit bytes that arrive in [L, L + T] after the common nonce instant."""
    out = {}
    t0 = time.monotonic()

    def collect(pid):
        s = conns[pid]
        nonce = os.urandom(32)
        exp = PP.expected(nonce, pid, total_bytes)
        s.sendall(nonce)
        s.settimeout(0.5)
        got, inwin, ok = 0, 0, True
        while True:
            now = time.monotonic() - t0
            if now > LEAD + WINDOW + 1:
                break
            try:
                b = s.recv(1 << 16)
            except socket.timeout:
                continue
            if not b:
                break
            arrival = time.monotonic() - t0
            ok &= exp[got:got + len(b)] == b
            got += len(b)
            if LEAD <= arrival <= LEAD + WINDOW:
                inwin += len(b)
            if got >= total_bytes:
                break
        out[pid] = {"credited_bps": int(inwin * 8 / WINDOW) if ok else 0, "verified": bool(ok)}
    ts = [threading.Thread(target=collect, args=(p,)) for p in pids]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return out


def run(scenario, n, rtt):
    ids = 2 * n if scenario == "sybil" else n
    up = n * B0 if scenario != "staggered" else n * B0 // 2
    total = int(B0 * (LEAD + WINDOW + 1) / 8)
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(64)
    port = srv.getsockname()[1]
    p = Process(target=prover_group, args=(port, list(range(ids)), up, total, rtt, scenario == "staggered"))
    p.start()
    conns = {}
    for _ in range(ids):
        c, _ = srv.accept()
        conns[struct.unpack(">I", PP._recv_exact(c, 4))[0]] = c
    res = measure(conns, list(range(ids)), total)
    for c in conns.values():
        c.close()
    srv.close()
    p.join(30)
    if p.is_alive():
        p.terminate()
    ratios = sorted(r["credited_bps"] / B0 for r in res.values())
    return {"scenario": scenario, "identities": ids, "uplink_mbps": up / 1e6, "rtt_s": rtt,
            "min_ratio": round(ratios[0], 4), "max_ratio": round(ratios[-1], 4),
            "sum_credited_over_uplink": round(sum(r["credited_bps"] for r in res.values()) / up, 4),
            "verified": all(r["verified"] for r in res.values())}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out")
    a = ap.parse_args()
    rows = []
    for rtt in (0.02, 0.1, 0.3, 0.6):
        for n in (1, 4):
            rows.append(run("honest", n, rtt))
            print(rows[-1], flush=True)
    for sc in ("sybil", "staggered"):
        rows.append(run(sc, 4, 0.1))
        print(rows[-1], flush=True)
    honest = [r for r in rows if r["scenario"] == "honest"]
    doc = {"tool": "tools/v32/pocc_probe_window.py",
           "label": "MEASURED on loopback; RTT, slow start and uplink EMULATED",
           "b0_bps": B0, "lead_s": LEAD, "window_s": WINDOW,
           "worst_honest_ratio": min(r["min_ratio"] for r in honest),
           "max_sum_over_uplink": max(r["sum_credited_over_uplink"] for r in rows), "rows": rows}
    text = json.dumps(doc, indent=1)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text + "\n")
    print(json.dumps({k: doc[k] for k in ("worst_honest_ratio", "max_sum_over_uplink")}))


if __name__ == "__main__":
    main()
