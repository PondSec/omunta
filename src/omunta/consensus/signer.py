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
from contextlib import closing
import sqlite3
import threading
import time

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
CREATE TABLE IF NOT EXISTS resize_ready(step INTEGER PRIMARY KEY, statement BLOB NOT NULL, signature TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS heal_manifests(config TEXT, step INTEGER, pin TEXT NOT NULL, PRIMARY KEY(config, step));
"""


class SignOnceViolation(Exception):
    """Refused: signing would contradict an earlier persisted vote."""


class SignerLocked(Exception):
    """Refused at start-up: the journal is missing, empty, reset or
    contradicts the certified history (heal C). Raised before any key use."""


class SignerPaused(SignOnceViolation, Reject):
    """Refused: the storage guard paused all new signatures (v0.22).

    A paused signer releases nothing new. Returning an already journalled
    identical vote is still allowed because it reveals no new statement."""


class Signer:
    def __init__(self, path: str, seed: bytes, chain: str, *, create: bool = True, locked: str | None = None):
        """``create=False`` refuses to make a new journal (daemon resume path):
        a missing, empty or identity-less file raises :class:`SignerLocked`
        instead of silently starting a fresh, voting signer. ``locked`` keeps
        every new signature refused until :meth:`unlock` (start-up checks)."""
        require(type(seed) is bytes and len(seed) == 32, "guardian seed")
        self.public = pq.public_key(seed)
        self._seed = seed
        self.chain = chain
        self.paused: str | None = None
        self.locked: str | None = locked
        self.floor: int = -1                 # no registry votes at or below this step
        self.coin_quarantine_until: float = 0.0
        self._frozen: int | None = None
        self.mu = threading.RLock()
        if path != ":memory:":
            new = not os.path.exists(path)
            if not create and (new or os.path.getsize(path) == 0):
                raise SignerLocked("signer journal missing or empty: refusing to create a new voting signer")
            if new:
                fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
                os.close(fd)
            elif not create:
                try:
                    with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as probe:
                        ok = probe.execute("PRAGMA quick_check").fetchone() == ("ok",)
                        has = probe.execute("SELECT name FROM sqlite_master WHERE name='meta'").fetchone()
                        ident = probe.execute("SELECT v FROM meta WHERE k='identity'").fetchone() if has else None
                except sqlite3.DatabaseError as e:
                    raise SignerLocked(f"signer journal unreadable: {e}") from None
                if not ok or ident is None:
                    raise SignerLocked("signer journal reset or corrupt (no identity)")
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
        if self.locked is not None:
            raise SignerPaused("signer locked: " + self.locked)
        if self.paused is not None:
            raise SignerPaused("signer paused: " + self.paused)

    def lock(self, reason: str) -> None:
        self.locked = reason

    def unlock(self, *, floor: int = -1, coin_quarantine_until: float = 0.0) -> None:
        """Release the start-up lock. ``floor``: refuse registry votes for
        steps <= floor (the old instance may have voted there without a
        journal row surviving). Coin votes stay refused until the quarantine
        deadline (wall clock)."""
        with self.mu:
            self.floor = max(self.floor, floor)
            self.coin_quarantine_until = max(self.coin_quarantine_until, coin_quarantine_until)
            self.locked = None

    def journal_summary(self) -> dict:
        """Read-only facts for the resume check (heal C)."""
        with self.mu:
            commits = self.db.execute("SELECT obj, step, value FROM commits").fetchall()
            votes = self.db.execute("SELECT COUNT(*), COALESCE(MAX(step), -1) FROM votes WHERE obj=?",
                                    (_registry_id(),)).fetchone()
        reg = {step: value for obj, step, value in commits if obj == _registry_id()}
        coins = {obj: value for obj, step, value in commits if obj != _registry_id()}
        return {"registry_commits": reg, "coin_commits": coins, "registry_votes": votes[0],
                "max_registry_vote_step": votes[1]}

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
                if obj == _registry_id() and step <= self.floor:
                    raise SignOnceViolation("resume floor: no registry vote at or below step %d" % self.floor)
                if obj != _registry_id() and self.coin_quarantine_until:
                    if time.time() < self.coin_quarantine_until:
                        raise SignOnceViolation("resume quarantine: coin votes held")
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

    def sign_delivery_batch(self, msg: list) -> str:
        from ..v32.delivery_batch import REGISTRY_DOMAIN

        self._check_paused()
        require(type(msg) is list and len(msg) == 6 and msg[:2] == [REGISTRY_DOMAIN, self.chain],
                "delivery batch message")
        return pq.sign(self._seed, msg)

    def sign_ready(self, msg: list) -> str:
        self._check_paused()
        require(msg[0] == M.PROTOCOL and msg[1] == "ready" and msg[2] == self.chain, "ready message")
        return pq.sign(self._seed, msg)

    def sign_resize_ready(self, msg: list) -> str:
        """A certified resize seal fixes one successor at the next registry step."""
        require(type(msg) is list and len(msg) == 8 and msg[:3] == [M.PROTOCOL, "ready", self.chain]
                and type(msg[3]) is int and msg[3] >= 0, "resize readiness statement")
        statement = encode(msg)
        with self.mu:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                self._check_paused()
                row = self.db.execute("SELECT statement, signature FROM resize_ready WHERE step=?", (msg[3],)).fetchone()
                if row is not None:
                    if row[0] != statement:
                        raise SignOnceViolation("conflicting AQ7 readiness at the same registry step")
                    sig = row[1]
                else:
                    sig = pq.sign(self._seed, msg)
                    self.db.execute("INSERT INTO resize_ready VALUES(?,?,?)", (msg[3], statement, sig))
                self.db.execute("COMMIT")
                return sig
            except BaseException:
                if self.db.in_transaction:
                    self.db.execute("ROLLBACK")
                raise

    def sign_genesis_accept(self) -> str:
        self._check_paused()
        return pq.sign(self._seed, M.genesis_accept(self.chain))

    def sign_probation(self, step: int, value: str) -> str:
        self._check_paused()
        return pq.sign(self._seed, M.probation(self.chain, step, value))

    # -------------------------------------------- heal: typed statements
    def sign_checkpoint(self, body: dict, local: dict) -> tuple[str, str]:
        """Sign one checkpoint manifest plus the matching state attestation.

        ``body`` must equal this node's own locally computed checkpoint facts
        ``local`` field by field (chain, config, step, head, state digests,
        predecessor pin, budget). At most one manifest pin per (config,
        step), persisted before the signature is released. Different
        signature sets or coin orders never change the body, so honest
        guardians sign identical bodies for the same state."""
        from ..heal import manifest as HM
        from .. import snapshot as SN
        HM.check_body(body)
        require(body["chain"] == self.chain, "manifest chain")
        for k in HM.BODY_FIELDS:
            require(k in local and local[k] == body[k], "manifest differs from local state: " + k)
        pin = HM.pin(body)
        with self.mu:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                self._check_paused()
                row = self.db.execute("SELECT pin FROM heal_manifests WHERE config=? AND step=?",
                                      (body["config"], body["step"])).fetchone()
                if row is not None and row[0] != pin:
                    raise SignOnceViolation("already signed another manifest for this checkpoint step")
                if row is None:
                    self.db.execute("INSERT INTO heal_manifests VALUES(?,?,?)", (body["config"], body["step"], pin))
                m = pq.sign(self._seed, HM.statement(body))
                a = pq.sign(self._seed, SN.attestation_message(self.chain, body["step"], body["head"], body["root"],
                                                               body["coins"], body["configs"]))
                self.db.execute("COMMIT")
                return m, a
            except BaseException:
                if self.db.in_transaction:
                    self.db.execute("ROLLBACK")
                raise

    def sign_storage_receipt(self, pin: str, seat: str, region: int, layout: str, fragment: str, nonce: str,
                             expires: int) -> str:
        """Holder receipt after durable write and read-back of one fragment."""
        from ..heal import manifest as HM
        self._check_paused()
        return pq.sign(self._seed, HM.receipt_message(self.chain, pin, seat, region, layout, fragment, nonce, expires))

    def sign_links(self, seat: str, config: str, at: int, links: dict) -> tuple[int, str]:
        """Link-hint advertisement with a persisted, strictly increasing sequence."""
        from ..heal import manifest as HM
        self._check_paused()
        with self.mu:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                r = self.db.execute("SELECT v FROM meta WHERE k='heal_link_seq'").fetchone()
                seq = 1 if r is None else int(r[0]) + 1
                self.db.execute("INSERT OR REPLACE INTO meta VALUES('heal_link_seq', ?)", (str(seq),))
                sig = pq.sign(self._seed, HM.links_message(self.chain, config, seat, seq, at, links))
                self.db.execute("COMMIT")
                return seq, sig
            except BaseException:
                if self.db.in_transaction:
                    self.db.execute("ROLLBACK")
                raise

    def prune_below(self, obj: str, step: int) -> None:
        """Drop per-view state of an ordered object's instances below a decided
        step (also those decided through synchronisation instead of the engine)."""
        with self.mu:
            self.db.execute("DELETE FROM state WHERE obj=? AND step < ?", (obj, step))

    def prune(self, obj: str, step: int) -> None:
        """Keep commit-once rows forever; drop per-view rows of finished instances."""
        with self.mu:
            self.db.execute("DELETE FROM state WHERE obj=? AND step=?", (obj, step))
