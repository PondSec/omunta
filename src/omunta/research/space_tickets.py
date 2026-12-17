"""v0.31 lab: Proof-of-Space tickets as entry to the guardian lottery (model).

Design (docs/v31/SYBIL_UND_SPEICHER.md)
* A ticket is an ML-DSA key. Its plots are bound to it: plot_id must equal
  SHA-256(DOMAIN | ticket key | plot index). A plot therefore counts for
  exactly one ticket, and a plot made for one key is useless for another.
* Plots use the Chia proof of space (chiapos, k >= MIN_K). Reviewed
  construction with seven tables; this module adds no own lattice or hash
  tricks to it. chiapos is optional: without it only the arithmetic parts run.
* Each epoch a public beacon derives R challenges per plot. A plot answers
  about one proof per challenge on average (Poisson). The ticket passes the
  epoch if its plots return at least ``min_proofs`` valid proofs in time.
* Weight per ticket = min(registered space, CAP). Above CAP more space gives
  nothing to that ticket. Below FLOOR a ticket is not eligible.
* Qualification = pass rate over the rolling window (v0.30: 90 days).
* Seats are drawn without replacement with weight w (Efraimidis-Spirakis
  keys u^(1/w), u from the beacon). Equal vote per seat.

What it does NOT do: tell one owner of 400 capped tickets apart from 400
households. That limit is proven in v0.30 section 1.1 and holds here too.
"""
from __future__ import annotations

import hashlib
import math
from fractions import Fraction

from ..core.codec import encode, require

DOMAIN = "OMUNTA/v0.31/space-ticket"
MIN_K = 32                         # production floor; the lab uses small k with an explicit override
GIB = 1 << 30
# Expected on-disk size of an uncompressed chiapos plot ~ 0.762 * k * 2^k bytes.
def plot_bytes(k: int) -> int:
    return int(0.762 * k * (1 << k))


def plot_id(ticket_pub: str, index: int) -> bytes:
    return hashlib.sha256(encode([DOMAIN, "plot", ticket_pub, index])).digest()


def epoch_challenges(beacon: str, ticket_pub: str, index: int, epoch: int, r: int) -> list:
    return [hashlib.sha256(encode([DOMAIN, "challenge", beacon, ticket_pub, index, epoch, j])).digest()
            for j in range(r)]


def weight(space_bytes: int, cap: int, floor: int) -> int:
    return 0 if space_bytes < floor else min(space_bytes, cap)


class Ticket:
    """Owner side. ``provers`` maps plot index -> chiapos DiskProver."""

    def __init__(self, pub: str, provers: dict):
        self.pub, self.provers = pub, provers
        for i, p in provers.items():
            require(bytes(p.get_id()) == plot_id(pub, i), "plot not bound to this ticket")

    def prove_epoch(self, beacon: str, epoch: int, r: int) -> list:
        out = []
        for i, p in self.provers.items():
            for ch in epoch_challenges(beacon, self.pub, i, epoch, r):
                for j in range(len(p.get_qualities_for_challenge(ch))):
                    out.append({"plot": i, "k": p.get_size(), "challenge": ch.hex(),
                                "proof": bytes(p.get_full_proof(ch, j)).hex()})
        return out


def verify_epoch(beacon: str, epoch: int, ticket_pub: str, plots: dict, proofs: list, r: int,
                 *, min_k: int = MIN_K) -> int:
    """plots: {index: k} as registered. Returns the number of valid, distinct proofs."""
    from chiapos import Verifier
    v, seen, ok = Verifier(), set(), 0
    for p in proofs:
        i, k = p["plot"], p["k"]
        if plots.get(i) != k or k < min_k:
            continue
        ch = bytes.fromhex(p["challenge"])
        if ch not in epoch_challenges(beacon, ticket_pub, i, epoch, r):
            continue
        key = (i, p["challenge"], p["proof"])
        if key in seen:
            continue
        if v.validate_proof(plot_id(ticket_pub, i), k, ch, bytes.fromhex(p["proof"])):
            seen.add(key)
            ok += 1
    return ok


def honest_fail_probability(plots: int, r: int, min_proofs: int) -> float:
    """P(Poisson(plots*r) < min_proofs): an honest ticket fails an epoch by bad luck."""
    lam = plots * r
    return sum(math.exp(-lam) * lam ** j / math.factorial(j) for j in range(min_proofs))


def draw(beacon: str, election: int, tickets: dict, seats: int) -> list:
    """tickets: {pub: weight}. Weighted sampling without replacement, reproducible."""
    keyed = []
    for pub, w in tickets.items():
        if w <= 0:
            continue
        h = int.from_bytes(hashlib.sha3_256(encode([DOMAIN, "draw", beacon, election, pub])).digest(), "big")
        u = (h + 1) / (2 ** 256 + 1)
        keyed.append((math.log(u) / w, pub))      # = log(u^(1/w)); larger wins
    keyed.sort(reverse=True)
    return [pub for _, pub in keyed[:seats]]


def seat_share_bound(attacker_weight: int, honest_weight: int) -> Fraction:
    """Expected seat share for an attacker weight A among honest weight H (first seat)."""
    return Fraction(attacker_weight, attacker_weight + honest_weight)


def required_attacker_space(p: float, honest_space: float) -> float:
    """Space an attacker must add for expected share p: H*p/(1-p) (v0.30 section 1.2)."""
    return honest_space * p / (1 - p)


def per_ticket_overhead_limit(upload_bps: float, probe_bytes: int, window_s: float) -> int:
    """Max tickets one uplink can keep qualified under a shared v0.30 probe window."""
    return int(upload_bps * window_s // (probe_bytes * 8))
