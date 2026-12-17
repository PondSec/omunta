"""Reconciliation of the v0.25 long-term reserve figures (ANALYSIS + REGISTRY CHECK).

Checks the derivation of the four headline numbers of v0.25
(286,156.8 / 95,385.6 / 35,769.6 / 2,014.10 OMT), separates lock period,
epoch, evidence window, concurrently open obligations and the reserve that is
actually held by the *active* guardians, and validates the two structural
findings on the real consensus code (``Registry`` + ``ReserveBook``,
profile ``v25-secure``, accelerated horizons):

1. the current-epoch binding follows b_e = X_e - b_(e-1) - b_(e-2)
   (three obligations open at each epoch start because the deadline is
   inclusive), i.e. one third of the locked reserve in steady state and
   3-periodic, not constant;
2. under binding terms the locked reserve belongs to every credential that
   held a mandate during the lock period, so the active guardians hold only
   about n/M of it (M = rotating pool) – the v0.25 year-1 coalition figure
   assumes a static guardian set (M = n).

    python tools/v26/esi_reconcile.py --out research/v26/esi-reconciliation.json
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from fractions import Fraction

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "tests", "v23")]

from omunta.core import params as P  # noqa: E402
from omunta.econ import esi as E  # noqa: E402
from omunta.research.geom26 import Geo, study_geometry  # noqa: E402

ATOMS = P.ATOMS
L = W = 288
P_CONS = Fraction(900924367, 1000000000)


def omt(x) -> float:
    return round(float(Fraction(x) / ATOMS), 4)


def headline() -> dict:
    per_round = P.INITIAL_REWARD                      # 20 OMT
    guardian_day = per_round * 288 * 60 // 100       # 60 % guardian share
    locked_day = guardian_day * 46 // 100
    X = locked_day * (P.LOCK_ROUNDS // 288)           # 180 days
    epoch = X // 3
    g16 = study_geometry(16)
    mc = g16.min_conflict
    coalition = epoch * mc // 16
    cov = E.maximum_covered_gain(R=coalition, C=0, P=P_CONS, V=Fraction(5, 8), target=10).atoms
    return {"guardian_budget_per_day": omt(guardian_day), "locked_inflow_per_day": omt(locked_day),
            "lock_days": P.LOCK_ROUNDS // 288, "X_locked_total": omt(X), "current_epoch_bound": omt(epoch),
            "min_conflict_16": mc, "coalition_reserve_16": omt(coalition), "covered_gain_V58": omt(cov),
            "v25_reported": {"X": 286156.8, "epoch": 95385.6, "coalition": 35769.6, "covered": 2014.10},
            "arithmetic_consistent": [omt(X), omt(epoch), omt(coalition)] == [286156.8, 95385.6, 35769.6]
            and abs(omt(cov) - 2014.10) < 0.01}


def timeline() -> dict:
    """Separate time quantities (rounds and days at 300 s)."""
    return {
        "nominal_lock_rounds": P.LOCK_ROUNDS, "nominal_lock_days": P.LOCK_ROUNDS / 288,
        "obligation_epoch_rounds": L, "evidence_window_rounds": W,
        "obligation_lifetime_rounds": "epoch remainder + W, i.e. at most L + W = 576 (2 days)",
        "deadline_rule": "deadline = (e+1)L + W, released at the first step with rounds > deadline (inclusive)",
        "open_obligations_at_epoch_start": 3,
        "extra_hold_beyond_lock_rounds": "at most L + W = 576 (released only after both lock and deadline)",
        "lock_vs_inflow": "locked stock = 180 days of 46 % inflow; obligations re-bind the same stock daily",
    }


def recursion(days=400) -> dict:
    """b_e = X_e - b_(e-1) - b_(e-2) for linear growth then constant X (aggregate)."""
    day = P.INITIAL_REWARD * 288 * 60 // 100 * 46 // 100
    b = [0, 0]
    rows = []
    for d in range(days):
        X = day * min(d + 1, 180)
        be = X - b[-1] - b[-2]
        b.append(be)
        if d in (0, 1, 2, 3, 4, 5, 6, 178, 179, 180, 181, 182, 183, 364, 365, 366, 399):
            rows.append({"day": d, "X": omt(X), "b_current": omt(be), "ratio": round(be / X, 6) if X else None})
    tail = b[-3:]
    return {"rows": rows, "period3_tail": [omt(x) for x in tail], "sum_tail_equals_X": sum(tail) == day * 180}


def rotation_dilution(sizes=(16, 64, 202), pools=(16, 28, 100, 1000, 10000)) -> list:
    """Steady-state FIFO with equal tenure: a credential holds a mandate a
    share n/M of the time, so its locked reserve is X/M; the active coalition
    holds mc*X/M (epoch-exclusive: one third of that)."""
    X = P.INITIAL_REWARD * 288 * 60 // 100 * 46 // 100 * 180
    out = []
    for n in sizes:
        g = study_geometry(n)
        mc = g.min_conflict
        for M in pools:
            if M < n:
                continue
            per_cred = Fraction(X, M)
            R_epoch = per_cred * mc / 3
            R_conv = per_cred * mc
            row = {"seats": n, "pool_M": M, "min_conflict": mc, "locked_per_credential": omt(per_cred),
                   "coalition_epoch_exclusive": omt(R_epoch), "coalition_whole_locked": omt(R_conv),
                   "factor_vs_static": str(Fraction(n, M))}
            for name, V in (("V_static", g.v_static()), ("V_dynamic", g.v_dynamic())):
                cov = E.maximum_covered_gain(R=int(R_epoch), C=0, P=P_CONS, V=V, target=10).atoms
                row["covered_gain_" + name] = omt(cov)
            out.append(row)
    return out


def registry_check(rounds=1300) -> dict:
    """Real Registry + ReserveBook (v25-secure, accelerated): epoch binding
    recursion and the share of the locked reserve held by active guardians."""
    from ocgp_world import World
    Lr = 20
    w = World((4,), profile="v25-secure", admissions_per_election=16, obligation_rounds=Lr,
              evidence_window=Lr, lock_rounds=400)
    for _ in range(12):
        w.admit("r0")
    samples = []
    while w.reg.s["rounds"] < rounds:
        r0 = w.reg.s["rounds"]
        if w.reg.s["ocgp"]["plan"] is not None and w.reg.s["ocgp"]["freeze"] is None and r0 % 20 == 0:
            w.execute_plan()
        else:
            w.step()
        s = w.reg.s
        if s["rounds"] % Lr == 0 and s["rounds"] != r0:
            sm = w.reg.reserve.summary(s)
            active = [s["seats"][x]["occupant"] for x in w.reg.geometry.seats]
            locked_all = sum(o["locked"] for o in s["ops"].values())
            locked_active = sum(s["ops"][op]["locked"] for op in active)
            cur = sm["current_epoch_bound"]
            samples.append({"rounds": s["rounds"], "locked_all": locked_all, "locked_active": locked_active,
                            "current_bound_active": sum(cur.get(op, 0) for op in active),
                            "credentials_with_reserve": sum(1 for o in s["ops"].values() if o["locked"]),
                            "open": sm["open"]})
    w.reg.check_invariants()
    late = [x for x in samples if x["rounds"] >= 600]
    share = Fraction(sum(x["locked_active"] for x in late), sum(x["locked_all"] for x in late))
    bshare = Fraction(sum(x["current_bound_active"] for x in late), sum(x["locked_active"] for x in late))
    return {"profile": "v25-secure", "sizes": [4], "pool_M": 16, "obligation_rounds": Lr, "evidence_window": Lr,
            "lock_rounds": 400, "rounds": rounds, "samples": samples,
            "active_share_of_locked_after_600": round(float(share), 4), "predicted_n_over_M": 0.25,
            "current_bound_share_of_active_locked": round(float(bshare), 4), "predicted_third": round(1 / 3, 4)}


def esi_corrections() -> dict:
    """Lab and year-1 values of v0.25 recomputed with the v0.26 V bounds."""
    R_lab = Fraction(1656010868, ATOMS)
    G = Fraction(1, 10)
    g4 = Geo((4,))
    lab = {"R": float(R_lab), "G": 0.1,
           "MODEL": round(float(R_lab * Fraction(9, 10) * Fraction(4, 5) / G), 2),
           "OBSERVED": round(float(R_lab / G), 2),
           "CONSERVATIVE_v25 (V=min(1, V_static=1))": round(float(R_lab * P_CONS * 1 / G), 2),
           "CONSERVATIVE_v26 (V=min(1, V_dynamic=1/2))": round(float(R_lab * P_CONS * g4.v_dynamic() / G), 2),
           "GUARANTEED": 0}
    g16 = study_geometry(16)
    R16 = Fraction(35_769_6, 10)
    y1 = {"R_v25_static_set": float(R16),
          "ESI_CONS_G100_v25": round(float(R16 * P_CONS * Fraction(5, 8) / 100), 2),
          "ESI_CONS_G100_V_dynamic": round(float(R16 * P_CONS * g16.v_dynamic() / 100), 2)}
    for M in (100, 1000):
        Rm = R16 * 16 / M
        y1[f"ESI_CONS_G100_M{M}_V_dynamic"] = round(float(Rm * P_CONS * g16.v_dynamic() / 100), 3)
    return {"lab_4_guardians": lab, "year1_16_guardians": y1,
            "interpretation": {"ESI >= 10": "target margin reached (within the stated assumptions)",
                               "1 < ESI < 10": "expected net return of the violation negative in the model, below target margin",
                               "ESI < 1": "positive expected net incentive under the chosen assumptions"}}


def git_revision():
    try:
        return subprocess.check_output(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--rounds", type=int, default=1300)
    a = ap.parse_args(argv)
    out = {"version": "0.26", "kind": "ANALYSIS (exact) + REGISTRY CHECK (real consensus code, accelerated)",
           "git_revision": git_revision(), "headline": headline(), "timeline": timeline(),
           "recursion": recursion(), "rotation_dilution": rotation_dilution(),
           "registry_check": registry_check(a.rounds), "esi_corrections": esi_corrections()}
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)
    rc = out["registry_check"]
    print("headline consistent:", out["headline"]["arithmetic_consistent"])
    print("registry active share", rc["active_share_of_locked_after_600"], "bound share", rc["current_bound_share_of_active_locked"])


if __name__ == "__main__":
    main()
