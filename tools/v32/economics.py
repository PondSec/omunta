#!/usr/bin/env python3
"""Economic security model for PoCC + Adaptive Q7 (v0.32).

Usage:  PYTHONPATH=src python3 tools/v32/economics.py [--out research/v32/economics]

Every output field carries one of the labels
  PROVEN    follows mathematically from protocol rules
  MEASURED  measured in this repository (lab, not field)
  MODELLED  computed from a stated model
  ASSUMED   an input assumption (prices, behaviour, distributions)
  UNKNOWN   not determinable (e.g. OMT market value)

No OMT price is assumed. Future rewards are never treated as guaranteed
income. The provable monetary lower bound on attack cost is 0 (see
``proven_monetary_bound``) and is reported as such.
"""
from __future__ import annotations

import json
import math
import os
import platform
import sys
import time
from fractions import Fraction

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))

from omunta.core import aq7  # noqa: E402
from omunta.core import params as PR  # noqa: E402
from omunta.v32 import controller as C  # noqa: E402
from omunta.v32 import pocc as PO  # noqa: E402

SIZES = [100, 500, 1_000, 5_000, 10_000, 50_000, 100_000, 500_000, 1_000_000]
GIB = PO.GIB
TIB = 1 << 40
ROUNDS_PER_YEAR = Fraction(36525 * 86400, 100 * PR.ROUND_SECONDS)

# ASSUMED input scenarios (EUR, 2026 price level, not field data)
PRICES = {
    "low": {"eur_per_tib_month": 1.5, "eur_per_mbit_month": 0.2, "eur_per_kwh": 0.10, "watts_per_unit": 3.0},
    "mid": {"eur_per_tib_month": 4.0, "eur_per_mbit_month": 1.0, "eur_per_kwh": 0.25, "watts_per_unit": 5.0},
    "high": {"eur_per_tib_month": 10.0, "eur_per_mbit_month": 4.0, "eur_per_kwh": 0.40, "watts_per_unit": 8.0},
}
# household mix of PoCC units per participant (ASSUMED) and professional scale discount
UNIT_MIX = [(1, 0.55), (2, 0.25), (4, 0.15), (8, 0.05)]
PRO_COST_FACTOR = 0.35          # ASSUMED: data-centre cost per unit relative to households
HW_DECLINE = [0.0, 0.10, 0.20]  # ASSUMED yearly price decline of storage/bandwidth


def emission_by_year(years: int = 30) -> list:
    """Exact OMT emission per year from the normative schedule (PROVEN)."""
    out = []
    for y in range(years):
        start = int(ROUNDS_PER_YEAR * y)
        end = int(ROUNDS_PER_YEAR * (y + 1))
        atoms = PR.scheduled_between(start, end)
        guardian = atoms * PR.V24_GUARDIAN_SHARE // 100
        reserve = guardian * PR.RESERVE_PERCENT // 100
        out.append({"year": y + 1, "emission_omt": atoms / PR.ATOMS, "guardian_omt": guardian / PR.ATOMS,
                    "reserve_locked_omt": reserve / PR.ATOMS, "label": "PROVEN"})
    return out


def mean_units() -> float:
    return sum(u * w for u, w in UNIT_MIX)


def per_unit_month_cost(pr: dict, p: PO.PoCCParams) -> float:
    storage = p.s0_bytes / TIB * pr["eur_per_tib_month"]
    bw = p.b0_bps / 1e6 * pr["eur_per_mbit_month"]
    energy = pr["watts_per_unit"] * 24 * 30.44 / 1000 * pr["eur_per_kwh"]
    return storage + bw + energy


def committee_for_pool(P: int, pol: C.Policy) -> int:
    """Largest ladder n whose pool requirement (pool_factor * n per region) fits P participants
    with the mean unit count, evenly spread over 7 regions (MODELLED)."""
    units_per_region = P * mean_units() / 7
    best = None
    for n in pol.ladder:
        if units_per_region >= pol.pool_factor * n:
            best = n
    return best


def tolerable_fraction(n: int, budget_log10: float, table: dict) -> str | None:
    """Largest studied adversary fraction whose required n (eps=1 %, binomial, E_int) is <= n."""
    best = None
    for f, req in table.items():
        if req is not None and req <= n:
            if best is None or Fraction(f) > Fraction(best):
                best = f
    return best


def load_sizing() -> dict:
    path = os.path.join(ROOT, "research", "v32", "sizing", "sizing.json")
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        s = json.load(f)
    out = {}
    for row in s["binomial_table"]:
        if row["eps"] == "1/100":
            out[row["f"]] = row["int"]["stable_n"]
    return out


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "research", "v32", "economics"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()
    p = PO.PoCCParams()
    pol = C.Policy()
    req = load_sizing()
    res = {"tool": "tools/v32/economics.py", "python": sys.version.split()[0], "platform": platform.platform(),
           "labels": ["PROVEN", "MEASURED", "MODELLED", "ASSUMED", "UNKNOWN"],
           "assumed_prices_eur": PRICES, "assumed_unit_mix": UNIT_MIX, "assumed_pro_cost_factor": PRO_COST_FACTOR,
           "pocc_params": p.wire(), "pocc_compatibility": p.compatibility()}
    res["proven_monetary_bound"] = {
        "value_eur": 0, "label": "PROVEN",
        "reason": "The protocol fixes resource quantities (S0, B0, probation), not prices. An attacker who already "
                  "owns idle storage and uplink pays no marginal cost; therefore no positive monetary lower bound "
                  "follows from the rules. All euro figures below are MODELLED from ASSUMED prices."}
    res["omt"] = {"value": None, "label": "UNKNOWN", "note": "No OMT market value is assumed; rewards appear in OMT only."}
    res["emission"] = emission_by_year(30)
    res["emission_total_30y_omt"] = sum(r["emission_omt"] for r in res["emission"])
    rows = []
    for P in SIZES:
        units = P * mean_units()
        n = committee_for_pool(P, pol)
        f_tol = tolerable_fraction(n, None, req) if n else None
        row = {"participants": P, "label_participants": "ASSUMED",
               "honest_units": units, "label_units": "MODELLED",
               "honest_bound_storage_tib": units * p.s0_bytes / TIB,
               "honest_bound_upload_gbit": units * p.b0_bps / 1e9,
               "committee_n": n, "guardians": None if n is None else 7 * n,
               "studied_f_tolerated_eps_1pct": f_tol, "label_committee": "MODELLED"}
        for f in ("0.1", "0.2", "0.25", "0.3"):
            ff = float(f)
            att_units = units * ff / (1 - ff)
            row[f"attacker_units_for_f_{f}"] = att_units
            row[f"attacker_storage_tib_f_{f}"] = att_units * p.s0_bytes / TIB
            row[f"attacker_upload_gbit_f_{f}"] = att_units * p.b0_bps / 1e9
            for sc, pr in PRICES.items():
                m = per_unit_month_cost(pr, p)
                q = att_units * m * (p.probation_epochs / 30.44)
                row[f"qualification_cost_eur_{sc}_f_{f}"] = q
                row[f"qualification_cost_eur_{sc}_f_{f}_pro"] = q * PRO_COST_FACTOR
                row[f"running_cost_eur_month_{sc}_f_{f}"] = att_units * m
        rows.append(row)
    res["by_network_size"] = rows
    # reserve per seat (OMT) in year y for a committee of N seats (PROVEN given N)
    res["reserve_per_seat_omt"] = [
        {"year": r["year"], **{str(N): r["reserve_locked_omt"] * Fraction(PR.LOCK_ROUNDS, int(ROUNDS_PER_YEAR)).__float__() / N
                               for N in (28, 84, 308, 840)}, "label": "PROVEN"}
        for r in res["emission"]]
    # hardware price decline: cost of sustaining a fixed attacker share at P=10_000 over 30 years
    dec = []
    P = 10_000
    units = P * mean_units()
    for d in HW_DECLINE:
        m0 = per_unit_month_cost(PRICES["mid"], p)
        yearly = [units * 0.25 / 0.75 * m0 * 12 * (1 - d) ** y for y in range(30)]
        dec.append({"decline": d, "attacker_f_0.25_eur_year1": yearly[0], "eur_year30": yearly[-1],
                    "eur_30y_total": sum(yearly), "label": "MODELLED"})
    res["hardware_decline_P10000"] = dec
    res["notes"] = {
        "reserve": "The 46 % reserve is delayed remuneration and is confiscated on certified misconduct; it gives no "
                   "vote, seat or selection weight (PROVEN by code: core/reserve.py is read only by release rules).",
        "low_load": "With few participants the pool supports only small committees; the studied adversary fraction "
                    "that the risk target tolerates shrinks accordingly (MODELLED).",
        "concentration": "A professional operator with PRO_COST_FACTOR pays a fraction of household cost per unit "
                         "(ASSUMED) and so obtains proportionally more units per euro.",
    }
    res["seconds"] = round(time.time() - t0, 2)
    with open(os.path.join(a.out, "economics.json"), "w") as f:
        json.dump(res, f, indent=1, sort_keys=True)
    for r in rows:
        print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()
               if k in ("participants", "honest_units", "honest_bound_storage_tib", "committee_n",
                        "studied_f_tolerated_eps_1pct", "qualification_cost_eur_mid_f_0.25")})


if __name__ == "__main__":
    main()
