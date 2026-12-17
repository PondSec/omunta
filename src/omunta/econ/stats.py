"""Exact binomial confidence bounds for sanction experiments (v0.25).

One-sided Clopper-Pearson bounds are computed with integer arithmetic only:
the bound is searched on the grid ``m / 10**digits`` and every comparison
of a binomial tail with ``alpha`` is an exact integer comparison. The lower
bound is rounded *down* and the upper bound *up* to the grid, so rounding
never makes a result look better than the data.

Lower bound for ``s`` successes in ``n`` trials at level ``alpha``:
the largest ``p`` with ``P[X >= s | n, p] <= alpha`` (for ``s = 0``: 0).
For ``s = n`` this is ``alpha ** (1/n)``.

Statistical validity requires independent trials with a constant success
probability and a sample size fixed in advance (see STATISTICAL_METHODS.md).
:func:`independence_audit` removes repetitions of the *same* deterministic
run before counting; it cannot detect shared systematic errors.
"""
from __future__ import annotations

from fractions import Fraction
from math import comb

from .esi import EconError

DIGITS = 9


def _alpha(alpha) -> Fraction:
    if isinstance(alpha, (float, bool)):
        raise EconError("alpha must be a Fraction or decimal string")
    a = Fraction(alpha)
    if not 0 < a < 1:
        raise EconError("alpha must lie in (0, 1)")
    return a


def _counts(s: int, n: int) -> None:
    for x in (s, n):
        if isinstance(x, bool) or not isinstance(x, int):
            raise EconError("counts must be integers")
    if not 0 <= s <= n:
        raise EconError("need 0 <= successes <= trials")


def _upper_tail(n: int, s: int, m: int, d: int) -> int:
    """D**n * P[X >= s] for p = m/d (exact integer)."""
    return sum(comb(n, k) * m ** k * (d - m) ** (n - k) for k in range(s, n + 1))


def _lower_tail(n: int, s: int, m: int, d: int) -> int:
    """D**n * P[X <= s] for p = m/d (exact integer)."""
    return sum(comb(n, k) * m ** k * (d - m) ** (n - k) for k in range(0, s + 1))


def clopper_pearson_lower(successes: int, trials: int, alpha, digits: int = DIGITS) -> Fraction:
    """One-sided exact lower confidence bound (confidence 1 - alpha), rounded down."""
    _counts(successes, trials)
    a = _alpha(alpha)
    if successes == 0:
        return Fraction(0)
    d = 10 ** digits
    limit = a.numerator * d ** trials
    lo, hi = 0, d          # invariant: tail(lo) <= alpha, tail(hi) > alpha
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if _upper_tail(trials, successes, mid, d) * a.denominator <= limit:
            lo = mid
        else:
            hi = mid
    return Fraction(lo, d)


def clopper_pearson_upper(successes: int, trials: int, alpha, digits: int = DIGITS) -> Fraction:
    """One-sided exact upper confidence bound, rounded up."""
    _counts(successes, trials)
    a = _alpha(alpha)
    if successes == trials:
        return Fraction(1)
    d = 10 ** digits
    limit = a.numerator * d ** trials
    lo, hi = 0, d          # invariant: P[X<=s|lo] > alpha, P[X<=s|hi] <= alpha
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if _lower_tail(trials, successes, mid, d) * a.denominator <= limit:
            hi = mid
        else:
            lo = mid
    return Fraction(hi, d)


def all_success_lower(trials: int, alpha, digits: int = DIGITS) -> Fraction:
    """Closed form alpha**(1/n) for s = n, on the same grid (rounded down)."""
    _counts(trials, trials)
    a = _alpha(alpha)
    d = 10 ** digits
    lo, hi = 0, d
    while lo + 1 < hi:            # largest m with (m/d)**n <= alpha
        mid = (lo + hi) // 2
        if mid ** trials * a.denominator <= a.numerator * d ** trials:
            lo = mid
        else:
            hi = mid
    return Fraction(lo, d)


def bonferroni(total_alpha, groups: int) -> Fraction:
    if isinstance(groups, bool) or not isinstance(groups, int) or groups < 1:
        raise EconError("groups must be a positive integer")
    return _alpha(total_alpha) / groups


def group_bounds(counts: dict, total_alpha="0.05") -> dict:
    """Bonferroni-corrected one-sided lower bounds for pre-defined groups.

    ``counts`` maps group -> (successes, trials). The joint statement "every
    group's success probability is at least its bound" holds with
    confidence >= 1 - total_alpha. The combined conservative bound is the
    minimum over groups (valid for any mixture of the tested conditions).
    """
    if not counts:
        raise EconError("no groups")
    a = bonferroni(total_alpha, len(counts))
    rows = {}
    for g, (s, n) in counts.items():
        rows[g] = {"successes": s, "trials": n, "point": None if n == 0 else Fraction(s, n),
                   "lower": clopper_pearson_lower(s, n, a) if n else Fraction(0),
                   "upper": clopper_pearson_upper(s, n, a) if n else Fraction(1)}
    return {"alpha_total": Fraction(total_alpha), "alpha_group": a, "groups": rows,
            "combined_lower": min(r["lower"] for r in rows.values())}


def independence_audit(trials: list) -> dict:
    """Detect repetitions that must not count as independent evidence.

    Each trial is a dict with ``id``, ``group``, ``seed``, ``config`` (a hash
    of every non-seed parameter) and ``fingerprint`` (a hash of the outcome
    trace). Two trials with equal (group, seed, config) are the same
    deterministic experiment; only the first counts. Equal fingerprints under
    different seeds are reported (possible lack of variation), but counted.
    """
    seen_ids, keys, prints = set(), {}, {}
    duplicates, same_trace = [], []
    kept = []
    for t in trials:
        if t["id"] in seen_ids:
            raise EconError(f"trial id {t['id']} appears twice")
        seen_ids.add(t["id"])
        key = (t["group"], t["seed"], t["config"])
        if key in keys:
            duplicates.append([t["id"], keys[key]])
            continue
        keys[key] = t["id"]
        fp = (t["group"], t.get("fingerprint"))
        if t.get("fingerprint") is not None and fp in prints:
            same_trace.append([t["id"], prints[fp]])
        else:
            prints[fp] = t["id"]
        kept.append(t)
    return {"kept": kept, "duplicates": duplicates, "identical_traces": same_trace,
            "distinct_seeds": len({(t["group"], t["seed"]) for t in kept})}


def decimal(x: Fraction, digits: int = 6, *, up: bool = False) -> str:
    """Exact decimal rendering, rounded down (or up)."""
    scale = 10 ** digits
    q = x * scale
    v = -((-q.numerator) // q.denominator) if up else q.numerator // q.denominator
    w, f = divmod(v, scale)
    return f"{w}.{f:0{digits}d}"
