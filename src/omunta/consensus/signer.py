"""Persistent guardian signer with sign-once journal.

The signer is the *only* component holding a guardian signing key. It signs
exclusively protocol messages it constructs itself; there is no API for
signing caller-supplied bytes, and nothing reachable from the public P2P
port can request a signature directly.

Invariants enforced against a durable journal (SQLite, ``synchronous=FULL``,
written **before** a signature is released):

* at most one vote per (object, step, view, phase);
* at most one COMMIT value per (object, step) across all views and
  configuration versions (commit-once);
* the HotStuff lock and highest prepare certificate are stored in the same
  transaction as the vote that depends on them.

Restoring this journal from an old backup can make an honest guardian sign a
conflicting vote that is punishable. Never restore signer state (assumption
A3); rotate to a fresh key instead.
"""
from __future__ import annotations

import os
import sqlite3
import threading

from ..core import messages as M, pq
from ..core.codec import Reject, decode, encode, require
from ..ocgp import messages as OM

# object id of the serialized registry (same derivation as core.registry.REGISTRY)
_REGISTRY = None


def _registry_id() -> str:
    global _REGISTRY
    if _REGISTRY is None:
        from ..core.registry import REGISTRY
        _REGISTRY = REGISTRY
    return _REGISTRY

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS votes(obj TEXT, step INTEGER, view INTEGER, phase TEXT, value TEXT,
    version INTEGER, msg BLOB, sig TEXT, PRIMARY KEY(obj, step, view, phase));
CREATE TABLE IF NOT EXISTS commit_witnesses(obj TEXT, step INTEGER, qc BLOB, body BLOB,
    PRIMARY KEY(obj, step));
CREATE TABLE IF NOT EXISTS commits(obj TEXT, step INTEGER, value TEXT, PRIMARY KEY(obj, step));
CREATE TABLE IF NOT EXISTS state(obj TEXT, step INTEGER, locked BLOB, high BLOB, high_body BLOB,
    view INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(obj, step));
"""


class SignOnceViolation(Exception):
    """Refused: signing would contradict an earlier persisted vote."""


class SignerPaused(SignOnceViolation, Reject):
    """Refused: the storage guard paused all new signatures (v0.22).

    A paused signer releases nothing new. Returning an already journalled
    identical vote is still allowed because it reveals no new statement."""


class Signer:
    def __init__(self, path: str, seed: bytes, chain: str):
        require(type(seed) is bytes and len(seed) == 32, "guardian seed")
        self.public = pq.public_key(seed)
        self._seed = seed
        self.chain = chain
        self.paused: str | None = None
        self._frozen: int | None = None
        self.mu = threading.RLock()
        if path != ":memory:":
            new = not os.path.exists(path)
            if new:
                fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
                os.close(fd)
        self.db = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript(SCHEMA)
        row = self.db.execute("SELECT v FROM meta WHERE k='identity'").fetchone()
        ident = f"{chain}:{pq.key_id(self.public)}"
        if row is None:
            self.db.execute("INSERT INTO meta VALUES('identity', ?)", (ident,))
        else:
            require(row[0] == ident, "signer journal belongs to another key or chain")

    def __repr__(self) -> str:  # never print secrets
        return f"Signer({pq.key_id(self.public)[:16]})"

    def close(self) -> None:
        with self.mu:
            self.db.close()

    def pause(self, reason: str) -> None:
        self.paused = reason

    def resume(self) -> None:
        self.paused = None

    def _check_paused(self) -> None:
        if self.paused is not None:
            raise SignerPaused("signer paused: " + self.paused)

    # ---------------------------------------------------------------- state
    def load_state(self, obj: str, step: int) -> dict:
        with self.mu:
            r = self.db.execute("SELECT locked, high, high_body, view FROM state WHERE obj=? AND step=?",
                                (obj, step)).fetchone()
        if r is None:
            return {"locked": None, "high": None, "high_body": None, "view": 0}
        return {"locked": None if r[0] is None else decode(r[0]), "high": None if r[1] is None else decode(r[1]),
                "high_body": None if r[2] is None else decode(r[2]), "view": r[3]}

    def _save_state(self, obj, step, locked=None, high=None, high_body=None, view=None):
        cur = self.load_state(obj, step)
        if locked is not None:
            cur["locked"] = locked
        if high is not None:
            cur["high"], cur["high_body"] = high, high_body
        if view is not None:
            cur["view"] = max(cur["view"], view)
        self.db.execute("INSERT OR REPLACE INTO state VALUES(?,?,?,?,?,?)",
                        (obj, step, None if cur["locked"] is None else encode(cur["locked"]),
                         None if cur["high"] is None else encode(cur["high"]),
                         None if cur["high_body"] is None else encode(cur["high_body"]), cur["view"]))

    def enter_view(self, obj: str, step: int, view: int) -> None:
        with self.mu:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                self._save_state(obj, step, view=view)
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise

    # ---------------------------------------------------------------- votes
    def vote(self, v: dict, *, lock: dict | None = None, high: dict | None = None,
             high_body: object = None, commit_witness: tuple | None = None) -> str:
        """Sign vote ``v`` (fields of messages.vote) if the journal allows it."""
        obj, step, view, phase, value = v["obj"], v["step"], v["view"], v["phase"], v["value"]
        require(v["chain"] == self.chain and phase in M.PHASES, "vote chain/phase")
        msg = M.vote(v["chain"], obj, step, v["parent"], v["version"], v["config"], view, phase, value)
        with self.mu:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                row = self.db.execute("SELECT value, msg, sig FROM votes WHERE obj=? AND step=? AND view=? AND phase=?",
                                      (obj, step, view, phase)).fetchone()
                if row is not None:
                    if row[0] != value or decode(row[1]) != msg:
                        raise SignOnceViolation(f"already voted {phase} in view {view} for another value")
                    self.db.execute("COMMIT")
                    return row[2]
                self._check_paused()
                if obj != _registry_id() and v["version"] <= self.coin_frozen():
                    raise SignOnceViolation("coin voting frozen for an OCGP handover (v0.23)")
                if phase == "commit":
                    c = self.db.execute("SELECT value FROM commits WHERE obj=? AND step=?", (obj, step)).fetchone()
                    if c is not None and c[0] != value:
                        raise SignOnceViolation("commit-once: already committed another value for this instance")
                    if c is None:
                        self.db.execute("INSERT INTO commits VALUES(?,?,?)", (obj, step, value))
                if phase == "commit" and commit_witness is not None and obj != _registry_id():
                    witness, body = commit_witness
                    # Keep a certificate for this lock even when transport
                    # delivered the precommit QC before the prepare QC.
                    self.db.execute("INSERT OR REPLACE INTO commit_witnesses VALUES(?,?,?,?)",
                                    (obj, step, encode(witness), encode(body)))
                sig = pq.sign(self._seed, msg)
                self.db.execute("INSERT INTO votes VALUES(?,?,?,?,?,?,?,?)",
                                (obj, step, view, phase, value, v["version"], encode(msg), sig))
                if lock is not None or high is not None:
                    self._save_state(obj, step, locked=lock, high=high, high_body=high_body)
                self.db.execute("COMMIT")
                return sig
            except BaseException:
                if self.db.in_transaction:
                    self.db.execute("ROLLBACK")
                raise

    # ------------------------------------------------------ OCGP (v0.23)
    def coin_frozen(self) -> int:
        """Highest configuration version for which coin votes are frozen (-1: none)."""
        if self._frozen is None:
            r = self.db.execute("SELECT v FROM meta WHERE k='coin_frozen'").fetchone()
            self._frozen = -1 if r is None else int(r[0])
        return self._frozen

    def freeze_coins(self, version: int) -> list:
        """Durably stop all coin votes under ``version`` (and older) and return
        the per-instance HotStuff state that exists at that moment. Runs in the
        same transaction, so no vote can slip in between."""
        require(type(version) is int and version >= 0, "freeze version")
        with self.mu:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                if self.coin_frozen() < version:
                    self.db.execute("INSERT OR REPLACE INTO meta VALUES('coin_frozen', ?)", (str(version),))
                    self._frozen = version
                rows = self.db.execute("SELECT obj, step, high, high_body FROM state WHERE obj != ? AND high IS NOT NULL",
                                       (_registry_id(),)).fetchall()
                witnesses = self.db.execute("SELECT obj, step, qc, body FROM commit_witnesses").fetchall()
                self.db.execute("COMMIT")
            except BaseException:
                if self.db.in_transaction:
                    self.db.execute("ROLLBACK")
                raise
        return [(o, st, decode(h), None if b is None else decode(b)) for o, st, h, b in rows + witnesses]

    def sign_ocgp(self, msg: list) -> str:
        """Sign an OCGP statement of this node's own construction: an
        endorsement decision or a freeze report (only after freezing)."""
        self._check_paused()
        require(type(msg) is list and len(msg) >= 3 and msg[1] == self.chain, "OCGP message chain")
        require(msg[0] in (OM.D_ENDORSEMENT, OM.D_FREEZE, OM.D_MEMBER, OM.D_APPLICATION), "OCGP domain")
        if msg[0] == OM.D_FREEZE:
            require(type(msg[2]) is int and msg[2] <= self.coin_frozen(), "freeze report before freezing")
        return pq.sign(self._seed, msg)

    def committed_value(self, obj: str, step: int):
        with self.mu:
            r = self.db.execute("SELECT value FROM commits WHERE obj=? AND step=?", (obj, step)).fetchone()
        return None if r is None else r[0]

    def sign_new_view(self, msg: list) -> str:
        self._check_paused()
        require(msg[0] == M.PROTOCOL and msg[1] == "new-view" and msg[2] == self.chain, "new-view message")
        return pq.sign(self._seed, msg)

    def sign_ready(self, msg: list) -> str:
        self._check_paused()
        require(msg[0] == M.PROTOCOL and msg[1] == "ready" and msg[2] == self.chain, "ready message")
        return pq.sign(self._seed, msg)

    def sign_genesis_accept(self) -> str:
        self._check_paused()
        return pq.sign(self._seed, M.genesis_accept(self.chain))

    def sign_probation(self, step: int, value: str) -> str:
        self._check_paused()
        return pq.sign(self._seed, M.probation(self.chain, step, value))

    def prune_below(self, obj: str, step: int) -> None:
        """Drop per-view state of an ordered object's instances below a decided
        step (also those decided through synchronisation instead of the engine)."""
        with self.mu:
            self.db.execute("DELETE FROM state WHERE obj=? AND step < ?", (obj, step))

    def prune(self, obj: str, step: int) -> None:
        """Keep commit-once rows forever; drop per-view rows of finished instances."""
        with self.mu:
            self.db.execute("DELETE FROM state WHERE obj=? AND step=?", (obj, step))
