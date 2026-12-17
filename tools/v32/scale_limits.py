#!/usr/bin/env python3
"""SCALE-001a/b/d: reproduce the size limits with real ML-DSA-65 signatures.

For each guardian count N it builds, with fresh throw-away keys,
  * one Full-Node delivery receipt exactly as core.rewards.delivery checks it
    (full-node signature + guardian acknowledgments [[seat, sig], ...]) with
    the minimum quorum T = N - floor((N-1)/3) and with all N acknowledgments,
  * a quorum certificate signature list with T and with N signatures,
and measures the canonical wire bytes (core.codec.encode). It compares the
measurement with the analytic bound core.rewards.delivery_task_bound and
reports how many receipts fit into half a frame (MAX_WIRE // 2), the room the
genesis check reserves for receipts.

Nothing here changes a limit. Output: JSON (stdout or --out).
Usage: PYTHONPATH=src python tools/v32/scale_limits.py --sizes 28,56,84,140,196,308 --out research/v32/scale_limits.json
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import time

from omunta.core import pq
from omunta.core.codec import MAX_WIRE, H, encode
from omunta.core.quorum import MAX_SEATS, bft_threshold
from omunta.core.rewards import DOMAIN, MAX_TASKS, delivery_message, delivery_task_bound

DEFAULT_SIZES = (28, 56, 84, 140, 196, 308)


def seat_name(i: int, n: int) -> str:
    # realistic 7-region naming, e.g. "r3-s017"; at most 32 chars allowed
    return f"r{i % 7}-s{i // 7:03d}"


def measure(n: int, keys: list) -> dict:
    seats = sorted(seat_name(i, n) for i in range(n))
    t = bft_threshold(n)
    op_pub, op_seed = pq.keypair()
    op = H(["op", op_pub])
    content = H(["content", n])
    cfg = H(["config", n])
    m = delivery_message(H(["chain"]), H(["parent"]), 7, 9, op, content, cfg)
    full_sig = pq.sign(op_seed, m)
    ack_msg = [DOMAIN, "received", H(m)]
    acks = [[s, pq.sign(keys[i][1], ack_msg)] for i, s in enumerate(seats)]
    out = {"seats": n, "quorum_T": t}
    for label, k in (("T", t), ("N", n)):
        receipt = {"op": op, "content": content, "signature": full_sig, "acknowledgments": acks[:k]}
        rb = len(encode(receipt))
        qc_sigs = len(encode(acks[:k]))
        out[f"receipt_bytes_{label}"] = rb
        out[f"receipts_per_half_frame_{label}"] = (MAX_WIRE // 2) // rb
        out[f"qc_signature_list_bytes_{label}"] = qc_sigs
        out[f"qc_fits_frame_{label}"] = qc_sigs < MAX_WIRE
    out["analytic_worst_receipt"] = (n + 1) * (pq.DSA_SIG * 2 + 144) + 256
    out["analytic_task_bound"] = delivery_task_bound(n)
    out["analytic_bound_without_MAX_TASKS"] = (MAX_WIRE // 2) // out["analytic_worst_receipt"]
    out["analytic_is_upper_bound_of_measurement"] = out["analytic_worst_receipt"] >= out["receipt_bytes_N"]
    out["exceeds_MAX_SEATS"] = n > MAX_SEATS
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sizes", default=",".join(map(str, DEFAULT_SIZES)))
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    sizes = [int(x) for x in a.sizes.split(",")]
    t0 = time.time()
    keys = [pq.keypair() for _ in range(max(sizes))]
    rows = [measure(n, keys) for n in sizes]
    res = {
        "tool": "tools/v32/scale_limits.py",
        "environment": {"python": sys.version.split()[0], "platform": platform.platform(), "pq": pq.info()},
        "constants": {"MAX_WIRE": MAX_WIRE, "half_frame": MAX_WIRE // 2, "MAX_TASKS": MAX_TASKS,
                      "MAX_SEATS": MAX_SEATS, "DSA_SIG": pq.DSA_SIG, "standard_full_task_limit": 4},
        "rows": rows,
        "seconds": round(time.time() - t0, 2),
    }
    text = json.dumps(res, indent=1, sort_keys=True)
    if a.out:
        open(a.out, "w").write(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
