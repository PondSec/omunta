"""Operator aliases, conserved admission capacity and concentration (model).

An observer cannot tell whether two keys share an operator (indistinguishable
identical answers). What limits an alias operator is only what it must pay
per identity. This module quantifies the share an operator with A aliases
obtains under different admission rules, and the capital it needs.
"""
from __future__ import annotations

import random

from . import beacon as Bc


def hhi(shares: list) -> float:
    total = sum(shares)
    return sum((s / total) ** 2 for s in shares) if total else 0.0


def nakamoto(shares: list, threshold: float = 0.5) -> int:
    total, acc = sum(shares), 0
    for i, s in enumerate(sorted(shares, reverse=True), 1):
        acc += s
        if acc > threshold * total:
            return i
    return len(shares)


def assignment_share(honest: int, aliases: int, k: int, slots: int, *, capacity: int | None = None,
                     alias_first: bool = True, seed: int = 5) -> dict:
    """Share of beacon assignments that go to one operator holding ``aliases``
    separately admitted identities next to ``honest`` independent operators.

    ``capacity`` caps eligible identities (conserved admission capacity);
    ``alias_first`` says the alias operator queued first (worst case)."""
    rng = random.Random(seed)
    ids = [("A", i) for i in range(aliases)] + [("H", i) for i in range(honest)]
    if capacity is not None:
        order = ids if alias_first else ids[aliases:] + ids[:aliases]
        ids = order[:capacity]
    names = [f"{o}{i}" for o, i in ids]
    alias_hits = 0
    per_operator = {f"H{i}": 0 for i in range(honest)}
    per_operator["A"] = 0
    for s in range(slots):
        value = rng.randbytes(32)
        for nid in Bc.assign(value, s, names, k):
            if nid.startswith("A"):
                alias_hits += 1
                per_operator["A"] += 1
            else:
                per_operator[nid] += 1
    total = slots * min(k, len(names))
    shares = list(per_operator.values())
    return {"honest": honest, "aliases": aliases, "capacity": capacity, "k": k, "slots": slots,
            "alias_share": round(alias_hits / total, 4), "expected": round(sum(n.startswith("A") for n in names) / len(names), 4),
            "hhi": round(hhi(shares), 4), "nakamoto_50": nakamoto(shares),
            "honest_admitted": sum(n.startswith("H") for n in names)}


def capital(aliases: int, bond_atoms: int) -> int:
    return aliases * bond_atoms


def seat_capture(qualified_honest: int, qualified_alias: int, seats: int, trials: int = 20000, seed: int = 9) -> dict:
    """Probability that FIFO-by-qualification or random election hands an alias
    operator enough of the seats to block or control a quorum."""
    rng = random.Random(seed)
    pool = ["A"] * qualified_alias + ["H"] * qualified_honest
    q = seats - (seats - 1) // 3
    block, control = 0, 0
    for _ in range(trials):
        chosen = rng.sample(pool, min(seats, len(pool)))
        a = chosen.count("A")
        block += a > seats - q
        control += a >= q
    return {"seats": seats, "quorum": q, "qualified_honest": qualified_honest, "qualified_alias": qualified_alias,
            "p_blocking_set": round(block / trials, 4), "p_quorum": round(control / trials, 4)}
