"""v0.31 vault key backup: one master secret, paper code, t-of-n slips.

Pure Python (no numpy), so the wallet UI can use it without the storage lab.
The master derives the ML-KEM-768 seed (opens the documents) and the ML-DSA-65
key (signs anchors, finds them again on the ledger).
"""
from __future__ import annotations

import hashlib
import os

from ..core import pq
from ..core.codec import require


def _gf_tables():
    exp, log = [0] * 512, [0] * 256
    x = 1
    for i in range(255):
        exp[i], log[x] = x, i
        x <<= 1
        if x & 0x100:
            x ^= 0x11D
    for i in range(255, 512):
        exp[i] = exp[i - 255]
    return exp, log


_EXP, _LOG = _gf_tables()


def _gmul(a: int, b: int) -> int:
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def _ginv(a: int) -> int:
    require(a != 0, "GF(256) inverse of zero")
    return _EXP[255 - _LOG[a]]


DOMAIN = "OMUNTA/v0.31/vault"
MASTER = 32
_B32 = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"          # Crockford base32: no I, L, O, U


# ---------------------------------------------------------------- keys
class Keys:
    def __init__(self, master: bytes):
        require(type(master) is bytes and len(master) == MASTER, "master secret must be 32 bytes")
        self.master = master
        x = hashlib.shake_256((DOMAIN + "/keys").encode() + master).digest(pq.KEM_SEED + pq.DSA_SEED)
        self.kem_seed, self.dsa_seed = x[:pq.KEM_SEED], x[pq.KEM_SEED:]
        self.kem_pub = pq.kem_public(self.kem_seed)
        self.dsa_pub = pq.public_key(self.dsa_seed)
        self.owner = pq.key_id(self.dsa_pub)

    @classmethod
    def new(cls) -> "Keys":
        return cls(os.urandom(MASTER))


# ---------------------------------------------------------------- paper code
def _b32(data: bytes) -> str:
    n, bits = int.from_bytes(data, "big"), len(data) * 8
    pad = -bits % 5
    n <<= pad
    return "".join(_B32[(n >> (5 * i)) & 31] for i in reversed(range((bits + pad) // 5)))


def _unb32(text: str, nbytes: int) -> bytes:
    t = "".join(text.split()).upper().replace("-", "").replace("O", "0").replace("I", "1").replace("L", "1")
    require(all(c in _B32 for c in t) and len(t) == -(-nbytes * 8 // 5), "paper code has wrong characters or length")
    n = 0
    for c in t:
        n = (n << 5) | _B32.index(c)
    return (n >> (-nbytes * 8 % 5)).to_bytes(nbytes, "big")


def _group(s: str) -> str:
    return "-".join(s[i:i + 5] for i in range(0, len(s), 5))


def _check(kind: bytes, body: bytes) -> bytes:
    return hashlib.sha3_256((DOMAIN + "/paper").encode() + kind + body).digest()[:3]


def paper_code(master: bytes) -> str:
    """56 characters in groups of five. A 24-bit checksum catches typos."""
    require(len(master) == MASTER, "master secret must be 32 bytes")
    return _group(_b32(master + _check(b"M", master)))


def from_paper_code(code: str) -> bytes:
    raw = _unb32(code, MASTER + 3)
    require(raw[MASTER:] == _check(b"M", raw[:MASTER]), "paper code checksum mismatch (typo?)")
    return raw[:MASTER]


# ---------------------------------------------------------------- Shamir t-of-n over GF(256)
def split_master(master: bytes, t: int, n: int) -> list:
    """Paper shares; any t rebuild the master, t-1 reveal nothing."""
    require(len(master) == MASTER and 2 <= t <= n <= 16, "split parameters")
    coeffs = [[b] + list(os.urandom(t - 1)) for b in master]
    split_id = os.urandom(3)                 # random, so shares of two different splits never mix silently
    shares = []
    for x in range(1, n + 1):
        ys = bytearray()
        for c in coeffs:
            y = 0
            for a in reversed(c):           # Horner
                y = _gmul(y, x) ^ a
            ys.append(y)
        head = bytes([t, x]) + split_id
        shares.append(_group(_b32(head + bytes(ys) + _check(b"S", head + bytes(ys)))))
    return shares


def join_master(shares: list) -> bytes:
    pts = []
    for s in shares:
        raw = _unb32(s, 5 + MASTER + 3)
        require(raw[-3:] == _check(b"S", raw[:-3]), "share checksum mismatch (typo?)")
        pts.append((raw[0], raw[1], raw[5:-3], raw[2:5]))
    t = pts[0][0]
    require(all(p[0] == t and p[3] == pts[0][3] for p in pts), "shares from different splits")
    xs = {p[1] for p in pts}
    require(len(xs) == len(pts) and len(pts) >= t, f"need {t} different shares")
    pts = [p[:3] for p in pts[:t]]
    out = bytearray(MASTER)
    for i, (_, xi, yi) in enumerate(pts):
        num = den = 1
        for j, (_, xj, _) in enumerate(pts):
            if i != j:
                num = _gmul(num, xj)                 # (0 - xj) = xj in GF(2^8)
                den = _gmul(den, xi ^ xj)
        li = _gmul(num, _ginv(den))
        for b in range(MASTER):
            out[b] ^= _gmul(yi[b], li)
    return bytes(out)


