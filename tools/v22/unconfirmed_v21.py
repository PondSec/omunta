"""Break the 108 unconfirmed assignments of the v0.21 soak down by observation window and node.

Input: research/v21/coverage.json (certified counters only; there is no per-assignment record).
    python tools/v22/unconfirmed_v21.py research/v21/coverage.json
"""
import json
import sys


def main(path):
    d = json.load(open(path))
    total = sum(d["assigned"].values()) - sum(d["delivered"].values())
    windows = {}
    for w, rows in sorted(d["daily_assigned_delivered"].items(), key=lambda x: int(x[0])):
        gaps = {k[:8]: a - b for k, (a, b) in rows.items() if a != b}
        windows[w] = {"assigned": sum(a for a, _ in rows.values()), "missing": sum(gaps.values()),
                      "nodes_with_gap": len(gaps), "gap_histogram": {str(g): list(gaps.values()).count(g)
                                                                    for g in sorted(set(gaps.values()))},
                      "nodes": gaps}
    out = {"verified_steps": d["verified_steps"], "assigned": sum(d["assigned"].values()),
           "delivered": sum(d["delivered"].values()), "unconfirmed": total, "windows": windows,
           "per_assignment_records": False}
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1])
