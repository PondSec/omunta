#!/usr/bin/env python3
"""VAULT-001c: compare vault fragment variants 5/7, 8/14, 20/50, 34/85.

Model values (src/omunta/research/vault_variants.py) plus a local codec
measurement: a synthetic 4 MiB file is encrypted-size padded, RS-encoded with
the v0.31 codec (storage_market.rs_encode), n-k fragments are dropped and the
file is rebuilt from the remaining k (median of 3 runs). Labels: MODEL for
probabilities and traffic, MEASURED (local CPU) for codec times.

Usage: python tools/v32/vault_variants.py [--out research/v32/vault_variants.json]
"""
import argparse
import json
import os
import platform
import random
import statistics
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))
from omunta.research import storage_market as SM  # noqa: E402
from omunta.research import vault as V  # noqa: E402
from omunta.research import vault_variants as VV  # noqa: E402

FILE = 4 * 1024 * 1024
AVAIL = (0.95, 0.98, 0.99)
DEPART = (0.001, 0.003)          # per holder and day
REPAIR_DAYS = (1, 7)
REGION_DOWN = (0.01, 0.05)
LINK = {"down_bps": 50e6, "up_bps": 10e6}   # household link assumption, not measured


def codec(k, n):
    data = random.Random(f"vault/{k}/{n}").randbytes(FILE)
    data = data + bytes((-len(data)) % k)
    enc, dec = [], []
    for _ in range(3):
        t = time.perf_counter()
        frags = SM.rs_encode(data, k, n)
        enc.append(time.perf_counter() - t)
        keep = random.Random(len(enc)).sample(range(n), k)          # n-k fragments lost
        t = time.perf_counter()
        out = SM.rs_decode({i: frags[i] for i in keep}, k, n)
        dec.append(time.perf_counter() - t)
        assert out == data
    return {"encode_s": round(statistics.median(enc), 3), "decode_from_k_s": round(statistics.median(dec), 3)}


def row(k, n):
    return {
        "variant": f"{k}/{n}", "k": k, "n": n,
        "storage_factor": round(n / k, 3), "tolerated_losses": n - k,
        "unavailable": {str(a): VV.unavailable(k, n, a) for a in AVAIL},
        "annual_loss": {f"d={d},repair={r}d": VV.loss_probability(k, n, d, r) for d in DEPART for r in REPAIR_DAYS},
        "region_loads": VV.region_loads(n), "regions_survivable": VV.regions_survivable(k, n),
        "unreachable_region_outages": {f"q={q},a={a}": VV.unreachable_with_regions(k, n, q, a)
                                       for q in REGION_DOWN for a in (0.98,)},
        "lost_if_operator_vanishes": {str(s): V.correlated_risk(k, n, operator_share=s)["lost_if_operator_vanishes"]
                                      for s in (0.1, 0.2, 0.33)},
        "repair": VV.repair_traffic(k, n, FILE),
        "repair_network_s": round(VV.repair_seconds(k, FILE, **LINK), 3),
        "codec_local": codec(k, n),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out")
    a = ap.parse_args()
    doc = {"tool": "tools/v32/vault_variants.py", "file_bytes": FILE, "regions": VV.REGIONS, "link": LINK,
           "machine": platform.machine(), "python": platform.python_version(),
           "rows": [row(k, n) for k, n in VV.VARIANTS]}
    text = json.dumps(doc, indent=1)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
