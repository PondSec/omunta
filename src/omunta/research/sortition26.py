"""Exact committee-composition probabilities (v0.26 research model).

Everything here is exact rational/float arithmetic on binomial and
hypergeometric distributions (``math.comb``); no Monte Carlo. Union bounds
over many elections are valid **without** any independence assumption
between consecutive committees (Boole's inequality); they are upper bounds,
not estimates.

Events for a committee with ``b`` adversarial seats per region:

* ``block_flat``  : ``sum(b) >= n - F + 1`` (the historical model);
* ``block``       : the real dual-floor geometry cannot certify without the
                    adversary (``min_blocking`` structure: flat OR regional);
* ``conflict_nc`` : ``sum(b) >= min_conflict`` (necessary condition for two
                    conflicting certificates, hence an upper bound);
* ``control``     : the adversary alone satisfies the dual-floor quorum
                    (eigenständige Quorumskontrolle).
"""
from __future__ import annotations

from fractions import Fraction
from math import comb

from .geom26 import Geo


def hyper_pmf(N: int, K: int, n: int):
    """P(X = x) for x = 0..n, X ~ Hypergeometric(N, K, n), as floats."""
    tot = comb(N, n)
    return [comb(K, x) * comb(N - K, n - x) / tot if 0 <= n - x <= N - K and x <= K else 0.0
            for x in range(n + 1)]


def binom_pmf(n: int, p: float):
    return [comb(n, x) * p ** x * (1 - p) ** (n - x) for x in range(n + 1)]


def tail(pmf, t: int) -> float:
    return float(sum(pmf[t:])) if t < len(pmf) else 0.0


def historical(N=1000, n=202, Q=135, periods=10958, shares=(0.15, 0.20)) -> list:
    """Reproduces the earlier simplified model: one fresh hypergeometric draw
    of n out of N per period, blockade iff more than n - Q adversaries."""
    rows = []
    for s in shares:
        K = round(N * s)
        p = tail(hyper_pmf(N, K, n), n - Q + 1)
        rows.append({"share": s, "K": K, "per_period": p, "union_bound": min(1.0, p * periods),
                     "union_bound_percent": min(100.0, 100 * p * periods)})
    return rows


def region_dists(geo: Geo, share: float, pool_per_seat: int | None = None):
    """Adversarial-seat distribution of each region.

    ``pool_per_seat=None``: binomial (infinite pool, every seat independently
    adversarial with probability ``share``). Otherwise each region draws its
    ``n_r`` seats without replacement from a regional pool of
    ``n_r * pool_per_seat`` credentials with ``round(share * pool)`` adversaries.
    """
    out = []
    for n_r in geo.sizes:
        if pool_per_seat is None:
            out.append(binom_pmf(n_r, share))
        else:
            N = n_r * pool_per_seat
            out.append(hyper_pmf(N, round(share * N), n_r))
    return out


def joint_events(geo: Geo, dists) -> dict:
    """Exact probabilities of the four events for independent regions.

    DP over regions with state (total adversarial seats, regions where the
    adversary alone reaches q_r, regions the adversary blocks)."""
    F, R = geo.flat, geo.regional
    mc = geo.min_conflict
    state = {(0, 0, 0): 1.0}
    for (n_r, q), pmf in zip(zip(geo.sizes, geo.local), dists):
        nxt = {}
        for (tot, ctl, blk), p in state.items():
            for b, pb in enumerate(pmf):
                if pb == 0.0:
                    continue
                key = (tot + b, ctl + (b >= q), blk + (b >= n_r - q + 1))
                nxt[key] = nxt.get(key, 0.0) + p * pb
        state = nxt
    m = geo.m
    ev = {"block_flat": 0.0, "block": 0.0, "conflict_nc": 0.0, "control": 0.0}
    for (tot, ctl, blk), p in state.items():
        flat_block = tot >= geo.n - F + 1
        regional_block = blk >= m - R + 1
        if flat_block:
            ev["block_flat"] += p
        if flat_block or regional_block:
            ev["block"] += p
        if mc is not None and tot >= mc:
            ev["conflict_nc"] += p
        if tot >= F and ctl >= R:
            ev["control"] += p
    return ev


def horizon(per_committee: float, committees: int) -> float:
    """Boole bound over ``committees`` (possibly dependent) committees."""
    return min(1.0, per_committee * committees)


def elections_in(years: float, round_seconds=300, interval=20) -> int:
    return int(years * 365.25 * 86400 // (round_seconds * interval))


def rule_of_three(trials: int, alpha=0.05) -> float:
    """One-sided (1-alpha) upper bound on an event probability after
    ``trials`` independent trials with zero events: 1 - alpha**(1/trials)."""
    return 1 - alpha ** (1 / trials)


def exact_fraction_block_flat(N, K, n, t) -> Fraction:
    tot = comb(N, n)
    return Fraction(sum(comb(K, x) * comb(N - K, n - x) for x in range(t, n + 1) if n - x <= N - K), tot)
