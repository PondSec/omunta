"""Quorum overlap, availability and seat-concentration analysis (v0.25).

Uses the implemented dual-floor geometry (``core.quorum.Geometry``) and its
exact predicates. All results are statements about *seats*. A seat count is
never evidence of independent operators: one person can hold many
credentials (Sybil), and the reserve size says nothing about independence.
"""
from __future__ import annotations

from fractions import Fraction

from ..core.quorum import Geometry, bft_threshold


def max_non_quorum(g: Geometry) -> int:
    """Largest seat set that does *not* satisfy the certificate predicate.

    A set fails if it has fewer than ``flat`` seats, or if fewer than
    ``regional`` regions reach their local threshold. The largest failing
    set of the second kind fills the ``regional - 1`` largest regions
    completely and every other region up to ``local - 1`` seats."""
    return g.max_non_quorum()  # same formula, moved to Geometry (exact q7 census since v0.28)


def quorum_profile(g: Geometry) -> dict:
    mc = g.min_conflict_keys()
    mb = g.min_blocking_keys()
    mnq = max_non_quorum(g)
    region_loss = []
    for name, seats in g.regions:
        rest = [s for s in g.seats if s not in seats]
        region_loss.append({"region": name, "seats": len(seats), "live_without_region": g.satisfied(rest)})
    return {
        "seats": g.n, "regions": g.m, "region_sizes": list(g.sizes),
        "flat_threshold": g.flat,
        "regional_threshold": g.regional if g.rule == "dual" else None,
        "local_thresholds": list(g.local) if g.rule == "dual" else None,
        # two certificates always share at least ``mc`` seats (exact DP)
        "min_quorum_overlap": mc,
        "max_byzantine_for_safety": None if mc is None else mc - 1,
        "min_blocking_keys": mb,
        "required_available_seats": g.n - mb + 1,
        "required_availability": str(Fraction(g.n - mb + 1, g.n)),
        "max_non_quorum": mnq,
        "region_loss": region_loss,
        "note": "seats, not independent operators",
        **({} if g.rule == "dual" else {"quorum_rule": g.rule,
                                         "unsupported": ["regional_threshold", "local_thresholds"]}),
    }


def honest_overlap(g: Geometry, byzantine: int) -> int | None:
    """Minimal number of *honest* seats in the intersection of two
    certificates when ``byzantine`` seats may sign both (>= 1 means safe)."""
    mc = g.min_conflict_keys()
    return None if mc is None else mc - byzantine


def recapture_bound(g: Geometry) -> dict:
    """Lower bound for the effective loss share V of confiscated reserve.

    Confiscated reserve goes to the recycling pool and is paid out in equal
    per-seat quotas to serving active occupants. An attacker who keeps
    seats that did *not* equivocate receives their quotas back. Under the
    assumption that the attacker cannot certify alone (its seats do not
    satisfy the quorum predicate, A1), it holds at most ``max_non_quorum``
    seats and needs at least ``min_conflict`` of them to equivocate, so it
    can keep at most ``max_non_quorum - min_conflict`` paying seats.
    ``V >= 1 - kept / n``. Returns ``attack_possible=False`` if A1 already
    makes a conflicting pair of certificates impossible."""
    mc = g.min_conflict_keys()
    mnq = max_non_quorum(g)
    if mc is None or mnq < mc:
        return {"attack_possible": False, "kept_seats": 0, "v_lower": None, "min_conflict": mc,
                "max_non_quorum": mnq}
    kept = mnq - mc
    return {"attack_possible": True, "kept_seats": kept, "v_lower": Fraction(g.n - kept, g.n),
            "min_conflict": mc, "max_non_quorum": mnq}


def hhi(shares: dict) -> Fraction:
    """Herfindahl-Hirschman index of integer holdings (exact)."""
    total = sum(shares.values())
    if total == 0:
        return Fraction(0)
    return sum(Fraction(v, total) ** 2 for v in shares.values())


def analytic_geometry(sizes) -> dict:
    """Thresholds for seat counts beyond the implemented 64-seat limit.

    Uses the same formulas (n - floor((n-1)/3) per level). The exact
    combined conflict DP is only run up to 64 seats (MAX_SEATS); above that
    the flat-only overlap 2F - n is reported, which is an *upper* bound for
    the combined minimum and must not be read as a safety guarantee."""
    n, m = sum(sizes), len(sizes)
    flat = bft_threshold(n)
    regional = bft_threshold(m)
    local = [bft_threshold(k) for k in sizes]
    flat_block = n - flat + 1
    per_region = sorted(k - q + 1 for k, q in zip(sizes, local))
    blocking = min(flat_block, sum(per_region[: m - regional + 1]))
    return {"seats": n, "regions": m, "flat_threshold": flat, "regional_threshold": regional,
            "flat_only_overlap": 2 * flat - n, "min_blocking_keys": blocking,
            "implemented": n <= 64, "note": "analytic only above 64 seats (MAX_SEATS)"}
