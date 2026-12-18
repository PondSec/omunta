"""Bounded, authenticated partial transfer of single history objects (v0.22).

A registry record is valid only if its canonical encoding fits ``MAX_WIRE``.
A page envelope adds bytes around it, so a valid record close to the limit
cannot travel in an ordinary page and used to stop the sync cursor. Such a
record now travels in fragments:

* ``manifest`` = total size, fixed fragment size, SHA3-256 of each fragment
  and of the whole object, bound to (kind, step). The manifest is untrusted.
* Size control *before* any reservation: a manifest above ``MAX_WIRE`` names
  an object that can never be a valid record. It is classified as
  ``protocol-invalid`` and never reserved. That is different from an object
  that is only too large for one transport frame.
* Each fragment is checked against its manifest hash before it is written to
  the spool. Gaps, duplicates and any order are allowed; a wrong fragment is
  rejected and attributed to the sending connection.
* Fragments of the same manifest may come from different peers (peer change).
  The spool and its bitmap are stored on disk, so a restart resumes.
* The final check is atomic: the whole object must match the manifest digest
  and then pass the ledger's own certificate verification. Only then is it
  applied. A manifest whose object fails is blacklisted, so a faulty peer
  cannot block the cursor forever: other peers' manifests are still accepted.
"""
from __future__ import annotations

import json
import os
from hashlib import sha3_256

from ..core.codec import MAX_WIRE, Reject, fields, hexstr, integer, require

FRAGMENT = 256 * 1024
MAX_MANIFESTS_PER_OBJECT = 4
KINDS = ("registry",)


def manifest(kind: str, index: int, raw: bytes) -> dict:
    hashes = [sha3_256(raw[i:i + FRAGMENT]).hexdigest() for i in range(0, len(raw), FRAGMENT)]
    return {"kind": kind, "index": index, "size": len(raw), "fragment": FRAGMENT,
            "hashes": hashes, "digest": sha3_256(raw).hexdigest()}


def fragment(raw: bytes, m: dict, i: int) -> dict:
    return {"t": "chunk", "manifest": m, "i": i, "data": raw[i * FRAGMENT:(i + 1) * FRAGMENT].hex()}


def classify(m: object) -> str:
    """'ok', 'protocol-invalid' (can never be a valid record) or 'malformed'."""
    if not (fields(m, "kind index size fragment hashes digest") and m["kind"] in KINDS
            and integer(m["index"]) and integer(m["size"], 1) and m["fragment"] == FRAGMENT
            and hexstr(m["digest"], 32) and type(m["hashes"]) is list):
        return "malformed"
    if m["size"] > MAX_WIRE:
        return "protocol-invalid"
    n = -(-m["size"] // FRAGMENT)
    if len(m["hashes"]) != n or not all(hexstr(h, 32) for h in m["hashes"]):
        return "malformed"
    return "ok"


class Assembler:
    """Collect fragments for objects the local cursor needs."""

    def __init__(self, directory: str | None, *, needed=None):
        self.dir = directory
        if directory:
            os.makedirs(directory, mode=0o700, exist_ok=True)
        self.parts: dict[str, dict] = {}          # digest -> {"m", "have", "buf"}
        self.bad: set[str] = set()
        self.stats = {"fragments": 0, "duplicates": 0, "rejected": 0, "protocol_invalid": 0,
                      "completed": 0, "failed_final": 0, "resumed": 0}
        if directory:
            self._resume(needed)

    # ---------------------------------------------------------- persistence
    def _paths(self, digest):
        return os.path.join(self.dir, digest + ".part"), os.path.join(self.dir, digest + ".json")

    def _resume(self, needed):
        max_parts = -(-MAX_WIRE // FRAGMENT)
        # Allow the fixed envelope, a hexadecimal digest and an index per part.
        metadata_limit = 1024 + 100 * max_parts
        for name in sorted(os.listdir(self.dir)):
            if not name.endswith(".json"):
                continue
            digest = name[:-5]
            part, meta = self._paths(digest)
            try:
                with open(meta, "rb") as f:
                    raw = f.read(metadata_limit + 1)
                require(len(raw) <= metadata_limit, "spool metadata size")
                state = json.loads(raw)
                require(fields(state, "m have"), "spool fields")
                m = state["m"]
                require(classify(m) == "ok" and m["digest"] == digest, "spool manifest")
                if needed is not None and not needed(m["kind"], m["index"]):
                    self._drop(digest)
                    continue
                require(self._room_for(m), "too many competing spool manifests")
                bits = state["have"]
                require(type(bits) is list and len(bits) <= len(m["hashes"])
                        and all(integer(i, 0, len(m["hashes"]) - 1) for i in bits), "spool bitmap")
                have = set(bits)
                with open(part, "rb") as f:
                    buf = bytearray(f.read(m["size"] + 1))
                require(len(buf) == m["size"], "spool size")
                for i in list(have):     # never trust a fragment on disk without its hash
                    if sha3_256(bytes(buf[i * FRAGMENT:(i + 1) * FRAGMENT])).hexdigest() != m["hashes"][i]:
                        have.discard(i)
                self.parts[digest] = {"m": m, "have": have, "buf": buf}
                self.stats["resumed"] += 1
            except (OSError, ValueError, KeyError, TypeError, RecursionError):
                self._drop(digest)

    def _save(self, digest, index, data):
        if not self.dir:
            return
        p = self.parts[digest]
        part, meta = self._paths(digest)
        with open(part, "r+b" if os.path.exists(part) else "w+b") as f:
            f.truncate(p["m"]["size"])
            f.seek(index * FRAGMENT)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        tmp = meta + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"m": p["m"], "have": sorted(p["have"])}, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, meta)

    def _drop(self, digest):
        self.parts.pop(digest, None)
        if self.dir:
            for path in self._paths(digest):
                try:
                    os.unlink(path)
                except FileNotFoundError:
                    pass

    # --------------------------------------------------------------- intake
    def _room_for(self, m):
        ident = (m["kind"], m["index"])
        count = sum((p["m"]["kind"], p["m"]["index"]) == ident for p in self.parts.values())
        return count < MAX_MANIFESTS_PER_OBJECT

    def wanted(self, kind: str, index: int) -> list:
        """Missing fragment numbers of every open manifest for this object."""
        out = []
        for digest, p in self.parts.items():
            m = p["m"]
            if (m["kind"], m["index"]) == (kind, index):
                out += [(m, i) for i in range(len(m["hashes"])) if i not in p["have"]]
        return out

    def discard_obsolete(self, needed) -> None:
        for digest, pending in list(self.parts.items()):
            m = pending["m"]
            if not needed(m["kind"], m["index"]):
                self._drop(digest)

    def add(self, msg: dict, need) -> bytes | None:
        """Accept one fragment. ``need(kind, index)`` says whether the cursor
        currently needs this object. Returns the complete raw object once."""
        require(fields(msg, "t manifest i data") and integer(msg["i"]) and type(msg["data"]) is str, "fragment")
        m = msg["manifest"]
        verdict = classify(m)
        if verdict == "protocol-invalid":
            self.stats["protocol_invalid"] += 1
            raise Reject("manifest names an object above the protocol size limit")
        require(verdict == "ok", "fragment manifest")
        digest = m["digest"]
        require(digest not in self.bad, "manifest failed final verification before")
        require(need(m["kind"], m["index"]), "object not needed")
        p = self.parts.get(digest)
        require(p is None or m == p["m"], "fragment manifest changed during transfer")
        i = msg["i"]
        require(i < len(m["hashes"]) and hexstr(msg["data"]), "fragment index")
        data = bytes.fromhex(msg["data"])
        expected = min(FRAGMENT, m["size"] - i * FRAGMENT)
        if len(data) != expected or sha3_256(data).hexdigest() != m["hashes"][i]:
            self.stats["rejected"] += 1
            raise Reject("fragment does not match its manifest")
        if p is None:
            self.discard_obsolete(need)
            require(self._room_for(m), "too many competing manifests")
            p = self.parts[digest] = {"m": m, "have": set(), "buf": bytearray(m["size"])}
        if i in p["have"]:
            self.stats["duplicates"] += 1
            return None
        p["buf"][i * FRAGMENT:i * FRAGMENT + len(data)] = data
        p["have"].add(i)
        self.stats["fragments"] += 1
        if len(p["have"]) < len(m["hashes"]):
            try:
                self._save(digest, i, data)
            except OSError as exc:
                p["have"].discard(i)
                self.stats["fragments"] -= 1
                raise Reject("could not save partial fragment") from exc
            return None
        raw = bytes(p["buf"])
        if sha3_256(raw).hexdigest() != digest:
            self.fail(digest)
            raise Reject("assembled object does not match the manifest digest")
        self._drop(digest)
        return raw

    def fail(self, digest: str) -> None:
        """The assembled object failed the ledger checks: never fetch it again."""
        self.bad.add(digest)
        self.stats["failed_final"] += 1
        self._drop(digest)

    def done(self, kind: str, index: int) -> None:
        for digest in [d for d, p in self.parts.items() if (p["m"]["kind"], p["m"]["index"]) == (kind, index)]:
            self._drop(digest)
        self.stats["completed"] += 1
