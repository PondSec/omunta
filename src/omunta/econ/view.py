"""Economic-security view of one node's verified registry state (v0.25).

Read-only. Combines the reserve book (consensus state) with a sanction
measurement report (lab or field data) into the four ESI categories. The
view never turns an unknown input into a known one and never reports a
lab measurement as a property of the connected network.
"""
from __future__ import annotations

import json
import os
from fractions import Fraction

from . import concentration as Q
from . import esi as E
from . import stats as S

DEFAULT_REPORT = os.path.join(os.path.dirname(__file__), "data", "sanction-report.json")
GUARANTEE_ASSUMPTIONS = (
    "A1 the attacking seats cannot certify a registry step without an honest seat",
    "A2 every honest guardian learns the fraud proof at least one round plus the catch-up bound before the deadline",
    "A3 honest guardians refuse proposals that omit a fraud proof they know (v0.18 rule)",
    "A4 certified rounds continue until the deadline (otherwise the reserve is frozen, not released)",
)


def load_report(path: str | None = DEFAULT_REPORT):
    if not path or not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _frac(x):
    if x is None:
        return None
    if isinstance(x, list):
        return Fraction(x[0], x[1])
    return Fraction(x)


def reserve_totals(reg) -> dict:
    """Ledger-wide reserve classes (atoms). None where the profile has no data."""
    s = reg.s
    ops = s["ops"].values()
    out = {"total_earned": sum(o["earned"] for o in ops), "available": sum(o["available"] for o in ops),
           "claimed": sum(o["claimed"] for o in ops), "locked": sum(o["locked"] for o in ops),
           "confiscated": sum(o["penalty"] for o in ops), "recycled": sum(o["recycled"] for o in ops),
           "recycling_pool": s["pool"], "unallocated": None, "obligation_bound": None,
           "pending_release": None, "finalized_release": None, "obligations_open": None,
           "obligation_counters": None, "exclusive_binding": reg.reserve is not None}
    if reg.reserve is not None:
        sm = reg.reserve.summary(s)
        out.update(unallocated=out["locked"] - sm["bound"], obligation_bound=sm["bound"],
                   pending_release=sm["pending_release"], finalized_release=sm["counters"]["matured_atoms"],
                   obligations_open=sm["open"], obligation_counters=sm["counters"],
                   epoch=sm["epoch"], epoch_end=sm["epoch_end"], deadline_current=sm["deadline_current"],
                   obligation_rounds=sm["obligation_rounds"], evidence_window=sm["evidence_window"])
    return out


def coalition_input(reg) -> dict:
    """Exclusive reserve at stake for the smallest conflicting coalition in
    the current signing epoch (v25-secure only)."""
    s = reg.s
    cfg = reg.config()
    g = cfg.geometry
    mc = g.min_conflict_keys()
    if reg.reserve is None:
        return {"R": None, "min_conflict": mc, "reason": "profile has no exclusive reserve binding"}
    current = reg.reserve.summary(s)["current_epoch_bound"]
    active = {}
    for seat in g.seats:
        op = s["seats"][seat]["occupant"]
        if op is not None and s["ops"][op]["status"] == "active":
            active[op] = current.get(op, 0)
    r = E.coalition_reserve(active, mc) if mc else None
    return {"R": r, "min_conflict": mc, "active": len(active), "per_operator": active,
            "reason": None if r is not None else "fewer active guardians than the conflict threshold"}


def measurement_state(report, chain: str) -> tuple:
    if report is None:
        return "none", ["no sanction measurement report loaded"]
    reasons = []
    groups = report.get("groups", {})
    planned = report.get("planned_per_group")
    complete = bool(groups) and all(g["valid"] >= (planned or 0) and not g.get("aborted") for g in groups.values())
    if not complete:
        reasons.append("measurement series incomplete")
    if report.get("scope") != "this-network" or report.get("chain") != chain:
        reasons.append("measured in an isolated lab simulation, not on this network")
        return "incomplete", reasons
    return ("complete" if complete else "incomplete"), reasons


def security_view(reg, *, report=None, gain=None, cost=0, target=E.DEFAULT_TARGET) -> dict:
    g = reg.config().geometry
    co = coalition_input(reg)
    R = co["R"]
    rb = Q.recapture_bound(g)
    v_geom = rb["v_lower"]
    if reg.params.cohort_cap and rb["attack_possible"]:
        # v0.26 (docs/v26/ESI_RECONCILIATION.md): under rotation the attacker can
        # rotate further credentials in during the recycling horizon; A1 alone
        # bounds its later seats by max_non_quorum, not by max_non_quorum - min_conflict.
        v_geom = Fraction(g.n - rb["max_non_quorum"], g.n)
        rb = dict(rb, v_lower=v_geom, v_static=rb["v_lower"], bound="dynamic (A1 only)")
    model = (report or {}).get("model") or {}
    P_m, V_m = _frac(model.get("P")), _frac(model.get("V"))
    P_o = P_c = V_o = V_c = None
    stats = None
    if report and report.get("groups"):
        counts = {k: (v["successes"], v["valid"]) for k, v in report["groups"].items()}
        b = S.group_bounds(counts, report.get("alpha_total", "0.05"))
        s_all = sum(c[0] for c in counts.values())
        n_all = sum(c[1] for c in counts.values())
        P_o = Fraction(s_all, n_all) if n_all else None
        P_c = b["combined_lower"]
        vo = report.get("v_observed") or {}
        V_o = _frac(vo.get("mean"))
        V_c = _frac(vo.get("min"))
        if V_c is not None and v_geom is not None:
            V_c = min(V_c, v_geom)
        stats = {"alpha_total": str(b["alpha_total"]), "alpha_group": str(b["alpha_group"]),
                 "groups": {k: {"successes": r["successes"], "trials": r["trials"],
                                "lower": S.decimal(r["lower"])} for k, r in b["groups"].items()},
                 "combined_lower": S.decimal(P_c), "trials": n_all, "successes": s_all}
    est = {"MODEL": (P_m, V_m), "OBSERVED": (P_o, V_o), "CONSERVATIVE": (P_c, V_c),
           "GUARANTEED": (Fraction(0), v_geom)}
    results, coverage = {}, {}
    for cat, (p, v) in est.items():
        extra = {"assumptions": GUARANTEE_ASSUMPTIONS} if cat == "GUARANTEED" else {}
        P = E.Estimate(p, cat, "", **extra)
        V = E.Estimate(v, cat, "", **extra)
        results[cat] = E.calculate_esi(C=cost, R=R, P=P, V=V, G=gain, category=cat)
        cov = E.maximum_covered_gain(R=R, C=cost, P=P, V=V, target=target)
        coverage[cat] = {"atoms": cov.atoms, "state": cov.state, "note": cov.note}
    measurement, mreasons = measurement_state(report, reg.chain)
    guarantee = E.Estimate(Fraction(0), "GUARANTEED", "protocol", GUARANTEE_ASSUMPTIONS, verified=False)
    assess = E.evaluate_security_status(results, target=target, measurement=measurement, guarantee=guarantee)
    conditional = None
    if R is not None and v_geom is not None:
        conditional = {"max_covered_gain_atoms": E.maximum_covered_gain(R=R, C=cost, P=1, V=v_geom,
                                                                         target=target).atoms,
                       "P": "1 (conditional)", "V": str(v_geom), "assumptions": list(GUARANTEE_ASSUMPTIONS),
                       "verified": False}
    return {
        "target": str(Fraction(target)), "gain": gain, "cost": cost,
        "status": assess.status, "green": assess.green, "reasons": list(assess.reasons) + mreasons,
        "results": {k: r.wire() for k, r in results.items()}, "covered_gain": coverage,
        "inputs": {"R": R, "min_conflict": co["min_conflict"], "active_guardians": co.get("active"),
                   "R_reason": co["reason"],
                   "P": {k: (None if v[0] is None else S.decimal(v[0])) for k, v in est.items()},
                   "V": {k: (None if v[1] is None else S.decimal(v[1])) for k, v in est.items()}},
        "recapture": {k: (str(v) if isinstance(v, Fraction) else v) for k, v in rb.items()},
        "conditional_guarantee": conditional,
        "measurement": {"state": measurement, "statistics": stats,
                        "scope": (report or {}).get("scope"), "period": (report or {}).get("period"),
                        "git_revision": (report or {}).get("git_revision"),
                        "data_quality": (report or {}).get("data_quality"),
                        "planned_per_group": (report or {}).get("planned_per_group")},
        "categories_note": "MODEL = declared planning values; OBSERVED = point estimates; CONSERVATIVE = "
                           "Bonferroni Clopper-Pearson lower bound and worst observed loss share; "
                           "GUARANTEED = no probabilistic assumption (P = 0 unless every assumption is verified)",
    }


def concentration_view(reg) -> dict:
    """What the registry can show about seat concentration. Credentials are
    not operators; nothing here proves independence."""
    s = reg.s
    g = reg.config().geometry
    out = {"quorum": Q.quorum_profile(g), "regions": {}, "mandates": None, "tags": {}}
    for name, seats in g.regions:
        occ = [s["seats"][seat]["occupant"] for seat in seats]
        out["regions"][name] = {"seats": len(seats), "occupied": sum(o is not None for o in occ)}
    tags = {}
    for seat in g.seats:
        op = s["seats"][seat]["occupant"]
        if op is None:
            continue
        for t in s["ops"][op]["tags"]:
            tags[t] = tags.get(t, 0) + 1
    out["tags"] = {"declared_dependency_tags": tags, "max_seats_one_tag": max(tags.values(), default=0),
                   "note": "self-declared, not verified"}
    if reg.ocgp is not None:
        members = s["ocgp"]["members"]
        mandates = {cid: m["mandates"] for cid, m in members.items() if m["mandates"]}
        out["mandates"] = {"credentials_with_mandate": len(mandates), "total_mandates": sum(mandates.values()),
                           "max_mandates_one_credential": max(mandates.values(), default=0),
                           "hhi_mandates": str(Q.hhi(mandates)), "credentials": len(members)}
    out["note"] = "Seat and credential counts only. The reserve is not evidence of independent operators."
    return out
