"""Static check over local failure states. No key transfer, no authority on votes."""
from itertools import product

from itertools import combinations

from ..core.quorum import AQ7, DUAL


def _readable(online, sizes, copies, max_withheld):
    return sum(int(max(0, o + c - n) > b) for o, n, c, b in zip(online, sizes, copies, max_withheld))


def _check_inputs(geo, copies, max_withheld):
    if len(copies) != geo.m or len(max_withheld) != geo.m:
        raise ValueError("geometry")
    for n, c, b in zip(geo.sizes, copies, max_withheld):
        if not (type(c) is int and type(b) is int and 0 <= c <= n and 0 <= b <= n):
            raise ValueError("holder count")


def plan_counts(geo, copies, k, max_withheld):
    """Rule-neutral variant: every per-region online vector the geometry accepts
    (geo.accepts_counts), worst readable count first, ties by smallest vector.
    Exhaustive, so only for small geometries (7 x 4 = 78,125 vectors)."""
    _check_inputs(geo, copies, max_withheld)
    best = None
    for online in product(*(range(n + 1) for n in geo.sizes)):
        if geo.accepts_counts(online):
            cand = (_readable(online, geo.sizes, copies, max_withheld), online)
            if best is None or cand < best:
                best = cand
    have, worst = best
    return dict(pass_check=have >= k, min_available=have, witness_online=worst)


def plan_monotone(geo, copies, k, max_withheld):
    """Exact for any monotone rule, in 2^m evaluations (v0.32, used for aq7 where
    plan_counts would enumerate (n+1)^7 vectors).

    Region i is readable iff online_i > t_i = n_i - c_i + b_i. For a fixed set R of
    readable regions the adversary's best accepted vector is online_i = n_i in R and
    online_i = min(n_i, t_i) outside R (monotonicity: more online seats never turn an
    accepted vector into a rejected one). So the minimum number of readable regions
    is the smallest |R| whose vector is accepted. Ties: smallest witness vector."""
    _check_inputs(geo, copies, max_withheld)
    m = geo.m
    t = [min(n, max(0, n - c + b)) for n, c, b in zip(geo.sizes, copies, max_withheld)]
    for size in range(m + 1):
        found = []
        for R in combinations(range(m), size):
            online = tuple(geo.sizes[i] if i in R else t[i] for i in range(m))
            if geo.accepts_counts(online):
                found.append(online)
        if found:
            worst = min(found)
            have = _readable(worst, geo.sizes, copies, max_withheld)
            return dict(pass_check=have >= k, min_available=have, witness_online=worst)
    return dict(pass_check=False, min_available=0, witness_online=None)


def plan(geo, copies, k, max_withheld):
    if getattr(geo, "rule", DUAL) == AQ7:
        return plan_monotone(geo, copies, k, max_withheld)
    if getattr(geo, "rule", DUAL) != DUAL:
        # Q7 and any later rule: geo.local / geo.regional are not defined (v0.28 integration).
        return plan_counts(geo, copies, k, max_withheld)
    if len(copies) != geo.m or len(max_withheld) != geo.m:
        raise ValueError("geometry")
    states = {(0, 0): (0, ())}
    for n, q, c, b in zip(geo.sizes, geo.local, copies, max_withheld):
        if not (type(c) is int and type(b) is int and 0 <= c <= n and 0 <= b <= n):
            raise ValueError("holder count")
        nxt = {}
        for (total, regions), (have, path) in states.items():
            for online in range(n + 1):
                # min intersection of online seats and distinct holders
                readable = int(max(0, online + c - n) > b)
                key = (
                    min(total + online, geo.flat),
                    min(regions + (online >= q), geo.regional),
                )
                nxt[key] = min(
                    nxt.get(key, (9999, ())), (have + readable, path + (online,))
                )
        states = nxt
    have, worst = states[(geo.flat, geo.regional)]
    return dict(pass_check=have >= k, min_available=have, witness_online=worst)
