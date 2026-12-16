"""Independently verifiable availability over observation periods (model).

Inputs are signed observer reports (verification of the ML-DSA signatures is
the caller's job; here every report is already authenticated). Each period of
each target is classified as exactly one of

* ``maintenance``          announced in advance within a bounded budget
* ``observers-unavailable`` the assigned observers did not report at all
* ``insufficient-coverage`` too few distinct, well-connected observers
* ``partition``            failing observers also fail their reference probes
* ``down``                 a quorum of well-connected observers failed to reach it
* ``up``                   a quorum of well-connected observers reached it
* ``disputed``             reports disagree without a quorum either way

Task success is classified separately and needs real demand: a period with
no assigned task is ``no-demand``, never "successful". Silence is never
counted as success. Qualification uses only periods with sufficient coverage
and requires a minimum coverage share, so an operator cannot qualify by being
unobservable, and an observer outage cannot disqualify anyone.
"""
from __future__ import annotations

from collections import defaultdict


def classify_period(reports: list, *, assigned_observers: set, quorum: int, min_observers: int,
                    maintenance: bool = False) -> str:
    """reports: [{"observer", "group", "target_ok": bool, "reference_ok": bool}]"""
    if maintenance:
        return "maintenance"
    seen = {r["observer"]: r for r in reports if r["observer"] in assigned_observers}
    if not seen:
        return "observers-unavailable"
    groups = {}
    for r in seen.values():
        groups.setdefault(r["group"], r)          # one report per network group counts
    distinct = list(groups.values())
    connected = [r for r in distinct if r["reference_ok"]]
    if len(distinct) < min_observers:
        return "insufficient-coverage"
    ok = sum(r["target_ok"] for r in connected)
    fail = sum(not r["target_ok"] for r in connected)
    cut = [r for r in distinct if not r["reference_ok"]]
    if ok >= quorum:
        return "up"
    if fail >= quorum:
        return "down"
    if len(connected) < quorum and len(cut) >= len(distinct) - len(connected) > 0:
        return "partition"
    if len(connected) < min_observers:
        return "insufficient-coverage"
    return "disputed"


def classify_tasks(assigned: int, delivered: int) -> str:
    if assigned == 0:
        return "no-demand"
    return "served" if delivered == assigned else ("partial" if delivered else "missed")


def qualification(periods: list, tasks: list, *, min_coverage: float = 0.9, min_availability: float = 0.98,
                  min_success: float = 0.95, maintenance_budget: float = 0.02) -> dict:
    """periods: list of period classes; tasks: list of (assigned, delivered)."""
    n = len(periods)
    c = defaultdict(int)
    for p in periods:
        c[p] += 1
    maint_allowed = int(n * maintenance_budget)
    maint_excess = max(0, c["maintenance"] - maint_allowed)
    judged = c["up"] + c["down"] + maint_excess
    coverage = judged / max(1, n - min(c["maintenance"], maint_allowed))
    availability = c["up"] / judged if judged else None
    assigned = sum(a for a, _ in tasks)
    delivered = sum(d for _, d in tasks)
    success = delivered / assigned if assigned else None
    reasons = []
    if coverage < min_coverage:
        reasons.append("insufficient independent observation coverage")
    if availability is None or availability < min_availability:
        reasons.append("availability below threshold or unknown")
    if success is None:
        reasons.append("no assigned tasks (no demand): success rate unknown")
    elif success < min_success:
        reasons.append("task success below threshold")
    return {"periods": n, "classes": dict(c), "coverage": round(coverage, 4),
            "availability": None if availability is None else round(availability, 4),
            "task_success": None if success is None else round(success, 4), "assigned": assigned,
            "qualified": not reasons, "reasons": reasons}
