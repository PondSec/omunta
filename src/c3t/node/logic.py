"""Transport-independent node logic shared by the daemon and the simulator.

Roles: every node is a full node (independent verification). A node with a
guardian key whose seat is eligible additionally votes. A candidate signs
probation receipts. Relays only forward self-authenticating messages; the
validity of any data comes from its signatures, never from who forwarded it.
"""
from __future__ import annotations

import time

from ..consensus.engine import Engine
from ..consensus.signer import Signer
from ..core import messages as M, pq
from ..core.certs import ready_message
from ..core.codec import H, Reject, encode, fields, integer, require
from ..core.registry import REGISTRY, step_value
from ..ledger import Ledger, SafetyHalt

SYNC_PAGE = 32
APP_TYPES = ("tx", "claim", "evidence", "accept", "probation", "ready", "change", "get_registry",
             "registry_records", "get_coins", "coin_records", "status")


class NodeLogic:
    def __init__(self, genesis: dict, *, db_path: str | None = None, guardian_seed: bytes | None = None,
                 signer_path: str = ":memory:", clock=time.time, base_timeout: float | None = None,
                 name: str = "node"):
        self.name = name
        self.clock = clock
        key = pq.public_key(guardian_seed) if guardian_seed else None
        self.ledger = Ledger(genesis, db_path, clock=clock, seat_key=key)
        self.chain = self.ledger.chain
        self.guardian_seed = guardian_seed
        self.signer = Signer(signer_path, guardian_seed, self.chain) if guardian_seed else None
        rs = self.ledger.params.round_seconds
        self.engine = Engine(self.ledger, self.signer, clock=clock,
                             base_timeout=base_timeout if base_timeout is not None else min(max(1.0, rs / 2), 8.0))
        # View timeouts are a network-delay scale, not a round-length scale: a
        # lost proposal must not cost half a 300 s round. Short timeouts never
        # create extra rounds (a round is only proposed when its slot is due).
        self.ledger.engine = self.engine
        self.sent_accept = False
        self.sent_probation: set = set()
        self.sent_ready: set = set()
        self.last_sync_request = 0.0
        self.sync_hint = 0
        self.sync_interval = min(max(2.0, self.ledger.params.round_seconds * 2), 30.0)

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
        return {"active": "guardian", "candidate": "candidate"}.get(st, f"former-guardian ({st})")

    # ----------------------------------------------------------------- tick
    def tick(self, now: float | None = None) -> list:
        now = self.clock() if now is None else now
        out = []
        try:
            out += self._duties(now)
            out += self.engine.tick(now)
            while self.ledger.outbox:
                out.append(("all", self.ledger.outbox.pop(0)))
            if now - self.last_sync_request > self.sync_interval:
                out += self._request_sync(now)
        except SafetyHalt:
            pass
        return out

    def _duties(self, now) -> list:
        out = []
        led = self.ledger
        if self.signer is None:
            return out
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
        for body, cfg in led.pending_ready_bodies():
            seat = cfg.seat_of_key.get(self.signer.public)
            v = step_value(body)
            if seat in cfg.eligible and (v, seat) not in self.sent_ready:
                sig = self.signer.sign_ready(ready_message(self.chain, body["step"], body["parent"], v, cfg))
                self.sent_ready.add((v, seat))
                led.add_ready(v, seat, sig)
                out.append(("all", {"t": "ready", "value": v, "seat": seat, "sig": sig, "version": cfg.version}))
        return out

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
        obj = msg.get("obj") or (msg.get("vote") or {}).get("obj")
        step = msg.get("step") if "step" in msg else (msg.get("vote") or {}).get("step")
        return obj == REGISTRY and integer(step) and step > self.ledger.reg.step

    def _request_sync(self, now) -> list:
        if now - self.last_sync_request < 0.5:
            return []
        self.last_sync_request = now
        return [("any", {"t": "get_registry", "from": self.ledger.reg.step}),
                ("any", {"t": "get_coins", "from": max(0, len(self.ledger.spent) - SYNC_PAGE)})]

    def _app_tx(self, msg, now):
        tid = self.ledger.submit_tx(msg["tx"])
        out = [("all", {"t": "tx", "tx": msg["tx"]})]
        for c in msg["tx"]["inputs"]:
            out += self.engine.start(c["id"], 0, now)
        return out if tid else []

    def _app_claim(self, msg, now):
        self.ledger.submit_claim(msg["claim"])
        return [("all", msg)]

    def _app_evidence(self, msg, now):
        self.ledger.add_evidence(msg["proof"])
        return [("all", msg)]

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
        recs = self.ledger.records[k:k + SYNC_PAGE]
        return [("reply", {"t": "registry_records", "from": k, "records": recs})] if recs else []

    def _app_registry_records(self, msg, now):
        k = msg["from"]
        require(integer(k) and type(msg["records"]) is list and len(msg["records"]) <= SYNC_PAGE, "page")
        added = 0
        for i, rec in enumerate(msg["records"]):
            if k + i < self.ledger.reg.step:
                self.ledger._apply_registry(rec)   # compares, halts on conflict
                continue
            if k + i == self.ledger.reg.step:
                self.ledger._apply_registry(rec)
                added += 1
        if added == SYNC_PAGE:
            return [("reply", {"t": "get_registry", "from": self.ledger.reg.step})]
        return []

    def _app_get_coins(self, msg, now):
        k = msg["from"]
        require(integer(k), "from")
        items = sorted(self.ledger.spent.items())[k:k + SYNC_PAGE]
        recs = [{"coin": c, "tx": self.ledger.txs[v["txid"]], "qc": v["qc"]} for c, v in items]
        return [("reply", {"t": "coin_records", "from": k, "records": recs})] if recs else []

    def _app_coin_records(self, msg, now):
        require(type(msg["records"]) is list and len(msg["records"]) <= SYNC_PAGE, "page")
        pending = list(msg["records"])
        progress = True
        while pending and progress:
            progress, rest = False, []
            for r in pending:
                if r.get("coin") in self.ledger.coins:
                    self.ledger._apply_coin(r)
                    progress = True
                else:
                    rest.append(r)
            pending = rest
        if len(msg["records"]) == SYNC_PAGE:
            return [("reply", {"t": "get_coins", "from": msg["from"] + SYNC_PAGE})]
        return []

    def _app_status(self, msg, now):
        return [("reply", {"t": "status_reply", "status": self.status()})]

    def status(self) -> dict:
        led = self.ledger
        return {"name": self.name, "role": self.role(), "seat": self.seat(), "step": led.reg.step,
                "head": led.reg.head, "version": led.reg.s["version"], "halted": dict(led.halted),
                "supply": led.supply(), "registry": led.reg.summary(), "engine": dict(self.engine.stats),
                "mempool": {"tx": len(led.mem_tx), "claims": len(led.mem_claims),
                            "evidence": len(led.mem_evidence), "changes": len(led.mem_change)}}
