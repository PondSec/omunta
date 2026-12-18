#!/usr/bin/env python3
"""POCC-001: measure the concurrent upload probe (1.75 MiB per ticket in 5 s) over real TCP.

Setup (one machine, loopback, EMULATED uplink):
* a prober process opens one TCP connection per prover, sends a fresh 32-byte
  nonce to all of them at the same instant and accepts a response only if
  all ``probe_bytes`` arrive within the window and equal
  SHAKE-256(domain | nonce | prover id) - the content cannot be prepared
  before the nonce is known;
* all provers of one uplink group run as threads of one process and share a
  token bucket of ``uplink_bps`` (the emulated home uplink);
* ``concurrent``: every prover of the group is probed in the same window
  (PoCC rule); ``sequential``: the same provers one after another (what the
  rule prevents).

Expectation from v0.31 (space_tickets.per_ticket_overhead_limit):
floor(uplink * window / (probe_bytes * 8)) probes pass. Output: passes per
group size, completion times, and the prober's verification cost.

Usage: python tools/v32/pocc_probe.py [--out research/v32/pocc_probe.json]
"""
import argparse
import hashlib
import json
import os
import socket
import struct
import sys
import threading
import time
from multiprocessing import Process, Queue

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))
from omunta.research import space_tickets as T  # noqa: E402

DOMAIN = b"OMUNTA/v0.32/pocc-probe"
CHUNK = 16 * 1024


def expected(nonce: bytes, pid: int, n: int) -> bytes:
    return hashlib.shake_256(DOMAIN + nonce + struct.pack(">I", pid)).digest(n)


class Bucket:
    """Token bucket shared by all provers of one group (bytes per second)."""

    def __init__(self, rate_Bps: float, burst: int = CHUNK):
        self.rate, self.burst, self.tokens, self.t, self.lock = rate_Bps, burst, float(burst), time.monotonic(), threading.Lock()

    def take(self, n: int):
        while True:
            with self.lock:
                now = time.monotonic()
                self.tokens = min(self.burst, self.tokens + (now - self.t) * self.rate)
                self.t = now
                if self.tokens >= n:
                    self.tokens -= n
                    return
                wait = (n - self.tokens) / self.rate
            time.sleep(wait)


def _recv_exact(s, n):
    buf = bytearray()
    while len(buf) < n:
        c = s.recv(min(1 << 20, n - len(buf)))
        if not c:
            raise ConnectionError
        buf += c
    return bytes(buf)


def prover_group(port: int, pids: list, uplink_bps: float, probe_bytes: int, rounds: int):
    """One process = one uplink. Each prover answers ``rounds`` nonces."""
    bucket = Bucket(uplink_bps / 8)

    def run(pid):
        with socket.create_connection(("127.0.0.1", port)) as s:
            s.sendall(struct.pack(">I", pid))
            for _ in range(rounds):
                nonce = _recv_exact(s, 32)
                data = expected(nonce, pid, probe_bytes)
                for i in range(0, len(data), CHUNK):
                    part = data[i:i + CHUNK]
                    bucket.take(len(part))
                    s.sendall(part)
    ts = [threading.Thread(target=run, args=(p,)) for p in pids]
    for t in ts:
        t.start()
    for t in ts:
        t.join()


def probe_window(conns: dict, pids: list, probe_bytes: int, window: float) -> dict:
    """Send nonces to ``pids`` at once, collect responses in parallel threads."""
    res = {}
    start = time.monotonic()

    def collect(pid):
        s = conns[pid]
        nonce = os.urandom(32)
        s.sendall(nonce)
        data = _recv_exact(s, probe_bytes)
        dt = time.monotonic() - start
        ok = hashlib.sha3_256(data).digest() == hashlib.sha3_256(expected(nonce, pid, probe_bytes)).digest()
        res[pid] = {"seconds": round(dt, 3), "pass": bool(ok and dt <= window)}
    ts = [threading.Thread(target=collect, args=(p,)) for p in pids]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return res


def experiment(n: int, uplink_bps: float, probe_bytes: int, window: float, mode: str) -> dict:
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(64)
    port = srv.getsockname()[1]
    pids = list(range(n))
    rounds = 1
    p = Process(target=prover_group, args=(port, pids, uplink_bps, probe_bytes, rounds))
    p.start()
    conns = {}
    for _ in pids:
        c, _ = srv.accept()
        conns[struct.unpack(">I", _recv_exact(c, 4))[0]] = c
    if mode == "concurrent":
        res = probe_window(conns, pids, probe_bytes, window)
    else:
        res = {}
        for pid in pids:
            res.update(probe_window(conns, [pid], probe_bytes, window))
    p.join(60)
    for c in conns.values():
        c.close()
    srv.close()
    times = sorted(r["seconds"] for r in res.values())
    return {"mode": mode, "provers": n, "uplink_mbps": uplink_bps / 1e6, "probe_bytes": probe_bytes, "window_s": window,
            "passed": sum(r["pass"] for r in res.values()), "fastest_s": times[0], "slowest_s": times[-1],
            "predicted_max": T.per_ticket_overhead_limit(uplink_bps, probe_bytes, window)}


def verify_cost(probe_bytes: int, reps: int = 20) -> float:
    t = time.perf_counter()
    for i in range(reps):
        hashlib.sha3_256(expected(bytes(32), i, probe_bytes)).digest()
    return (time.perf_counter() - t) / reps


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out")
    ap.add_argument("--uplink-mbps", type=float, default=30.0)
    a = ap.parse_args()
    up = a.uplink_mbps * 1e6
    v31 = int(1.75 * (1 << 20))                     # v0.30/v0.31 probe: 1.75 MiB in 5 s
    b0 = 5_000_000 * 5 // 8                          # PoCC B0 = 5 Mbit/s over the same 5 s window
    rows = []
    for probe in (v31, b0):
        lim = T.per_ticket_overhead_limit(up, probe, 5.0)
        for n in sorted({1, lim - 1, lim, lim + 1, lim + 4}):
            rows.append(experiment(n, up, probe, 5.0, "concurrent"))
        rows.append(experiment(lim + 4, up, probe, 5.0, "sequential"))
    doc = {"tool": "tools/v32/pocc_probe.py", "label": "MEASURED on loopback with an EMULATED shared uplink",
           "uplink_mbps": a.uplink_mbps,
           "probe_rate_mbps": {"v31_1.75MiB_per_5s": round(v31 * 8 / 5 / 1e6, 3), "pocc_b0": 5.0},
           "verify_seconds_per_probe": {"v31": round(verify_cost(v31), 4), "pocc_b0": round(verify_cost(b0), 4)},
           "rows": rows}
    text = json.dumps(doc, indent=1)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
