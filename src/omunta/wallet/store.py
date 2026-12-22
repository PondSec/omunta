"""Encrypted wallet file.

* One random 32-byte master secret; address keys are derived with
  HKDF-SHA3-256 (``OMUNTA/v0.19/wallet/address/<i>``), so the recovery code
  restores every address.
* The file is encrypted with AES-256-GCM under a key from scrypt
  (N=2^15, r=8, p=1, 16-byte salt). The associated data binds the format and
  the network fingerprint.
* Written atomically with mode 0600. The plaintext never touches disk.
* Recovery code: the master secret in Crockford base32, groups of four, with a
  SHA3 checksum. Whoever has the code has the funds.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import time
import tempfile

from cryptography.exceptions import InvalidTag

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from ..core import pq
from ..core.codec import Reject, require
from . import address

FORMAT = "omunta-wallet-v1"
SCRYPT = {"n": 2**15, "r": 8, "p": 1}
B32 = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def _kdf(passphrase: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    require(type(passphrase) is str and len(passphrase) >= 8, "passphrase must have at least 8 characters")
    return Scrypt(salt=salt, length=32, n=n, r=r, p=p).derive(passphrase.encode("utf-8"))


def derive_seed(master: bytes, index: int, purpose: str = "address") -> bytes:
    return HKDF(algorithm=hashes.SHA3_256(), length=32 if purpose == "address" else 64, salt=None,
                info=f"OMUNTA/v0.19/wallet/{purpose}/{index}".encode()).derive(master)


def recovery_code(master: bytes) -> str:
    data = master + hashlib.sha3_256(b"OMUNTA-RECOVERY:" + master).digest()[:2]
    bits = int.from_bytes(data, "big")
    nchars = (len(data) * 8 + 4) // 5
    chars = "".join(B32[(bits >> (5 * (nchars - 1 - i))) & 31] for i in range(nchars))
    return "-".join(chars[i:i + 4] for i in range(0, len(chars), 4))


def parse_recovery(code: str) -> bytes:
    t = code.upper().replace("-", "").replace(" ", "").replace("O", "0").replace("I", "1").replace("L", "1")
    require(len(t) == 55 and all(c in B32 for c in t), "recovery code format")
    bits = 0
    for c in t:
        bits = (bits << 5) | B32.index(c)
    require(bits < 1 << 272, "recovery code range")
    data = bits.to_bytes(34, "big")
    master, cs = data[:32], data[32:]
    require(hashlib.sha3_256(b"OMUNTA-RECOVERY:" + master).digest()[:2] == cs, "recovery code checksum mismatch")
    return master


class Wallet:
    def __init__(self, path: str, data: dict, key: bytes, salt: bytes):
        self.path, self.data, self._key, self._salt = path, data, key, salt

    # ------------------------------------------------------------- lifecycle
    @classmethod
    def create(cls, path: str, passphrase: str, network: str, master: bytes | None = None) -> "Wallet":
        require(not os.path.exists(path), "wallet file already exists")
        salt = os.urandom(16)
        key = _kdf(passphrase, salt, **SCRYPT)
        master = master or os.urandom(32)
        w = cls(path, {"master": master.hex(), "network": network, "next_index": 0, "labels": {},
                       "sent": {}, "created": int(time.time())}, key, salt)
        w.new_address("Main")
        w.save()
        return w

    @classmethod
    def open(cls, path: str, passphrase: str) -> "Wallet":
        with open(path, "rb") as f:
            env = json.loads(f.read())
        require(env.get("format") == FORMAT, "not a OMT v0.19 wallet file")
        salt = bytes.fromhex(env["kdf"]["salt"])
        key = _kdf(passphrase, salt, env["kdf"]["n"], env["kdf"]["r"], env["kdf"]["p"])
        aad = json.dumps({"format": FORMAT, "network": env["network"]}, sort_keys=True).encode()
        try:
            plain = AESGCM(key).decrypt(bytes.fromhex(env["nonce"]), bytes.fromhex(env["ct"]), aad)
        except Exception as e:
            raise Reject("wrong passphrase or corrupted wallet file") from e
        return cls(path, json.loads(plain), key, salt)

    def save(self, path: str | None = None, passphrase: str | None = None) -> str:
        path = path or self.path
        key, salt = self._key, self._salt
        if passphrase is not None:
            salt = os.urandom(16)
            key = _kdf(passphrase, salt, **SCRYPT)
        nonce = os.urandom(12)
        aad = json.dumps({"format": FORMAT, "network": self.data["network"]}, sort_keys=True).encode()
        ct = AESGCM(key).encrypt(nonce, json.dumps(self.data).encode(), aad)
        env = {"format": FORMAT, "network": self.data["network"], "kdf": dict(SCRYPT, name="scrypt", salt=salt.hex()),
               "cipher": "AES-256-GCM", "nonce": nonce.hex(), "ct": ct.hex()}
        tmp = path + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(json.dumps(env).encode())
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        return path

    def _preview_cipher(self):
        return AESGCM(HKDF(algorithm=hashes.SHA256(), length=32, salt=self._salt,
                           info=b"omunta-wallet-balance-preview-v1").derive(self._key))

    def read_preview(self):
        """Untrusted display hint only. A missing or unreadable cache is a cold start."""
        try:
            with open(self.path + ".preview", "rb") as f:
                blob = f.read(16 * 1024 * 1024)
            return json.loads(self._preview_cipher().decrypt(
                blob[:12], blob[12:], self.data["network"].encode()))
        except (OSError, InvalidTag, ValueError):
            return None

    def write_preview(self, snapshot):
        nonce = os.urandom(12)
        blob = nonce + self._preview_cipher().encrypt(
            nonce, json.dumps(snapshot).encode(), self.data["network"].encode())
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(self.path)))
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(blob)
            os.replace(tmp, self.path + ".preview")
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    def export_backup(self, path: str, passphrase: str) -> str:
        """Encrypted backup under a (possibly different) backup passphrase."""
        require(not os.path.exists(path), "backup file exists")
        return self.save(path, passphrase)

    # ------------------------------------------------------------ addresses
    @property
    def master(self) -> bytes:
        return bytes.fromhex(self.data["master"])

    def recovery(self) -> str:
        return recovery_code(self.master)

    def new_address(self, label: str = "") -> str:
        i = self.data["next_index"]
        self.data["next_index"] = i + 1
        self.data["labels"][str(i)] = label[:64]
        return self.address(i)

    def seed(self, i: int) -> bytes:
        return derive_seed(self.master, i)

    def kem_seed(self, i: int) -> bytes:
        return derive_seed(self.master, i, "kem")

    def public(self, i: int) -> str:
        return pq.public_key(self.seed(i))

    def key_id(self, i: int) -> str:
        return pq.key_id(self.public(i))

    def address(self, i: int) -> str:
        return address.encode(self.key_id(i))

    def addresses(self) -> list:
        return [{"index": i, "label": self.data["labels"].get(str(i), ""), "address": self.address(i),
                 "key_id": self.key_id(i), "kem_public": pq.kem_public(self.kem_seed(i))}
                for i in range(self.data["next_index"])]

    def seeds_by_owner(self) -> dict:
        return {self.key_id(i): self.seed(i) for i in range(self.data["next_index"])}

    def remember_sent(self, txid: str, tx: dict, message: str | None = None) -> None:
        self.data["sent"][txid] = {"tx": tx, "time": int(time.time())}
        if message:
            self.data["sent"][txid]["message"] = message
        self.save()
