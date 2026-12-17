"""v0.31 lab: why naive replica sealing does not stop self-dealing (model).

Toy seal per node: leaf j is XORed with a pad that needs the previous sealed
leaf and ``rounds`` sequential SHA3 calls. A node holding only the plaintext
plus every c-th sealed leaf can still answer a check on leaf j by recomputing
at most c-1 pads. With a deadline D and pad time t it needs c ~ D/t, so its
stored fraction is about 32 / (c * LEAF). A chain is not depth-robust; real
PoRep (Filecoin SDR: stacked depth-robust graphs) exists exactly for this, but
sealing a 32 GiB sector there takes hours and large RAM. This module only
quantifies the gap; it is not a proposal to ship.
"""
from __future__ import annotations

import hashlib

LEAF = 4096


def _pad(replica_id: bytes, j: int, prev: bytes, rounds: int) -> bytes:
    h = hashlib.sha3_256(replica_id + j.to_bytes(8, "big") + prev).digest()
    for _ in range(rounds - 1):
        h = hashlib.sha3_256(h).digest()
    return hashlib.shake_256(h).digest(LEAF)


def _xor(a: bytes, b: bytes) -> bytes:
    return (int.from_bytes(a, "big") ^ int.from_bytes(b, "big")).to_bytes(len(a), "big")


def seal(leaves: list, replica_id: bytes, rounds: int) -> list:
    out, prev = [], bytes(32)
    for j, leaf in enumerate(leaves):
        s = _xor(leaf, _pad(replica_id, j, prev, rounds))
        out.append(s)
        prev = hashlib.sha3_256(s).digest()
    return out


def unseal(sealed: list, replica_id: bytes, rounds: int) -> list:
    """Retrieval: every pad depends only on stored data, so this is parallelisable."""
    prevs = [bytes(32)] + [hashlib.sha3_256(s).digest() for s in sealed[:-1]]
    return [_xor(s, _pad(replica_id, j, p, rounds)) for j, (s, p) in enumerate(zip(sealed, prevs))]


class CheckpointCheater:
    """Keeps the plaintext leaves (regenerable for a self-dealer) and one 32-byte
    digest every ``every`` sealed leaves instead of the sealed replica."""

    def __init__(self, leaves: list, replica_id: bytes, rounds: int, every: int):
        self.leaves, self.rid, self.rounds, self.every = leaves, replica_id, rounds, every
        sealed = seal(leaves, replica_id, rounds)
        self.cp = {j: (hashlib.sha3_256(sealed[j - 1]).digest() if j else bytes(32))
                   for j in range(0, len(leaves), every)}

    def stored_extra_bytes(self) -> int:
        return 32 * len(self.cp)

    def leaf(self, j: int) -> bytes:
        start = j - j % self.every
        prev = self.cp[start]
        for i in range(start, j + 1):
            s = _xor(self.leaves[i], _pad(self.rid, i, prev, self.rounds))
            prev = hashlib.sha3_256(s).digest()
        return s
