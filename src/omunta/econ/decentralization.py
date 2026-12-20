"""Decentralization view of one node's verified registry state (v0.26).

Read-only. Every figure carries a ``status`` and a ``source``:

* ``VERIFIED``          – follows from certified registry state and a protocol
                          rule (e.g. one seat per credential, quorum overlap);
* ``MEASURED``          – observed in this node's state (waiting times, mandates);
* ``SIMULATED``         – from the research simulation shipped with the code,
                          not from this network;
* ``CONDITIONAL``       – a bound that holds only under stated assumptions;
* ``UNKNOWN``           – the protocol cannot know it (real operators);
* ``INSUFFICIENT_DATA`` – too little history for the statistic.

Different keys or credentials are never reported as different operators,
and no global "security percentage" is produced.
"""
from __future__ import annotations

import json
import os
from fractions import Fraction

from ..ocgp import selection as SEL
from . import concentration as Q

RESEARCH = os.path.join(os.path.dirname(__file__), "data", "decentralization-research.json")
MIN_HANDOVERS_FOR_FAIRNESS = 4


def _f(status, value, source, **extra):
    d = {"status": status, "value": value, "source": source}
    d.update(extra)
    return d


def gini(values) -> Fraction:
    v = sorted(values)
    n, s = len(v), sum(v)
    if n == 0 or s == 0:
        return Fraction(0)
    return Fraction(2 * sum((i + 1) * x for i, x in enumerate(v)), n * s) - Fraction(n + 1, n)


def load_research(path: str | None = RESEARCH):
    if not path or not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def v_bounds(g) -> dict:
    """Loss-share bounds V for recycled confiscations.

    ``v_static`` (v0.25): the attacker keeps exactly its non-convicted seats
    for the whole recycling horizon. ``v_dynamic`` (v0.26): A1 only – other
    credentials of the attacker may rotate in, so in every later round it can
    hold up to ``max_non_quorum`` seats and recapture that share."""
    rb = Q.recapture_bound(g)
    mnq = Q.max_non_quorum(g)
    dyn = Fraction(g.n - mnq, g.n) if rb["attack_possible"] else None
    return {"v_static": rb["v_lower"], "v_dynamic": dyn, "max_non_quorum": mnq,
            "min_conflict": rb["min_conflict"], "attack_possible": rb["attack_possible"]}


def view(reg, research=None) -> dict:
    s = reg.s
    p = reg.params
    cfg = reg.config()
    g = cfg.geometry
    out = {"profile": p.profile, "rounds": s["rounds"], "config_version": s["version"],
           "statuses": ["VERIFIED", "MEASURED", "SIMULATED", "CONDITIONAL", "UNKNOWN", "INSUFFICIENT_DATA"]}
    seats = [s["seats"][seat]["occupant"] for seat in g.seats]
    active = [op for op in seats if op is not None and s["ops"][op]["status"] == "active"]
    mb = g.min_blocking_keys()
    mc = g.min_conflict_keys()
    out["seats"] = {
        "total": _f("VERIFIED", g.n, "genesis geometry (fixed)"),
        "active": _f("VERIFIED", len(active), "registry seat table"),
        "vacant": _f("VERIFIED", sum(op is None for op in seats), "registry seat table"),
        "one_seat_per_credential": _f("VERIFIED", len(set(active)) == len(active),
                                      "registry invariant: a credential occupies at most one seat"),
    }
    live = None
    if reg.ocgp is not None:
        live = reg.ocgp.live_margin(set(seat for seat in g.seats if s["seats"][seat]["occupant"] in set(active)))
    out["quorum"] = {
        "min_overlap": _f("VERIFIED", mc, "exact DP over the dual-floor geometry (Geometry.min_conflict_keys)"
                          if g.rule == "dual" else
                          "exact search over all minimal q7 quorums (Geometry.min_conflict_keys)"),
        "min_blocking": _f("VERIFIED", mb, "exact (Geometry.min_blocking_keys)"),
        "required_available": _f("VERIFIED", g.n - mb + 1, "n - min_blocking + 1"),
        "availability_reserve": _f("VERIFIED", len(active) - (g.n - mb + 1),
                                   "active seats above the smallest certifying set (seat counts, not operators)"),
        "live_margin": _f("VERIFIED", live, "-1 cannot certify, 0 no spare seat, 1 tolerates any single further loss"),
        "regions": [{"region": name, "seats": len(ss),
                     "active": sum(1 for x in ss if s["seats"][x]["occupant"] in set(active))}
                    for name, ss in g.regions],
    }
    vb = v_bounds(g)
    out["esi_impact"] = {
        "v_static": _f("CONDITIONAL", None if vb["v_static"] is None else str(vb["v_static"]),
                       "v0.25 bound; assumes the attacker gains no further seat during the recycling horizon"),
        "v_dynamic": _f("CONDITIONAL", None if vb["v_dynamic"] is None else str(vb["v_dynamic"]),
                        "v0.26 bound under A1 only (attacker may rotate other credentials in)"),
        "used_for_conservative": "v_dynamic" if p.cohort_cap else "v_static (v0.25 profile, historical)",
        "note": "Rotation spreads the locked reserve over every credential that served in the lock period; "
                "the coalition reserve R on the economics page uses the actual current-epoch binding of the "
                "active guardians.",
    }
    if reg.ocgp is None:
        out["rotation"] = None
        out["operators"] = _f("UNKNOWN", None, "no cooperative registry in this profile")
        return out
    o = s["ocgp"]
    members = o["members"]
    iv = p.election_interval
    e = o["election"]
    waiting = [cid for cid in o["pool"] if cid in members and s["ops"][cid]["status"] == "member"]
    qualified = [cid for cid in waiting if reg.ocgp.qualified(s, cid)]
    slots = sum(min(p.rotation_k, len(ss)) for _, ss in g.regions)
    handovers = o["counters"]["handovers"]
    out["rotation"] = {
        "candidate_pool": _f("VERIFIED", len(waiting), "members in queue state"),
        "qualified_candidates": _f("VERIFIED", len(qualified), "pinned qualification rule at this round"),
        "mandates_per_election": _f("VERIFIED", slots, "sum over regions of min(rotation_k, region seats)"),
        "generation": _f("VERIFIED", handovers, "certified handovers so far (configuration generations)"),
        "config_version": _f("VERIFIED", s["version"], "registry configuration version"),
        "election": _f("VERIFIED", e, "last election index"),
        "next_election_round": _f("VERIFIED", (e + 1) * iv, "every election_interval certified rounds"),
        "next_snapshot_round": _f("VERIFIED", (e + 1) * iv - p.snapshot_lead, "snapshot S_e = 20e - d"),
        "plan_pending": _f("VERIFIED", o["plan"] is not None, "plan of the last election not yet handed over"),
        "halt": _f("VERIFIED", o["halt"], "visible halt reason (never a lowered threshold)"),
        "transitional_mandates": _f("VERIFIED", sum(1 for op in active if members[op]["overdue"] > 0),
                                    "guardians past their binding term without admissible successor"),
    }
    now = s["rounds"]
    cur_waits = [now - members[cid]["queue_since"] for cid in qualified]
    if cur_waits:
        out["rotation"]["current_wait_mean_rounds"] = _f("MEASURED", round(sum(cur_waits) / len(cur_waits), 2),
                                                         "qualified candidates, rounds since queue entry")
        out["rotation"]["current_wait_max_rounds"] = _f("MEASURED", max(cur_waits), "longest current wait")
    else:
        out["rotation"]["current_wait_mean_rounds"] = _f("INSUFFICIENT_DATA", None, "no qualified candidate waiting")
        out["rotation"]["current_wait_max_rounds"] = _f("INSUFFICIENT_DATA", None, "no qualified candidate waiting")
    mand = {cid: m["mandates"] for cid, m in members.items()}
    with_m = {c: v for c, v in mand.items() if v}
    enough = handovers >= MIN_HANDOVERS_FOR_FAIRNESS
    st = "MEASURED" if enough else "INSUFFICIENT_DATA"
    hist = {}
    for v in mand.values():
        hist[v] = hist.get(v, 0) + 1
    out["mandates"] = {
        "distribution": _f(st, {str(k): hist[k] for k in sorted(hist)}, "credentials by number of mandates"),
        "gini": _f(st, str(gini(list(mand.values()))) if mand else None, "Gini of mandates over all credentials"),
        "hhi": _f(st, str(Q.hhi(with_m)) if with_m else None, "HHI of mandates (credentials, not operators)"),
        "never_elected_qualified": _f(st, sum(1 for c in qualified if mand.get(c, 0) == 0),
                                      "qualified waiting credentials without any mandate yet"),
        "note": f"needs at least {MIN_HANDOVERS_FOR_FAIRNESS} handovers" if not enough else None,
    }
    # ---------------------------------------------------- cohorts (v0.26)
    from ..ocgp import launch_age
    W = p.cohort_rounds if p.cohort_cap else None
    short = W and launch_age.active(reg.chain, p, reg.s["rounds"])
    if short:
        W = 20
        coh = reg.ocgp.cohort_of_fn(reg.s)
    elif W:
        coh = lambda cid: SEL.cohort(members[cid]["admitted"], W)   # noqa: E731
    else:
        coh = lambda cid: members[cid]["admitted"] // 2016           # noqa: E731  (display only)
    counts = SEL.cohort_counts(active, coh)
    cap = p.cohort_seat_cap if p.cohort_cap else None
    founders = [cid for cid in active if members[cid]["admitted"] == 0]
    out["cohorts"] = {
        "enforced": _f("VERIFIED", bool(p.cohort_cap), "profile rule (v26-decentralized)"),
        "cohort_rounds": _f("VERIFIED" if W else "UNKNOWN", W or 2016,
                            "launch transition" if short else "genesis-pinned" if W else "not part of this profile; 2016 used for display only"),
        "seat_cap": _f("VERIFIED" if cap else "UNKNOWN", cap, "genesis-pinned" if cap else "no cap in this profile"),
        "recommended_cap": _f("CONDITIONAL", SEL.recommended_cap(mb) if mb >= 2 else 1,
                              "research recommendation: ceil(min_blocking / cap) >= 4"),
        "seats_by_cohort": _f("VERIFIED", {str(k): v for k, v in sorted(counts.items())},
                              "admission cohort of each active credential (credentials, not operators)"),
        "max_seats_one_cohort": _f("VERIFIED", max(counts.values(), default=0), "current configuration"),
        "distinct_cohorts": _f("VERIFIED", len(counts), "current configuration"),
        "genesis_cohort_seats": _f("VERIFIED", len(founders), "credentials admitted at round 0 (no founder flag exists)"),
    }
    if cap:
        out["cohorts"]["group_bound"] = _f(
            "CONDITIONAL", {"formula": "seats <= cap * (ceil(D / cohort_rounds) + 1)",
                            "cohorts_needed_to_block": -(-mb // cap),
                            "cohorts_needed_for_conflict": None if mc is None else -(-mc // cap),
                            "min_admission_span_to_block_rounds": SEL.min_span_for_seats(mb, W, cap),
                            "min_admission_span_for_conflict_rounds":
                                None if mc is None else SEL.min_span_for_seats(mc, W, cap)},
            "Satz K1 (docs/v26/FAIRNESS_PROOFS.md); holds for credentials admitted within D rounds, "
            "after the genesis cohort's first term; says nothing about who operates them")
    # ---------------------------------------------------- operators
    tags = {}
    for op in active:
        for t in s["ops"][op]["tags"]:
            tags[t] = tags.get(t, 0) + 1
    out["concentration"] = {
        "keys": _f("VERIFIED", {"max_seats_per_key": 1}, "every seat is signed by one guardian key"),
        "credentials": _f("VERIFIED", {"max_seats_per_credential": 1, "active_credentials": len(set(active))},
                          "registry rule"),
        "seats": _f("VERIFIED", {"hhi_by_credential": str(Fraction(1, len(active))) if active else None},
                    "equal weight per seat"),
        "organisations_declared": _f("CONDITIONAL", {"tags": tags, "max_seats_one_tag": max(tags.values(), default=0)},
                                     "self-declared dependency tags, not verified"),
        "operators": _f("UNKNOWN", None, "different keys or credentials do not prove different operators; "
                                         "the protocol has no operator identity"),
    }
    research = research if research is not None else load_research()
    if research:
        rows = [r for r in research.get("rows", []) if r.get("seats") == g.n]
        out["simulated"] = _f("SIMULATED", rows[:6] or None,
                              "research model tools/v26/rotation_study.py (not this network)",
                              revision=research.get("git_revision"))
    else:
        out["simulated"] = _f("INSUFFICIENT_DATA", None, "no research summary bundled")
    out["note"] = ("Seat, credential and cohort counts only. A low key or credential concentration is never "
                   "evidence of a low operator concentration.")
    return out
