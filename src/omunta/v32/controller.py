"""Deterministic target geometry for adaptive AQ7 (v0.32).

Every full node recomputes the decision from certified measurement records;
the decision is part of the reconfiguration proposal and a proposal whose
decision differs from the recomputation is invalid.

Policy (all values genesis-pinned in ``Policy``):

* Only adjacent steps of the ladder (28, 56, 84, 140, 196, 308, 420, 560, 840
  guardians = n 4, 8, 12, 20, 28, 44, 60, 80, 120 per region).
* Growth to the next step only if the next step is *supportable* in each of
  the last ``k_up`` measurement periods: every region has at least
  ``pool_factor * n_next`` qualified candidates (seats plus a rotation pool).
* Shrinking to the previous step only if the current step is *not fillable*
  (some region has fewer qualified candidates than seats) in each of the last
  ``k_down`` periods and the previous step is not below ``floor_n``. A timeout,
  a short dip or missing votes never shrink anything.
* At least ``min_periods`` periods between two changes (hysteresis).
* Below the security floor the profile waits and says why.

The requirement itself (``floor_n``, derived from the explicit risk target in
tools/v32/sizing.py) is never lowered by this controller.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

from ..core import aq7
from ..core.codec import H, integer, require

LADDER = (4, 8, 12, 20, 28, 44, 60, 80, 120)
DOMAIN = "OMUNTA/v0.32/controller"


@dataclass(frozen=True)
class Policy:
    ladder: tuple = LADDER
    floor_n: int = 4
    max_n: int = 120
    pool_factor: int = 2
    k_up: int = 3
    k_down: int = 6
    min_periods: int = 6

    def __post_init__(self):
        require(type(self.ladder) is tuple and len(self.ladder) >= 1 and list(self.ladder) == sorted(set(self.ladder))
                and all(aq7.valid_n(n) for n in self.ladder), "ladder")
        require(self.floor_n in self.ladder and self.max_n in self.ladder and self.floor_n <= self.max_n, "floor/max")
        require(integer(self.pool_factor, 1, 16) and integer(self.k_up, 1, 1000) and integer(self.k_down, 1, 1000)
                and integer(self.min_periods, 1, 10_000), "policy counters")
        require(self.k_down >= self.k_up, "shrinking needs at least as much evidence as growth")

    def wire(self) -> dict:
        d = asdict(self)
        d["ladder"] = list(self.ladder)
        return d

    @property
    def digest(self) -> str:
        return H([DOMAIN, "policy", self.wire()])


def measurement(period: int, qualified: list, candidates_digest: str) -> dict:
    """One certified measurement record: qualified candidates per region (7)."""
    require(integer(period) and type(qualified) is list and len(qualified) == 7
            and all(integer(q, 0, 10**9) for q in qualified), "measurement")
    return {"period": period, "qualified": list(qualified), "candidates": candidates_digest}


def supportable(n: int, rec: dict, pol: Policy) -> bool:
    return min(rec["qualified"]) >= pol.pool_factor * n


def fillable(n: int, rec: dict) -> bool:
    return min(rec["qualified"]) >= n


def decide(current_n: int, last_change_period: int, history: list, pol: Policy) -> dict:
    """Return {"action": "grow"|"shrink"|"stay"|"wait", "target_n", "reason", "digest"}.

    ``history`` = certified measurement records, oldest first, consecutive periods."""
    require(current_n in pol.ladder, "current geometry not on the ladder")
    require(type(history) is list and all(type(r) is dict for r in history), "history")
    for a, b in zip(history, history[1:]):
        require(b["period"] == a["period"] + 1, "measurement periods must be consecutive")
    period = history[-1]["period"] if history else 0
    i = pol.ladder.index(current_n)
    since = period - last_change_period
    out = {"period": period, "current_n": current_n, "action": "stay", "target_n": current_n, "reason": ""}

    def done(action, target, reason):
        out.update(action=action, target_n=target, reason=reason)
        out["digest"] = H([DOMAIN, "decision", pol.digest, out["period"], current_n, last_change_period,
                           action, target, reason, [r["qualified"] for r in history[-max(pol.k_down, pol.k_up):]]])
        return out

    if not history:
        return done("stay", current_n, "no certified measurement yet")
    last = history[-1]
    if not fillable(current_n, last) and current_n == pol.floor_n:
        return done("wait", current_n,
                    f"region with {min(last['qualified'])} qualified candidates < {current_n} seats; "
                    f"geometry is at the security floor n={pol.floor_n}, no smaller configuration allowed")
    if since < pol.min_periods:
        return done("stay", current_n, f"hysteresis: {since} of {pol.min_periods} periods since the last change")
    if i + 1 < len(pol.ladder) and pol.ladder[i + 1] <= pol.max_n:
        nxt = pol.ladder[i + 1]
        window = history[-pol.k_up:]
        if len(window) == pol.k_up and all(supportable(nxt, r, pol) for r in window):
            return done("grow", nxt, f"{pol.k_up} consecutive periods with >= {pol.pool_factor * nxt} "
                                     f"qualified candidates in every region")
    if i > 0 and pol.ladder[i - 1] >= pol.floor_n:
        window = history[-pol.k_down:]
        if len(window) == pol.k_down and all(not fillable(current_n, r) for r in window):
            return done("shrink", pol.ladder[i - 1],
                        f"{pol.k_down} consecutive periods in which some region could not fill {current_n} seats")
    if not fillable(current_n, last):
        return done("stay", current_n, f"region below {current_n} candidates, waiting for {pol.k_down} confirmed periods")
    return done("stay", current_n, "no step condition met")
