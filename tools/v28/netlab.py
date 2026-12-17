"""Run v0.28 Q7 network scenarios (tests/v28/q7_netlab.py) and write one
JSON result per run. Each run uses a fresh temporary directory (own SQLite
ledgers and signer journals per node) and a fresh process.

    PYTHONPATH=src python tools/v28/netlab.py v28-q7:17:222 v26-decentralized:17:222 \
        --out research/v28/netlab

Scenario names: 222 2221 44 441 332 2222 clean split succ-before succ-after.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def one(spec, out):
    profile, seed, scenario = spec.split(":")
    sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "tests", "v23"), os.path.join(ROOT, "tests", "v28")]
    import pathlib
    import q7_netlab
    with tempfile.TemporaryDirectory(prefix="q7net-") as d:
        t = time.time()
        try:
            res = q7_netlab.run(profile, int(seed), scenario, pathlib.Path(d))
            res["error"] = None
        except AssertionError as e:
            res = {"profile": profile, "seed": int(seed), "scenario": scenario, "error": f"assertion: {e}"}
        res["wall_total_s"] = round(time.time() - t, 1)
    with open(os.path.join(out, f"{profile}-{seed}-{scenario}.json"), "w") as f:
        json.dump(res, f, indent=1, default=str, sort_keys=True)
    print(json.dumps({k: res.get(k) for k in ("profile", "seed", "scenario", "advanced", "paid", "unique", "error",
                                               "wall_total_s")}), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("specs", nargs="+")
    ap.add_argument("--out", default=os.path.join(ROOT, "research", "v28", "netlab"))
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--single", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.single or (a.jobs == 1 and len(a.specs) == 1):
        for s in a.specs:
            one(s, a.out)
        return
    running = []
    pending = list(a.specs)
    while pending or running:
        while pending and len(running) < a.jobs:
            s = pending.pop(0)
            running.append(subprocess.Popen([sys.executable, __file__, "--single", "--out", a.out, s]))
        for p in list(running):
            if p.poll() is not None:
                running.remove(p)
        time.sleep(2)


if __name__ == "__main__":
    main()
