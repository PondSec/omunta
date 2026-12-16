"""Publicly verifiable assignment selection from a commit-reveal beacon.

Why commit-reveal: ML-DSA signatures are randomised (hedged), so a signer can
produce many valid signatures and grind any value derived from them. There
is no post-quantum VRF or threshold signature in this code base. A
commit-reveal beacon is verifiable with hashes only.

Protocol per epoch e
1. Each active guardian i publishes c_i = H(chain, e, seat_i, r_i) inside a
   certified registry step of epoch e-1 (commit window).
2. In epoch e it reveals r_i. Anyone can verify H(...) == c_i. Reveals are
   self-verifying, so *any* proposer can include them; one guardian cannot
   suppress another guardian's reveal (see censorship.py).
3. R_e = H(chain, e, [r_i for committed i that revealed, sorted by seat]).
   If fewer than ``min_reveals`` reveal, R_e falls back to H(R_{e-1}, e) and
   the epoch is marked "degraded" (visible, not punished automatically).
4. Assignment for slot s: rank eligible service ids by H(R_e, s, id); the
   first ``k`` are assigned. Everybody recomputes it from public data.

Bias: a guardian that sees the other reveals before its own can withhold,
choosing between at most two beacon values; t colluding withholders choose
among at most 2^t values. ``withholding_bias`` measures what that buys.
Withholding is publicly attributable (certified commit, no reveal). The
model only excludes that commit from future beacons; it never confiscates.
"""
from __future__ import annotations

import hashlib
import random

DOMAIN = "OMUNTA/v0.22/beacon"


def h(*parts) -> bytes:
    m = hashlib.sha3_256()
    for p in parts:
        b = p if isinstance(p, bytes) else str(p).encode()
        m.update(len(b).to_bytes(4, "big") + b)
    return m.digest()


def commit(chain: str, epoch: int, seat: str, secret: bytes) -> bytes:
    return h(DOMAIN, "commit", chain, epoch, seat, secret)


def beacon(chain: str, epoch: int, commits: dict, reveals: dict, previous: bytes, min_reveals: int):
    """Return (value, status, used seats). Invalid reveals are ignored (and visible)."""
    ok = sorted(s for s, r in reveals.items() if s in commits and commit(chain, epoch, s, r) == commits[s])
    if len(ok) < min_reveals:
        return h(DOMAIN, "fallback", previous, epoch), "degraded", ok
    return h(DOMAIN, "value", chain, epoch, *[reveals[s] for s in ok]), "ok", ok


def assign(value: bytes, slot: int, eligible: list, k: int) -> list:
    """Publicly verifiable choice of k service ids for one slot."""
    return sorted(eligible, key=lambda i: h(DOMAIN, "rank", value, slot, i))[:k]


def assign_mixed(value: bytes, slot: int, eligible: list, k: int, deficit: dict) -> list:
    """Half by longest waiting time (bounded starvation), half by the beacon.

    The deficit half is deterministic from certified history, so it cannot be
    steered by the beacon; the beacon half keeps choices unpredictable."""
    fixed = sorted(eligible, key=lambda i: (-deficit.get(i, 0), h(DOMAIN, "tie", value, slot, i)))[: k // 2]
    rest = [i for i in eligible if i not in fixed]
    return sorted(fixed + assign(value, slot, rest, k - len(fixed)))


def withholding_bias(trials: int, n_nodes: int, k: int, colluders: int, slots_per_epoch: int, seed: int = 7) -> dict:
    """How much more often can t withholding guardians get a favoured node assigned?

    Each epoch the colluders see all honest reveals, evaluate all 2^t subsets
    of their own reveals and publish the one that maximises the favoured
    node's assignments in that epoch."""
    rng = random.Random(seed)
    nodes = [f"n{i}" for i in range(n_nodes)]
    fav = nodes[0]
    honest_hits = biased_hits = 0
    for e in range(trials):
        honest = [rng.randbytes(32) for _ in range(4)]
        mine = [rng.randbytes(32) for _ in range(colluders)]

        def hits(value):
            return sum(fav in assign(value, e * slots_per_epoch + s, nodes, k) for s in range(slots_per_epoch))

        full = h(DOMAIN, "value", "c", e, *honest, *mine)
        honest_hits += hits(full)
        best = 0
        for mask in range(1 << colluders):
            chosen = [m for j, m in enumerate(mine) if mask >> j & 1]
            best = max(best, hits(h(DOMAIN, "value", "c", e, *honest, *chosen)))
        biased_hits += best
    total = trials * slots_per_epoch
    return {"nodes": n_nodes, "k": k, "colluders": colluders, "slots_per_epoch": slots_per_epoch, "epochs": trials,
            "fair_share": k / n_nodes, "honest_share": honest_hits / total, "biased_share": biased_hits / total,
            "max_outcomes_per_epoch": 1 << colluders}


def fairness(epochs: int, slots_per_epoch: int, k: int, initial: int, joins: dict, mode: str = "beacon",
             seed: int = 11) -> dict:
    """Long-run assignment counts for honest nodes including later joiners.

    ``joins`` maps epoch -> number of nodes that become eligible then."""
    rng = random.Random(seed)
    nodes = [f"n{i}" for i in range(initial)]
    since = {n: 0 for n in nodes}
    count = {n: 0 for n in nodes}
    last = {n: -1 for n in nodes}
    longest = {n: 0 for n in nodes}
    deficit = {n: 0 for n in nodes}
    for e in range(epochs):
        for _ in range(joins.get(e, 0)):
            n = f"n{len(since)}"
            nodes.append(n)
            since[n], count[n], last[n], longest[n], deficit[n] = e * slots_per_epoch, 0, e * slots_per_epoch - 1, 0, 0
        value = rng.randbytes(32)
        for s in range(slots_per_epoch):
            slot = e * slots_per_epoch + s
            chosen = assign(value, slot, nodes, k) if mode == "beacon" else assign_mixed(value, slot, nodes, k, deficit)
            for n in nodes:
                if n in chosen:
                    count[n] += 1
                    longest[n] = max(longest[n], slot - last[n] - 1)
                    last[n] = slot
                    deficit[n] = 0
                else:
                    deficit[n] += 1
    end = epochs * slots_per_epoch
    for n in nodes:
        longest[n] = max(longest[n], end - last[n] - 1)
    rates = {n: count[n] / max(1, end - since[n]) for n in nodes}
    expect = [k / len(nodes)]
    late = [n for n in nodes if since[n] > 0]
    return {"mode": mode, "nodes": len(nodes), "k": k, "slots": end, "rate_min": min(rates.values()),
            "rate_max": max(rates.values()), "rate_expected_final": expect[0],
            "longest_unassigned_max": max(longest.values()),
            "joiner_rate_mean": sum(rates[n] for n in late) / len(late) if late else None,
            "initial_rate_mean": sum(rates[n] for n in nodes if since[n] == 0) / initial}
