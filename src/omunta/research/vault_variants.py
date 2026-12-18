"""VAULT-001c: compare erasure-code variants for the document vault (RESEARCH MODEL).

Variants k/n (any k of n fragments rebuild the file): 5/7 (v0.31 default),
8/14, 20/50, 34/85. Everything here is a model or a local codec measurement;
nothing is a field measurement.

* storage factor n/k and tolerated losses n-k;
* unavailability with independent holder availability ``a``;
* annual loss probability: the Markov chain of
  :func:`omunta.research.vault.loss_probability` (identical semantics, built
  as a transition matrix so that n = 85 stays cheap; equality is tested);
* repair traffic: rebuilding one lost fragment downloads k fragments of size
  F/k, i.e. the whole file F, and uploads F/k;
* region placement on R regions with more fragments than regions:
  balanced loads, number of whole regions whose simultaneous outage is
  survivable, and unreachability under independent region outages combined
  with independent holder availability (exact enumeration of region subsets).
"""
from __future__ import annotations

from itertools import combinations
from math import comb

VARIANTS = ((5, 7), (8, 14), (20, 50), (34, 85))
REGIONS = 7


def binom_pmf(n: int, p: float, j: int) -> float:
    return comb(n, j) * p ** j * (1 - p) ** (n - j)


def unavailable(k: int, n: int, availability: float) -> float:
    """P(fewer than k of n independent holders reachable)."""
    q = 1 - availability
    return sum(binom_pmf(n, q, j) for j in range(n - k + 1, n + 1))


def transition(k: int, n: int, depart_per_day: float, repair_days: float):
    """Daily transition over m = missing fragments (0..n-k) plus loss."""
    m_max = n - k
    r = min(1.0, 1.0 / repair_days)
    rows = []
    for m in range(m_max + 1):
        alive = n - m
        row = [0.0] * (m_max + 1)
        lost = 0.0
        for dep in range(alive + 1):
            pd = binom_pmf(alive, depart_per_day, dep)
            m2 = m + dep
            if m2 > m_max:
                lost += pd
                continue
            for rep in range(m2 + 1):
                row[m2 - rep] += pd * binom_pmf(m2, r, rep)
        rows.append((row, lost))
    return rows


def loss_probability(k: int, n: int, depart_per_day: float, repair_days: float, days: int = 365) -> float:
    rows = transition(k, n, depart_per_day, repair_days)
    state = [1.0] + [0.0] * (n - k)
    lost = 0.0
    for _ in range(days):
        nxt = [0.0] * len(state)
        for m, p in enumerate(state):
            if p:
                row, lo = rows[m]
                lost += p * lo
                for j, v in enumerate(row):
                    if v:
                        nxt[j] += p * v
        state = nxt
    return lost


def region_loads(n: int, regions: int = REGIONS) -> list[int]:
    base, extra = divmod(n, regions)
    return [base + (i < extra) for i in range(regions)]


def regions_survivable(k: int, n: int, regions: int = REGIONS) -> int:
    """Largest j such that any j whole regions may be down at once (worst case)."""
    loads = sorted(region_loads(n, regions), reverse=True)
    acc, j = 0, 0
    for x in loads:
        if acc + x > n - k:
            break
        acc += x
        j += 1
    return j


def unreachable_with_regions(k: int, n: int, region_down: float, availability: float,
                             regions: int = REGIONS) -> float:
    """Regions fail independently with ``region_down``; holders in live regions
    are reachable independently with ``availability``. Exact over all subsets."""
    loads = region_loads(n, regions)
    total = 0.0
    for d in range(regions + 1):
        for down in combinations(range(regions), d):
            p_sub = region_down ** d * (1 - region_down) ** (regions - d)
            live = n - sum(loads[i] for i in down)
            if live < k:
                total += p_sub
                continue
            total += p_sub * sum(binom_pmf(live, 1 - availability, j) for j in range(live - k + 1, live + 1))
    return total


def repair_traffic(k: int, n: int, file_bytes: int) -> dict:
    frag = -(-file_bytes // k)
    return {"fragment_bytes": frag, "download_per_repaired_fragment": k * frag, "upload_per_helper": frag,
            "stored_bytes": n * frag}


def repair_seconds(k: int, file_bytes: int, down_bps: float, up_bps: float) -> float:
    """Network time to rebuild one fragment: k helpers send F/k in parallel."""
    frag = -(-file_bytes // k)
    return max(k * frag * 8 / down_bps, frag * 8 / up_bps)
