"""Lossless compact storage of canonical protocol objects (v0.22).

The protocol signs and hashes *canonical JSON* in which every byte string is
lowercase hex. Hex doubles the size of the dominant data (ML-DSA signatures,
public keys, digests). This module stores the same object as a small tagged
binary tree in which every even-length lowercase-hex string is kept as raw
bytes, then deflates it.

Safety rules

* ``pack`` is only used when ``unpack(pack(raw)) == raw`` was checked at write
  time. Otherwise the canonical bytes are stored unchanged (``RAW`` form).
* Canonical JSON always starts with ``{``, ``[``, ``"``, a digit, ``n``, ``t``,
  ``f`` or ``-``. Packed rows start with ``MAGIC`` (0xC3 0x16), which cannot
  start valid ASCII JSON. Legacy rows therefore remain readable, and a row can
  be migrated or rolled back individually.
* Signed bytes, hashes and certificates are never re-derived from a lossy
  form. Every reader returns exactly the canonical bytes that were stored.
* ``unpack`` enforces the same MAX_WIRE bound as the wire codec before and
  after inflation (decompression bombs are rejected).
"""
from __future__ import annotations

import os
import re
import zlib

from .core.codec import MAX_WIRE, Reject, decode, encode, require

MAGIC = b"\xc3\x16"
_HEX = re.compile(rb"(?:[0-9a-f]{2})+")
NONE, FALSE, TRUE, INT, STR, HEX, LIST, DICT = range(8)
LEVEL = 6


def enabled() -> bool:
    """Compact rows are the default. OMUNTA_STORAGE=legacy keeps canonical rows,
    which is only used for measured comparisons and rollback tests."""
    return os.environ.get("OMUNTA_STORAGE", "compact") != "legacy"


def _varint(n: int, out: bytearray) -> None:
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return


def _tree(x, out: bytearray) -> None:
    if x is None:
        out.append(NONE)
    elif x is False:
        out.append(FALSE)
    elif x is True:
        out.append(TRUE)
    elif type(x) is int:
        out.append(INT)
        _varint((x << 1) ^ (x >> 63), out)
    elif type(x) is str:
        b = x.encode("ascii")
        if b and _HEX.fullmatch(b):
            raw = bytes.fromhex(x)
            out.append(HEX)
            _varint(len(raw), out)
            out += raw
        else:
            out.append(STR)
            _varint(len(b), out)
            out += b
    elif type(x) is list:
        out.append(LIST)
        _varint(len(x), out)
        for v in x:
            _tree(v, out)
    elif type(x) is dict:
        out.append(DICT)
        _varint(len(x), out)
        for k, v in x.items():
            kb = k.encode("ascii")
            _varint(len(kb), out)
            out += kb
            _tree(v, out)
    else:
        raise Reject("unsupported stored type")


class _Reader:
    def __init__(self, b: bytes):
        self.b, self.i = b, 0

    def byte(self) -> int:
        require(self.i < len(self.b), "truncated stored object")
        v = self.b[self.i]
        self.i += 1
        return v

    def varint(self) -> int:
        n = shift = 0
        while True:
            b = self.byte()
            n |= (b & 0x7F) << shift
            if not b & 0x80:
                return n
            shift += 7
            require(shift <= 70, "stored varint too long")

    def take(self, n: int) -> bytes:
        require(0 <= n <= len(self.b) - self.i, "truncated stored object")
        v = self.b[self.i:self.i + n]
        self.i += n
        return v

    def tree(self, depth: int = 0):
        require(depth <= 40, "stored nesting")
        t = self.byte()
        if t == NONE:
            return None
        if t == FALSE:
            return False
        if t == TRUE:
            return True
        if t == INT:
            z = self.varint()
            return (z >> 1) ^ -(z & 1)
        if t == STR:
            return self.take(self.varint()).decode("ascii")
        if t == HEX:
            return self.take(self.varint()).hex()
        if t == LIST:
            n = self.varint()
            require(n <= len(self.b), "stored list size")
            return [self.tree(depth + 1) for _ in range(n)]
        if t == DICT:
            n = self.varint()
            require(n <= len(self.b), "stored map size")
            d = {}
            for _ in range(n):
                k = self.take(self.varint()).decode("ascii")
                require(k not in d, "duplicate stored key")
                d[k] = self.tree(depth + 1)
            return d
        raise Reject("unknown stored tag")


def pack(raw: bytes) -> bytes:
    """Compact form of canonical bytes, or the canonical bytes unchanged."""
    raw = bytes(raw)
    if not enabled():
        return raw
    out = bytearray()
    _tree(decode(raw), out)
    blob = MAGIC + zlib.compress(bytes(out), LEVEL)
    if len(blob) >= len(raw):
        return raw
    if unpack(blob) != raw:      # never store a form that does not reproduce the signed bytes
        return raw
    return blob


def unpack(blob) -> bytes:
    """Exact canonical bytes of a stored row (compact or legacy)."""
    blob = bytes(blob)
    if not blob.startswith(MAGIC):
        require(len(blob) <= MAX_WIRE, "stored object too large")
        return blob
    d = zlib.decompressobj()
    try:
        tree = d.decompress(blob[2:], 2 * MAX_WIRE)
    except zlib.error as e:
        raise Reject("corrupt compact row") from e
    require(not d.unconsumed_tail and d.eof and not d.unused_data, "corrupt or oversized compact row")
    r = _Reader(tree)
    obj = r.tree()
    require(r.i == len(tree), "trailing stored bytes")
    return encode(obj)


def load(blob):
    """Decoded object of a stored row."""
    return decode(unpack(blob))


def store(obj) -> bytes:
    """Stored form of an object (canonical encoding checked first)."""
    return pack(encode(obj))


def is_packed(blob) -> bool:
    return bytes(blob[:2]) == MAGIC
