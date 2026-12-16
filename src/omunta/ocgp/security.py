"""Quorum arithmetic for OCGP admission, seat and consensus safety (section 4).

All bounds are computed from the *actual* dual-floor geometry
(``core.quorum.Geometry``), never from a flat 2/3 formula. Counts are seats,
not people: nothing here can tell how many real operators control them.
"""
from __future__ import annotations

from itertools import combinations

from ..core.codec import integer, require
from ..core.quorum import Geometry, bft_threshold, geometry


def reference(n: int) -> dict:
    """Simple reference model n = 3f + 1, q = 2f + 1 (single region)."""
    require(integer(n, 1, 10_000), "n")
    f = (n - 1) // 3
    q = n - f
    return {"n": n, "f": f, "q": q, "overlap": 2 * q - n, "quorum_exceeds_f": q > f,
            "overlap_at_least_f_plus_1": 2 * q - n >= f + 1}


def min_quorum_size(g: Geometry) -> int:
    """Smallest signer set that satisfies both floors."""
    regional = sum(sorted(g.local)[: g.regional])
    return max(g.flat, regional)


def bounds(g: Geometry) -> dict:
    mc = g.min_conflict_keys()
    mb = g.min_blocking_keys()
    mq = min_quorum_size(g)
    return {
        "seats": g.n, "regions": g.m, "sizes": list(g.sizes),
        "min_quorum_size": mq,
        "min_conflict_keys": mc,
        "safety_tolerance": None if mc is None else mc - 1,
        "min_blocking_keys": mb,
        "liveness_tolerance": mb - 1,
        # A Byzantine set can certify an admission on its own iff it can form a quorum.
        "max_bad_without_unilateral_certificate": mq - 1,
        # A refusing set blocks admission iff it reaches min_blocking_keys.
        "max_refusers_without_veto": mb - 1,
    }


def unilateral_certificate_possible(g: Geometry, bad: set) -> bool:
    return g.satisfied(set(bad) & set(g.seats))


def can_block(g: Geometry, refusing: set) -> bool:
    return not g.capacity(set(g.seats) - set(refusing))


def exhaustive_minority_check(g: Geometry) -> dict:
    """Check every seat subset (small geometries only) against the bounds."""
    require(g.n <= 16, "exhaustive check limited to 16 seats")
    b = bounds(g)
    seats = g.seats
    for size in range(g.n + 1):
        for bad in combinations(seats, size):
            bad = set(bad)
            if size <= b["max_bad_without_unilateral_certificate"]:
                require(not unilateral_certificate_possible(g, bad), "minority certified alone")
            if size <= b["max_refusers_without_veto"]:
                require(not can_block(g, bad), "minority blocked")
    return b


def capture_series(A0: int, elections: int, *, B: int, removed=0, compromised=0, threshold: int) -> dict:
    """Worst-case capture bound A_{e+1} <= A_e - removed_e + B_e + compromised_e.

    ``removed`` and ``compromised`` may be ints or callables of e. Returns the
    first election at which A reaches ``threshold`` (or None). This is an upper
    bound on adversarial seats if honest reviewers are fooled each time, not a
    stationary guarantee.
    """
    rm = removed if callable(removed) else (lambda e: removed)
    cp = compromised if callable(compromised) else (lambda e: compromised)
    A, series, first = A0, [A0], None
    for e in range(elections):
        A = max(0, A - rm(e)) + B + cp(e)
        series.append(A)
        if first is None and A >= threshold:
            first = e + 1
    return {"series": series, "first_reaching_threshold": first, "threshold": threshold}


def lab_geometry(sizes) -> Geometry:
    return geometry({f"r{i}": [f"r{i}-g{j}" for j in range(n)] for i, n in enumerate(sizes)})


__all__ = ["reference", "bounds", "min_quorum_size", "exhaustive_minority_check", "capture_series",
           "unilateral_certificate_possible", "can_block", "lab_geometry", "bft_threshold"]
