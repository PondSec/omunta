"""Simulated v23 vs v24 dissemination under random message loss (v0.24 engine resends its own messages once per view).

    python tools/v24/loss_compare.py --output research/v24/loss-compare.json
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "..", "src"), os.path.join(HERE, "..", "..", "tests", "v19")]
from simkit import Net  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=80)
    ap.add_argument("--output")
    a = ap.parse_args()
    rows = []
    for loss in (0.0, 0.03, 0.05, 0.10, 0.20):
        for routing in ("v23", "v24"):
            for seed in (4, 5, 6):
                n = Net((4, 3), seed=seed, loss=loss)
                for nd in n.net.nodes.values():
                    nd.engine.routing = routing
                n.run(a.seconds)
                rows.append({"kind": "simulated", "loss": loss, "routing": routing, "seed": seed,
                             "guardians": 7, "sim_seconds": a.seconds,
                             "common_step": min(s for s, _ in n.heads().values()), "agree": n.agree(),
                             "view_changes": sum(nd.engine.stats["views"] for nd in n.net.nodes.values())})
                print(json.dumps(rows[-1]), flush=True)
    if a.output:
        with open(a.output, "w") as f:
            json.dump(rows, f, indent=1)


if __name__ == "__main__":
    main()
