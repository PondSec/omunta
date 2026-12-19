"""Verified combined ledger: registry chain + independent coin histories.

The ledger is the consensus *host*: it tells the engine which instances exist,
validates proposals, builds proposals when this node leads, and applies
certified decisions. Every decision applied here carries a COMMIT certificate
that the ledger verifies itself; nothing is accepted because a peer says so.

Persistence: decisions are stored in SQLite (WAL, synchronous=FULL) *before*
they are applied in memory, and on start the whole verified history is
replayed from disk, re-checking every certificate. A crash at any point
therefore never re-executes a claim or payout twice: claims are protected by
the registry claim nonce and coins by their one-shot ids.
"""
from __future__ import annotations

import math
import os
import sqlite3
import threading
import time

from .consensus.engine import Ctx
from .history import History
from . import storage as S
from .core import coins as C, evidence as ev, messages as M, pq
from .core.certs import ConfigView, check_qc, check_ready
from .core.codec import H, MAX_WIRE, Reject, decode, encode, fields, hexstr, integer, require
from .core.params import AQ7_BATCH_PROFILE, AQ7_LIVE_PROFILE
from .core.registry import REGISTRY, Registry, step_value

SCHEMA = """
CREATE TABLE IF NOT EXISTS pending_tx(id TEXT PRIMARY KEY, body BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS registry(step INTEGER PRIMARY KEY, record BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS coin_decisions(coin TEXT PRIMARY KEY, record BLOB NOT NULL, seq INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS evidence(id TEXT PRIMARY KEY, proof BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS conflicts(id TEXT PRIMARY KEY, detail BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS deliveries(slot INTEGER, op TEXT, receipt BLOB, PRIMARY KEY(slot,op));
CREATE TABLE IF NOT EXISTS genesis_service(seat TEXT PRIMARY KEY, sig TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS observed_votes(id INTEGER PRIMARY KEY, signer TEXT, obj TEXT,
    step INTEGER, phase TEXT, view INTEGER, vote BLOB, UNIQUE(signer,obj,step,phase,view));
CREATE TABLE IF NOT EXISTS registry_service(step INTEGER NOT NULL, seat TEXT NOT NULL,
    vote BLOB NOT NULL, PRIMARY KEY(step, seat));
CREATE TABLE IF NOT EXISTS ocgp_pending(kind TEXT NOT NULL, k TEXT NOT NULL, seat TEXT NOT NULL,
    record BLOB NOT NULL, PRIMARY KEY(kind, k, seat));
"""
MAX_MEMPOOL_TX = 4096
MAX_MEMPOOL_BYTES = 32 * 1024 * 1024
MAX_PENDING_CLAIMS = 256
MAX_PENDING_EVIDENCE = 128
WAL_LIMIT = 4 * 1024 * 1024


class SafetyHalt(Exception):
    """Two valid finality certificates disagree. The affected area stops."""


class Ledger:
    def __init__(self, genesis: dict, path: str | None = None, *, clock=time.time, seat_key: str | None = None,
                 snapshot: dict | None = None, trusted_configs=()):
        self.reg = Registry(genesis)
        self.genesis = genesis
        self.chain = self.reg.chain
        self.params = self.reg.params
        self.clock = clock
        self.mu = threading.RLock()
        self.engine = None              # set by the node
        self.seat_key = seat_key        # our guardian public key, if any
        self.records: list[dict] | History = []   # registry step records
        self.coins: dict[str, dict] = {}
        self.spent: dict[str, dict] = {}        # coin -> {"txid", "qc"}
        self.coin_history: list[str] = []      # peer-local, append only
        self.coin_prefixes = [H(["coin-history-v1", self.chain])]
        self.txs: dict[str, dict] = {}          # txid -> tx
        self.tx_of_coin: dict[str, set] = {}    # coin -> txids that reference it
        self.completed: dict[str, int] = {}     # txid -> fee
        self.failed: set[str] = set()
        self.claim_origin: dict[str, int] = {}
        self.unabsorbed: dict[str, dict] = {}   # txid -> completion proof for fees or archive
        self.halted: dict[str, str] = {}        # area -> reason
        self.events: list[dict] = []
        # mempools
        self.mem_tx: dict[str, dict] = {}
        self.recent_conflicts: dict[str, dict] = {}
        self.pending_sizes: dict[str, int] = {}
        self.mem_claims: dict[tuple, dict] = {}
        self.mem_evidence: dict[str, dict] = {}
        self.mem_change: dict[str, dict] = {}
        self.full_receipts: dict[tuple[int, str], dict] = {}
        self.delivery_batches: dict[int, dict] = {}
        self.genesis_accepts: dict[str, str] = {}
        self.probation: dict[int, dict] = {}   # step -> {op: sig}
        self._resize_successor = None
        self.ready_sigs: dict[str, dict] = {}  # body value -> {seat: sig}
        self.ocgp_transport_blocker = None
        self._completion_sizes: dict[str, int] = {}
        self._freeze_budget = None
        self._seal_budget = None
        self.sealed_pending = {}  # certified seal decisions awaiting Coin dependencies
        self.freeze_reports: dict[str, dict] = {}  # v0.23 OCGP: seat -> {"claims", "sig", "proofs"}
        self.endorsements: dict[tuple, dict] = {}  # (version, target, decision) -> {seat: entry}
        self.evidence_seen_at: dict[str, float] = {}
        self.outbox: list = []                 # messages for the node to gossip
        self.db = None
        self.history_from = 0          # v0.22: first stored registry step (0 = archive)
        self.timing = {"registry_writes": 0, "registry_write_seconds": 0.0, "registry_write_max": 0.0}
        # v0.25: bounded economic time series, rebuilt by the replay at startup
        # (node-local view, not consensus state)
        self.econ_history: list[dict] = []
        p = self.reg.params
        self.econ_sample = p.obligation_rounds if p.reserve_obligations else max(1, 3600 // p.round_seconds)
        if path:
            self._open(path, snapshot, set(trusted_configs))
        elif snapshot is not None:
            self.records = History(None)
            self._install_snapshot(snapshot, set(trusted_configs), persist=True)

    # ---------------------------------------------------------------- store
    def _install_snapshot(self, snap: dict, trusted: set, persist: bool) -> None:
        require(self.reg.fee_proofs is None, "seal references require full replay from genesis")
        from . import snapshot as SN
        parsed = SN.verify(snap, self.chain, self.reg.configs[0], trusted,
                           live_aq7=self.params.profile == AQ7_LIVE_PROFILE)
        SN.restore(self, snap, parsed)
        if persist:
            SN.apply_coins(self, snap)

    def _open(self, path: str, snapshot: dict | None = None, trusted: set = frozenset()) -> None:
        new = not os.path.exists(path)
        if new:
            os.close(os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600))
        self.db = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("PRAGMA trusted_schema=OFF")
        # v0.22: truncate the WAL after checkpoints instead of keeping its peak size.
        self.db.execute("PRAGMA journal_size_limit=%d" % WAL_LIMIT)
        self.db.executescript(SCHEMA)
        # v0.24: observations that are not consensus decisions (other guardians'
        # votes for fraud detection and service evidence) use a second
        # connection with synchronous=NORMAL. Measured: one fsync per received
        # vote dominated ledger CPU at 16+ guardians. A power loss can drop the
        # last few observations; it cannot corrupt or roll back a decision,
        # which stays on the synchronous=FULL connection.
        self.aux = sqlite3.connect(path, isolation_level=None, check_same_thread=False, timeout=5.0)
        self.aux.execute("PRAGMA synchronous=NORMAL")
        self.aux.execute("PRAGMA trusted_schema=OFF")
        self.records = History(self.db)
        row = self.db.execute("SELECT v FROM meta WHERE k='chain'").fetchone()
        if row is None:
            self.db.execute("INSERT INTO meta VALUES('chain', ?)", (self.chain,))
        else:
            require(row[0] == self.chain, "database belongs to another chain")
        self.db.execute("CREATE TABLE IF NOT EXISTS snapshot(id INTEGER PRIMARY KEY CHECK(id=1), data BLOB NOT NULL, "
                        "trusted BLOB NOT NULL)")
        stored = self.db.execute("SELECT data, trusted FROM snapshot").fetchone()
        live = self.params.profile == AQ7_LIVE_PROFILE
        if live:
            from . import snapshot as SN
        if snapshot is not None:
            require(stored is None and self.db.execute("SELECT COUNT(*) FROM registry").fetchone()[0] == 0,
                    "a snapshot can only start a new data directory")
            self._install_snapshot(snapshot, trusted, persist=True)
            # Coin decisions and evidence are persisted in their own tables by
            # apply_coins; the stored copy only re-installs the registry part on
            # reopen. Keeping them out keeps large snapshots within MAX_WIRE.
            stored_snap = dict(snapshot, coin_records=[], evidence=[])
            data = SN.live_bytes(stored_snap) if live else S.store(stored_snap)
            self.db.execute("INSERT INTO snapshot VALUES(1,?,?)", (data, S.store(sorted(trusted))))
            self.db.execute("INSERT INTO registry VALUES(?,?)", (snapshot["step"] - 1, S.store(snapshot["anchor"])))
        elif stored is not None:
            snap = SN.load_live(stored[0]) if live else S.load(stored[0])
            self._install_snapshot(snap, set(S.load(stored[1])), persist=False)
        sealed_decisions = []
        for (rec,) in self.db.execute("SELECT record FROM registry WHERE step >= ? ORDER BY step",
                                      (self.reg.step,)):
            effects = self._apply_registry(S.load(rec), persist=False)
            sealed_decisions.extend((effects.get("change") or {}).get("decided", []))
        # Sort identifiers so SQLite does not retain certificate blobs in its sorter.
        ordered_ids = self.db.execute("SELECT rowid FROM coin_decisions ORDER BY seq")
        records = self.db.cursor()
        pending = (S.load(records.execute("SELECT record FROM coin_decisions WHERE rowid=?", row).fetchone()[0])
                   for row in ordered_ids)
        progress = True
        while progress:
            progress, rest = False, []
            for r in pending:
                if r["coin"] in self.coins:
                    self._apply_coin(r, persist=False)
                    progress = True
                else:
                    rest.append(r)
            if not rest:
                break
            pending = rest
        require(not rest, "stored coin decision without known coin (corrupt database)")
        # Replay persisted Coin rows in their original order first. A crash
        # can leave the certified seal on disk without all of its Coin rows.
        self._apply_sealed_decisions(sealed_decisions)
        for (p,) in self.db.execute("SELECT proof FROM evidence"):
            try:
                self.add_evidence(S.load(p), persist=False)
            except Reject:
                pass
        for (cid, d) in self.db.execute("SELECT id, detail FROM conflicts"):
            self.halted[cid] = S.load(d)["reason"]
        if self.params.weighted_rewards:
            for slot, op, raw in list(self.db.execute("SELECT slot, op, receipt FROM deliveries")):
                try:
                    receipt = S.load(raw)
                    require(self.reg.verify_delivery(self.reg.s, slot, receipt) == op, "invalid saved receipt")
                    self.full_receipts[slot, op] = receipt
                except Reject:
                    self.db.execute("DELETE FROM deliveries WHERE slot=? AND op=?", (slot,op))
        if self.params.profile == AQ7_BATCH_PROFILE:
            self.db.execute("CREATE TABLE IF NOT EXISTS delivery_batches(slot INTEGER PRIMARY KEY, batch BLOB NOT NULL)")
            local = max(self.slot(self.clock()), self.reg.s["last_slot"] + 1)
            for slot, raw in list(self.db.execute("SELECT slot, batch FROM delivery_batches")):
                try:
                    require(local <= slot <= local + 1, "saved delivery batch slot")
                    batch = S.load(raw)
                    assignment = self.reg.full_assignment(self.reg.s, slot)
                    self.reg.verify_delivery_batch(self.reg.s, assignment, batch)
                    self.delivery_batches[slot] = batch
                except Reject:
                    self.db.execute("DELETE FROM delivery_batches WHERE slot=?", (slot,))
        if self.reg.step == 0:
            for seat, sig in self.db.execute("SELECT seat,sig FROM genesis_service"):
                self.add_genesis_accept(seat, sig, persist=False)
        self._load_ocgp_pending()
        self._restore_pending()

    def checkpoint(self) -> dict:
        """Passive WAL checkpoint. Never blocks writers, never removes history."""
        if self.db is None:
            return {}
        with self.mu:
            busy, log, done = self.db.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
        return {"busy": busy, "wal_frames": log, "checkpointed": done}

    def close(self):
        if getattr(self, "aux", None) is not None:
            self.aux.close()
            self.aux = None
        if self.db is not None:
            self.db.close()
            self.db = None

    # ------------------------------------------------------------- config
    def config(self, version: int | None = None) -> ConfigView:
        return self.reg.config(version)

    # --------------------------------------------------------- engine host
    def context(self, obj: str, step: int):
        with self.mu:
            if obj in self.halted or "registry" in self.halted and obj == REGISTRY:
                return None
            if obj == REGISTRY:
                if step != self.reg.step:
                    return None
                return Ctx(REGISTRY, step, self.reg.head, self.reg.config(), "registry")
            if step != C.COIN_STEP or obj not in self.coins or obj in self.spent:
                return None
            return Ctx(obj, C.COIN_STEP, C.coin_digest(self.coins[obj]), self.reg.config(), "coin")

    def is_future(self, obj: str, step: int) -> bool:
        if obj == REGISTRY:
            return step > self.reg.step
        return obj not in self.coins and obj not in self.spent

    def slot(self, t: float) -> int:
        return math.floor((t - self.genesis["start_unix"]) / self.params.round_seconds)

    def round_due(self, now: float) -> bool:
        s = self.reg.s
        return self.slot(now) > s["last_slot"] and self.slot(now) >= 0

    def wanted(self, now: float):
        with self.mu:
            out = []
            if "registry" not in self.halted and (self.round_due(now) or self._registry_items()):
                out.append((REGISTRY, self.reg.step))
            for tid, tx in list(self.mem_tx.items()):
                for c in tx["inputs"]:
                    if c["id"] in self.coins and c["id"] not in self.spent:
                        out.append((c["id"], C.COIN_STEP))
            if self.reg.ocgp is not None and self.reg.s["ocgp"]["freeze"] is None:
                for obj in self.reg.s["ocgp"]["carry"]:
                    if obj in self.coins and obj not in self.spent:
                        out.append((obj, C.COIN_STEP))
            return out

    def _registry_items(self) -> bool:
        return bool(self.mem_claims or self.mem_evidence or self.mem_change or self._fee_proofs()
                    or self.ocgp_change() is not None)

    # ------------------------------------------------------ OCGP (v0.23)
    def freeze_over_budget(self, version):
        """Lower bound only. Never truncate commitments to make a seal fit.

        Committed coins are append-only for a live ledger. Even a single
        report needs every current-version QC, before bodies and signatures.
        Cache the result across ticks; never cache the proofs themselves.
        """
        refs = getattr(self.reg, "fee_proofs", None)
        key = (version, len(self.spent), len(refs.by_coin) if refs else 0)
        if self._freeze_budget is None or self._freeze_budget[0] != key:
            total = 0
            for cid, record in self.spent.items():
                qc = record["qc"]
                if refs and refs.reference(cid, qc):
                    continue
                if qc["version"] == version:
                    total += len(encode(qc))
                    if total > MAX_WIRE:
                        break
            self._freeze_budget = (key, total > MAX_WIRE)
        return self._freeze_budget[1]

    def _seal_over_budget(self, version):
        """Local preflight only. Reserve space for reports, justification and QC.

        Even when one report fits, a seal repeats claims for every reporter.
        Allow an ongoing freeze to send any individually valid report.
        """
        refs = getattr(self.reg, "fee_proofs", None)
        if refs is None:
            return False
        cfg = self.reg.config()
        key = (version, len(self.spent), len(refs.by_coin), len(cfg.eligible))
        if self._seal_budget is None or self._seal_budget[0] != key:
            claims, proofs = self.freeze_claims([], version)
            try:
                size = len(encode(proofs)) + len(cfg.eligible) * (len(encode(claims)) + 8192)
            except Reject:
                size = MAX_WIRE
            self._seal_budget = key, size > MAX_WIRE * 2 // 3
        return self._seal_budget[1]

    def ocgp_change(self):
        """The next certified OCGP step this node would propose, if any."""
        if self.reg.ocgp is None:
            return None
        o = self.reg.s["ocgp"]
        plan, fz = o["plan"], o["freeze"]
        if plan is None:
            return self._objective_admission()
        if fz is None:
            # Local proposal policy only. Validation of certified records is unchanged.
            if self.freeze_over_budget(self.reg.s["version"]):
                self.ocgp_transport_blocker = "freeze deferred: committed proofs exceed message limit"
                return None
            if self._seal_over_budget(self.reg.s["version"]):
                self.ocgp_transport_blocker = "freeze deferred: projected seal exceeds proposal budget"
                return None
            self.ocgp_transport_blocker = None
            return {"kind": "freeze", "plan": plan["hash"]}
        if not fz["sealed"]:
            return self._seal_change(fz)
        return None  # handover goes through mem_change (needs READY)

    def _objective_admission(self):
        """v24-objective: propose the FIFO head of a region with free capacity."""
        reg = self.reg
        if not reg.params.objective_admission:
            return None
        o = reg.s["ocgp"]
        for region, _ in reg.geometry.regions:
            if o["admitted"].get(region, 0) >= reg.params.admissions_per_election:
                continue
            h = reg.ocgp.objective_next(reg.s, region)
            if h is not None:
                return {"kind": "admit", "app": h, "endorsements": []}
        return None

    def _seal_change(self, fz):
        cfg = self.reg.config()
        reports = {seat: r for seat, r in self.freeze_reports.items()
                   if r["step"] == fz["step"] and r["plan"] == fz["plan"] and seat in cfg.eligible}
        if not cfg.geometry.satisfied(reports):
            return None
        best = {}
        for seat in sorted(reports):
            for claim, proof in zip(reports[seat]["claims"], reports[seat]["proofs"]):
                obj, cstep, parent, version, view, phase, value = claim
                rank = (version, view, {"prepare": 0, "precommit": 1, "commit": 2}[phase])
                key = (obj, cstep, parent)
                if key not in best or rank > best[key][0]:
                    # A freeze report may predate a certified archive batch.
                    # Signatures bind the claim. Repack only the very same QC
                    # claim, leaving signed reports and unarchived locks intact.
                    refs = self.reg.fee_proofs
                    if refs is not None and phase == "commit" and fields(proof, "qc body"):
                        proof = refs.reference(obj, proof["qc"]) or proof
                    best[key] = (rank, proof)
        change = {"kind": "seal", "plan": fz["plan"],
                  "reports": [[seat, reports[seat]["claims"], reports[seat]["sig"]] for seat in sorted(reports)],
                  "proofs": [best[k][1] for k in sorted(best)]}
        try:
            if (self.reg.service is not None and self.reg.fee_proofs is not None
                    and "upgrade_until" not in self.reg.s["service_pool"]
                    and any("fee_proof" in p for p in change["proofs"])):
                change["service_upgrade"] = "grace-rejoin-v1"
            encode(change)
        except Reject:
            self.ocgp_transport_blocker = "seal exceeds canonical message limits"
            return None
        return change

    def freeze_claims(self, states: list, version: int):
        """Claims and proofs of this node for a freeze of ``version``: the
        highest prepare certificate of every open coin instance in the signer
        journal, and every coin decision certified under ``version``."""
        claims, proofs = [], []
        for obj, step, high, high_body in states:
            if high is None or high_body is None or obj in self.spent:
                continue
            claims.append([obj, step, high["parent"], high["version"], high["view"], high["phase"], high["value"]])
            proofs.append({"qc": high, "body": high_body["body"]})
        for cid, d in sorted(self.spent.items()):
            q = d["qc"]
            if q["version"] == version:
                claims.append([cid, q["step"], q["parent"], q["version"], q["view"], "commit", q["value"]])
                refs = self.reg.fee_proofs
                ref = refs.reference(cid, q) if refs else None
                proofs.append(ref or {"qc": q, "body": self.txs[d["txid"]]})
        order = sorted(range(len(claims)), key=lambda i: claims[i])
        return [claims[i] for i in order], [proofs[i] for i in order]

    def check_endorsement_target(self, target, credential, decision, epoch):
        require(self.reg.ocgp is not None, "not a cooperative network")
        o = self.reg.s["ocgp"]
        require(integer(epoch) and epoch == o["election"], "endorsement epoch")
        if decision == "revoke":
            from .ocgp import messages as OM
            require(credential in o["members"] and target == H([OM.D_ENDORSEMENT, "revoke", credential, epoch]),
                    "invalid revocation target")
        else:
            application = o["apps"].get(target)
            require(application and application["cred"] == credential, "unknown application or credential")

    def add_endorsement(self, e: dict) -> bool:
        """Collect a signed admission decision of a current guardian seat; a
        dual-floor quorum of identical decisions becomes a pending change."""
        from .ocgp import messages as OM
        with self.mu:
            require(self.reg.ocgp is not None, "not a cooperative network")
            require(fields(e, "target cred decision reason expires seat sig version epoch"), "endorsement fields")
            cfg = self.reg.config()
            s = self.reg.s
            require(e["version"] == cfg.version and e["seat"] in cfg.eligible, "endorser")
            require(e["decision"] in OM.DECISIONS and e["reason"] in OM.REASONS, "decision")
            self.check_endorsement_target(e["target"], e["cred"], e["decision"], e["epoch"])
            require(integer(e["expires"], s["rounds"], s["rounds"] + self.params.endorsement_ttl), "expiry")
            m = OM.endorsement(self.chain, cfg.version, cfg.digest, e["target"], e["cred"], e["decision"],
                               e["reason"], e["expires"])
            require(pq.verify(cfg.key_of[e["seat"]], m, e["sig"]), "endorsement signature")
            key = (cfg.version, e["target"], e["decision"])
            bucket = self.endorsements.setdefault(key, {})
            for seat in list(bucket):
                if bucket[seat][2] < s["rounds"]:
                    del bucket[seat]
            if e["seat"] in bucket:
                return False
            bucket[e["seat"]] = [e["seat"], e["reason"], e["expires"], e["sig"]]
            if len(self.endorsements) > 256:
                self.endorsements.pop(next(iter(self.endorsements)))
            if cfg.geometry.satisfied(bucket):
                items = [bucket[x] for x in sorted(bucket)]
                if e["decision"] == "revoke":
                    ch = {"kind": "revoke", "cred": e["cred"], "epoch": e["epoch"], "endorsements": items}
                else:
                    ch = {"kind": "admit" if e["decision"] == "accept" else "decline", "app": e["target"],
                          "endorsements": items}
                try:
                    self.submit_change(ch)
                except Reject:
                    pass
            return True

    def add_freeze_report(self, seat: str, claims: list, sig: str, proofs: list, persist: bool = True) -> bool:
        from .ocgp import messages as OM
        with self.mu:
            require(self.reg.ocgp is not None, "not a cooperative network")
            fz = self.reg.s["ocgp"]["freeze"]
            require(fz is not None and not fz["sealed"], "no open freeze")
            cfg = self.reg.config()
            require(seat in cfg.eligible and type(claims) is list and type(proofs) is list
                    and len(claims) == len(proofs) <= 4096, "freeze report shape")
            m = OM.freeze_report(self.chain, cfg.version, cfg.digest, fz["step"], fz["plan"], claims)
            require(pq.verify(cfg.key_of[seat], m, sig), "freeze report signature")
            if seat in self.freeze_reports and self.freeze_reports[seat]["step"] == fz["step"]:
                return False
            for claim, proof in zip(claims, proofs):
                # The exact claim was already checked by verify_completion.
                # Avoid redoing every signature for every reporter. The seal
                # itself always expands and rechecks the full proof.
                if self.reg.fee_proofs is not None and fields(proof, "fee_proof"):
                    self.reg.fee_proofs.resolve(claim, proof)
                else:
                    self.reg.ocgp.verify_coin_proof(claim, proof)
            self.freeze_reports[seat] = {"claims": claims, "sig": sig, "proofs": proofs, "step": fz["step"],
                                         "plan": fz["plan"]}
            if persist:
                self._persist_pending("freeze", "%d:%s" % (fz["step"], fz["plan"]), seat,
                                      {"claims": claims, "sig": sig, "proofs": proofs})
            return True

    def _fee_proofs(self) -> list:
        # Keep whole transactions. Leave room for the registry envelope,
        # NEW-VIEW justification, service data and commit certificate.
        batch = []
        remaining = MAX_WIRE * 2 // 3
        for tid, proof in sorted(self.unabsorbed.items()):
            if tid in self.reg.absorbed:
                continue
            # A completion is immutable until absorbed. Do not serialize
            # every pending certificate again on every consensus timer tick.
            if tid not in self._completion_sizes:
                try:
                    self._completion_sizes[tid] = len(encode(proof)) + 1
                except Reject:
                    self._completion_sizes[tid] = MAX_WIRE + 1
            size = self._completion_sizes[tid]
            if size > remaining:
                continue
            batch.append(proof)
            remaining -= size
            if len(batch) == 64:
                break
        return batch

    def validate(self, obj: str, step: int, body, ready, now: float, fresh: bool = True) -> str:
        with self.mu:
            if obj == REGISTRY:
                require(step == self.reg.step, "registry step")
                value = step_value(body)
                self.reg.preview(body, ready, value=value)
                if body["round"] is not None and fresh:
                    self._check_time(body["round"], now)
                # A resize fixes three consecutive change-only steps. Evidence
                # remains queued and the normal deadline resumes immediately.
                if fresh and not self.reg.resize_phase():
                    self._check_no_censorship(body, now)
                return value
            require(ready is None and obj in self.coins and obj not in self.spent, "coin instance")
            tid = C.check_tx(body, self.chain)
            require(self.coins[obj] in body["inputs"], "transaction does not spend this coin")
            if self.reg.ocgp is not None:
                o = self.reg.s["ocgp"]
                if o["freeze"] is not None and fresh:
                    raise Reject("coin consensus frozen for an OCGP handover")
                carried = o["carry"].get(obj)
                if carried is not None:
                    require(carried["value"] == tid, "proposal ignores the carried constraint of a handover")
            return tid

    def _check_no_censorship(self, body: dict, now: float) -> None:
        """Honest voters refuse fresh proposals that omit a valid fraud proof
        they have known for longer than one round (proof censorship, v0.18)."""
        included = set()
        for p in body["evidence"]:
            try:
                included.add(self.reg.check_evidence(self.reg.s, p)[0])
            except Reject:
                pass
        grace = self.params.round_seconds + self.params.max_clock_skew
        for eid, p in self.mem_evidence.items():
            if now - self.evidence_seen_at.get(eid, now) < grace:
                continue
            try:
                op, _ = self.reg.check_evidence(self.reg.s, p)
            except Reject:
                continue
            require(op in included or len(body["evidence"]) >= 8, "proposal censors a known fraud proof")

    def _check_time(self, rnd: dict, now: float) -> None:
        """Voter-local conservative time checks (D7). Not part of history validity."""
        skew = self.params.max_clock_skew
        lo, hi = self.slot(now - skew), self.slot(now + skew)
        require(rnd["slot"] <= hi, "emission round is premature by local clock")
        require(lo <= rnd["issued_at"] <= hi, "issued_at disagrees with local clock beyond skew")

    def proposal(self, obj: str, step: int, now: float):
        with self.mu:
            if obj != REGISTRY:
                if self.reg.ocgp is not None:
                    carried = self.reg.s["ocgp"]["carry"].get(obj)
                    if carried is not None:
                        return carried["body"], None
                for tx in self.mem_tx.values():
                    if any(c["id"] == obj for c in tx["inputs"]):
                        return tx, None
                return None
            return self.build_registry_body(now)

    def build_registry_body(self, now: float):
        s = self.reg.s
        base = {"chain": self.chain, "step": s["step"], "parent": s["head"], "version": s["version"],
                "round": None, "evidence": [], "fees": [], "claims": [], "change": None}
        phase = self.reg.resize_phase()
        if phase:
            if phase != "handover":
                change = self.ocgp_change()
                return (dict(base, change=change), None) if change else None
            if not self._handover_dependencies_known():
                return None
            body, cfg = self._resize_body()
            sigs = self.ready_sigs.get(step_value(body), {})
            seats = cfg.eligible.intersection(sigs)
            if not cfg.geometry.satisfied(seats):
                return None
            return body, [[seat, sigs[seat]] for seat in sorted(seats)]
        # A membership change that needs readiness is proposed alone, with a
        # canonical body every successor member can compute and sign.
        for key, ch in sorted(self.mem_change.items()):
            body = dict(base, change=ch)
            try:
                cfg = self.reg.successor(body)
                needs = self.reg.preview(body, None, skip_ready=True)[1]["needs_ready"]
            except Reject:
                self.mem_change.pop(key, None)
                continue
            if needs:
                sigs = self.ready_sigs.get(step_value(body), {})
                chosen = [[st, sigs[st]] for st in sorted(sigs) if st in cfg.eligible]
                if cfg.geometry.satisfied({x[0] for x in chosen}):
                    return body, chosen
                continue
            base["change"] = ch
            break
        if base["change"] is None:
            auto = self.ocgp_change()
            if auto is not None:
                base["change"] = auto
        if self.round_due(now):
            local = self.slot(now)
            slot = local if self.params.v20 else max(s["last_slot"] + 1, local - self.params.catchup_window)
            base["round"] = {"slot": slot, "issued_at": local, "service": self.service_entries(),
                             "probation": sorted([op, sig] for op, sig in self.probation.get(s["step"] - 1, {}).items()
                                                 if op in s["ops"] and s["ops"][op]["status"] == "candidate")}
            if self.params.weighted_rewards:
                receipts = []
                for (assigned_slot, _), receipt in sorted(self.full_receipts.items()):
                    if assigned_slot == slot:
                        self.reg.verify_delivery(s, slot, receipt)
                        receipts.append(receipt)
                batch = self.delivery_batches.get(slot)
                if batch and {r["op"] for r in receipts} <= {r["op"] for r in batch["receipts"]}:
                    base["round"]["full_service"] = batch
                else:
                    base["round"]["full_service"] = receipts
        base["evidence"] = self._evidence_for_step()
        # Do not combine two individually large payloads in one envelope.
        # If a seal is ready it can stand alone. Propose fees on a later
        # step, where their normal checks and accounting still apply.
        if (base["change"] or {}).get("kind") != "seal":
            base["fees"] = self._fee_proofs()
        base["claims"] = self._claims_for_step()
        try:
            self.reg.preview(base, None)
        except Reject:
            # fall back to the safest non-empty subset
            for k in ("change", "claims", "fees", "evidence"):
                base[k] = None if k == "change" else []
                try:
                    self.reg.preview(base, None)
                    break
                except Reject:
                    continue
            else:
                return None
        return base, None

    def service_entries(self) -> list:
        s = self.reg.s
        if s["last"] is None:
            cfg = self.reg.config()
            return [[seat, 0, self.genesis_accepts[seat]] for seat in sorted(self.genesis_accepts) if seat in cfg.eligible]
        last = s["last"]
        qc = self.records[last["step"]]["qc"]
        votes = {seat: [qc["view"], sig] for seat, sig in qc["sigs"]}
        if self.db is not None:
            saved = self.db.execute("SELECT vote FROM registry_service WHERE step=?", (last["step"],))
            for (record,) in saved:
                v = S.load(record)
                if self._service_vote_matches(v, last):
                    cfg = self.reg.config(v["version"])
                    if v["seat"] in cfg.eligible and pq.verify(cfg.key_of[v["seat"]], ev.message(v), v["sig"]):
                        votes.setdefault(v["seat"], [v["view"], v["sig"]])
        elif self.engine is not None:
            seen = self.engine.commit_votes.get((REGISTRY, last["step"]), {})
            for seat, (view, sig, value) in seen.items():
                if value == last["value"]:
                    votes.setdefault(seat, [view, sig])
        return [[seat, *v] for seat, v in sorted(votes.items())]

    @staticmethod
    def _service_vote_matches(v, last):
        return (v["obj"] == REGISTRY and v["phase"] == "commit" and
                all(v[key] == last[key] for key in ("step", "value", "parent", "version", "config")))

    def prior_vote(self, key, v):
        """Keep the first authenticated statement in each conflict class across restarts."""
        if self.db is None or not self.params.v20:
            return None
        if v["obj"] == REGISTRY:
            step = v["step"]
            if step > self.reg.step:
                return None
            expected = self.reg.vote_contexts[step] if step < self.reg.step else (self.reg.s["version"], self.reg.head)
            if (v["version"], v["parent"]) != expected:
                return None
        elif v["step"] != C.COIN_STEP:
            return None
        view = -1 if v["phase"] == "commit" else v["view"]
        identity = (pq.key_id(key), v["obj"], v["step"], v["phase"], view)
        with self.mu:
            row = self.aux.execute("SELECT vote FROM observed_votes WHERE signer=? AND obj=? AND step=? "
                                  "AND phase=? AND view=?", identity).fetchone()
            if row:
                old = S.load(row[0])
                return {k: old[k] for k in ev.VOTE_FIELDS.split()}, old["sig"]
            cur = self.aux.execute("INSERT INTO observed_votes(signer,obj,step,phase,view,vote) VALUES(?,?,?,?,?,?)",
                                  (*identity, S.store(v)))
            if cur.lastrowid % 64 == 0:
                self.aux.execute("DELETE FROM observed_votes WHERE id<=?", (cur.lastrowid - 8192,))
        return None

    def record_service_vote(self, v):
        """Retain a verified original vote for the current or last decision."""
        if self.db is None or v["obj"] != REGISTRY or v["phase"] != "commit":
            return
        last = self.reg.s["last"]
        if v["step"] == self.reg.step:
            cfg = self.reg.config()
            if (v["parent"], v["version"], v["config"]) != (self.reg.head, cfg.version, cfg.digest):
                return
        elif last is None or not self._service_vote_matches(v, last):
            return
        self.aux.execute("INSERT OR IGNORE INTO registry_service VALUES(?,?,?)",
                        (v["step"], v["seat"], S.store(v)))

    def _evidence_for_step(self) -> list:
        out, ops = [], set()
        for eid, p in sorted(self.mem_evidence.items()):
            try:
                op, _ = self.reg.check_evidence(self.reg.s, p)
            except Reject:
                continue
            if op not in ops:
                ops.add(op)
                out.append(p)
        return out[:8]

    def _claims_for_step(self) -> list:
        out = []
        for (op, nonce), c in sorted(self.mem_claims.items()):
            o = self.reg.s["ops"].get(op)
            if o and nonce == o["claim_nonce"] and all(x[0] != op for x in out):
                out.append((op, c))
        return [c for _, c in out][:32]

    def evidence(self, proof: dict) -> None:
        try:
            self.add_evidence(proof)
        except Reject:
            pass

    # --------------------------------------------------------- decisions
    def decided(self, obj: str, step: int, body, ready, qc) -> None:
        with self.mu:
            if obj == REGISTRY:
                self._apply_registry({"body": body, "ready": ready, "qc": qc})
            else:
                self._apply_coin({"coin": obj, "tx": body, "qc": qc})

    def _check_registry_record(self, rec: dict):
        require(fields(rec, "body ready qc"), "registry record")
        b = rec["body"]
        value = step_value(b)
        check_qc(rec["qc"], self.reg.config(), chain=self.chain, obj=REGISTRY, step=self.reg.step,
                 parent=self.reg.head, phase="commit", value=value)
        return value

    def _apply_registry(self, rec: dict, persist: bool = True) -> dict:
        with self.mu:
            b = rec["body"]
            if type(b) is dict and b.get("step", -1) < self.reg.step:
                return self._compare_historical(rec)
            raw = encode(rec)  # fail before applying an unpersistable certificate
            value = self._check_registry_record(rec)
            def store():
                t0 = time.perf_counter()
                self._store_registry(b, raw)
                dt = time.perf_counter() - t0
                self.timing["registry_writes"] += 1
                self.timing["registry_write_seconds"] += dt
                self.timing["registry_write_max"] = max(self.timing["registry_write_max"], dt)

            eff = self.reg.apply(b, value, rec["ready"], persist=store if persist and self.db is not None else None)
            if isinstance(self.records, History):
                self.records.append_verified(raw)
            else:
                self.records.append(rec)
            for coin in eff["coins"]:
                self.coins[coin["id"]] = coin
                self.claim_origin[coin["id"]] = b["step"]
            for a in eff["absorbed"]:
                self.unabsorbed.pop(a["txid"], None)
                self._completion_sizes.pop(a["txid"], None)
            for c in b["claims"]:
                self.mem_claims.pop((c["op"], c["nonce"]), None)
            for p in b["evidence"]:
                try:
                    self.mem_evidence.pop(ev.verify(p, self.chain)["id"], None)
                except Reject:
                    pass
            if b["change"] is not None:
                self.mem_change = {k: v for k, v in self.mem_change.items() if v != b["change"]}
            if self.reg.ocgp is not None:
                self._after_ocgp(eff, persist=persist)
                if persist:
                    self._drain_sealed_decisions()
            self.full_receipts.clear()  # every receipt commits to the preceding registry head
            self.delivery_batches.clear()
            self.probation = {k: v for k, v in self.probation.items() if k >= b["step"]}
            self.events.append({"type": "registry", "step": b["step"], "effects": eff})
            del self.events[:-512]
            if eff["round"] is not None and (self.reg.s["rounds"] % self.econ_sample == 0
                                             or self.reg.s["rounds"] == 1):
                self._econ_sample()
            return eff

    def _econ_sample(self) -> None:
        """One bounded time-series point (O(operators), every sample interval)."""
        s = self.reg.s
        ops = s["ops"].values()
        row = {"step": s["step"], "rounds": s["rounds"], "slot": s["last_slot"], "issued": s["issued"],
               "unissued": s["unissued"], "locked": sum(o["locked"] for o in ops),
               "available": sum(o["available"] for o in ops), "claimed": s["claimed"], "pool": s["pool"],
               "confiscated": sum(o["penalty"] for o in ops), "recycled": sum(o["recycled"] for o in ops),
               "bound": None, "active": sum(o["status"] == "active" for o in ops)}
        if self.reg.reserve is not None:
            row["bound"] = sum(s["reserve"]["bound"].values())
        self.econ_history.append(row)
        del self.econ_history[:-512]

    def _apply_sealed_decisions(self, decisions):
        for record in decisions:
            cid, txid = record["coin"], record["qc"]["value"]
            self.sealed_pending.setdefault((cid, txid), record)
        self._drain_sealed_decisions()

    # v0.24 recovery: freeze reports and READY signatures are not consensus
    # decisions, but a handover cannot finish without a quorum of them. They
    # are kept on disk (aux connection) until the handover, so that a restart
    # in any handover phase does not lose what this node already verified,
    # and peers can fetch them later with ``get_ocgp``.
    def _persist_pending(self, kind: str, k: str, seat: str, record) -> None:
        if getattr(self, "aux", None) is None:
            return
        self.aux.execute("INSERT OR IGNORE INTO ocgp_pending VALUES(?,?,?,?)", (kind, k, seat, S.store(record)))

    def _clear_pending(self, kind: str | None = None) -> None:
        if getattr(self, "aux", None) is None:
            return
        if kind is None:
            self.aux.execute("DELETE FROM ocgp_pending")
        else:
            self.aux.execute("DELETE FROM ocgp_pending WHERE kind=?", (kind,))

    def _load_ocgp_pending(self) -> None:
        if self.reg.ocgp is None:
            return
        rows = list(self.aux.execute("SELECT kind, k, seat, record FROM ocgp_pending"))
        fz = self.reg.s["ocgp"]["freeze"]
        stale = False
        for kind, k, seat, raw in rows:
            r = S.load(raw)
            if kind == "freeze":
                if fz is None or fz["sealed"] or k != "%d:%s" % (fz["step"], fz["plan"]):
                    stale = True
                    continue
                try:
                    self.add_freeze_report(seat, r["claims"], r["sig"], r["proofs"], persist=False)
                except Reject:
                    stale = True
            elif kind == "ready":
                # verified again when a body is proposed (preview checks READY)
                self.ready_sigs.setdefault(k, {})[seat] = r["sig"]
        if stale and fz is None:
            self._clear_pending("freeze")

    def missing_ocgp(self, have_reports: list, have_ready: dict) -> list:
        """Messages a peer lacks for the open freeze or pending READY bodies."""
        out = []
        fz = self.reg.s["ocgp"]["freeze"] if self.reg.ocgp is not None else None
        if fz is not None and not fz["sealed"]:
            for seat in sorted(self.freeze_reports):
                r = self.freeze_reports[seat]
                if seat not in have_reports and r["step"] == fz["step"] and r["plan"] == fz["plan"]:
                    out.append({"t": "freeze_report", "seat": seat, "claims": r["claims"], "sig": r["sig"],
                                "proofs": r["proofs"]})
        values = {step_value(body): cfg for body, cfg in self.pending_ready_bodies()}
        for v, cfg in values.items():
            for seat, sig in sorted(self.ready_sigs.get(v, {}).items()):
                if seat not in have_ready.get(v, ()):
                    out.append({"t": "ready", "value": v, "seat": seat, "sig": sig, "version": cfg.version})
        return out

    def ocgp_wanted(self) -> dict | None:
        """What this node still collects for a handover (None if nothing)."""
        if self.reg.ocgp is None:
            return None
        fz = self.reg.s["ocgp"]["freeze"]
        reports = None
        if fz is not None and not fz["sealed"]:
            reports = sorted(s for s, r in self.freeze_reports.items() if r["step"] == fz["step"])
        ready = {step_value(body): sorted(self.ready_sigs.get(step_value(body), {}))
                 for body, _ in self.pending_ready_bodies()}
        if reports is None and not ready:
            return None
        return {"reports": reports or [], "ready": ready}

    def _drain_sealed_decisions(self):
        while self.sealed_pending:
            ready = [key for key in self.sealed_pending if key[0] in self.coins]
            if not ready:
                return
            for key in ready:
                record = self.sealed_pending[key]
                self._apply_coin(record, drain_seals=False)
                del self.sealed_pending[key]

    def _handover_dependencies_known(self):
        return not self.sealed_pending and all(
            cid in self.coins for cid in self.reg.s["ocgp"]["carry"]
        )

    def _after_ocgp(self, eff: dict, *, persist: bool) -> None:
        ch = eff.get("change") or {}
        o = self.reg.s["ocgp"]
        # Different endorsement subsets can certify the same application.
        # Removing only the winning bytes leaves other variants triggering
        # empty registry views until each node happens to lead. A decided
        # or expired application cannot be voted on again.
        if self.mem_change:
            self.mem_change = {
                k: v for k, v in self.mem_change.items()
                if v["kind"] not in ("admit", "decline") or v["app"] in o["apps"]
            }
        if ch.get("kind") == "seal":
            if persist:
                self._apply_sealed_decisions(ch.get("decided", []))
            fz = o["freeze"]
            if fz is not None and fz["sealed"]:
                h = {"kind": "handover", "plan": fz["plan"]}
                self.mem_change[H(h)] = h
        if ch.get("kind") == "handover":
            self.ocgp_transport_blocker = None
            self._resize_successor = None
            self.freeze_reports.clear()
            if persist:
                self._clear_pending()
            self.mem_change = {k: v for k, v in self.mem_change.items() if v.get("kind") != "handover"}

    def _store_registry(self, b: dict, raw: bytes) -> None:
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute("INSERT INTO registry VALUES(?,?)", (b["step"], S.pack(raw)))
            if self.params.weighted_rewards:
                self.db.execute("DELETE FROM deliveries")
            if self.params.profile == AQ7_BATCH_PROFILE:
                self.db.execute("DELETE FROM delivery_batches")
            self.db.execute("DELETE FROM registry_service WHERE step < ?", (b["step"],))
            if b["step"] == 0:
                self.db.execute("DELETE FROM genesis_service")

    def _compare_historical(self, rec: dict) -> dict:
        """A certificate for an already decided step: same value or HALT."""
        b = rec["body"]
        k = b["step"]
        if k < self.history_from:
            # Snapshot mode: no local record to compare. Never treat as agreement.
            self.events.append({"type": "unverifiable-historical-certificate", "step": k})
            return {}
        mine = self.records[k]
        if step_value(mine["body"]) == step_value(b):
            return {}
        # verify the competing record against the historical configuration
        version = mine["body"]["version"]
        try:
            check_qc(rec["qc"], self.reg.config(version), chain=self.chain, obj=REGISTRY, step=k,
                     parent=mine["body"]["parent"], phase="commit", value=step_value(b))
        except Reject:
            return {}
        self._halt("registry", f"conflicting finality certificates for registry step {k}", rec)
        raise SafetyHalt("registry")

    def _halt(self, area: str, reason: str, detail) -> None:
        self.halted[area] = reason
        if self.db is not None:
            self.db.execute("INSERT OR REPLACE INTO conflicts VALUES(?,?)",
                            (area, S.store({"reason": reason, "detail": detail})))
        self.events.append({"type": "SAFETY_HALT", "area": area, "reason": reason})

    def _apply_coin(self, rec: dict, persist: bool = True, *, drain_seals=True) -> None:
        with self.mu:
            require(fields(rec, "coin tx qc"), "coin record")
            cid = rec["coin"]
            require(cid in self.coins, "unknown coin")
            coin = self.coins[cid]
            tid = C.check_tx(rec["tx"], self.chain)
            require(coin in rec["tx"]["inputs"], "transaction does not spend coin")
            C.check_commit(rec["qc"], self.reg.config, self.chain, coin, tid)
            if cid in self.spent:
                if self.spent[cid]["txid"] != tid:
                    self._halt(cid, "conflicting finality certificates for coin", rec)
                    raise SafetyHalt(cid)
                return
            if self.params.profile == AQ7_LIVE_PROFILE:
                if cid in self.halted:
                    raise SafetyHalt(cid)
                constraint = self.reg.s["ocgp"]["carry"].get(cid)
                if constraint and constraint["value"] != tid:
                    self._halt(cid, "finality certificate conflicts with sealed AQ7 carry", rec)
                    raise SafetyHalt(cid)
            if persist and self.db is not None:
                seq = self.db.execute("SELECT COALESCE(MAX(seq),0)+1 FROM coin_decisions").fetchone()[0]
                self.db.execute("INSERT INTO coin_decisions VALUES(?,?,?)", (cid, S.store(rec), seq))
            self.spent[cid] = {"txid": tid, "qc": rec["qc"]}
            self.coin_history.append(cid)
            self.coin_prefixes.append(H([self.coin_prefixes[-1], H(rec)]))
            self.txs[tid] = rec["tx"]
            for c in rec["tx"]["inputs"]:
                self.tx_of_coin.setdefault(c["id"], set()).add(tid)
            self._settle(tid)
            for other in list(self.tx_of_coin.get(cid, ())):
                if other != tid:
                    self._settle(other)
            # Conflicting submissions with no certified inputs have no
            # entry in tx_of_coin yet. Do not retain them indefinitely.
            for other, pending in list(self.mem_tx.items()):
                if other != tid and any(c["id"] == cid for c in pending["inputs"]):
                    # Keep a bounded, volatile lookup for the losing tx. It
                    # must not remain pending or re-enter the work queue.
                    self.recent_conflicts[other] = pending
                    while len(self.recent_conflicts) > 16:
                        del self.recent_conflicts[next(iter(self.recent_conflicts))]
                    self._forget_pending(other)
            self.events.append({"type": "coin", "coin": cid, "txid": tid})
            del self.events[:-512]
            if drain_seals and persist:
                self._drain_sealed_decisions()

    def coin_record(self, index: int) -> dict:
        cid = self.coin_history[index]
        decision = self.spent[cid]
        return {"coin": cid, "tx": self.txs[decision["txid"]], "qc": decision["qc"]}

    def _settle(self, tid: str) -> None:
        """Apply the multi-input completion / refund rule (D3)."""
        tx = self.txs.get(tid)
        if tx is None or tid in self.completed:
            return
        states = [self.spent.get(c["id"], {}).get("txid") for c in tx["inputs"]]
        if all(s == tid for s in states):
            self.completed[tid] = tx["fee"]
            for coin in C.output_coins(tx):
                self.coins.setdefault(coin["id"], coin)
            # Zero-fee completions already pass verify_completion. In the
            # genesis-pinned archive profile, propose them through the same
            # registry lane so unchanged verifiers can rebuild references.
            if tid not in self.reg.absorbed and (tx["fee"] > 0 or self.reg.fee_proofs is not None):
                certs = [self.spent[c["id"]]["qc"] for c in tx["inputs"]]
                if tx["fee"] > 0 or any(q["version"] == self.reg.s["version"] for q in certs):
                    self.unabsorbed[tid] = {"tx": tx, "certs": certs}
            self._forget_pending(tid)
        elif any(s is not None and s != tid for s in states):
            self.failed.add(tid)
            self._forget_pending(tid)
            for c, s in zip(tx["inputs"], states):
                if s == tid:
                    r = C.refund_coin(tid, c)
                    self.coins.setdefault(r["id"], r)

    # ----------------------------------------------------------- mempools
    def _forget_pending(self, tid):
        if self.mem_tx.pop(tid, None) is not None:
            self.pending_sizes.pop(tid, None)
            if self.db is not None:
                self.db.execute("DELETE FROM pending_tx WHERE id=?", (tid,))

    def _restore_pending(self):
        # Replay certificates first. A crash may leave an already settled
        # row here. This cache is never a source of balances or finality.
        rows = self.db.execute("SELECT id,body FROM pending_tx ORDER BY rowid")
        stale = []
        for tid, raw in rows:
            try:
                tx = decode(raw)
                require(C.check_tx(tx, self.chain) == tid, "pending id")
                self._enqueue(tid, tx, persist=False)
            except Reject:
                stale.append((tid,))
        self.db.executemany("DELETE FROM pending_tx WHERE id=?", stale)

    def _enqueue(self, tid, tx, *, persist):
        require(tid not in self.completed, "transaction is already final (replay)")
        require(tid not in self.failed, "transaction failed and its inputs were refunded (replay)")
        if tid in self.mem_tx:
            return tid
        for c in tx["inputs"]:
            require(self.coins.get(c["id"]) == c, "unknown input coin")
            spent = self.spent.get(c["id"])
            require(spent is None or spent["txid"] == tid, "input already spent (double spend)")
        require(len(self.mem_tx) < MAX_MEMPOOL_TX, "mempool full")
        raw = encode(tx)
        require(len(raw) + sum(self.pending_sizes.values()) <= MAX_MEMPOOL_BYTES, "mempool byte limit")
        if persist and self.db is not None:
            self.db.execute("INSERT INTO pending_tx VALUES(?,?)", (tid, raw))
        self.mem_tx[tid] = tx
        self.pending_sizes[tid] = len(raw)
        return tid

    def submit_tx(self, tx: dict) -> str:
        with self.mu:
            return self._enqueue(C.check_tx(tx, self.chain), tx, persist=True)

    def submit_claim(self, c: dict) -> None:
        with self.mu:
            require(fields(c, "op nonce outputs sig") and c["op"] in self.reg.s["ops"], "claim")
            o = self.reg.s["ops"][c["op"]]
            require(c["nonce"] >= o["claim_nonce"], "stale claim nonce")
            require(pq.verify(o["payout"], M.claim(self.chain, c["op"], c["nonce"], c["outputs"]), c["sig"]),
                    "claim signature")
            require(len(self.mem_claims) < MAX_PENDING_CLAIMS, "claim pool full")
            self.mem_claims[(c["op"], c["nonce"])] = c

    def submit_delivery(self, envelope, now):
        grouped = self.params.profile == AQ7_BATCH_PROFILE and fields(envelope, "slot batch")
        require((grouped or fields(envelope, "slot receipt")) and integer(envelope["slot"]), "delivery fields")
        slot = envelope["slot"]
        with self.mu:
            local = max(self.slot(now), self.reg.s["last_slot"] + 1)
            require(local <= slot <= local + 1, "delivery slot outside the local intake window")
            if grouped:
                return self._submit_delivery_batch(slot, local, envelope["batch"])
            receipt = envelope["receipt"]
            # Only a previously verified and parent-bound entry may suppress work.
            if type(receipt) is dict and hexstr(receipt.get("op"), 32):
                if self.full_receipts.get((slot, receipt["op"])) == receipt:
                    return False
            op = self.reg.verify_delivery(self.reg.s, slot, receipt)
            self.full_receipts = {k: v for k, v in self.full_receipts.items() if k[0] >= local}
            if (slot, op) in self.full_receipts:
                return False
            if self.db is not None:
                self.db.execute("DELETE FROM deliveries WHERE slot < ?", (local,))
                self.db.execute("INSERT OR REPLACE INTO deliveries VALUES(?,?,?)",
                                (slot, op, S.store(envelope["receipt"])))
            self.full_receipts[slot, op] = envelope["receipt"]
            return True

    def _submit_delivery_batch(self, slot, local_slot, batch):
        existing = self.delivery_batches.get(slot)
        if existing == batch and existing is not None:
            return False
        assignment = self.reg.full_assignment(self.reg.s, slot)
        operators = self.reg.verify_delivery_batch(self.reg.s, assignment, batch)
        if existing:
            old = existing["receipts"]
            # Prefer more verified deliveries, then pick the same canonical
            # receipt set regardless of the order the candidates arrived.
            if (-len(old), H(old)) <= (-len(operators), H(batch["receipts"])):
                return False
        if self.db is not None:
            self.db.execute("INSERT OR REPLACE INTO delivery_batches VALUES(?,?)", (slot, S.store(batch)))
            self.db.execute("DELETE FROM delivery_batches WHERE slot < ?", (local_slot,))
        self.delivery_batches = {k: v for k, v in self.delivery_batches.items() if k >= local_slot}
        self.delivery_batches[slot] = batch
        return True

    def add_evidence(self, proof: dict, persist: bool = True) -> str:
        with self.mu:
            self.reg.evidence_context(proof)
            info = ev.verify(proof, self.chain)
            if info["id"] in self.mem_evidence or info["id"] in self.reg.s["convictions"]:
                return info["id"]
            op, _ = self.reg.check_evidence(self.reg.s, proof)
            require(len(self.mem_evidence) < MAX_PENDING_EVIDENCE, "verified evidence pool full")
            if persist and self.db is not None:
                self.db.execute("INSERT OR IGNORE INTO evidence VALUES(?,?)", (info["id"], S.store(proof)))
            self.mem_evidence[info["id"]] = proof
            self.evidence_seen_at[info["id"]] = self.clock()
            self.outbox.append({"t": "evidence", "proof": proof})
            self.events.append({"type": "evidence", "id": info["id"], "op": op, "kind": info["kind"]})
            return info["id"]

    def submit_change(self, ch: dict) -> str:
        with self.mu:
            s = self.reg.s
            body = {"chain": self.chain, "step": s["step"], "parent": s["head"], "version": s["version"],
                    "round": None, "evidence": [], "fees": [], "claims": [], "change": ch}
            self.reg.preview(body, None, skip_ready=True)
            key = H(ch)
            self.mem_change[key] = ch
            return key

    def add_genesis_accept(self, seat: str, sig: str, persist: bool = True) -> None:
        cfg = self.reg.config(0)
        require(seat in cfg.eligible and pq.verify(cfg.key_of[seat], M.genesis_accept(self.chain), sig),
                "genesis acceptance")
        if persist and self.db is not None and self.reg.step == 0:
            self.db.execute("INSERT OR IGNORE INTO genesis_service VALUES(?,?)", (seat, sig))
        self.genesis_accepts[seat] = sig

    def add_probation(self, step: int, op: str, sig: str) -> None:
        with self.mu:
            require(step == self.reg.step - 1 and self.reg.s["last"] is not None, "probation step")
            o = self.reg.s["ops"].get(op)
            require(o is not None and o["status"] == "candidate", "probation op")
            require(pq.verify(o["keys"][-1][0], M.probation(self.chain, step, self.reg.s["last"]["value"]), sig),
                    "probation signature")
            self.probation.setdefault(step, {})[op] = sig

    def add_ready(self, value: str, seat: str, sig: str) -> None:
        with self.mu:
            known = seat in self.ready_sigs.get(value, {})
            self.ready_sigs.setdefault(value, {})[seat] = sig
            if not known and self.reg.ocgp is not None:
                self._persist_pending("ready", value, seat, {"sig": sig})

    def _resize_body(self):
        """Reconstruct the only permitted handover even after checkpoint import."""
        state = self.reg.s
        plan = state["ocgp"]["plan"]
        body = dict(chain=self.chain, step=state["step"], parent=state["head"], version=state["version"],
                    round=None, evidence=[], fees=[], claims=[], change=dict(kind="handover", plan=plan["hash"]))
        # Repeated READY messages refer to one immutable committed parent.
        # Verification of the final proposal still recomputes all effects.
        key = step_value(body)
        if self._resize_successor is None or self._resize_successor[0] != key:
            self._resize_successor = (key, self.reg.successor(body))
        return body, self._resize_successor[1]

    def pending_ready_bodies(self) -> list:
        """Canonical change-only bodies needing readiness at the current step."""
        if self.reg.resize_phase() == "handover":
            return [self._resize_body()] if self._handover_dependencies_known() else []
        out = []
        s = self.reg.s
        for ch in self.mem_change.values():
            if ch["kind"] == "handover" and not self._handover_dependencies_known():
                continue
            body = {"chain": self.chain, "step": s["step"], "parent": s["head"], "version": s["version"],
                    "round": None, "evidence": [], "fees": [], "claims": [], "change": ch}
            try:
                _, eff, cfg = self.reg.preview(body, None, skip_ready=True)
            except Reject:
                continue
            if eff["needs_ready"]:
                out.append((body, cfg))
        return out

    # ------------------------------------------------------------- queries
    def unspent(self) -> dict:
        return {k: v for k, v in self.coins.items() if k not in self.spent}

    def coin_status(self, cid: str) -> str:
        if cid in self.halted:
            return "conflict"
        if cid not in self.coins:
            return "unknown"
        if cid not in self.spent:
            return "unspent"
        tid = self.spent[cid]["txid"]
        if tid in self.completed:
            return "spent"
        if tid in self.failed:
            return "refunded"
        return "in-flight"

    def supply(self) -> dict:
        """Global supply invariant over everything this node verified."""
        with self.mu:
            utxo = sum(c["amount"] for k, c in self.coins.items() if k not in self.spent)
            inflight = sum(self.coins[k]["amount"] for k, v in self.spent.items()
                           if v["txid"] not in self.completed and v["txid"] not in self.failed)
            fees_unabsorbed = sum(f for t, f in self.completed.items() if t not in self.reg.absorbed)
            r = self.reg.summary()
            rhs = utxo + inflight + fees_unabsorbed + r["available"] + r["locked"] + r["pool"] + r["fee_backlog"]
            return {"issued": r["issued"], "unspent_coins": utxo, "in_flight": inflight,
                    "unabsorbed_fees": fees_unabsorbed, "available_credits": r["available"],
                    "locked_reserves": r["locked"], "recycling_pool": r["pool"], "fee_backlog": r["fee_backlog"],
                    "sum": rhs, "conserved": rhs == r["issued"], "burned": 0,
                    "coin_history_coverage": "unknown",
                    "assessment": "locally-conserved" if rhs == r["issued"] else "discrepancy-in-local-view"}

    def balances(self, owner: str) -> dict:
        with self.mu:
            mine = [c for k, c in self.coins.items() if c["owner"] == owner]
            return {"unspent": [c for c in mine if c["id"] not in self.spent],
                    "in_flight": [c for c in mine if self.coin_status(c["id"]) == "in-flight"],
                    "total_unspent": sum(c["amount"] for c in mine if c["id"] not in self.spent)}
