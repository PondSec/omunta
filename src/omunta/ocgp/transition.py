"""Read-only diagnostics for certificates and guardian transitions (v0.28).

Nothing here decides anything: certificates are only ever checked by
``Geometry.satisfied`` through ``check_qc`` / ``check_ready`` / the seal
rule. These helpers explain *why* a node is waiting, so that operators can
tell missing quorum capacity from other progress obstacles (no plan yet,
missing freeze reports, missing successor readiness, missing evidence,
transport limits). They never lower a threshold, never start an election and
never lift a freeze.
"""
from __future__ import annotations

from ..core.quorum import DUAL, Q7, q7_score

CAPACITY = "quorum-capacity-missing"


def quorum_diagnosis(cfg, seats) -> dict:
    """How ``seats`` (signers, reporters, reachable seats) relate to the
    rule of ``cfg``. Only distinct eligible seats of ``cfg`` count."""
    geo = cfg.geometry
    counted = set(seats) & set(cfg.eligible)
    counts = list(geo.counts(counted))
    out = {"rule": geo.rule, "config_version": cfg.version, "config": cfg.digest,
           "counted": len(counted), "ignored": len(set(seats) - counted), "per_region": counts,
           "satisfied": geo.satisfied(counted)}
    if geo.rule == Q7:
        score = q7_score(counts)
        out["score"] = score
        missing = []
        if sum(counts) < 19:
            missing.append(f"{19 - sum(counts)} more distinct signing seats (have {sum(counts)}, need 19)")
        if score < 8:
            missing.append(f"q7 score {score} < 8: votes after the first in the five weakest regions")
        out["missing"] = missing
    else:
        flat = geo.flat
        live = sum(c >= q for c, q in zip(counts, geo.local))
        missing = []
        if sum(counts) < flat:
            missing.append(f"{flat - sum(counts)} more distinct signing seats (have {sum(counts)}, need {flat})")
        if live < geo.regional:
            missing.append(f"{geo.regional - live} more regions at their local threshold "
                           f"(have {live}, need {geo.regional})")
        out["missing"] = missing
    return out


def capacity_diagnosis(cfg, reachable) -> dict:
    """Static quorum availability: can the eligible seats that are reachable
    (by the caller's own view, e.g. connected peers) still form a
    certificate? This is *not* evidence of progress."""
    d = quorum_diagnosis(cfg, set(reachable))
    d["capacity"] = d["satisfied"]
    d["kind"] = None if d["capacity"] else CAPACITY
    d["note"] = "static availability of a quorum, not a liveness guarantee"
    return d


def transition_wait(reg, *, freeze_reports=(), ready_signers=None, reachable=None) -> dict:
    """The concrete reason a guardian transition is (not) progressing.

    ``freeze_reports`` are seats with a verified report for the current
    freeze, ``ready_signers`` seats with a verified READY for the pending
    handover body (new configuration), ``reachable`` optionally the seats
    this node can currently reach. Returns ``{"phase", "reason", ...}``.
    """
    if reg.ocgp is None:
        return {"phase": "none", "reason": "profile without guardian transitions"}
    s = reg.s
    o = s["ocgp"]
    old = reg.config()
    out = {"rule": old.geometry.rule, "version": old.version, "halt": o["halt"]}
    if reachable is not None:
        cap = capacity_diagnosis(old, reachable)
        out["capacity_old"] = cap
    plan, fz = o["plan"], o["freeze"]
    if plan is None:
        return dict(out, phase="no-plan", reason="no certified plan is due (no local replacement election)")
    if fz is None:
        reason = "freeze needs a commit certificate of the current configuration"
        if reachable is not None and not out["capacity_old"]["capacity"]:
            reason = f"{CAPACITY}: reachable seats cannot certify the freeze under {old.geometry.rule}"
        return dict(out, phase="await-freeze", plan=plan["hash"], reason=reason)
    if not fz["sealed"]:
        d = quorum_diagnosis(old, freeze_reports)
        reason = ("freeze reports complete; seal awaits a commit certificate" if d["satisfied"] else
                  "freeze reports of the frozen configuration are missing: " + "; ".join(d["missing"]))
        return dict(out, phase="await-seal", plan=plan["hash"], reports=d, reason=reason)
    body = {"chain": reg.chain, "step": s["step"], "parent": s["head"], "version": s["version"],
            "round": None, "evidence": [], "fees": [], "claims": [],
            "change": {"kind": "handover", "plan": plan["hash"]}}
    try:
        new = reg.successor(body)
    except Exception as e:  # noqa: BLE001 - diagnostics only, report the refusal text
        return dict(out, phase="handover-refused", plan=plan["hash"], reason=f"handover not valid now: {e}")
    d = quorum_diagnosis(new, ready_signers or ())
    unready = sorted(seat for seat in new.eligible if seat not in set(ready_signers or ()))
    successors = sorted(seat for seat, _, _ in plan["changes"])
    reason = ("READY of the new configuration complete; handover awaits the old commit certificate"
              if d["satisfied"] else
              "successor readiness missing (new configuration): " + "; ".join(d["missing"]))
    res = dict(out, phase="await-ready", plan=plan["hash"], ready=d, new_version=new.version,
               new_config=new.digest, unready=unready, successor_seats=successors, reason=reason)
    if reachable is not None:
        res["capacity_new"] = capacity_diagnosis(new, reachable)
    return res


__all__ = ["CAPACITY", "DUAL", "Q7", "capacity_diagnosis", "quorum_diagnosis", "transition_wait"]
