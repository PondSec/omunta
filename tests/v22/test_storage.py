"""v0.22 compact storage: exact canonical bytes, legacy rows, corruption."""
import os
import sqlite3
import zlib

import pytest

from omunta import storage as S
from omunta.core import pq
from omunta.core.codec import MAX_WIRE, Reject, encode


def sample():
    seed = os.urandom(32)
    key = pq.public_key(seed)
    return {"body": {"step": 7, "parent": "ab" * 32, "neg": -5, "big": 2**63 - 1, "odd": "abc", "upper": "AB",
                     "empty": "", "digits": "12", "none": None, "flags": [True, False]},
            "qc": {"sigs": [["r0-g0", pq.sign(seed, ["x"])]], "key": key}}


def test_roundtrip_is_byte_exact_and_smaller():
    raw = encode(sample())
    blob = S.pack(raw)
    assert S.is_packed(blob) and S.unpack(blob) == raw
    assert len(blob) < 0.6 * len(raw)


def test_legacy_rows_and_legacy_mode(monkeypatch):
    raw = encode(sample())
    assert S.unpack(raw) == raw
    monkeypatch.setenv("OMUNTA_STORAGE", "legacy")
    assert S.pack(raw) == raw


def test_tiny_objects_stay_canonical():
    raw = encode({"a": 1})
    assert S.pack(raw) == raw


@pytest.mark.parametrize("damage", ["flip", "truncate", "trailing"])
def test_corrupt_rows_are_rejected(damage):
    blob = bytearray(S.pack(encode(sample())))
    if damage == "flip":
        blob[len(blob) // 2] ^= 0xFF
    elif damage == "truncate":
        del blob[-10:]
    else:
        blob = bytearray(S.MAGIC + zlib.compress(bytes(zlib.decompress(bytes(blob[2:]))) + b"\x00"))
    with pytest.raises(Reject):
        S.unpack(bytes(blob))


def test_decompression_bomb_is_bounded():
    bomb = S.MAGIC + zlib.compress(bytes([S.STR]) + b"\xff\xff\xff\x01" + b"a" * (3 * MAX_WIRE))
    with pytest.raises(Reject):
        S.unpack(bomb)


def test_ledger_rows_are_compact_and_replay(tmp_path):
    from omunta import devnet
    from omunta.ledger import Ledger
    ops = devnet.make_operators([4])
    g = devnet.make_genesis(ops)
    path = str(tmp_path / "l.sqlite3")
    led = Ledger(g, path)
    proof_like = {"reason": "test", "detail": sample()}
    led._halt("unit", "test", proof_like)
    led.close()
    db = sqlite3.connect(path)
    (blob,) = db.execute("SELECT detail FROM conflicts").fetchone()
    assert S.is_packed(blob)
    db.close()
    again = Ledger(g, path)
    assert again.halted == {"unit": "test"}
    again.close()
