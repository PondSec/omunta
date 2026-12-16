"""Confidential memos: ML-KEM-768 + HKDF-SHA3-256 + AES-256-GCM.

A memo hides only its *text* from everyone but the recipient. Amounts, owners
and the transaction graph stay public. This is NOT an anonymous or private
currency and not a zero-knowledge construction.
"""
from __future__ import annotations

import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from . import pq
from .codec import Reject, require
from .coins import MAX_MEMO_CT, check_memo

INFO = b"OMUNTA/v0.19/memo/aes-256-gcm"


def _key(ss: bytes, kem_ct: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA3_256(), length=32, salt=kem_ct[:32], info=INFO).derive(ss)


def seal(recipient_kem_public: str, text: str, aad: bytes = b"") -> dict:
    data = text.encode("utf-8")
    require(len(data) <= MAX_MEMO_CT - 16, "memo too long")
    ct_kem, ss = pq.kem_encapsulate(recipient_kem_public)
    nonce = os.urandom(12)
    ct = AESGCM(_key(ss, ct_kem)).encrypt(nonce, data, INFO + aad)
    m = {"kem": ct_kem.hex(), "nonce": nonce.hex(), "ct": ct.hex()}
    require(check_memo(m), "memo encoding")
    return m


def open_memo(kem_seed: bytes, memo: dict, aad: bytes = b"") -> str:
    require(check_memo(memo) and memo is not None, "memo format")
    ct_kem = bytes.fromhex(memo["kem"])
    ss = pq.kem_decapsulate(kem_seed, ct_kem)
    try:
        return AESGCM(_key(ss, ct_kem)).decrypt(bytes.fromhex(memo["nonce"]), bytes.fromhex(memo["ct"]),
                                                INFO + aad).decode("utf-8")
    except Exception as e:  # authentication failure or not for us
        raise Reject("memo cannot be opened with this key") from e
