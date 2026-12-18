#!/usr/bin/env python3
"""POCC-001: choose window length and grace of the concurrent upload probe from measurements.

Worst honest case: an uplink group of ``n`` units whose uplink is exactly
n * B0. Each prover answers the nonce over its own TCP connection with
``B0 * T / 8`` bytes. EMULATED on loopback: one-way delays (nonce and first
byte, together one RTT) and TCP slow start per connection (initial window
10 segments of 1,460 bytes, doubling per RTT until the per-flow
bandwidth-delay product). The shared uplink is a token bucket as in
tools/v32/pocc_probe.py.

Measured per run: the longest time from nonce to last verified byte, and the
overhead over the ideal T. A deadline T + g passes every honest prover iff
g >= overhead. Any grace lets a dishonest uplink of U * T / (T + g) claim U,
so the over-claim is g / T. The tool reports, per window T, the measured
worst overhead and the resulting over-claim.

Usage: python tools/v32/pocc_probe_tolerance.py [--out research/v32/pocc_probe_tolerance.json]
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

B0 = 5_000_000
IW = 10 * 1460


def prover_group(port, pids, uplink_bps, probe_bytes, rtt):
    bucket = PP.Bucket(uplink_bps / 8)
    per_flow_bdp = uplink_bps / len(pids) / 8 * rtt

    def run(pid):
        with socket.create_connection(("127.0.0.1", port)) as s:
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            s.sendall(struct.pack(">I", pid))
            nonce = PP._recv_exact(s, 32)
            time.sleep(rtt)                                   # nonce one way + first byte one way
            data = PP.expected(nonce, pid, probe_bytes)
            sent, cwnd = 0, IW
            while sent < len(data):
                start = time.monotonic()
                budget = len(data) - sent if cwnd >= per_flow_bdp else min(cwnd, len(data) - sent)
                end = sent + budget
                while sent < end:
                    part = data[sent:min(end, sent + PP.CHUNK)]
                    bucket.take(len(part))
                    s.sendall(part)
                    sent += len(part)
                if cwnd < per_flow_bdp:
                    rest = rtt - (time.monotonic() - start)
                    if rest > 0:
                        time.sleep(rest)                      # wait for the ACK clock
                    cwnd *= 2
            PP._recv_exact(s, 1)
    ts = [threading.Thread(target=run, args=(p,)) for p in pids]
    for t in ts:
        t.start()
    for t in ts:
        t.join()


def run(n, window, rtt):
    probe = B0 * window // 8
    up = n * B0
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(64)
    port = srv.getsockname()[1]
    p = Process(target=prover_group, args=(port, list(range(n)), up, probe, rtt))
    p.start()
    conns = {}
    for _ in range(n):
        c, _ = srv.accept()
        conns[struct.unpack(">I", PP._recv_exact(c, 4))[0]] = c
    res = PP.probe_window(conns, list(range(n)), probe, 10 ** 6)
    for c in conns.values():
        c.sendall(b"x")
    p.join(60)
    for c in conns.values():
        c.close()
    srv.close()
    worst = max(r["seconds"] for r in res.values())
    return {"provers": n, "window_s": window, "rtt_s": rtt, "probe_bytes": probe, "worst_s": worst,
            "overhead_s": round(worst - window, 3), "all_verified": all(r["pass"] for r in res.values())}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out")
    a = ap.parse_args()
    rows = []
    for window in (10, 20, 30):
        for rtt in (0.02, 0.1, 0.3, 0.6):
            for n in (1, 4):
                rows.append(run(n, window, rtt))
                print(rows[-1], flush=True)
    summary = []
    for window in (10, 20, 30):
        ws = [r for r in rows if r["window_s"] == window]
        worst = max(r["overhead_s"] for r in ws)
        summary.append({"window_s": window, "worst_overhead_s": worst, "overclaim_if_grace_equals_worst": round(worst / window, 4),
                        "probe_bytes": B0 * window // 8, "monthly_bytes_per_unit": B0 * window // 8 * 30})
    doc = {"tool": "tools/v32/pocc_probe_tolerance.py",
           "label": "MEASURED on loopback; RTT and slow start EMULATED; uplink exactly n * B0",
           "b0_bps": B0, "rows": rows, "summary": summary}
    text = json.dumps(doc, indent=1)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text + "\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
