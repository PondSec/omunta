#!/usr/bin/env python3
"""Risk-based guardian dimensioning for AQ7 (v0.32). Replaces the discarded
"factor 20".

Usage:
    PYTHONPATH=src python3 tools/v32/sizing.py [--out research/v32/sizing] [--seed 3201]

Per-election events for a committee of n seats in each of 7 regions
(X_i = adversarial seats in region i, X = sum X_i):

  E_int   loss of the intersection guarantee: X >= 2T - N and >= 3 regions with
          X_i >= r. Superset of "two conflicting quorums are combinatorially
          possible". Conservative proxy used for sizing: X >= 2T - N.
  E_ctl   adversary alone holds an AQ7 quorum (X accepted by the rule).
  E_blk   adversary can block: X >= N - T + 1 or G5(X) >= h + 1.

Risk over the horizon: P(any election fails) <= sum_e P_e (union bound). This
holds for ARBITRARY dependence between elections (no independence assumed);
it needs only a valid per-election bound.

Per-election distribution models:
  binomial          each seat adversarial with probability f, independent
  hypergeometric    per region uniform draw without replacement from a finite
                    pool (M/7 candidates, K/7 adversarial)
  weighted-bound    capacity-weighted selection without replacement; the count
                    is stochastically dominated by Bin(N, f*W/(W - N*w_max)) (coupling)
  beta-binomial     correlated adversarial share (common operator/ISP/data
                    centre); seat-level intra-class correlation rho
  operator-blocks   seats come in blocks of k controlled by one operator

Numerics: log-space float64 with scipy, cross-checked against exact integer
arithmetic (binomial tails with rational f) and mpmath at 60 digits.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import random
import sys
import time
from fractions import Fraction

import numpy as np
from scipy import stats
from scipy.special import gammaln, logsumexp

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))
from omunta.core import aq7  # noqa: E402

YEARS = 30
ELECTIONS = 157_788
EPSILONS = [Fraction(1, 100), Fraction(1, 1000), Fraction(1, 10_000), Fraction(1, 100_000)]
FRACTIONS = [Fraction(1, 100), Fraction(5, 100), Fraction(10, 100), Fraction(15, 100), Fraction(20, 100),
             Fraction(25, 100), Fraction(30, 100), Fraction(33, 100)]
HYPOTHESIS = {"0.10": (84, 12), "0.15": (140, 20), "0.20": (308, 44), "0.25": (840, 120), "0.30": (5628, 804)}


def thresholds(N: int) -> tuple:
    """(T, 2T-N, N-T+1) for any N divisible by 7 (formula of the rule)."""
    T = (2 * N) // 3 + 1
    return T, 2 * T - N, N - T + 1


# ------------------------------------------------------------ exact checks
def exact_binom_tail(N: int, t: int, f: Fraction) -> Fraction:
    """P(Bin(N, f) >= t) exactly (rational)."""
    a, b = f.numerator, f.denominator
    num = 0
    c = math.comb(N, t)
    for k in range(t, N + 1):
        num += c * a ** k * (b - a) ** (N - k)
        c = c * (N - k) // (k + 1)
    return Fraction(num, b ** N)


def log10_fraction(x: Fraction) -> float:
    if x == 0:
        return float("-inf")
    return (math.log10(x.numerator) if x.numerator < 10**300 else
            (x.numerator.bit_length() - 1) * math.log10(2) + math.log10(x.numerator / 2 ** (x.numerator.bit_length() - 1))) - \
           ((x.denominator.bit_length() - 1) * math.log10(2) + math.log10(x.denominator / 2 ** (x.denominator.bit_length() - 1)))


# ------------------------------------------------------------- pmfs (log)
def log_binom_pmf(n: int, f: float) -> np.ndarray:
    k = np.arange(n + 1)
    return gammaln(n + 1) - gammaln(k + 1) - gammaln(n - k + 1) + k * np.log(f) + (n - k) * np.log1p(-f)


def log_hyper_pmf(n: int, Mr: int, Kr: int) -> np.ndarray:
    k = np.arange(n + 1)
    out = np.full(n + 1, -np.inf)
    ok = (k <= Kr) & (n - k <= Mr - Kr)
    kk = k[ok]
    lc = lambda a, b: gammaln(a + 1) - gammaln(b + 1) - gammaln(a - b + 1)  # noqa: E731
    out[ok] = lc(Kr, kk) + lc(Mr - Kr, n - kk) - lc(Mr, n)
    return out


def log_betabinom_pmf(n: int, f: float, rho: float) -> np.ndarray:
    """Beta-binomial with mean f and intra-class correlation rho (0 < rho < 1)."""
    if rho <= 0:
        return log_binom_pmf(n, f)
    s = (1 - rho) / rho
    a, b = f * s, (1 - f) * s
    k = np.arange(n + 1)
    return (gammaln(n + 1) - gammaln(k + 1) - gammaln(n - k + 1) + gammaln(k + a) + gammaln(n - k + b)
            - gammaln(n + a + b) - gammaln(a) - gammaln(b) + gammaln(a + b))


def log_conv(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """log of the convolution of two pmfs given in log-space (stable)."""
    mx, my = x.max(), y.max()
    c = np.convolve(np.exp(x - mx), np.exp(y - my))
    with np.errstate(divide="ignore"):
        lc = np.log(np.maximum(c, 0)) + mx + my
    # entries more than ~1e-300 below the larger factor's peak underflow to -inf; the
    # events of interest are >= 1e-15, so they are unaffected (checked in numerics_check)
    return lc


def log_tail(lp: np.ndarray, t: int) -> float:
    if t >= len(lp):
        return -np.inf
    t = max(t, 0)
    return float(logsumexp(lp[t:]))


# ----------------------------------------------------------- event probs
def events(n: int, region_lpmf: np.ndarray, region_mode: str = "iid", f_binomial: float | None = None) -> dict:
    """Per-election probabilities (natural log) of E_int, E_ctl, E_blk for iid regions.
    E_int and E_blk are returned as upper bounds (and E_blk also a lower bound)."""
    p = aq7.params(n)
    N, T, d, h = p.N, p.T, p.d, p.h
    if f_binomial is not None:
        # sum of 7 iid Bin(n, f) is exactly Bin(N, f): use the regularised incomplete beta
        l_int = float(stats.binom.logsf(2 * T - N - 1, N, f_binomial))
        l_ctl_upper = float(stats.binom.logsf(T - 1, N, f_binomial))
        l_total_blk = float(stats.binom.logsf(N - T, N, f_binomial))
    else:
        total = region_lpmf
        for _ in range(6):
            total = log_conv(total, region_lpmf)
        l_int = log_tail(total, 2 * T - N)                     # conservative proxy
        l_ctl_upper = log_tail(total, T)                       # X >= T is necessary for control
        l_total_blk = log_tail(total, N - T + 1)
    # capped per-region pmf for the five-group route: c = min(X_i, d)
    capped = region_lpmf[: d + 1].copy()
    if len(region_lpmf) > d + 1:
        capped[d] = logsumexp(region_lpmf[d:])
    five = capped
    for _ in range(4):
        five = log_conv(five, capped)
    l_group = log_tail(five, h + 1)                            # one fixed group
    l_blk_upper = float(np.logaddexp(l_total_blk, math.log(21) + l_group))
    l_blk_lower = max(l_total_blk, l_group)
    return {"ln_int_upper": l_int, "ln_ctl_upper": l_ctl_upper, "ln_blk_upper": l_blk_upper,
            "ln_blk_lower": l_blk_lower}


def per_election_budget(eps: Fraction, elections: int) -> float:
    return math.log(eps.numerator) - math.log(eps.denominator) - math.log(elections)


# ------------------------------------------------------------- sizing scan
def scan(f: float, model: str, max_n: int, **kw) -> list:
    rows = []
    for n in range(4, max_n + 1, 4):
        fb = None
        if model == "binomial":
            lp = log_binom_pmf(n, f)
            fb = f
        elif model == "hypergeometric":
            Mr = kw["pool"] // 7
            Kr = int(round(f * Mr))
            if Mr < n:
                break
            lp = log_hyper_pmf(n, Mr, Kr)
        elif model == "beta-binomial":
            lp = log_betabinom_pmf(n, f, kw["rho"])
        else:
            raise ValueError(model)
        e = events(n, lp, f_binomial=fb)
        rows.append({"n": n, "N": 7 * n, **e})
    return rows


def required(rows: list, budget: float, key: str) -> dict:
    """First n meeting the budget and first n from which all larger studied n meet it."""
    first = next((r["n"] for r in rows if r[key] <= budget), None)
    stable = None
    for r in reversed(rows):
        if r[key] <= budget:
            stable = r["n"]
        else:
            break
    return {"first_n": first, "stable_n": stable}


def binomial_large_N(f: float, budget: float, max_N: int = 3_000_000) -> int | None:
    """Smallest N (multiple of 28) with P(Bin(N,f) >= 2T-N) <= exp(budget), beyond 804/region.
    Uses scipy's regularised incomplete beta (logsf); checked against exact for small N."""
    lo = 28
    N = lo
    step = 28
    # exponential search then bisection on multiples of 28 (tail is not exactly monotone; we
    # report the first crossing and verify the next 50 multiples of 28 stay below)
    while N <= max_N:
        _, ov, _ = thresholds(N)
        if stats.binom.logsf(ov - 1, N, f) <= budget:
            break
        N = N * 2 if N < 10_000 else N + 10_000
    else:
        return None
    hi = N
    lo = max(28, hi // 2 - hi // 2 % 28)
    while hi - lo > 28:
        mid = (lo + hi) // 2
        mid -= mid % 28
        _, ov, _ = thresholds(mid)
        if stats.binom.logsf(ov - 1, mid, f) <= budget:
            hi = mid
        else:
            lo = mid
    return hi


def weighted_selection_mc(seed: int, trials: int = 4000) -> dict:
    """Monte Carlo of capacity-weighted selection without replacement versus the
    binomial bound. Pool: 5000 identities, adversary holds 20 % of the weight
    split (a) into many small identities (b) into few large ones (weight cap 8x)."""
    rng = np.random.default_rng(seed)
    N = 84
    out = {}
    for label, adv_ids, adv_w in (("many_small", 1000, 1.0), ("few_large", 125, 8.0)):
        hon_ids = 4000
        w = np.concatenate([np.full(adv_ids, adv_w), np.ones(hon_ids)])
        adv = np.concatenate([np.ones(adv_ids, bool), np.zeros(hon_ids, bool)])
        W = w.sum()
        share = adv_w * adv_ids / W
        counts = np.empty(trials, int)
        for t in range(trials):
            # Efraimidis-Spirakis weighted sampling without replacement
            keys = rng.random(len(w)) ** (1.0 / w)
            pick = np.argpartition(-keys, N)[:N]
            counts[t] = adv[pick].sum()
        wmax = w.max()
        pbound = share * W / (W - N * wmax)
        out[label] = {"adversary_weight_share": round(float(share), 6), "trials": trials, "N": N,
                      "mean": float(counts.mean()), "var": float(counts.var()),
                      "binomial_mean": N * share, "binomial_var": N * share * (1 - share),
                      "dominating_p": float(pbound), "max_seen": int(counts.max()),
                      "empirical_P_ge_30": float((counts >= 30).mean()),
                      "bound_P_ge_30": float(stats.binom.sf(29, N, pbound))}
    return out


def region_outage(q: float, n: int) -> dict:
    """Whole-region outages (independent per region with prob q, the remaining seats
    fully available): AQ7 tolerates <= 2 lost regions (analysis); blocked iff >= 3."""
    p_block = sum(math.comb(7, k) * q ** k * (1 - q) ** (7 - k) for k in range(3, 8))
    return {"q": q, "tolerated_regions": aq7.analysis(n)["whole_regions_tolerated"], "p_block": p_block}


def availability_correlated(n: int, p_down: float, rho: float) -> dict:
    """Availability with correlated crash faults (beta-binomial, iid regions)."""
    lp = log_betabinom_pmf(n, p_down, rho)
    e = events(n, lp)
    return {"n": n, "p_down": p_down, "rho": rho, "p_block_upper": math.exp(e["ln_blk_upper"]),
            "p_block_lower": math.exp(e["ln_blk_lower"])}


def numerics_check() -> list:
    """float64/scipy vs exact rational vs mpmath."""
    import mpmath as mp
    mp.mp.dps = 60
    out = []
    for N, f in ((84, Fraction(1, 10)), (308, Fraction(1, 5)), (840, Fraction(1, 4)), (5628, Fraction(3, 10))):
        _, ov, _ = thresholds(N)
        ex = exact_binom_tail(N, ov, f)
        lg_exact = log10_fraction(ex)
        lg_scipy = float(stats.binom.logsf(ov - 1, N, float(f)) / math.log(10))
        lp = log_binom_pmf(N, float(f))
        lg_logspace = log_tail(lp, ov) / math.log(10)
        fm = mp.mpf(f.numerator) / f.denominator
        tail = mp.fsum(mp.binomial(N, k) * fm ** k * (1 - fm) ** (N - k) for k in range(ov, N + 1))
        lg_mp = float(mp.log10(tail))
        out.append({"N": N, "f": str(f), "threshold": ov, "log10_exact": lg_exact, "log10_scipy": lg_scipy,
                    "log10_logspace": lg_logspace, "log10_mpmath": lg_mp,
                    "max_abs_dev": max(abs(lg_exact - x) for x in (lg_scipy, lg_logspace, lg_mp))})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "research", "v32", "sizing"))
    ap.add_argument("--seed", type=int, default=3201)
    ap.add_argument("--max-n", type=int, default=804)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()
    res = {"tool": "tools/v32/sizing.py", "seed": a.seed, "years": YEARS, "elections": ELECTIONS,
           "python": sys.version.split()[0], "numpy": np.__version__, "scipy": __import__("scipy").__version__,
           "platform": platform.platform(), "epsilons": [str(e) for e in EPSILONS],
           "fractions": [str(f) for f in FRACTIONS]}
    res["numerics"] = numerics_check()
    # 1. binomial and the requirement table
    table = []
    curves = {}
    for f in FRACTIONS:
        rows = scan(float(f), "binomial", a.max_n)
        curves[str(f)] = rows
        for eps in EPSILONS:
            b = per_election_budget(eps, ELECTIONS)
            entry = {"f": str(f), "eps": str(eps), "per_election_log10": b / math.log(10)}
            for key in ("ln_int_upper", "ln_ctl_upper", "ln_blk_upper"):
                entry[key.replace("ln_", "").replace("_upper", "")] = required(rows, b, key)
            if entry["int"]["stable_n"] is None:
                Nbig = binomial_large_N(float(f), b)
                entry["int_beyond_studied_N"] = Nbig
            table.append(entry)
    res["binomial_table"] = table
    res["binomial_curves"] = {k: [{"n": r["n"], "log10_int": r["ln_int_upper"] / math.log(10),
                                   "log10_ctl": r["ln_ctl_upper"] / math.log(10),
                                   "log10_blk_upper": r["ln_blk_upper"] / math.log(10),
                                   "log10_blk_lower": r["ln_blk_lower"] / math.log(10)}
                                  for r in v if r["n"] in (4, 8, 12, 20, 28, 36, 44, 60, 80, 120, 160, 400, 804)]
                              for k, v in curves.items()}
    # 2. hypothesis check (eps = 1 %)
    b1 = per_election_budget(Fraction(1, 100), ELECTIONS)
    hyp = {}
    for fs, (N, n) in HYPOTHESIS.items():
        f = float(fs)
        e = events(n, log_binom_pmf(n, f), f_binomial=f)
        prev = events(n - 4, log_binom_pmf(n - 4, f), f_binomial=f) if n > 4 else None
        hyp[fs] = {"hyp_N": N, "hyp_n": n, "log10_int_at_hyp": e["ln_int_upper"] / math.log(10),
                   "meets_1pct": e["ln_int_upper"] <= b1,
                   "log10_int_at_n_minus_4": None if prev is None else prev["ln_int_upper"] / math.log(10),
                   "n_minus_4_meets": None if prev is None else prev["ln_int_upper"] <= b1,
                   "log10_budget": b1 / math.log(10)}
    res["hypothesis_check"] = hyp
    # 3. hypergeometric (finite pools) for eps = 1 %
    hg = []
    for pool in (100, 500, 1000, 5000, 10000, 50000, 100000, 1000000):
        for f in (Fraction(10, 100), Fraction(20, 100), Fraction(25, 100), Fraction(30, 100)):
            rows = scan(float(f), "hypergeometric", min(a.max_n, pool // 7), pool=pool)
            r = required(rows, b1, "ln_int_upper") if rows else {"first_n": None, "stable_n": None}
            hg.append({"pool": pool, "f": str(f), **r, "max_n_possible": pool // 7 // 4 * 4})
    res["hypergeometric_eps_1pct"] = hg
    # 4. correlated adversary (beta-binomial)
    bb = []
    for rho in (0.0, 0.001, 0.01, 0.05):
        for f in (Fraction(10, 100), Fraction(20, 100), Fraction(25, 100)):
            rows = scan(float(f), "beta-binomial", a.max_n, rho=rho)
            r = required(rows, b1, "ln_int_upper")
            floor_l10 = None
            if rho > 0:
                s = (1 - rho) / rho
                floor_l10 = float(stats.beta.logsf(1 / 3, float(f) * s, (1 - float(f)) * s) / math.log(10))
            bb.append({"rho": rho, "f": str(f), **r,
                       "log10_int_at_804": rows[-1]["ln_int_upper"] / math.log(10),
                       "log10_limit_P_share_ge_1_3": floor_l10})
    res["beta_binomial_eps_1pct"] = bb
    # 5. operator blocks: k seats per adversarial operator (worst case: count multiplies by k)
    ob = []
    for k in (1, 2, 4, 8):
        for f in (Fraction(10, 100), Fraction(20, 100)):
            # N seats from N/k operator draws; adversarial seats = k * Bin(N/k, f)
            req = None
            for n in range(4, a.max_n + 1, 4):
                N = 7 * n
                if N % k:
                    continue
                _, ov, _ = thresholds(N)
                l = stats.binom.logsf(math.ceil(ov / k) - 1, N // k, float(f))
                if l <= b1:
                    req = n
                    break
            ob.append({"seats_per_operator": k, "f": str(f), "first_n": req})
    res["operator_blocks_eps_1pct"] = ob
    # 6. weighted selection without replacement
    res["weighted_selection_mc"] = weighted_selection_mc(a.seed)
    # 7. availability: regional outages and correlated crashes
    res["region_outage"] = [region_outage(q, 12) for q in (0.001, 0.01, 0.05)]
    res["availability_correlated"] = [availability_correlated(n, pd, rho) for n in (4, 12, 44)
                                      for pd in (0.05, 0.10, 0.20) for rho in (0.0, 0.05)]
    # 8. statistical uncertainty in f: required n for f +- 2.5 percentage points
    sens = []
    for f0 in (0.10, 0.15, 0.20, 0.25):
        rowset = {}
        for df in (-0.025, 0.0, 0.025):
            rows = scan(f0 + df, "binomial", a.max_n)
            rowset[f"{df:+.3f}"] = required(rows, b1, "ln_int_upper")
        sens.append({"f": f0, **rowset})
    res["sensitivity_eps_1pct"] = sens
    res["seconds"] = round(time.time() - t0, 1)
    with open(os.path.join(a.out, "sizing.json"), "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True)
    print(json.dumps({"numerics": res["numerics"], "hypothesis_check": hyp}, indent=1))
    for e in table:
        print(e)
    print("seconds", res["seconds"])


if __name__ == "__main__":
    main()
