"""Registry-level harness for v23-cooperative tests (no network).

Keeps the seeds of every credential so tests can sign as founders, members
and successors. Every step is applied exactly as a certified step would be:
``Registry.apply`` with a commit QC from the current configuration checked by
the caller (here: produced by the harness) and READY where required.
"""
from __future__ import annotations

import os

from omunta import devnet
from omunta.core import messages as M, params as P, pq
from omunta.core.certs import ready_message
from omunta.core.registry import REGISTRY, Registry, step_value
from omunta.ocgp import messages as OM


class World:
    def __init__(self, sizes=(4,), *, full=1, **ocgp):
        ocgp.setdefault("qualification_min_rounds", 0)
        ocgp.setdefault("qualification_min_tasks", 0)
        self.params = P.cooperative(15, **ocgp)
        self.ops = devnet.make_operators(list(sizes))
        roster = [dict(service_key=pq.public_key(pq.new_seed()), payout_key=pq.public_key(pq.new_seed()))
                  for _ in range(full)]
        self.genesis = devnet.make_genesis(self.ops, params=self.params, start_unix=1000, full_rewards=roster)
        self.reg = Registry(self.genesis)
        self.chain = self.reg.chain
        self.seed = {o.op_id: o.guardian_seed for o in self.ops}  # credential -> guardian seed
        self.payout = {o.op_id: o.payout_seed for o in self.ops}
        self.slot = -1

    # ------------------------------------------------------------- keys
    def seat_seeds(self, cfg=None):
        cfg = cfg or self.reg.config()
        by_key = {pq.public_key(seed): seed for seed in self.seed.values()}
        return {seat: by_key[key] for seat, key in cfg.keys if key in by_key}

    def base(self, change=None, rnd=None):
        s = self.reg.s
        return {"chain": self.chain, "step": s["step"], "parent": s["head"], "version": s["version"],
                "round": rnd, "evidence": [], "fees": [], "claims": [], "change": change}

    def service(self):
        s = self.reg.s
        last = s["last"]
        if last is None:
            cfg = self.reg.config()
            msg = M.genesis_accept(self.chain)
        else:
            cfg = self.reg.config(last["version"])
            msg = M.vote(self.chain, REGISTRY, last["step"], last["parent"], last["version"], last["config"],
                         0, "commit", last["value"])
        seeds = self.seat_seeds(cfg)
        return [[seat, 0, pq.sign(seeds[seat], msg)] for seat in sorted(cfg.eligible) if seat in seeds]

    def round_body(self):
        self.slot = max(self.slot, self.reg.s["last_slot"]) + 1
        return {"slot": self.slot, "issued_at": self.slot, "service": self.service(), "probation": [],
                "full_service": []}

    def apply(self, body, ready=None):
        value = step_value(body)
        return self.reg.apply(body, value, ready)

    def step(self, change=None, *, with_round=True, ready=None):
        body = self.base(change, self.round_body() if with_round else None)
        if change is not None and ready is None:
            eff = self.reg.preview(body, None, skip_ready=True)[1]
            if eff["needs_ready"]:
                ready = self.ready(body)
        return self.apply(body, ready)

    def rounds(self, n):
        for _ in range(n):
            self.step()

    def until_round(self, r):
        while self.reg.s["rounds"] < r:
            self.step()

    def ready(self, body, signers=None):
        cfg = self.reg.successor(body)
        seeds = self.seat_seeds(cfg)
        m = ready_message(self.chain, body["step"], body["parent"], step_value(body), cfg)
        seats = sorted(signers if signers is not None else (s for s in cfg.eligible if s in seeds))
        return [[seat, pq.sign(seeds[seat], m)] for seat in seats]

    # ------------------------------------------------------ applications
    def new_applicant(self, region="r0", label="member"):
        g, p, n = pq.new_seed(), pq.new_seed(), pq.new_seed()
        keys = {"guardian": pq.public_key(g), "payout": pq.public_key(p), "p2p": pq.public_key(n)}
        cid = pq.key_id(keys["guardian"])
        self.seed[cid] = g
        self.payout[cid] = p
        return {"cid": cid, "seeds": {"guardian": g, "payout": p, "p2p": n}, "keys": keys, "region": region,
                "label": label}

    def application(self, a, *, credential=None, expires=None, head=None, epoch=None):
        s = self.reg.s
        body = {"credential": credential, "region": a["region"], "keys": a["keys"], "endpoint": None,
                "label": a["label"], "registry_head": s["head"] if head is None else head,
                "epoch": s["ocgp"]["election"] if epoch is None else epoch,
                "expires": s["rounds"] + 10 if expires is None else expires, "service": None, "disclosure": None}
        m = OM.application(self.chain, body)
        sigs = {k: pq.sign(a["seeds"][k], m) for k in ("guardian", "payout", "p2p")}
        return {"kind": "apply", "application": body, "sigs": sigs}, OM.application_hash(self.chain, body)

    def endorse(self, app_hash, cid, decision="accept", seats=None, reason="ok", cfg=None, expires=None):
        cfg = cfg or self.reg.config()
        seeds = self.seat_seeds(cfg)
        exp = self.reg.s["rounds"] + 5 if expires is None else expires
        seats = sorted(seats if seats is not None else cfg.eligible)
        out = []
        for seat in seats:
            m = OM.endorsement(self.chain, cfg.version, cfg.digest, app_hash, cid, decision, reason, exp)
            out.append([seat, reason, exp, pq.sign(seeds[seat], m)])
        return out

    def admit(self, region="r0", seats=None):
        a = self.new_applicant(region)
        ch, h = self.application(a)
        self.step(ch)
        self.step({"kind": "admit", "app": h, "endorsements": self.endorse(h, a["cid"], seats=seats)})
        return a["cid"]

    # --------------------------------------------------------- handover
    def freeze_report(self, seat, claims, cfg=None):
        cfg = cfg or self.reg.config()
        fz = self.reg.s["ocgp"]["freeze"]
        m = OM.freeze_report(self.chain, cfg.version, cfg.digest, fz["step"], fz["plan"], claims)
        return [seat, claims, pq.sign(self.seat_seeds(cfg)[seat], m)]

    def execute_plan(self, reporters=None, claims=None, proofs=None):
        """freeze -> seal -> handover for the due plan. Returns effects."""
        o = self.reg.s["ocgp"]
        plan = o["plan"]
        assert plan is not None, o["halt"]
        self.step({"kind": "freeze", "plan": plan["hash"]})
        cfg = self.reg.config()
        reporters = sorted(reporters if reporters is not None else cfg.eligible)
        reports = [self.freeze_report(seat, (claims or {}).get(seat, [])) for seat in reporters]
        self.step({"kind": "seal", "plan": plan["hash"], "reports": reports, "proofs": proofs or []})
        return self.step({"kind": "handover", "plan": plan["hash"]})


def random_hex(n=32):
    return os.urandom(n).hex()
