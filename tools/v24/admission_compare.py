"""Simulated comparison of admission concepts A-D (see src/omunta/research/admission.py).

    python tools/v24/admission_compare.py --output research/v24/admission-compare.json
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src"))
from omunta.research import admission  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--output")
a = ap.parse_args()
out = {"16_seats_4_regions": admission.compare((4, 4, 4, 4)),
       "7_seats_1_region": admission.compare((7,)),
       "64_seats_4_regions": admission.compare((16, 16, 16, 16), runs=150)}
for name, block in out.items():
    print(name, block["geometry"])
    for r in block["rows"]:
        print(f"  {r['concept']} x={r['x']:.2f} block={r['median_elections_to_blocking']} "
              f"conflict={r['median_elections_to_conflict']} pB={r['p_blocking_within_horizon']} "
              f"pC={r['p_conflict_within_horizon']} veto={r['veto_seats']} wait={r['honest_wait_q8_c1']}")
if a.output:
    with open(a.output, "w") as f:
        json.dump(out, f, indent=1)
