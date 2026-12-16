"""Reproduce the rotation sweep (OCGP section 5) and the cluster counterexamples.

    python tools/v23/rotation_sweep.py --max-M 80 --out research/v23/rotation-sweep.json
"""
import argparse
import json
import subprocess
import time

from omunta.ocgp.rotation import Rotation, cluster_exposure, sweep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-M", type=int, default=80)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t = time.time()
    res = sweep(a.max_M)
    res["seconds"] = round(time.time() - t, 2)
    res["commit"] = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    res["examples"] = [Rotation(*x).check_cycle() for x in [(32, 16, 2), (20, 4, 1), (7, 4, 1), (37, 32, 4)]]
    clusters = []
    for M, n, k in [(20, 4, 1), (32, 16, 2), (64, 16, 4)]:
        r = Rotation(M, n, k)
        for share in (0.1, 0.2, 0.25, 0.33):
            b = int(M * share)
            contiguous = cluster_exposure(r, set(range(b)))
            spread = cluster_exposure(r, set(range(0, M, max(1, M // max(1, b))))) if b else None
            clusters.append({"M": M, "n": n, "k": k, "bad": b, "contiguous": contiguous, "spread": spread})
    res["clusters"] = clusters
    res["limit"] = "Arithmetic only. Says nothing about BFT safety of any committee."
    with open(a.out, "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({k: res[k] for k in ("configurations", "election_periods", "seconds")}))


if __name__ == "__main__":
    main()
