#!/usr/bin/env python3
"""Scaling measurements and deterministic communication model for AQ7 (v0.32).

Usage:  PYTHONPATH=src python3 tools/v32/scaling.py [--out research/v32/scaling] [--max-real 840]

Part A (MEASURED, this machine): ML-DSA-65 sign/verify rates (one process and a
process pool), real certificate sizes (encoded wire bytes) and full-certificate
verification time for each studied guardian count up to --max-real, epoch
engine finality round (all seats sign, the certificate is verified) and the
full reconfiguration certificate.

Part B (MODELLED): messages, bytes and verifications per consensus round for
all-to-all voting (current v0.19 engine pattern), deterministic collectors and
fan-out gossip, at the measured per-signature costs; frame-limit and bandwidth
thresholds. No signature is ever omitted: compact signer bitmaps index the
signatures; they never replace them.
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import platform
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))

from omunta.core import aq7, pq  # noqa: E402
from omunta.core.codec import MAX_WIRE, encode, H  # noqa: E402
from omunta.core.rewards import delivery_task_bound  # noqa: E402

SIZES = [28, 56, 84, 140, 196, 252, 308, 420, 560, 840, 1120, 2800, 5628]


def seed(i: int) -> bytes:
    import hashlib
    return hashlib.sha3_256(b"v32-scaling:%d" % i).digest()


def bench_sign_verify(k: int = 400) -> dict:
    s = seed(0)
    pub = pq.public_key(s)
    msgs = [["bench", i] for i in range(k)]
    t = time.perf_counter()
    sigs = [pq.sign(s, m) for m in msgs]
    sign_s = (time.perf_counter() - t) / k
    t = time.perf_counter()
    for m, g in zip(msgs, sigs):
        assert pq._backend_verify(pub, encode(m), g)
    ver_s = (time.perf_counter() - t) / k
    return {"sign_ms": sign_s * 1e3, "verify_ms": ver_s * 1e3, "sign_per_s": 1 / sign_s, "verify_per_s": 1 / ver_s,
            "sig_bytes": len(sigs[0]) // 2, "pub_bytes": len(pub) // 2, "backend": pq.info()}


def _verify_chunk(args):
    items = args
    ok = 0
    for pub, msg, sig in items:
        ok += pq._backend_verify(pub, bytes.fromhex(msg), sig)
    return ok


def parallel_verify(items, procs: int) -> tuple:
    chunks = [items[i::procs] for i in range(procs)]
    t = time.perf_counter()
    with mp.get_context("fork").Pool(procs) as pool:
        ok = sum(pool.map(_verify_chunk, chunks))
    return ok, time.perf_counter() - t


def wire_len(obj) -> int:
    """Canonical wire length; above MAX_WIRE encode() refuses, so measure the same JSON form."""
    try:
        return len(encode(obj))
    except Exception:
        return len(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode())


def real_certificate(N: int) -> dict:
    """T real signatures over one finality message, encoded as on the wire."""
    n = N // 7
    p = aq7.params(n)
    msg = ["OMUNTA/v0.19", "v32-finality", "chain", 0, 1, "ab" * 32, "cd" * 32]
    t = time.perf_counter()
    keys = [pq.public_key(seed(i)) for i in range(p.T)]
    keygen_s = time.perf_counter() - t
    t = time.perf_counter()
    sigs = [[f"r{i % 7}-s{i // 7}", pq.sign(seed(i), msg)] for i in range(p.T)]
    sign_s = time.perf_counter() - t
    sigs.sort()
    cert = {"sigs": sigs, "bitmap": format((1 << p.T) - 1, "x")}
    wire = wire_len(cert)
    m = encode(msg)
    t = time.perf_counter()
    ok = sum(pq._backend_verify(k, m, s) for k, (_, s) in zip(keys, sorted(sigs, key=lambda x: int(x[0].split("-s")[1]) * 7 + int(x[0][1]))))
    seq_s = time.perf_counter() - t
    items = [(k, m.hex(), s) for k, (_, s) in zip(keys, sorted(sigs, key=lambda x: int(x[0].split("-s")[1]) * 7 + int(x[0][1])))]
    pok, par_s = parallel_verify(items, min(4, os.cpu_count() or 1))
    config_wire = wire_len({"keys": [[f"s{i}", pq.public_key(seed(0))] for i in range(N)]})
    return {"N": N, "n": n, "T": p.T, "cert_wire_bytes": wire, "cert_fits_frame": wire <= MAX_WIRE,
            "config_keys_wire_bytes": config_wire, "config_fits_frame": config_wire <= MAX_WIRE,
            "sign_all_T_s": round(sign_s, 3), "verify_seq_s": round(seq_s, 3), "verify_par4_s": round(par_s, 3),
            "valid_seq": ok, "valid_par": pok, "keygen_s": round(keygen_s, 3)}


def epoch_engine_round(n: int) -> dict:
    """Real epoch-engine finality round: N guardians sign one block, the node verifies it."""
    sys.path.insert(0, os.path.join(ROOT, "tests", "v32"))
    import tempfile
    import epoch_lab as L
    lab = L.Lab(n, max_candidates_per_region=n, workdir=tempfile.mkdtemp(prefix="v32scale-"))
    times = []
    for _ in range(3):
        t = time.perf_counter()
        b = lab.next_block()
        cert = lab.finalize(b)
        t1 = time.perf_counter()
        lab.node.accept_block(b, cert)
        t2 = time.perf_counter()
        times.append((t1 - t, t2 - t1))
    return {"N": 7 * n, "sign_all_s": round(statistics.median(x for x, _ in times), 3),
            "verify_apply_s": round(statistics.median(y for _, y in times), 3),
            "cert_signers": len(cert), "cert_wire_bytes": len(encode(cert))}


def model(N: int, bench: dict, upload_bps: list) -> dict:
    n = N // 7
    p = aq7.params(n)
    sig = bench["sig_bytes"] * 2 + 40            # hex on the wire + seat id and framing (JSON)
    vote = sig + 200
    qc = p.T * sig + 300
    ver = bench["verify_ms"] / 1e3
    phases = 3
    out = {"N": N, "T": p.T}
    # all-to-all (every guardian sends its vote to every guardian, every phase)
    a2a_msgs = phases * N * (N - 1)
    a2a_up = phases * (N - 1) * vote
    a2a_ver = phases * (N - 1)
    # deterministic collectors (c = 3): votes to collectors, collectors broadcast the QC
    c = 3
    col_msgs = phases * (N * c + c * (N - 1))
    col_up_member = phases * c * vote
    col_up_collector = phases * (N - 1) * qc
    col_ver_member = phases * p.T              # verifies each received QC fully (no shortcut)
    col_ver_collector = phases * (N - 1)
    # gossip of the QC with fan-out f (each node forwards the QC to f peers once)
    f = 8
    gos_up = phases * (c * vote + f * qc)
    out.update({
        "all_to_all": {"messages_per_round": a2a_msgs, "upload_bytes_per_guardian": a2a_up,
                       "verifications_per_guardian": a2a_ver, "verify_cpu_s": a2a_ver * ver,
                       "total_bytes": a2a_msgs * vote},
        "collectors_c3": {"messages_per_round": col_msgs, "upload_member": col_up_member,
                          "upload_collector": col_up_collector, "verify_member": col_ver_member,
                          "verify_collector": col_ver_collector,
                          "verify_cpu_member_s": col_ver_member * ver, "qc_bytes": qc,
                          "qc_fits_frame": qc <= MAX_WIRE, "total_bytes": phases * (N * c * vote + c * (N - 1) * qc)},
        "gossip_f8": {"upload_per_guardian": gos_up, "total_bytes": N * gos_up, "hops": max(1, (N.bit_length() + 2) // 3)},
    })
    lat = {}
    for u in upload_bps:
        lat[str(u)] = {"all_to_all_s": a2a_up * 8 / u + a2a_ver * ver,
                       "collector_s": col_up_collector * 8 / u + col_ver_member * ver + col_ver_collector * ver,
                       "gossip_s": out["gossip_f8"]["hops"] * (f * qc * 8 / u + p.T * ver)}
    out["finality_lower_bound_s"] = lat
    out["delivery_tasks_per_round"] = delivery_task_bound(N)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "research", "v32", "scaling"))
    ap.add_argument("--max-real", type=int, default=5628)
    ap.add_argument("--max-engine", type=int, default=308)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()
    res = {"tool": "tools/v32/scaling.py", "python": sys.version.split()[0], "platform": platform.platform(),
           "cpus": os.cpu_count(), "max_wire": MAX_WIRE}
    res["bench"] = bench_sign_verify()
    print(json.dumps(res["bench"]), flush=True)
    res["certificates"] = []
    for N in SIZES:
        if N <= a.max_real:
            r = real_certificate(N)
            res["certificates"].append(r)
            print(json.dumps(r), flush=True)
    res["epoch_engine"] = []
    for N in SIZES:
        if N <= a.max_engine:
            r = epoch_engine_round(N // 7)
            res["epoch_engine"].append(r)
            print(json.dumps(r), flush=True)
    ups = [5_000_000, 50_000_000, 1_000_000_000]
    res["model"] = [model(N, res["bench"], ups) for N in SIZES]
    first = {}
    for m in res["model"]:
        if "delivery" not in first and m["delivery_tasks_per_round"] == 0:
            first["delivery"] = m["N"]
        if "qc_frame" not in first and not m["collectors_c3"]["qc_fits_frame"]:
            first["qc_frame"] = m["N"]
        if "a2a_5mbit_over_60s" not in first and m["finality_lower_bound_s"]["5000000"]["all_to_all_s"] > 60:
            first["a2a_5mbit_over_60s"] = m["N"]
        if "collector_5mbit_over_60s" not in first and m["finality_lower_bound_s"]["5000000"]["collector_s"] > 60:
            first["collector_5mbit_over_60s"] = m["N"]
    for c in res["certificates"]:
        if "config_frame" not in first and not c["config_fits_frame"]:
            first["config_frame"] = c["N"]
    res["first_limits"] = first
    res["seconds"] = round(time.time() - t0, 1)
    with open(os.path.join(a.out, "scaling.json"), "w") as f:
        json.dump(res, f, indent=1, sort_keys=True)
    print(json.dumps(first, indent=1))


if __name__ == "__main__":
    main()
