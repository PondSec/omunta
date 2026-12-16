"""Human-facing addresses: ``omunta`` + 64 hex key id + 8 hex checksum.

The protocol stores only the 32-byte key id (SHA3-256 of the ML-DSA-65
public key). The checksum catches typos; it is not a security mechanism.
"""
from __future__ import annotations

import hashlib

from ..core import pq
from ..core.codec import Reject, hexstr, require

PREFIX = "omt"


def checksum(key_id: str) -> str:
    return hashlib.sha3_256(b"OMUNTA-ADDRESS-v1:" + key_id.encode()).hexdigest()[:8]


def encode(key_id: str) -> str:
    require(hexstr(key_id, 32), "key id")
    return PREFIX + key_id + checksum(key_id)


def from_public(pub: str) -> str:
    return encode(pq.key_id(pub))


def parse(text: str) -> str:
    """Accept a checksummed address (or a bare 64-hex key id); return key id."""
    t = (text or "").strip().lower()
    if hexstr(t, 32):
        return t
    require(t.startswith(PREFIX) and len(t) == len(PREFIX) + 72, "not a OMT address")
    kid, cs = t[len(PREFIX):len(PREFIX) + 64], t[-8:]
    require(hexstr(kid, 32) and checksum(kid) == cs, "address checksum mismatch")
    return kid
