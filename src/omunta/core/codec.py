"""Strict canonical wire codec for v0.19.

* canonical JSON: sorted keys, no whitespace, ASCII only
* integers only (no floats, NaN, Infinity), bounded to signed 63 bit
* no duplicate keys, bounded nesting, array and map sizes
* byte strings are transported as lowercase hex

The canonical encoding is what gets hashed and signed, therefore two
semantically equal objects always produce identical bytes.
"""
from __future__ import annotations

import hashlib
import json
import binascii
import re

MAX_WIRE = 2 * 1024 * 1024
MAX_INT = 2**63 - 1
MAX_DEPTH = 32
MAX_ITEMS = 16384
_HEX = re.compile(r"[0-9a-f]*")


class Reject(ValueError):
    """Raised for any protocol-invalid input. Never carries secrets."""


def require(ok: object, why: str) -> None:
    if not ok:
        raise Reject(why)


def integer(x: object, lo: int = 0, hi: int = MAX_INT) -> bool:
    return type(x) is int and lo <= x <= hi


def hexstr(x: object, nbytes: int | None = None) -> bool:
    """Lowercase hexadecimal of even length (and of ``nbytes`` bytes if given).

    v0.24: binascii instead of a regular expression (about 9x faster on
    3309-byte ML-DSA signatures). Same accepted language: digits and a-f only,
    no whitespace, no prefix, no uppercase."""
    if type(x) is not str or len(x) % 2 or (nbytes is not None and len(x) != 2 * nbytes):
        return False
    try:
        binascii.unhexlify(x)
    except (binascii.Error, ValueError):
        return False
    return x == x.lower()


def fields(x: object, keys: str) -> bool:
    return type(x) is dict and set(x) == set(keys.split())


def _check(x: object, depth: int = 0) -> None:
    require(depth <= MAX_DEPTH, "nesting limit")
    if x is None or type(x) is bool:
        return
    if type(x) is int:
        require(-MAX_INT <= x <= MAX_INT, "integer limit")
        return
    if type(x) is str:
        require(len(x) <= MAX_WIRE and x.isascii(), "ASCII strings only")
        return
    if type(x) in (list, tuple):
        require(len(x) <= MAX_ITEMS, "array limit")
        for v in x:
            _check(v, depth + 1)
        return
    if type(x) is dict:
        require(len(x) <= MAX_ITEMS, "map limit")
        for k, v in x.items():
            require(type(k) is str and k.isascii() and len(k) <= 128, "map key")
            _check(v, depth + 1)
        return
    raise Reject("unsupported type " + type(x).__name__)


def encode(x: object) -> bytes:
    _check(x)
    b = json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                   allow_nan=False).encode("ascii")
    require(len(b) <= MAX_WIRE, "message too large")
    return b


def _no_float(_: str):
    raise Reject("floating point")


def decode(b: bytes) -> object:
    require(isinstance(b, (bytes, bytearray)) and len(b) <= MAX_WIRE, "message too large")

    def pairs(items):
        d = {}
        for k, v in items:
            require(k not in d, "duplicate key")
            d[k] = v
        return d

    try:
        x = json.loads(bytes(b).decode("ascii"), object_pairs_hook=pairs,
                       parse_float=_no_float, parse_constant=_no_float)
    except Reject:
        raise
    except (UnicodeError, ValueError, RecursionError) as e:
        raise Reject("invalid JSON") from e
    _check(x)
    return x


def canonical(b: bytes) -> object:
    """Decode and insist that the input already was canonical."""
    x = decode(b)
    require(encode(x) == bytes(b), "non-canonical encoding")
    return x


def H(x: object) -> str:
    """SHA3-256 of the canonical encoding, lowercase hex (64 chars)."""
    return hashlib.sha3_256(encode(x)).hexdigest()


def H512(x: object) -> str:
    return hashlib.sha3_512(encode(x)).hexdigest()


def sha3(b: bytes) -> str:
    return hashlib.sha3_256(b).hexdigest()
