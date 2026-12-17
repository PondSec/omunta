#!/usr/bin/env python3
"""Extract the small, label-carrying summary that the explorer shows from the
stored research results (research/v32/sizing/sizing.json). Reproducible:

    PYTHONPATH=src python3 tools/v32/build_ui_data.py
"""
import hashlib
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src = os.path.join(ROOT, "research", "v32", "sizing", "sizing.json")
dst = os.path.join(ROOT, "src", "omunta", "v32", "data", "sizing_summary.json")
with open(src, "rb") as f:
    raw = f.read()
s = json.loads(raw)
req = {}
for row in s["binomial_table"]:
    req.setdefault(row["eps"], {})[row["f"]] = {"intersection_n": row["int"]["stable_n"], "blocking_n": row["blk"]["stable_n"],
                                                "beyond_studied_N": row.get("int_beyond_studied_N")}
out = {"label": "MODELLED", "source": "research/v32/sizing/sizing.json",
       "source_sha256": hashlib.sha256(raw).hexdigest(), "elections": s["elections"], "years": s["years"],
       "model": "binomial seat sampling, union bound over elections (no independence across elections assumed)",
       "required_n": req,
       "caveat": "Not valid under correlated adversaries (beta-binomial, operator blocks); see docs/v32/aq7/THIRTY_YEAR_MODEL.md"}
with open(dst, "w") as f:
    json.dump(out, f, indent=1, sort_keys=True)
print(dst)
