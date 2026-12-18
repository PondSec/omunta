#!/usr/bin/env python3
"""Correlated failures by region, operator and infrastructure for AQ7 (Q7-002).

Usage:  python3 tools/v32/correlated_risk.py [--samples 200000] [--seed 3202]
                                            [--out research/v32/risk/correlated.json]

The existing sizing model (tools/v32/sizing.py) treats region outages and
correlated seat faults separately. This model combines them in one
hierarchy and asks, for every planned geometry 28 ... 840, how sensitive
availability and fault tolerance are to each assumption.

Hierarchy (one observation, e.g. one day):
  zones      the 7 regions form 3 macro zones of sizes 3, 2, 2 (e.g. shared
             sea cables or one jurisdiction); a zone fails with q_zone and
             takes all its regions down
  regions    each region fails independently with q_region
  providers  M infrastructure providers (cloud, AS, hosting) with market
             shares s_1 >= ... >= s_M (geometric decay from the top share);
             provider j fails with q_provider and takes down every operator
             block hosted on it, in every region
  operators  seats come in blocks of k seats run by one operator in one
             region; a block sits on one provider (drawn by share) and
             crashes with q_operator
  seats      every remaining seat fails independently with q_seat
Liveness: the online honest seats per region must satisfy AQ7
(omunta.core.aq7, vectorised below and cross-checked against accept()).

Safety: operators are compromised with p_operator (whole block Byzantine)
and providers with p_provider (every block on it Byzantine). Conflicting
certificates need at least 2T - N Byzantine seats (Satz 5, Z3-proved), so
P(Byzantine >= 2T - N) is an upper bound for the per-observation risk.
It is computed exactly (binomial mixture over provider subsets).

Monte Carlo resolution: an unavailability of 0 in S samples is reported with
the one-sided 95 % bound 3/S ("rule of three"), never as 0.
"""
from __future__ import annotations

import argparse
import itertools as it
import json
import math
import os
import sys

import numpy as np
from scipy import stats

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))
from omunta.core import aq7  # noqa: E402

GEOMETRIES = [4, 8, 12, 20, 28, 44, 60, 80, 120]
ZONES = [(0, 1, 2), (3, 4), (5, 6)]

BASE = {
    "q_zone": 1e-4, "q_region": 1e-3,
    "providers": 6, "top_share": 0.35, "q_provider": 1e-3,
    "block": 1, "q_operator": 5e-3, "q_seat": 1e-2,
    "p_operator": 0.10, "p_provider": 0.0,
}

# one-at-a-time sensitivity, every other parameter at BASE
SWEEPS = {
    "q_region": [0.0, 1e-3, 1e-2, 5e-2],
    "q_zone": [0.0, 1e-4, 1e-3, 1e-2],
    "top_share": [0.2, 0.35, 0.5, 0.7],
    "q_provider": [0.0, 1e-3, 1e-2, 5e-2],
    "block": [1, 2, 4, 8],
    "q_operator": [0.0, 5e-3, 2e-2, 5e-2],
    "q_seat": [1e-3, 1e-2, 5e-2, 1e-1],
}
# (parameter, values, overrides of BASE for this sweep)
SAFETY_SWEEPS = {
    "p_operator": ([0.05, 0.10, 0.20, 0.25, 0.30], {}),
    "block": ([1, 2, 4, 8], {}),
    "p_provider": ([0.0, 1e-3, 1e-2], {}),
    "top_share": ([0.2, 0.3, 0.35, 0.5, 0.7], {"p_provider": 1e-3}),
}


def shares(m: int, top: float) -> np.ndarray:
    """Geometric market shares with the given top share (sum 1, non-increasing)."""
    if m == 1:
        return np.array([1.0])
    lo, hi = 1e-9, 1.0
    for _ in range(200):                       # solve s1 = top for decay factor a
        a = (lo + hi) / 2
        w = a ** np.arange(m)
        if w[0] / w.sum() > top:
            lo = a
        else:
            hi = a
    w = a ** np.arange(m)
    return w / w.sum()


def accept_vec(counts: np.ndarray, n: int) -> np.ndarray:
    """AQ7 for an array of shape (S, 7) of signing seats per region."""
    p = aq7.params(n)
    m = np.minimum(n - counts, p.d)
    m.sort(axis=1)
    return (counts.sum(axis=1) >= p.T) & (m[:, 2:].sum(axis=1) <= p.h)


def simulate_availability(n: int, prm: dict, samples: int, rng: np.random.Generator) -> dict:
    k = prm["block"]
    assert n % k == 0, "operator blocks must divide the seats per region"
    blocks = n // k
    sh = shares(prm["providers"], prm["top_share"])
    out_blocked = 0
    done = 0
    batch = 50_000
    while done < samples:
        s = min(batch, samples - done)
        zone_down = rng.random((s, len(ZONES))) < prm["q_zone"]
        reg_down = rng.random((s, 7)) < prm["q_region"]
        for z, regs in enumerate(ZONES):
            reg_down[:, list(regs)] |= zone_down[:, [z]]
        prov_down = rng.random((s, len(sh))) < prm["q_provider"]
        down_share = (prov_down * sh).sum(axis=1)                       # share of blocks on failed providers
        p_block_up = (1.0 - down_share)[:, None] * (1.0 - prm["q_operator"])
        up_blocks = rng.binomial(blocks, np.broadcast_to(p_block_up, (s, 7)))
        online = rng.binomial(up_blocks * k, 1.0 - prm["q_seat"])
        online[reg_down] = 0
        out_blocked += int((~accept_vec(online, n)).sum())
        done += s
    u = out_blocked / samples
    lo, hi = wilson(out_blocked, samples)
    return {"unavailability": u, "ci95": [lo, hi], "blocked": out_blocked, "samples": samples,
            "upper95": hi if out_blocked else 3.0 / samples}


def wilson(x: int, nn: int, z: float = 1.96) -> tuple:
    if nn == 0:
        return 0.0, 1.0
    ph = x / nn
    den = 1 + z * z / nn
    c = (ph + z * z / (2 * nn)) / den
    w = z * math.sqrt(ph * (1 - ph) / nn + z * z / (4 * nn * nn)) / den
    return max(0.0, c - w), min(1.0, c + w)


def safety_risk(n: int, prm: dict) -> dict:
    """Exact P(Byzantine seats >= 2T - N) for compromised operators and providers.
    Blocks on a compromised provider are Byzantine; every other block is
    Byzantine with p_operator. Mixture over all provider subsets."""
    p = aq7.params(n)
    k = prm["block"]
    B = p.N // k                                # operator blocks in total
    need = -(-(2 * p.T - p.N) // k)            # blocks needed, ceil
    sh = shares(prm["providers"], prm["top_share"])
    pp, po = prm["p_provider"], prm["p_operator"]
    total = 0.0
    for sub in it.product((0, 1), repeat=len(sh)):
        w = 1.0
        for bit in sub:
            w *= pp if bit else (1 - pp)
        if w == 0.0:
            continue
        s = float(np.dot(sub, sh))
        # blocks on compromised providers: Bin(B, s); others Byzantine with po
        # => each block Byzantine independently with s + (1 - s) po
        q = min(1.0, max(0.0, s + (1 - s) * po))
        total += w * float(stats.binom.sf(need - 1, B, q))
    return {"p_byz_ge_overlap": total, "overlap": 2 * p.T - p.N, "blocks_needed": need, "blocks": B,
            "expected_share": po + pp * (1 - po)}


def region_floor(prm: dict) -> float:
    """Exact P(at least three regions down) from zone and region outages alone.
    Three missing regions always block (3n > N - T for every n), so this is a
    lower bound for the unavailability that no seat count can remove."""
    tot = 0.0
    for zbits in it.product((0, 1), repeat=len(ZONES)):
        wz = 1.0
        for b in zbits:
            wz *= prm["q_zone"] if b else 1 - prm["q_zone"]
        forced = sum(len(ZONES[z]) for z, b in enumerate(zbits) if b)
        free = 7 - forced
        need = max(0, 3 - forced)
        tot += wz * float(stats.binom.sf(need - 1, free, prm["q_region"])) if need else wz
    return tot


def uniform_loss_limit(n: int) -> dict:
    """Largest seat loss L per region, equal in all seven regions, that AQ7 still
    accepts. A provider (or any cause) that removes more than the share L/n of
    every region blocks the network, whatever N is."""
    L = max(x for x in range(n + 1) if aq7.accept([n - x] * 7, n))
    return {"seats_per_region": L, "share": L / n}


def exact_iid_unavailability(n: int, q_seat: float) -> float:
    """Exact unavailability with independent seat failures only (enumeration of
    sorted count vectors with multinomial weights), for the cross-check."""
    pmf = stats.binom.pmf(np.arange(n + 1), n, 1 - q_seat)
    tot = 0.0
    for combo in it.combinations_with_replacement(range(n + 1), 7):
        if aq7.accept(list(combo), n):
            continue
        mult = math.factorial(7)
        for v in set(combo):
            mult //= math.factorial(combo.count(v))
        tot += mult * float(np.prod(pmf[list(combo)]))
    return tot


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=200_000)
    ap.add_argument("--seed", type=int, default=3202)
    ap.add_argument("--out", default=os.path.join(ROOT, "research", "v32", "risk", "correlated.json"))
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    res = {"base": BASE, "zones": ZONES, "samples": a.samples, "seed": a.seed,
           "provider_shares_base": [round(x, 4) for x in shares(BASE["providers"], BASE["top_share"])],
           "availability": {}, "safety": {}, "checks": {}}
    # cross-check of the vectorised rule and the sampler against exact enumeration
    for n in (4, 8):
        cnt = rng.integers(0, n + 1, size=(20_000, 7))
        assert all(bool(x) == aq7.accept(list(map(int, c)), n) for x, c in zip(accept_vec(cnt, n), cnt))
    prm = dict(BASE, q_zone=0.0, q_region=0.0, q_provider=0.0, q_operator=0.0, q_seat=0.1)
    mc = simulate_availability(4, prm, a.samples, rng)
    ex = exact_iid_unavailability(4, 0.1)
    res["checks"]["iid_n4_q10"] = {"exact": ex, "mc": mc["unavailability"], "ci95": mc["ci95"],
                                   "inside_ci": mc["ci95"][0] <= ex <= mc["ci95"][1]}
    print("check n=4 q_seat=10%: exact", ex, "mc", mc["unavailability"], flush=True)
    res["uniform_loss_limit"] = {str(7 * n): uniform_loss_limit(n) for n in GEOMETRIES}
    res["region_floor"] = {name: {str(v): region_floor(dict(BASE, **{name: v})) for v in vals}
                           for name, vals in SWEEPS.items() if name in ("q_region", "q_zone")}
    print("uniform loss limit:", {k: round(v["share"], 3) for k, v in res["uniform_loss_limit"].items()}, flush=True)
    for name, values in SWEEPS.items():
        res["availability"][name] = {}
        for v in values:
            prm = dict(BASE, **{name: v})
            row = {}
            for n in GEOMETRIES:
                if n % prm["block"]:
                    continue
                row[str(7 * n)] = simulate_availability(n, prm, a.samples, rng)
            res["availability"][name][str(v)] = row
            print(f"avail {name}={v}: " + " ".join(f"{N}:{r['unavailability']:.2e}" for N, r in row.items()),
                  flush=True)
    for name, (values, over) in SAFETY_SWEEPS.items():
        res["safety"][name] = {"overrides": over}
        for v in values:
            prm = dict(BASE, **over, **{name: v})
            row = {str(7 * n): safety_risk(n, prm) for n in GEOMETRIES if n % prm["block"] == 0}
            res["safety"][name][str(v)] = row
            print(f"safety {name}={v}: " + " ".join(f"{N}:{r['p_byz_ge_overlap']:.1e}" for N, r in row.items()),
                  flush=True)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True)
        fh.write("\n")
    return 0 if res["checks"]["iid_n4_q10"]["inside_ci"] else 1


if __name__ == "__main__":
    sys.exit(main())
