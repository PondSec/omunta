#!/usr/bin/env python3
"""POCC-002 multi-process probe: one global window, separate OS processes.

Processes (multiprocessing, spawn):
* ``probers`` (default 3, POCC-002a) **prober** processes (TCP servers). Each
  receives 1/k of every prover's stream and attests k times its measured rate.
  After every expected prover is connected a prober sends all of them a fresh
  nonce after a barrier, with a shared monotonic window origin t0. A prover's credited
  rate counts only bytes that arrive in [t0 + L, t0 + L + T] (L = lead-in,
  T = window). Every received byte must equal SHAKE-256(domain | nonce | id),
  so nothing can be precomputed.
* one **uplink relay** per physical uplink: forwards prover -> prober through
  one shared FIFO reservation queue at the uplink rate (the emulated upload). Several
  provers behind the same relay share that uplink, whatever groups they declare.
* one **prover** per credential.

``run(scenario)`` returns per-prober and median rates and, per declared
group, the claims and the k totals that the assigned prober seats sign in a
``pocc_epoch`` change. ``tests/v32/test_pocc_multiprocess.py`` feeds them
into the real registry. ``sequential=True`` probes every uplink group in its
own window one after another (the design the protocol rejects).

MEASURED on loopback with an emulated uplink; not a WAN measurement.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing as mp
import os
import socket
import threading
import time
from pathlib import Path

DOMAIN = b"OMUNTA/v0.32-pocc/probe-stream"
CHUNK = 16384


def stream(nonce: bytes, cid: str, n: int) -> bytes:
    return hashlib.shake_256(DOMAIN + nonce + cid.encode()).digest(n)


# ------------------------------------------------------------------ prover
def _prover_link(addr, j, cid, nbytes, pace_bps):
    s = socket.create_connection(addr)
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    s.sendall(f"{j}\n{cid}\n".encode())
    buf = b""
    while len(buf) < 32:
        part = s.recv(32 - len(buf))
        if not part:
            return
        buf += part
    data = stream(buf, cid, nbytes)
    t0 = time.monotonic()
    try:
        for i in range(0, nbytes, CHUNK):
            if pace_bps:
                ahead = i * 8 / pace_bps - (time.monotonic() - t0)
                if ahead > 0:
                    time.sleep(ahead)
            s.sendall(data[i:i + CHUNK])
        s.shutdown(socket.SHUT_WR)
        s.recv(1)
    except OSError:
        pass
    finally:
        s.close()


def prover(addr, cid, nbytes, ready, pace_bps=None, probers=1):
    """Streams ``nbytes`` in total, split evenly over the ``probers`` assigned
    probers (one TCP link each, POCC-002a); with ``pace_bps`` never faster than
    that total rate (a prover claiming B0 has no reason to send faster, and
    pacing is the best strategy for an attacker who probes its credentials in
    separate windows)."""
    links = [threading.Thread(target=_prover_link,
                              args=(addr, j, cid, nbytes // probers, pace_bps and pace_bps / probers))
             for j in range(probers)]
    for t in links:
        t.start()
    ready.set()
    for t in links:
        t.join()


# ------------------------------------------------------------------ relay
class Bucket:
    def __init__(self, rate_bps):
        self.rate = rate_bps / 8.0
        self.tail = None
        self.lock = threading.Lock()

    def take(self, n):
        # Reserve once instead of racing other threads for refilled tokens.
        # Bound catch-up after scheduler stalls to 50 ms. Sleep outside
        # the lock so flows can book slots even if a thread wakes late.
        with self.lock:
            now = time.monotonic()
            start = now if self.tail is None else max(self.tail, now - 0.050)
            self.tail = start + n / self.rate
            deadline = self.tail
        delay = deadline - time.monotonic()
        if delay > 0:
            time.sleep(delay)


def relay(listen_port, targets, rate_bps, ready):
    """One physical uplink: every link of every prover behind it shares one
    token bucket. The first line of a link names the prober index."""
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", listen_port))
    srv.listen(64)
    ready.set()
    bucket = Bucket(rate_bps)

    def pump_up(a, b):
        try:
            while True:
                d = a.recv(1024)
                if not d:
                    break
                bucket.take(len(d))
                b.sendall(d)
            b.shutdown(socket.SHUT_WR)
        except OSError:
            pass

    def pump_down(b, a):
        try:
            while True:
                d = b.recv(4096)
                if not d:
                    break
                a.sendall(d)
        except OSError:
            pass

    while True:
        a, _ = srv.accept()
        line = b""
        while not line.endswith(b"\n"):
            line += a.recv(1)
        b = socket.create_connection(targets[int(line)])
        for sk in (a, b):
            sk.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        threading.Thread(target=pump_up, args=(a, b), daemon=True).start()
        threading.Thread(target=pump_down, args=(b, a), daemon=True).start()


# ------------------------------------------------------------------ prober
def _receive(cid, c, nonce, lo, hi, timeout, clock=time.monotonic):
    got, before, inside = bytearray(), 0, 0
    c.settimeout(timeout)
    try:
        while True:
            d = c.recv(65536)
            now = clock()
            if not d:
                break
            if now < lo:
                before += len(d)
            elif now <= hi:
                inside += len(d)
            got += d
            if now > hi + 1:
                break
    except OSError:
        pass
    ok = bool(got) and bytes(got) == stream(nonce, cid, len(got))
    c.close()
    return {"bytes_before": before, "bytes_in_window": inside if ok else 0,
            "bytes_rejected": 0 if ok else inside, "bytes_after": len(got) - before - inside,
            "bytes": len(got), "content_ok": ok}


def prober(port, expected, lead, window, out_q, ready, barrier, origin):
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", port))
    srv.listen(256)
    ready.set()
    conns = {}
    while len(conns) < len(expected):
        c, _ = srv.accept()
        line = b""
        while not line.endswith(b"\n"):
            line += c.recv(1)
        conns[line[:-1].decode()] = c
    nonce = os.urandom(32)
    results = {}
    if barrier.wait(timeout=60) == 0:
        origin.value = time.monotonic()
    barrier.wait(timeout=60)
    t0 = origin.value
    for c in conns.values():
        c.sendall(nonce)
    lo, hi = t0 + lead, t0 + lead + window

    def read(cid, c):
        results[cid] = _receive(cid, c, nonce, lo, hi, lead + window + 5)

    ths = [threading.Thread(target=read, args=(cid, c)) for cid, c in conns.items()]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    out_q.put(results)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def _window(uplinks, b0, lead, window, ctx, probers):
    """One global window for {name: {"rate": bps, "creds": [...]}} measured by
    ``probers`` prober processes. Returns one result dict per prober."""
    procs, queues = [], []
    try:
        return _measure(uplinks, b0, lead, window, ctx, probers, procs, queues)
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            p.join(5)
            if p.is_alive():
                p.kill()
                p.join()
        for q in queues:
            q.close()


def _measure(uplinks, b0, lead, window, ctx, probers, procs, queues):
    creds = [c for u in uplinks.values() for c in u["creds"]]
    ports = []
    barrier, origin = ctx.Barrier(probers), ctx.Value("d", 0)
    for _ in range(probers):
        port, q, ev = free_port(), ctx.Queue(), ctx.Event()
        p = ctx.Process(target=prober, args=(port, creds, lead, window, q, ev, barrier, origin), daemon=True)
        queues.append(q)
        p.start()
        procs.append(p)
        if not ev.wait(10):
            raise TimeoutError(f"prober on port {port} did not start")
        ports.append(port)
    targets = [("127.0.0.1", port) for port in ports]
    # Supply data for the entire paced interval. At 1.02 B0 the old
    # B0-sized payload ran dry before the end of the measurement.
    pace = b0 * 1.02
    nbytes = int(pace * (lead + window) / 8) + probers * CHUNK
    for name, u in uplinks.items():
        rp = free_port()
        ev = ctx.Event()
        p = ctx.Process(target=relay, args=(rp, targets, u["rate"], ev), daemon=True)
        p.start()
        procs.append(p)
        if not ev.wait(10):
            raise TimeoutError(f"relay for {name} did not start")
        for cid in u["creds"]:
            ev2 = ctx.Event()
            pp = ctx.Process(target=prover, args=(("127.0.0.1", rp), cid, nbytes, ev2, pace, probers),
                             daemon=True)
            pp.start()
            procs.append(pp)
            if not ev2.wait(10):
                raise TimeoutError(f"prover for {cid} did not start")
    return [q.get(timeout=lead + window + 60) for q in queues]


def run(scenario: dict, *, b0: int, lead: float, window: float, sequential=False, probers=3) -> dict:
    """``scenario``: {uplink: {"rate": bps, "creds": {cid: group}}}. Each of the
    ``probers`` probers receives 1/k of every stream and attests k times its
    measured rate. Returns per-prober rates, their median per credential and,
    per declared group, the claims and the k attested totals (pocc_epoch)."""
    ctx = mp.get_context("spawn")
    ups = {n: {"rate": u["rate"], "creds": sorted(u["creds"])} for n, u in scenario.items()}
    if sequential:
        res = [dict() for _ in range(probers)]
        groups = sorted({g for u in scenario.values() for g in u["creds"].values()})
        for g in groups:                              # one window per declared group, one after another
            part = {n: {"rate": u["rate"], "creds": [c for c in sorted(u["creds"]) if u["creds"][c] == g]}
                    for n, u in scenario.items()}
            part = {n: u for n, u in part.items() if u["creds"]}
            for j, r in enumerate(_window(part, b0, lead, window, ctx, probers)):
                res[j].update(r)
    else:
        res = _window(ups, b0, lead, window, ctx, probers)
    per = [{cid: int(r["bytes_in_window"] * 8 * probers / window) for cid, r in rj.items()} for rj in res]
    rates = {cid: sorted(pj[cid] for pj in per)[probers // 2] for cid in per[0]}
    # attestation as signed in pocc_epoch: claimed rate per member (each
    # credential claims one unit, B0) and one measured group total per prober;
    # the registry takes the majority value and scales claims down when they
    # exceed total * 1000 / (1000 - tolerance)
    groups = {}
    for u in scenario.values():
        for cid, g in u["creds"].items():
            groups.setdefault(g, {})[cid] = b0
    att = {g: {"members": m, "reports": [sum(pj[c] for c in m) for pj in per]} for g, m in sorted(groups.items())}
    return {"rates": rates, "per_prober": per, "raw": res, "attestations": att, "sequential": sequential,
            "probers": probers,
            "processes": probers + len(scenario) + sum(len(u["creds"]) for u in scenario.values())}


SCENARIO_B0 = 4_000_000


def default_scenario(b0=SCENARIO_B0):
    """Honest single, honest household (declared shared group), Sybil with
    separate groups on one uplink, Sybil declaring one group for too many credentials."""
    return {
        "honest-a": {"rate": b0, "creds": {"A": "gA"}},
        "honest-b": {"rate": 2 * b0, "creds": {"B1": "gB", "B2": "gB"}},
        "sybil-c": {"rate": 2 * b0, "creds": {"C1": "gC1", "C2": "gC2", "C3": "gC3", "C4": "gC4"}},
        "sybil-d": {"rate": 2 * b0, "creds": {"D1": "gD", "D2": "gD", "D3": "gD"}},
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--lead", type=float, default=1.0)
    ap.add_argument("--window", type=float, default=5.0)
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[2] / "research/v32/sybil/multiprocess.json"))
    a = ap.parse_args(argv)
    runs = []
    for i in range(a.repeat):
        for seq in (False, True):
            r = run(default_scenario(), b0=SCENARIO_B0, lead=a.lead, window=a.window, sequential=seq)
            runs.append({k: r[k] for k in ("rates", "per_prober", "raw", "attestations", "sequential", "probers", "processes")})
            print(json.dumps({"run": i, "sequential": seq, "rates": r["rates"]}))
    out = {"label": "MEASURED (loopback, emulated uplinks via relay processes, separate OS processes)",
           "b0_bps": SCENARIO_B0, "lead_s": a.lead, "window_s": a.window, "scenario": default_scenario(), "runs": runs}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
