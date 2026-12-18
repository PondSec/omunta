"""Epoch engine with certified AQ7 reconfiguration (v0.32 research).

This module is the reference implementation of *how the guardian count may
change*: only through a transition certificate that binds the old and the new
configuration. It is a self-contained, deterministic ledger layer with real
ML-DSA-65 signatures (``omunta.core.pq``), real coins and owner-signed
multi-input transactions (``omunta.core.coins``), a 54/46 reserve book, a
fee split without burning, PoCC-derived measurements and snapshot restore.
It does not replace the v0.19 three-phase engine in ``omuntad``: a block is
final with one AQ7 finality certificate of its epoch configuration and every
guardian keeps a sign-once journal per (epoch, height) and per epoch for
reconfiguration. The scope is stated in docs/v32/aq7/RECONFIGURATION.md.

Transition (epoch e -> e+1) at a period boundary height H:

1. The block at H carries the certified measurement record. Every node runs
   ``controller.decide``. If the action is grow/shrink, the *proposal* is
   fully determined: target geometry, seat assignment (existing holders keep
   their seats when growing, longest-tenure seats leave when shrinking, new
   seats are drawn from the committed candidate list with a commit-reveal
   beacon), state root, reserve root, checkpoint root, carried open
   transactions.
2. COMMIT: an AQ7 quorum of the *old* configuration signs the proposal digest.
   An honest guardian signs only if (a) it recomputed the same proposal,
   (b) it never signed a finality vote in epoch e above H and (c) it never
   signed another reconfiguration commit in epoch e. After signing it never
   signs finality in epoch e again.
3. READY: an AQ7 quorum of the *new* configuration signs the same proposal
   digest (under the new configuration digest).
4. The transition certificate (proposal, commit sigs, ready sigs) is verified
   by any full node from the genesis configuration through the whole lineage.
   Epochs strictly increase; a certificate for an older epoch is refused; two
   valid certificates for one epoch with different proposals are evidence of
   equivocation: the intersection of their commit signers is returned and the
   node halts (SafetyHalt) instead of choosing.

If COMMIT or READY cannot be collected the network waits; the waiting reason
is reported (``transition_status``). There is no emergency authority and no
timeout fallback.
"""
from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import dataclass, field

from ..core import aq7, coins, pq
from ..core import messages as M
from ..core.certs import ConfigView
from ..core.codec import H, Reject, fields, hexstr, integer, require
from ..core.quorum import AQ7, geometry
from ..research import beacon as B
from . import controller as C

DOMAIN = "OMUNTA/v0.32/epochs"
RESERVE_PERCENT = 46
LOCK_BLOCKS = 12            # lab value (normative networks use 51 840 rounds)
REWARD = 20 * 10**8         # atoms per block (lab value)
PERIOD = 4                  # blocks per measurement period (lab value)


class SafetyHalt(Exception):
    """Two valid, conflicting certificates were observed."""

    def __init__(self, why: str, evidence: dict):
        super().__init__(why)
        self.evidence = evidence


# ------------------------------------------------------------ configuration
def region_names() -> list:
    return [f"r{i}" for i in range(7)]


def make_geometry(n: int):
    return geometry({r: [f"{r}-s{j}" for j in range(n)] for r in region_names()}, AQ7)


@dataclass(frozen=True)
class EpochConfig:
    epoch: int
    prev: str                # digest of the transition proposal that created it ("" for genesis)
    view: ConfigView         # aq7 geometry + seat -> key
    holders: tuple = ()      # seat -> holder id (candidate id), same order as seats
    since: tuple = ()        # seat -> epoch in which the holder took the seat

    @property
    def n(self) -> int:
        return self.view.geometry.per_region

    def wire(self) -> dict:
        return {"epoch": self.epoch, "prev": self.prev, "config": self.view.wire(),
                "holders": list(self.holders), "since": list(self.since)}

    @property
    def digest(self) -> str:
        return H([DOMAIN, "epoch-config", self.wire()])

    def key_of(self, seat):
        return self.view.key_of[seat]


def epoch_config(epoch: int, prev: str, n: int, seat_keys: dict, holders: dict, since: dict) -> EpochConfig:
    geo = make_geometry(n)
    keys = tuple((s, seat_keys[s]) for s in geo.seats)
    view = ConfigView(epoch, geo, keys, frozenset(geo.seats))
    return EpochConfig(epoch, prev, view, tuple(holders[s] for s in geo.seats), tuple(since[s] for s in geo.seats))


def config_from_wire(w: dict) -> EpochConfig:
    require(fields(w, "epoch prev config holders since"), "epoch config wire")
    c = w["config"]
    require(fields(c, "version geometry keys eligible quorum") and c["quorum"] == AQ7, "aq7 config wire")
    view = ConfigView(c["version"], geometry(c["geometry"], AQ7), tuple((s, k) for s, k in c["keys"]),
                      frozenset(c["eligible"]))
    require(view.version == w["epoch"], "config version is the epoch")
    return EpochConfig(w["epoch"], w["prev"], view, tuple(w["holders"]), tuple(w["since"]))


# ----------------------------------------------------------------- messages
def finality_msg(chain: str, cfg: EpochConfig, height: int, block_hash: str) -> list:
    return [M.PROTOCOL, "v32-finality", chain, cfg.epoch, height, block_hash, cfg.digest]


def commit_msg(chain: str, old: EpochConfig, proposal_digest: str) -> list:
    return [M.PROTOCOL, "v32-reconfig-commit", chain, old.epoch, proposal_digest, old.digest]


def ready_msg(chain: str, new: EpochConfig, proposal_digest: str) -> list:
    return [M.PROTOCOL, "v32-reconfig-ready", chain, new.epoch, proposal_digest, new.digest]


def check_sigs(cfg: EpochConfig, sigs, message) -> set:
    """[[seat, sig], ...] sorted and unique, each a valid ML-DSA signature of an
    eligible seat of ``cfg``; returns the signer seats. Every signature is verified."""
    require(type(sigs) is list and 1 <= len(sigs) <= cfg.view.geometry.n, "signature list")
    seats = []
    for item in sigs:
        require(type(item) is list and len(item) == 2, "signature entry")
        seat, sig = item
        require(seat in cfg.view.eligible, "signer not eligible in this configuration")
        require(pq.verify(cfg.key_of(seat), message, sig), "invalid signature")
        seats.append(seat)
    require(seats == sorted(set(seats)), "duplicate or unsorted signers")
    return set(seats)


def check_quorum(cfg: EpochConfig, sigs, message, what: str) -> set:
    signers = check_sigs(cfg, sigs, message)
    require(cfg.view.geometry.satisfied(signers), f"{what} does not satisfy aq7 of epoch {cfg.epoch}")
    return signers


def bitmap(cfg: EpochConfig, signers) -> str:
    """Compact signer bitmap (hex) in seat order. Display/transport aid only: every
    certificate still carries and verifies every signature."""
    bits = 0
    for i, s in enumerate(cfg.view.geometry.seats):
        if s in signers:
            bits |= 1 << i
    return format(bits, "x")


# -------------------------------------------------------------------- state
def empty_state() -> dict:
    return {"utxo": {}, "reserve": {}, "minted": 0, "fees_paid": 0, "released": 0, "spent": {}}


def state_root(s: dict) -> str:
    return H([DOMAIN, "state", s])


def reserve_root(s: dict) -> str:
    return H([DOMAIN, "reserve", s["reserve"]])


def supply_check(s: dict) -> None:
    """minted == spendable coins + locked reserve. Nothing is burned."""
    coins_sum = sum(c["amount"] for c in s["utxo"].values())
    locked = sum(a for b in s["reserve"].values() for a, _ in b)
    require(coins_sum + locked == s["minted"], f"supply mismatch {coins_sum}+{locked} != {s['minted']}")


def _payout_coin(height: int, holder: str, index: int, owner: str, amount: int) -> dict:
    op = H([DOMAIN, "holder", holder])
    return coins.claim_coin(height, op, height, index, owner, amount)


def _shares(amount: int, rotate: int, k: int) -> list:
    q, r = divmod(amount, k)
    return [q + int((i - rotate) % k < r) for i in range(k)]


def apply_block(s: dict, cfg: EpochConfig, chain: str, block: dict, payout_of) -> dict:
    """Deterministic state transition. ``payout_of(holder)`` -> owner address."""
    s = json.loads(json.dumps(s))
    h = block["height"]
    # 1. transactions (multi-input, owner-signed). A tx is applied whole or not at all.
    fees = 0
    for tx in block["txs"]:
        tid = coins.check_tx(tx, chain)
        require(tid not in s["spent"].values(), "transaction replay")
        for c in tx["inputs"]:
            require(c["id"] in s["utxo"] and s["utxo"][c["id"]] == c, "input not unspent")
        for c in tx["inputs"]:
            del s["utxo"][c["id"]]
            s["spent"][c["id"]] = tid
        for c in coins.output_coins(tx):
            s["utxo"][c["id"]] = c
        fees += tx["fee"]
    # 2. emission and fees: equal split over all seats of the epoch (vacant seats: none here)
    holders = list(cfg.holders)
    k = len(holders)
    reward_shares = _shares(REWARD, h, k)
    fee_shares = _shares(fees, h, k)
    for i, (holder, r, f) in enumerate(zip(holders, reward_shares, fee_shares)):
        locked = r * RESERVE_PERCENT // 100
        avail = r - locked + f
        if avail:
            c = _payout_coin(h, holder, i, payout_of(holder), avail)
            require(c["id"] not in s["utxo"], "duplicate payout")
            s["utxo"][c["id"]] = c
        if locked:
            s["reserve"].setdefault(holder, []).append([locked, h + LOCK_BLOCKS])
    s["minted"] += REWARD
    s["fees_paid"] += fees
    # 3. reserve release: matured buckets become coins of the holder (never early, never twice)
    for holder in sorted(s["reserve"]):
        keep, due = [], 0
        for amount, unlock in s["reserve"][holder]:
            if unlock <= h:
                due += amount
            else:
                keep.append([amount, unlock])
        if due:
            c = coins.claim_coin(h, H([DOMAIN, "release", holder]), h, 0, payout_of(holder), due)
            require(c["id"] not in s["utxo"], "duplicate release")
            s["utxo"][c["id"]] = c
            s["released"] += due
        if keep:
            s["reserve"][holder] = keep
        else:
            del s["reserve"][holder]
    supply_check(s)
    return s


# ---------------------------------------------------------------- proposal
def candidates_digest(cands: list) -> str:
    return H([DOMAIN, "candidates", cands])


def plan_seats(old: EpochConfig, target_n: int, candidates: list, beacon_value: bytes) -> tuple:
    """Deterministic seat assignment for the new geometry.

    ``candidates``: committed list of {"id", "region", "key", "admitted"} (sorted by id).
    Growing keeps every current holder in its seat (same seat id) and fills new
    seats per region by beacon rank. Shrinking removes, per region, the seats
    whose holders have held them longest (ties: beacon rank), so operating age
    never protects a seat."""
    geo_new = make_geometry(target_n)
    keys, holders, since = {}, {}, {}
    old_by_seat = {s: (old.key_of(s), h, e) for s, h, e in zip(old.view.geometry.seats, old.holders, old.since)}
    sitting = {h for h in old.holders}
    for r in region_names():
        new_seats = [s for s in geo_new.seats if geo_new.region_of[s] == r]
        old_seats = [s for s in old.view.geometry.seats if old.view.geometry.region_of[s] == r]
        if target_n >= old.n:
            keep = old_seats
        else:
            ranked = sorted(old_seats, key=lambda s: (old_by_seat[s][2], B.h(B.DOMAIN, "shrink", beacon_value, s)))
            leave = set(ranked[: old.n - target_n])            # smallest "since" = longest tenure leaves
            keep = [s for s in old_seats if s not in leave]
        kept_holders = [old_by_seat[s] for s in keep]
        pool = [c for c in candidates if c["region"] == r and c["id"] not in sitting]
        pool = sorted(pool, key=lambda c: B.h(B.DOMAIN, "rank", beacon_value, r, c["id"]))
        need = target_n - len(kept_holders)
        require(len(pool) >= need, f"region {r}: {len(pool)} free candidates for {need} new seats")
        assign = kept_holders + [(c["key"], c["id"], old.epoch + 1) for c in pool[:need]]
        for seat, (key, hid, e) in zip(new_seats, assign):
            keys[seat], holders[seat], since[seat] = key, hid, e
    return keys, holders, since


def build_proposal(chain: str, old: EpochConfig, height: int, block_hash: str, st: dict, decision: dict,
                   candidates: list, beacon_value: bytes, beacon_status: str, carry: list,
                   checkpoint_root: str) -> tuple:
    keys, holders, since = plan_seats(old, decision["target_n"], candidates, beacon_value)
    new = epoch_config(old.epoch + 1, "", decision["target_n"], keys, holders, since)
    body = {"chain": chain, "epoch": old.epoch, "height": height, "block": block_hash,
            "old": old.digest, "decision": decision, "candidates": candidates_digest(candidates),
            "beacon": beacon_value.hex(), "beacon_status": beacon_status,
            "state_root": state_root(st), "reserve_root": reserve_root(st), "checkpoint": checkpoint_root,
            "carry": sorted(carry), "new_wire_without_prev": new.wire()}
    pdig = H([DOMAIN, "proposal", body])
    new = EpochConfig(new.epoch, pdig, new.view, new.holders, new.since)
    return body, pdig, new


def proposal_digest(body: dict) -> str:
    return H([DOMAIN, "proposal", body])


def new_config_of(body: dict) -> EpochConfig:
    w = dict(body["new_wire_without_prev"])
    w["prev"] = proposal_digest(body)
    return config_from_wire(w)


def verify_transition(chain: str, old: EpochConfig, tc: dict) -> EpochConfig:
    """Verify one transition certificate against the trusted old configuration."""
    require(fields(tc, "proposal commit ready"), "transition certificate fields")
    body = tc["proposal"]
    require(type(body) is dict and body.get("chain") == chain, "transition for another chain")
    require(body["epoch"] == old.epoch and body["old"] == old.digest, "transition does not extend this epoch")
    dec = body["decision"]
    require(dec["action"] in ("grow", "shrink") and dec["current_n"] == old.n, "transition decision")
    i = C.LADDER.index(old.n)
    require(dec["target_n"] in C.LADDER and abs(C.LADDER.index(dec["target_n"]) - i) == 1, "adjacent ladder step only")
    pdig = proposal_digest(body)
    new = new_config_of(body)
    require(new.epoch == old.epoch + 1 and new.n == dec["target_n"], "new configuration shape")
    check_quorum(old, tc["commit"], commit_msg(chain, old, pdig), "reconfiguration commit")
    check_quorum(new, tc["ready"], ready_msg(chain, new, pdig), "readiness")
    return new


def verify_lineage(chain: str, genesis_cfg: EpochConfig, tcs: list) -> EpochConfig:
    """Independent full-node check of the whole configuration history."""
    require(genesis_cfg.epoch == 0 and genesis_cfg.prev == "", "genesis configuration")
    cur = genesis_cfg
    for tc in tcs:
        cur = verify_transition(chain, cur, tc)
    return cur


def conflicting(chain: str, old: EpochConfig, tc1: dict, tc2: dict) -> dict | None:
    """Two valid certificates extending the same epoch with different proposals:
    returns equivocation evidence (seats that signed both commits)."""
    a, b = tc1["proposal"], tc2["proposal"]
    if proposal_digest(a) == proposal_digest(b):
        return None
    s1 = check_quorum(old, tc1["commit"], commit_msg(chain, old, proposal_digest(a)), "commit")
    s2 = check_quorum(old, tc2["commit"], commit_msg(chain, old, proposal_digest(b)), "commit")
    return {"epoch": old.epoch, "double_signers": sorted(s1 & s2), "count": len(s1 & s2),
            "proposals": [proposal_digest(a), proposal_digest(b)]}


# -------------------------------------------------------------- guardian
class Journal:
    """Sign-once journal (SQLite, synchronous=FULL). A signature is released
    only after the row that forbids its conflicts is durable."""

    def __init__(self, path: str):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS fin (epoch INT, height INT, value TEXT, PRIMARY KEY(epoch, height))")
        self.db.execute("CREATE TABLE IF NOT EXISTS rec (epoch INT PRIMARY KEY, value TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS rdy (epoch INT PRIMARY KEY, value TEXT)")

    def max_fin(self, epoch: int) -> int:
        r = self.db.execute("SELECT MAX(height) FROM fin WHERE epoch=?", (epoch,)).fetchone()[0]
        return -1 if r is None else r

    def get(self, table: str, *key):
        where = " AND ".join(f"{k}=?" for k in (("epoch", "height") if table == "fin" else ("epoch",)))
        r = self.db.execute(f"SELECT value FROM {table} WHERE {where}", key).fetchone()
        return None if r is None else r[0]

    def put(self, table: str, value: str, *key) -> None:
        cols = "epoch, height, value" if table == "fin" else "epoch, value"
        q = ",".join("?" * (len(key) + 1))
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self.db.execute(f"INSERT INTO {table} ({cols}) VALUES ({q})", (*key, value))
            self.db.execute("COMMIT")
        except Exception:
            self.db.execute("ROLLBACK")
            raise

    def close(self):
        self.db.close()


class Guardian:
    """One guardian: holds a seed, a sign-once journal and verifies everything it signs."""

    def __init__(self, gid: str, seed: bytes, journal_path: str):
        self.id = gid
        self.seed = seed
        self.key = pq.public_key(seed)
        self.journal = Journal(journal_path)

    def seat_in(self, cfg: EpochConfig):
        for s, h in zip(cfg.view.geometry.seats, cfg.holders):
            if h == self.id:
                return s
        return None

    def sign_finality(self, chain: str, cfg: EpochConfig, height: int, block_hash: str):
        seat = self.seat_in(cfg)
        if seat is None:
            return None
        if self.journal.get("rec", cfg.epoch) is not None:
            return None                              # frozen: committed to leave this epoch
        prev = self.journal.get("fin", cfg.epoch, height)
        if prev is not None and prev != block_hash:
            return None                              # never two values for one height
        if prev is None:
            self.journal.put("fin", block_hash, cfg.epoch, height)
        return [seat, pq.sign(self.seed, finality_msg(chain, cfg, height, block_hash))]

    def sign_commit(self, chain: str, old: EpochConfig, body: dict, recompute) -> object:
        """``recompute(body)`` must return True iff the node derived the same proposal."""
        seat = self.seat_in(old)
        if seat is None:
            return None
        pdig = proposal_digest(body)
        prev = self.journal.get("rec", old.epoch)
        if prev is not None and prev != pdig:
            return None                              # one reconfiguration per epoch
        if self.journal.max_fin(old.epoch) > body["height"]:
            return None                              # would roll back a signed later block
        if not recompute(body):
            return None
        if prev is None:
            self.journal.put("rec", pdig, old.epoch)
        return [seat, pq.sign(self.seed, commit_msg(chain, old, pdig))]

    def sign_ready(self, chain: str, body: dict, recompute) -> object:
        new = new_config_of(body)
        seat = self.seat_in(new)
        if seat is None or not recompute(body):
            return None
        pdig = proposal_digest(body)
        prev = self.journal.get("rdy", new.epoch)
        if prev is not None and prev != pdig:
            return None
        if prev is None:
            self.journal.put("rdy", pdig, new.epoch)
        return [seat, pq.sign(self.seed, ready_msg(chain, new, pdig))]


def collect(sigs: list) -> list:
    return sorted([s for s in sigs if s is not None], key=lambda x: x[0])


def quorum_status(cfg: EpochConfig, signers) -> dict:
    """Transparent waiting reason for a signature collection."""
    p = aq7.params(cfg.n)
    counts = cfg.view.geometry.counts(set(signers))
    load = aq7.worst_group_load(counts, cfg.n)
    missing = []
    if sum(counts) < p.T:
        missing.append(f"{p.T - sum(counts)} more distinct signers (have {sum(counts)}, need {p.T})")
    if load > p.h:
        missing.append(f"worst five-region deficit {load} > budget h={p.h} (cap d={p.d})")
    return {"epoch": cfg.epoch, "n": cfg.n, "per_region": list(counts), "satisfied": not missing, "missing": missing}


# ------------------------------------------------------------- full node
class Node:
    """Full node replica of the epoch chain. Verifies every certificate,
    persists blocks/certificates in SQLite and restores after a crash."""

    def __init__(self, chain: str, genesis_cfg: EpochConfig, policy: C.Policy, payout_of, db_path: str | None = None):
        self.chain = chain
        self.genesis_cfg = genesis_cfg
        self.policy = policy
        self.payout_of = payout_of
        self.cfg = genesis_cfg
        self.state = empty_state()
        self.height = 0
        self.head = H([DOMAIN, "genesis", chain, genesis_cfg.digest])
        self.blocks = []
        self._checkpoint_payments = None
        self.tcs = []
        self.measurements = []
        self.last_change_period = 0
        self.frozen = None             # proposal body once the epoch is frozen at H
        self.halt = None
        self.db = None
        if db_path:
            self.db = self._open_log(db_path)
            try:
                self._replay()
            except BaseException:
                self.db.close()
                raise

    # persistence: append-only log of verified inputs; replay re-verifies everything
    @staticmethod
    def _open_log(db_path):
        db = sqlite3.connect(db_path, isolation_level=None)
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("CREATE TABLE IF NOT EXISTS log (i INTEGER PRIMARY KEY, kind TEXT, body TEXT)")
        except BaseException:
            db.close()
            raise
        return db

    def _log(self, kind: str, body) -> None:
        if self.db is not None:
            self.db.execute("INSERT INTO log (kind, body) VALUES (?, ?)", (kind, json.dumps(body, sort_keys=True)))

    def _replay(self) -> None:
        rows = self.db.execute("SELECT kind, body FROM log ORDER BY i")
        db, self.db = self.db, None
        try:
            for index, (kind, body) in enumerate(rows):
                b = json.loads(body)
                if kind == "checkpoint":
                    require(index == 0, "checkpoint must start the log")
                    from .decision_batch import restore_checkpoint
                    restored = restore_checkpoint(self.chain, self.genesis_cfg, self.policy, self.payout_of,
                                                  b["checkpoint"], b["signatures"])
                    for attr in ("cfg", "state", "height", "head", "blocks", "tcs", "measurements",
                                 "last_change_period", "frozen", "_checkpoint_payments"):
                        setattr(self, attr, getattr(restored, attr))
                elif kind == "block":
                    self.accept_block(b["block"], b["cert"])
                elif kind == "transition":
                    self.accept_transition(b)
                elif kind == "freeze":
                    self.freeze(b)
                else:
                    require(False, "unknown epoch log record")
        finally:
            self.db = db

    # blocks
    def block_hash(self, block: dict) -> str:
        return H([DOMAIN, "block", block])

    def accept_block(self, block: dict, cert: list) -> None:
        require(self.halt is None, "node halted")
        require(fields(block, "chain epoch height parent txs measurement"), "block fields")
        require(block["chain"] == self.chain and block["epoch"] == self.cfg.epoch, "block epoch")
        require(block["height"] == self.height + 1 and block["parent"] == self.head, "block parent")
        require(self.frozen is None, "epoch frozen for reconfiguration: no further blocks in this epoch")
        bh = self.block_hash(block)
        check_quorum(self.cfg, cert, finality_msg(self.chain, self.cfg, block["height"], bh), "finality")
        is_boundary = block["height"] % PERIOD == 0
        require((block["measurement"] is not None) == is_boundary, "measurement exactly at period boundaries")
        st = apply_block(self.state, self.cfg, self.chain, block, self.payout_of)
        if is_boundary:
            m = block["measurement"]
            require(m["period"] == block["height"] // PERIOD, "measurement period")
            self.measurements.append(C.measurement(m["period"], m["qualified"], m["candidates"]))
        self.state, self.height, self.head = st, block["height"], bh
        self.blocks.append({"block": block, "cert": cert})
        self._log("block", {"block": block, "cert": cert})

    def decision(self) -> dict:
        return C.decide(self.cfg.n, self.last_change_period, self.measurements, self.policy)

    def freeze(self, body: dict) -> None:
        """Record a proposal that an old-configuration quorum committed (commit sigs checked)."""
        require(fields(body, "proposal commit"), "freeze fields")
        p = body["proposal"]
        check_quorum(self.cfg, body["commit"], commit_msg(self.chain, self.cfg, proposal_digest(p)), "commit")
        require(p["height"] == self.height and p["block"] == self.head, "commit must bind the current head")
        if self.frozen is not None and proposal_digest(self.frozen["proposal"]) != proposal_digest(p):
            ev = conflicting(self.chain, self.cfg, {**self.frozen, "ready": []}, {**body, "ready": []})
            self.halt = ev
            raise SafetyHalt("conflicting reconfiguration commits", ev)
        self.frozen = body
        self._log("freeze", body)

    def accept_transition(self, tc: dict) -> None:
        require(self.halt is None, "node halted")
        body = tc["proposal"]
        if body["epoch"] < self.cfg.epoch:
            # an old epoch: must equal what we already have, otherwise it is a conflict
            old_tc = self.tcs[body["epoch"]]
            if proposal_digest(old_tc["proposal"]) != proposal_digest(body):
                ev = conflicting(self.chain, self._config_at(body["epoch"]), old_tc, tc)
                self.halt = ev
                raise SafetyHalt("conflicting transition for an earlier epoch", ev)
            return
        require(body["height"] == self.height and body["block"] == self.head, "transition must bind the current head")
        require(body["state_root"] == state_root(self.state) and body["reserve_root"] == reserve_root(self.state),
                "transition state commitment")
        dec = self.decision()
        require(dec["action"] in ("grow", "shrink") and dec["digest"] == body["decision"]["digest"],
                "decision differs from local recomputation")
        new = verify_transition(self.chain, self.cfg, tc)
        self.tcs.append(tc)
        self.cfg = new
        self.last_change_period = self.measurements[-1]["period"]
        self.frozen = None
        self._log("transition", tc)

    def _config_at(self, epoch: int) -> EpochConfig:
        cur = self.genesis_cfg
        for tc in self.tcs[:epoch]:
            cur = new_config_of(tc["proposal"])
        return cur

    # snapshots (heal integration)
    def snapshot(self) -> dict:
        snap = {"chain": self.chain, "height": self.height, "head": self.head, "state": self.state,
                "epoch_config": self.cfg.wire(), "tcs": self.tcs, "measurements": self.measurements,
                "last_change_period": self.last_change_period,
                "frozen": self.frozen, "last_cert": self.blocks[-1]["cert"] if self.blocks else None,
                "last_block": self.blocks[-1]["block"] if self.blocks else None}
        return snap

    @staticmethod
    def snapshot_root(snap: dict) -> str:
        return H([DOMAIN, "snapshot", {k: snap[k] for k in ("chain", "height", "head", "state", "epoch_config")}])

    @classmethod
    def restore(cls, snap: dict, genesis_cfg: EpochConfig, policy: C.Policy, payout_of, db_path=None) -> "Node":
        """Restore from an untrusted snapshot: the lineage is verified from genesis,
        the head block's finality certificate is verified under the configuration
        that signed it, and the state must match the committed roots."""
        n = cls(snap["chain"], genesis_cfg, policy, payout_of, None)
        cfg = verify_lineage(snap["chain"], genesis_cfg, snap["tcs"])
        require(cfg.wire() == snap["epoch_config"], "snapshot configuration differs from verified lineage")
        supply_check(snap["state"])
        if snap["last_block"] is not None:
            b = snap["last_block"]
            signer_cfg = cfg if b["epoch"] == cfg.epoch else n_config_at(genesis_cfg, snap["tcs"], b["epoch"])
            check_quorum(signer_cfg, snap["last_cert"],
                         finality_msg(snap["chain"], signer_cfg, b["height"], H([DOMAIN, "block", b])), "finality")
            require(H([DOMAIN, "block", b]) == snap["head"] and b["height"] == snap["height"], "snapshot head")
        if snap["tcs"]:
            last = snap["tcs"][-1]["proposal"]
            if last["height"] == snap["height"]:
                require(last["state_root"] == state_root(snap["state"]), "snapshot state vs transition root")
        n.cfg, n.tcs = cfg, list(snap["tcs"])
        n.state, n.height, n.head = snap["state"], snap["height"], snap["head"]
        n.measurements = list(snap["measurements"])
        n.last_change_period = snap["last_change_period"]
        if snap["frozen"] is not None:
            n.freeze(snap["frozen"])
        if snap["last_block"] is not None:
            n.blocks = [{"block": snap["last_block"], "cert": snap["last_cert"]}]
        if db_path:
            n.db = n._open_log(db_path)
        return n

    def transition_status(self, commit_signers=(), ready_signers=(), proposal=None) -> dict:
        """Why the network waits (or not)."""
        dec = self.decision()
        out = {"epoch": self.cfg.epoch, "n": self.cfg.n, "guardians": 7 * self.cfg.n, "decision": dec,
               "phase": "running", "halt": self.halt}
        if self.halt:
            out["phase"] = "safety-halt"
            return out
        if dec["action"] == "wait":
            out["phase"] = "waiting"
            out["reason"] = dec["reason"]
        elif dec["action"] in ("grow", "shrink") and self.height % PERIOD == 0:
            if self.frozen is None:
                out["phase"] = "await-commit"
                out["commit"] = quorum_status(self.cfg, commit_signers)
            else:
                out["phase"] = "await-ready"
                out["ready"] = quorum_status(new_config_of(self.frozen["proposal"]), ready_signers)
        return out


def n_config_at(genesis_cfg: EpochConfig, tcs: list, epoch: int) -> EpochConfig:
    cur = genesis_cfg
    for tc in tcs[:epoch]:
        cur = new_config_of(tc["proposal"])
    return cur
