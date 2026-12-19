"""Protected local key files.

Each key type lives in its own file with mode 0600 inside a 0700 directory:
``guardian.key`` (consensus votes), ``payout.key`` (claims of earned
credit), ``p2p.key`` (transport identity). Wallet keys live only in the
encrypted wallet file. Loading refuses group/world readable files. The key
material is never logged, printed or returned by any API.
"""
from __future__ import annotations

import json
import os
import stat

from .core import pq
from .core.codec import Reject, hexstr, require

KINDS = ("guardian", "payout", "p2p", "service", "ticket")


def _check_private(path: str) -> None:
    st = os.stat(path, follow_symlinks=False)
    require(stat.S_ISREG(st.st_mode), f"{path}: not a regular file")
    require(st.st_mode & 0o077 == 0, f"{path}: permissions too open (must be 0600)")


def write_key(path: str, kind: str, seed: bytes) -> str:
    require(kind in KINDS and type(seed) is bytes and len(seed) == 32, "key kind/seed")
    os.makedirs(os.path.dirname(path) or ".", mode=0o700, exist_ok=True)
    data = json.dumps({"type": f"omunta-{kind}-ml-dsa-65-seed", "seed": seed.hex(),
                       "public": pq.public_key(seed)}).encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if kind == "guardian":
        mark_fresh_guardian(path, seed)
    return pq.public_key(seed)


def mark_fresh_guardian(path: str, seed: bytes) -> None:
    """Explicit first initialisation (heal C): a newly generated guardian key
    may create exactly one new signer journal. The daemon consumes this
    marker; without it a missing journal never yields a voting signer."""
    marker = os.path.join(os.path.dirname(path) or ".", "signer.init")
    fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps({"key_id": pq.key_id(pq.public_key(seed)), "state": "fresh"}))
        f.flush()
        os.fsync(f.fileno())


def read_key(path: str, kind: str) -> bytes:
    _check_private(path)
    with open(path, "rb") as f:
        d = json.loads(f.read())
    require(d.get("type") == f"omunta-{kind}-ml-dsa-65-seed" and hexstr(d.get("seed"), 32), f"{path}: wrong key type")
    seed = bytes.fromhex(d["seed"])
    require(pq.public_key(seed) == d.get("public"), f"{path}: corrupt key file")
    return seed


def ensure_key(path: str, kind: str) -> bytes:
    if os.path.exists(path):
        return read_key(path, kind)
    seed = pq.new_seed()
    write_key(path, kind, seed)
    return seed


def public_of(path: str, kind: str) -> str:
    return pq.public_key(read_key(path, kind))
