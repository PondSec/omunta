"""Transport-independent node logic shared by the daemon and the simulator.

Roles: every node is a full node (independent verification). A node with a
guardian key whose seat is eligible additionally votes. A candidate signs
probation receipts. Relays only forward self-authenticating messages; the
validity of any data comes from its signatures, never from who forwarded it.
"""
from __future__ import annotations

import os
import time

from ..consensus.engine import Engine
from ..consensus.signer import Signer
from ..core import coins as C
from ..core import evidence as ev
from ..core import messages as M, pq
from ..core.certs import ready_message
from ..core.codec import H, Reject, decode, encode, fields, hexstr, integer, require
from ..core.registry import REGISTRY, step_value
from ..ledger import Ledger, SafetyHalt
from .custody import Worker
from .sync import PAGE_RECORDS as SYNC_PAGE, page
from . import chunks as CH
from .. import storage

MAX_PENDING_COIN_BYTES = 4 * 1024 * 1024
MAX_COIN_CURSORS = 16
MAX_DEFERRED_PROOFS = 32
RELAY_TYPES = frozenset(("proposal", "vote", "qc", "newview", "tx", "claim", "accept",
                         "probation", "ready", "change", "freeze_report", "endorsement"))
APP_TYPES = ("tx", "claim", "evidence", "accept", "probation", "ready", "change", "get_registry",
             "registry_records", "get_coins", "coin_records", "get_evidence", "evidence_records",
             "full_delivery", "fragment", "fragment_ack", "delivery_batch_offer", "delivery_batch_ack",
             "status", "get_chunk", "chunk",
             "freeze_report", "endorsement", "get_ocgp")
OCGP_PULL_BATCH = 16  # messages per reply; repeated pulls fetch the rest
SYNC_BUDGET = None    # tests may lower the page budget to force fragment transfer


class NodeLogic:
    def __init__(self, genesis: dict, *, db_path: str | None = None, guardian_seed: bytes | None = None,
                 signer_path: str = ":memory:", clock=time.time, base_timeout: float | None = None,
                 name: str = "node", service_seed: bytes | None = None, signer_factory=None):
        self.name = name
        self.clock = clock
        key = pq.public_key(guardian_seed) if guardian_seed else None
        self.ledger = Ledger(genesis, db_path, clock=clock, seat_key=key)
        self.worker = Worker(self.ledger, service_seed)
        self.chain = self.ledger.chain
        self.guardian_seed = guardian_seed
        self.signer_blocked = None
        if guardian_seed and signer_factory is not None:
            # daemon start-up policy (heal C): may refuse to open or create a journal
            self.signer, self.signer_blocked = signer_factory(self.ledger)
        else:
            self.signer = Signer(signer_path, guardian_seed, self.chain) if guardian_seed else None
        rs = self.ledger.params.round_seconds
        self.engine = Engine(self.ledger, self.signer, clock=clock,
                             base_timeout=base_timeout if base_timeout is not None else min(max(1.0, rs / 2), 8.0))
        # View timeouts are a network-delay scale, not a round-length scale: a
        # lost proposal must not cost half a 300 s round. Short timeouts never
        # create extra rounds (a round is only proposed when its slot is due).
        window = int(os.environ.get("OMUNTA_COIN_WINDOW", "3"))
        if not 1 <= window <= 32:
            raise ValueError("OMUNTA_COIN_WINDOW must be between 1 and 32")
        self.engine.coin_window = window
        self.ledger.engine = self.engine
        self.sent_accept = False
        self.sent_probation: set = set()
        self.sent_ready: set = set()
        self.sent_freeze: set = set()  # v0.23: freeze steps this guardian reported
        self.freeze_retry = (None, 0.0)
        self.last_sync_request = 0.0
        self.sync_hint = 0
        self.sync_paused = False   # heal restore: no full replay while a checkpoint is fetched
        self.sync_interval = min(max(2.0, self.ledger.params.round_seconds * 2), 30.0)
        self.last_ocgp_pull = float("-inf")
        self.ocgp_pull_interval = min(max(1.0, self.ledger.params.round_seconds / 2), 10.0)
        spool = None if not db_path or db_path == ":memory:" else os.path.join(os.path.dirname(os.path.abspath(db_path)), "partial")
        self.chunks = CH.Assembler(spool, needed=self._needs_registry_chunk)
        self.pending_coins = {}
        self.pending_coin_bytes = 0
        self.coin_cursors = {}
        self.coin_checkpoint = None
        self.deferred_evidence = {}
        db = self.ledger.db
        if db is not None:
            db.execute("CREATE TABLE IF NOT EXISTS pending_inputs(coin TEXT, tid TEXT, data BLOB, PRIMARY KEY(coin,tid))")
            for cid, tid, raw in list(db.execute("SELECT coin,tid,data FROM pending_inputs ORDER BY rowid")):
                try:
                    done = self._accept_synced_coin(storage.load(raw))
                except Reject:
                    # An untrusted dependency can become objectively invalid as
                    # parents arrive. Never let it block authenticated replay.
                    done = True
                if done:
                    db.execute("DELETE FROM pending_inputs WHERE coin=? AND tid=?", (cid, tid))
            self._drain_pending_coins()

    # ---------------------------------------------------------------- roles
    @property
    def public(self):
        return None if self.signer is None else self.signer.public

    def seat(self):
        if self.signer is None:
            return None
        return self.ledger.config().seat_of_key.get(self.signer.public)

    def op(self):
        return None if self.signer is None else self.ledger.reg.op_of_key(self.signer.public)

    def role(self) -> str:
        if self.signer is None:
            return "full-node"
        op = self.op()
        if op is None:
            return "full-node"
        st = self.ledger.reg.s["ops"][op]["status"]
        if self.ledger.params.v20:
            return "guardian" if self.seat() in self.ledger.config().eligible else "full-node"
        return {"active": "guardian", "candidate": "candidate"}.get(st, f"former-guardian ({st})")

    # ----------------------------------------------------------------- tick
    def tick(self, now: float | None = None) -> list:
        now = self.clock() if now is None else now
        out = []
        try:
            out += self._duties(now)
            out += self.worker.send(now)
            if self.worker.batch_receipts:
                out += self.worker.offer_batch(now, self.seat(), self.signer)
            out += self.engine.tick(now)
            self.chunks.discard_obsolete(self._needs_registry_chunk)
            while self.ledger.outbox:
                out.append(("all", self.ledger.outbox.pop(0)))
            out += self._ocgp_pull(now)
            if now - self.last_sync_request > self.sync_interval:
                out += self._request_sync(now)
        except SafetyHalt:
            pass
        return out

    def _duties(self, now) -> list:
        out = []
        led = self.ledger
        if self.signer is None or self.signer.locked is not None:
            return out      # heal C: a locked signer has no duties until the start-up gate opens
        cfg0 = led.config(0)
        seat0 = cfg0.seat_of_key.get(self.signer.public)
        if not self.sent_accept and seat0 is not None and led.reg.step == 0:
            sig = self.signer.sign_genesis_accept()
            led.add_genesis_accept(seat0, sig)
            out.append(("all", {"t": "accept", "seat": seat0, "sig": sig}))
            self.sent_accept = True
        op = self.op()
        last = led.reg.s["last"]
        if op and last and led.reg.s["ops"][op]["status"] == "candidate" and last["step"] not in self.sent_probation:
            sig = self.signer.sign_probation(last["step"], last["value"])
            self.sent_probation.add(last["step"])
            try:
                led.add_probation(last["step"], op, sig)
            except Reject:
                pass
            out.append(("all", {"t": "probation", "step": last["step"], "op": op, "sig": sig}))
        out += self._freeze_duty()
        for body, cfg in led.pending_ready_bodies():
            seat = cfg.seat_of_key.get(self.signer.public)
            v = step_value(body)
            if seat in cfg.eligible and (v, seat) not in self.sent_ready:
                message = ready_message(self.chain, body["step"], body["parent"], v, cfg)
                if led.reg.resize_phase() == "handover":
                    sig = self.signer.sign_resize_ready(message)
                else:
                    sig = self.signer.sign_ready(message)
                self.sent_ready.add((v, seat))
                led.add_ready(v, seat, sig)
                out.append(("all", {"t": "ready", "value": v, "seat": seat, "sig": sig, "version": cfg.version}))
        return out

    # ------------------------------------------------------ OCGP (v0.23)
    def _freeze_duty(self) -> list:
        """After a certified freeze: stop coin votes durably, then report."""
        from ..ocgp import messages as OM
        led = self.ledger
        if led.reg.ocgp is None:
            return []
        fz = led.reg.s["ocgp"]["freeze"]
        if fz is None or fz["sealed"] or fz["step"] in self.sent_freeze:
            return []
        cfg = led.config()
        seat = cfg.seat_of_key.get(self.signer.public)
        if seat not in cfg.eligible:
            return []
        # Keep the durable signer freeze even if no report can be sent.
        if led.freeze_over_budget(fz["version"]):
            if self.signer.coin_frozen() < fz["version"]:
                self.signer.freeze_coins(fz["version"])
            led.ocgp_transport_blocker = "freeze blocked: committed proofs exceed message limit"
            return []
        step, deadline = self.freeze_retry
        if step == fz["step"] and time.monotonic() < deadline:
            return []
        states = self.signer.freeze_coins(fz["version"])
        claims, proofs = led.freeze_claims(states, fz["version"])
        try:
            sig = self.signer.sign_ocgp(OM.freeze_report(
                self.chain, cfg.version, cfg.digest, fz["step"], fz["plan"], claims))
            report = {"t": "freeze_report", "seat": seat, "claims": claims, "sig": sig, "proofs": proofs}
            encode({"t": "flood", "ttl": 4, "m": report})
            led.add_freeze_report(seat, claims, sig, proofs)
        except Reject:
            # Never truncate a report. A missing lock or commit could change
            # which payment the new group is allowed to finalize.
            self.freeze_retry = (fz["step"], time.monotonic() + 30)
            led.ocgp_transport_blocker = "local freeze report cannot be verified or sent"
            return []
        led.ocgp_transport_blocker = None
        self.sent_freeze.add(fz["step"])
        return [("all", report)]

    def endorse(self, target: str, cred: str, decision: str, reason: str, *, epoch: int | None = None) -> dict:
        """Local operator decision of this guardian (never automatic)."""
        from ..ocgp import messages as OM
        led = self.ledger
        cfg = led.config()
        seat = cfg.seat_of_key.get(self.signer.public) if self.signer else None
        require(seat in cfg.eligible, "only a current guardian seat can endorse")
        s = led.reg.s
        require(decision in OM.DECISIONS and reason in OM.REASONS, "decision")
        epoch = s["ocgp"]["election"] if epoch is None else epoch
        led.check_endorsement_target(target, cred, decision, epoch)
        expires = s["rounds"] + led.params.endorsement_ttl
        sig = self.signer.sign_ocgp(OM.endorsement(self.chain, cfg.version, cfg.digest, target, cred, decision,
                                                   reason, expires))
        e = {"target": target, "cred": cred, "decision": decision, "reason": reason, "expires": expires,
             "seat": seat, "sig": sig, "version": cfg.version,
             "epoch": epoch}
        led.add_endorsement(e)
        return {"t": "endorsement", "endorsement": e}

    def _app_endorsement(self, msg, now):
        require(fields(msg, "t endorsement"), "endorsement message")
        return [("all", msg)] if self.ledger.add_endorsement(msg["endorsement"]) else []

    def _ocgp_pull(self, now) -> list:
        """v0.24: ask a peer for freeze reports / READY signatures still
        missing for the open handover (after partitions, restarts, joins)."""
        if now - self.last_ocgp_pull < self.ocgp_pull_interval:
            return []
        self.last_ocgp_pull = now
        want = self.ledger.ocgp_wanted()
        if want is None:
            return []
        return [("any", {"t": "get_ocgp", "reports": want["reports"], "ready": want["ready"]})]

    def _app_get_ocgp(self, msg, now):
        require(fields(msg, "t reports ready") and type(msg["reports"]) is list and len(msg["reports"]) <= 512
                and type(msg["ready"]) is dict and len(msg["ready"]) <= 8
                and all(type(v) is list and len(v) <= 512 for v in msg["ready"].values()), "get_ocgp")
        missing = self.ledger.missing_ocgp(msg["reports"], msg["ready"])
        return [("reply", m) for m in missing[:OCGP_PULL_BATCH]]

    def _app_freeze_report(self, msg, now):
        require(fields(msg, "t seat claims sig proofs"), "freeze report message")
        if self.ledger.add_freeze_report(msg["seat"], msg["claims"], msg["sig"], msg["proofs"]):
            return [("all", msg)]
        return []

    # ------------------------------------------------------------- messages
    def handle(self, msg: dict, now: float | None = None) -> list:
        now = self.clock() if now is None else now
        try:
            require(type(msg) is dict and type(msg.get("t")) is str, "message")
            t = msg["t"]
            if t in ("proposal", "vote", "qc", "newview"):
                out = self.engine.handle(msg, now)
                if self._behind(msg):
                    out += self._request_sync(now)
                return out
            require(t in APP_TYPES, "unknown message type")
            return getattr(self, "_app_" + t)(msg, now) or []
        except SafetyHalt:
            return []
        except (Reject, KeyError, TypeError, ValueError):
            return []

    def _behind(self, msg) -> bool:
        vote = msg.get("vote")
        inner = vote if type(vote) is dict else msg
        obj, step = inner.get("obj"), inner.get("step")
        return obj == REGISTRY and integer(step) and step > self.ledger.reg.step

    def _request_sync(self, now) -> list:
        if self.sync_paused or now - self.last_sync_request < 0.5:
            return []
        self.last_sync_request = now
        cursor = self.coin_checkpoint or (len(self.ledger.coin_history), self.ledger.coin_prefixes[-1])
        open_parts = self._chunk_requests("any", 2) if self.chunks.wanted("registry", self.ledger.reg.step) else []
        return open_parts + [("any", {"t": "get_registry", "from": self.ledger.reg.step}),
                ("any", self._coin_request(*cursor)),
                ("any", {"t": "get_evidence", "after": ""})]

    def _app_tx(self, msg, now):
        tid = self.ledger.submit_tx(msg["tx"])
        out = [("all", {"t": "tx", "tx": msg["tx"]})]
        # Start work on the next bounded tick, even for a burst of submissions.
        return out if tid else []

    def _app_claim(self, msg, now):
        self.ledger.submit_claim(msg["claim"])
        return [("all", msg)]

    def _app_fragment(self, msg, now):
        return self.worker.receive(msg, now, self.seat(), self.guardian_seed)

    def _app_fragment_ack(self, msg, now):
        return self.worker.collect(msg, now)

    def _app_full_delivery(self, msg, now):
        require(fields(msg, "t delivery"), "delivery message")
        return [("all", msg)] if self.ledger.submit_delivery(msg["delivery"], now) else []

    def _app_delivery_batch_offer(self, msg, now):
        return self.worker.acknowledge_batch(msg, now, self.seat(), self.signer)

    def _app_delivery_batch_ack(self, msg, now):
        return self.worker.collect_batch(msg, now, self.seat(), self.signer)

    def _app_evidence(self, msg, now):
        require(fields(msg, "t proof"), "evidence message")
        proof = msg["proof"]
        if self._needs_evidence_context(proof):
            if len(self.deferred_evidence) < MAX_DEFERRED_PROOFS:
                self.deferred_evidence.setdefault(H(proof), proof)
            return self._request_sync(now)
        self.ledger.add_evidence(proof)  # its verified outbox is the only gossip path
        return []

    def _needs_evidence_context(self, proof):
        _, a, b, _ = ev.preflight(proof, self.chain)
        reg = self.ledger.reg
        return any(v["version"] > reg.s["version"] or
                   reg.params.v20 and v["obj"] == REGISTRY and v["step"] > reg.step for v in (a, b))

    def _app_get_evidence(self, msg, now):
        cursor = msg["after"]
        require(cursor == "" or hexstr(cursor, 32), "evidence cursor")
        # A later scan from the start picks up insertions below this cursor.
        ids = sorted(key for key in self.ledger.mem_evidence if key > cursor)
        if not ids:
            return []

        def envelope(nxt, more, blocked):
            return {"t": "evidence_records", "after": ids[nxt - 1] if nxt else cursor,
                    "more": more, "blocked": blocked, "records": []}

        def entry(index):
            return self.ledger.mem_evidence[ids[index]]

        return [("reply", page(entry, envelope, 0, len(ids), 4))]

    def _app_evidence_records(self, msg, now):
        require(fields(msg, "t after more blocked records") and type(msg["records"]) is list
                and len(msg["records"]) <= 4 and hexstr(msg["after"], 32), "evidence page")
        out = []
        for proof in msg["records"]:
            try:
                out += self._app_evidence({"t": "evidence", "proof": proof}, now)
            except Reject:
                continue
        if msg["more"] is True and msg["records"] and msg["blocked"] is False:
            out.append(("reply", {"t": "get_evidence", "after": msg["after"]}))
        return out

    def check_relay(self, msg):
        """Check evidence inside consensus messages before generic flooding."""
        kind = msg.get("t")
        require(type(kind) is str and kind in RELAY_TYPES, "message is not relayable")
        pending = [msg]
        while pending:
            item = pending.pop()
            if type(item) is list:
                pending.extend(item)
            elif type(item) is dict:
                for key, value in item.items():
                    if key == "evidence":
                        require(type(value) is list and len(value) <= 8, "embedded evidence limit")
                        for proof in value:
                            self.ledger.reg.evidence_context(proof)
                            ev.verify(proof, self.chain)
                    else:
                        if type(value) in (dict, list):
                            pending.append(value)

    def _app_accept(self, msg, now):
        if msg["seat"] in self.ledger.genesis_accepts:
            return []
        self.ledger.add_genesis_accept(msg["seat"], msg["sig"])
        return [("all", msg)]

    def _app_probation(self, msg, now):
        self.ledger.add_probation(msg["step"], msg["op"], msg["sig"])
        return [("all", msg)]

    def _app_ready(self, msg, now):
        cfg_ok = False
        for body, cfg in self.ledger.pending_ready_bodies():
            if step_value(body) == msg["value"] and msg["seat"] in cfg.eligible:
                m = ready_message(self.chain, body["step"], body["parent"], msg["value"], cfg)
                cfg_ok = pq.verify(cfg.key_of[msg["seat"]], m, msg["sig"])
        require(cfg_ok, "ready signature")
        if msg["seat"] in self.ledger.ready_sigs.get(msg["value"], {}):
            return []
        self.ledger.add_ready(msg["value"], msg["seat"], msg["sig"])
        return [("all", msg)]

    def _app_change(self, msg, now):
        self.ledger.submit_change(msg["change"])
        return [("all", msg)]

    # ------------------------------------------------------------------ sync
    def _app_get_registry(self, msg, now):
        k = msg["from"]
        require(integer(k), "from")
        end = len(self.ledger.records)
        if k >= end:
            return []

        def envelope(nxt, more, blocked):
            return {"t": "registry_records", "from": k, "next": nxt, "more": more,
                    "blocked": blocked, "records": []}

        return [("reply", page(self.ledger.records.__getitem__, envelope, k, end, budget=SYNC_BUDGET))]

    def _chunk_requests(self, dest, limit=4):
        step = self.ledger.reg.step
        missing = self.chunks.wanted("registry", step)
        if not missing:
            return [(dest, {"t": "get_chunk", "kind": "registry", "index": step, "i": 0})]
        return [(dest, {"t": "get_chunk", "kind": "registry", "index": step, "i": i}) for _, i in missing[:limit]]

    def _needs_registry_chunk(self, kind, index):
        return kind == "registry" and index == self.ledger.reg.step

    def _app_get_chunk(self, msg, now):
        require(fields(msg, "t kind index i") and msg["kind"] in CH.KINDS and integer(msg["index"])
                and integer(msg["i"], 0, 64), "chunk request")
        records = self.ledger.records
        if msg["index"] >= len(records):
            return []
        raw = records.raw(msg["index"]) if hasattr(records, "raw") else encode(records[msg["index"]])
        m = CH.manifest("registry", msg["index"], raw)
        if msg["i"] >= len(m["hashes"]):
            return []
        return [("reply", CH.fragment(raw, m, msg["i"]))]

    def _app_chunk(self, msg, now):
        led = self.ledger
        raw = self.chunks.add(msg, self._needs_registry_chunk)
        if raw is None:
            return self._chunk_requests("reply", 2)
        digest = msg["manifest"]["digest"]
        try:
            rec = decode(raw)
            require(type(rec) is dict and type(rec.get("body")) is dict and rec["body"].get("step") == led.reg.step,
                    "fragmented record step")
            self._apply_synced_registry(rec)
        except Reject:
            self.chunks.fail(digest)
            raise
        self.chunks.done("registry", msg["manifest"]["index"])
        self._drain_pending_coins()
        return [("reply", {"t": "get_registry", "from": led.reg.step})]

    def _apply_synced_registry(self, rec):
        effects = self.ledger._apply_registry(rec)   # also compares historical conflicts
        # The registry can reach a replica before its separate Coin stream.
        for index, absorbed in enumerate(effects.get("absorbed", ())):
            if absorbed["txid"] in self.ledger.completed:
                continue
            proof = rec["body"]["fees"][index]
            tx = proof["tx"]
            for coin, cert in zip(tx["inputs"], proof["certs"]):
                self._accept_synced_coin({"coin": coin["id"], "tx": tx, "qc": cert})

    def _app_registry_records(self, msg, now):
        k = msg["from"]
        require(integer(k) and type(msg["records"]) is list and len(msg["records"]) <= SYNC_PAGE, "page")
        require(k <= self.ledger.reg.step, "registry page gap")
        if msg.get("blocked") is True and not msg["records"]:
            require(msg.get("next") == k, "blocked registry cursor")
            return self._chunk_requests("reply") if k == self.ledger.reg.step else []
        for i, rec in enumerate(msg["records"]):
            require(rec["body"]["step"] == k + i, "registry page order")
            self._apply_synced_registry(rec)
        self.chunks.discard_obsolete(self._needs_registry_chunk)
        self._drain_pending_coins()
        for key, proof in list(self.deferred_evidence.items()):
            if not self._needs_evidence_context(proof):
                del self.deferred_evidence[key]
                try:
                    self.ledger.add_evidence(proof)
                except Reject:
                    pass
        if msg.get("more", len(msg["records"]) == SYNC_PAGE) and msg["records"]:
            require(msg.get("next", k + len(msg["records"])) == k + len(msg["records"]), "registry cursor")
            return [("reply", {"t": "get_registry", "from": self.ledger.reg.step})]
        return []

    def _coin_request(self, start, prefix, snapshot=None):
        # Older peers ignore the new cursor and start their legacy scan at zero.
        return {"t": "get_coins", "from": start if snapshot else 0, "cursor": start,
                "prefix": prefix, "snapshot": snapshot}

    def _app_get_coins(self, msg, now):
        led = self.ledger
        k = msg["from"]
        require(integer(k), "from")
        end = len(led.coin_history)
        if "prefix" not in msg:  # legacy reader
            def legacy(nxt, more, blocked):
                return {"t": "coin_records", "from": k, "records": []}
            return [("reply", page(led.coin_record, legacy, k, end))] if k < end else []

        k = msg["cursor"]
        require(integer(k) and hexstr(msg["prefix"], 32), "coin cursor prefix")
        snapshot = msg["snapshot"]
        if snapshot is not None:
            require(type(snapshot) is list and len(snapshot) == 2, "coin snapshot")
            end, root = snapshot
            require(integer(end, k, len(led.coin_history)) and led.coin_prefixes[end] == root
                    and led.coin_prefixes[k] == msg["prefix"], "coin snapshot cursor")
        elif k > end or led.coin_prefixes[k] != msg["prefix"]:
            k = 0
        snapshot = [end, led.coin_prefixes[end]]

        def envelope(nxt, more, blocked):
            return {"t": "coin_records", "from": k, "next": nxt, "more": more, "blocked": blocked,
                    "prefix": led.coin_prefixes[k], "next_prefix": led.coin_prefixes[nxt],
                    "snapshot": snapshot, "records": []}

        return [("reply", page(led.coin_record, envelope, k, end))]

    def _app_coin_records(self, msg, now):
        led = self.ledger
        start, records = msg["from"], msg["records"]
        require(integer(start) and type(records) is list and len(records) <= SYNC_PAGE, "coin page")
        if "snapshot" not in msg:
            for record in records:
                self._accept_synced_coin(record)
            self._drain_pending_coins()
            return [("reply", {"t": "get_coins", "from": start + SYNC_PAGE})] if len(records) == SYNC_PAGE else []

        snapshot = msg["snapshot"]
        require(type(snapshot) is list and len(snapshot) == 2, "coin snapshot")
        end, root = snapshot
        nxt = start + len(records)
        require(integer(end, nxt) and hexstr(root, 32) and nxt == msg["next"], "coin page cursor")
        require(type(msg["blocked"]) is bool and type(msg["more"]) is bool, "coin page flags")
        if msg["blocked"]:
            require(not records and not msg["more"] and start < end, "blocked coin page")
            self.coin_cursors.pop((end, root), None)
            return []
        require(msg["more"] == (nxt < end) and (records or nxt == end), "coin page continuity")
        prefix = msg["prefix"]
        prior = self.coin_cursors.get((end, root))
        checkpoint = (start, prefix)
        known_prefix = (checkpoint == self.coin_checkpoint or
                        start < len(led.coin_prefixes) and prefix == led.coin_prefixes[start])
        require(hexstr(prefix, 32) and (known_prefix or prior is not None and prior[:2] == checkpoint),
                "unknown coin prefix")
        contiguous = known_prefix or prior[2]
        for record in records:
            prefix = H([prefix, H(record)])
        require(prefix == msg["next_prefix"] and (nxt < end or prefix == root), "coin snapshot digest")
        for record in records:
            contiguous = self._accept_synced_coin(record) and contiguous
        self._drain_pending_coins()
        if nxt < end:
            if len(self.coin_cursors) >= MAX_COIN_CURSORS:
                self.coin_cursors.pop(next(iter(self.coin_cursors)))
            self.coin_cursors[end, root] = (nxt, prefix, contiguous)
            return [("reply", self._coin_request(nxt, prefix, snapshot))]
        self.coin_cursors.pop((end, root), None)
        if contiguous:
            self.coin_checkpoint = (end, root)
        return []

    def _accept_synced_coin(self, record):
        led = self.ledger
        require(fields(record, "coin tx qc") and hexstr(record["coin"], 32), "coin record")
        cid = record["coin"]
        if cid in led.coins:
            spent = led.spent.get(cid)
            if spent and record["qc"] == spent["qc"] and record["tx"] == led.txs[spent["txid"]]:
                return True
            led._apply_coin(record)
            return True
        qc = record["qc"]
        require(type(qc) is dict and integer(qc.get("version")), "coin certificate")
        if qc["version"] > led.reg.s["version"]:
            return False  # request the missing registry prefix and retry on the next scan
        tx = record["tx"]
        tid = C.check_tx(tx, self.chain)
        coin = next((coin for coin in tx["inputs"] if coin["id"] == cid), None)
        require(coin is not None, "certificate input")
        C.check_commit(qc, led.config, self.chain, coin, tid)
        key = cid, tid
        if key not in self.pending_coins:
            size = len(encode(record))
            while self.pending_coin_bytes + size > MAX_PENDING_COIN_BYTES:
                oldest = next(iter(self.pending_coins))
                _, removed_size = self.pending_coins.pop(oldest)
                self._forget_pending(oldest)
                self.pending_coin_bytes -= removed_size
            if led.db is not None:
                led.db.execute("INSERT OR IGNORE INTO pending_inputs VALUES(?,?,?)", (*key, storage.store(record)))
            self.pending_coins[key] = (record, size)
            self.pending_coin_bytes += size
        return False

    def _forget_pending(self, key):
        if self.ledger.db is not None:
            self.ledger.db.execute("DELETE FROM pending_inputs WHERE coin=? AND tid=?", key)

    def _drain_pending_coins(self):
        while True:
            ready = [key for key in self.pending_coins if key[0] in self.ledger.coins]
            if not ready:
                return
            for key in ready:
                record, size = self.pending_coins.pop(key)
                self.pending_coin_bytes -= size
                try:
                    self.ledger._apply_coin(record)
                except Reject:
                    pass
                self._forget_pending(key)

    def _app_status(self, msg, now):
        return [("reply", {"t": "status_reply", "status": self.status()})]

    def status(self) -> dict:
        led = self.ledger
        return {"name": self.name, "role": self.role(), "seat": self.seat(),
                "signer_blocked": self.signer_blocked, "step": led.reg.step,
                "head": led.reg.head, "version": led.reg.s["version"], "halted": dict(led.halted),
                "supply": led.supply(), "registry": led.reg.summary(), "engine": dict(self.engine.stats),
                "ocgp_transport_blocker": led.ocgp_transport_blocker,
                "coin_sync": {"global_completeness": "unknown", "peer_prefix": self.coin_checkpoint,
                              "pending_dependencies": len(self.pending_coins)},
                "mempool": {"tx": len(led.mem_tx), "claims": len(led.mem_claims),
                            "evidence": len(led.mem_evidence), "changes": len(led.mem_change)}}
