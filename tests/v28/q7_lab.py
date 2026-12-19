"""Shared harness for the v0.28 Q7 tests: real Registry, Ledger (SQLite),
ML-DSA signatures. Signatures are produced by the test (scripted signers);
every certificate still goes through ``check_qc`` / ``check_ready`` / the
seal rule of the configuration it names.

Controlled scenario (Labor 6.2): 7 regions x 4 seats, six admitted
replacement candidates (two in each of r0, r1, r2), ``rotation_k=2`` and two
admissions per election. The failed seats are chosen to match the seats the
deterministic plan replaces. Test parameters (all genesis-pinned and inside
their allowed ranges): qualification minima 0 (no service history in a
registry-only test) and, for the cohort-capped profiles, ``cohort_rounds=1``
so that the six candidates are distinct cohorts. The cohort cap itself (one
seat per cohort) stays enforced. Automatic elections without these settings
are covered by the network tests.
"""
from __future__ import annotations

from omunta.core import coins, messages, pq
from omunta.core.certs import qc_message
from omunta.core.codec import Reject
from omunta.core.registry import REGISTRY, step_value
from omunta.ledger import Ledger
from ocgp_world import World

PREFIX_ROUNDS = 19


def down_seats(pattern: str) -> set:
    """'2220000' -> seats g0..g(k-1) of region i are down."""
    return {f"r{i}-g{j}" for i, x in enumerate(pattern) for j in range(int(x))}


class SignedLab:
    def __init__(self, profile: str, path: str, *, rotation_k=2, admissions=2, candidates=(0, 1, 2)):
        kw = dict(rotation_k=rotation_k, admissions_per_election=admissions)
        if profile in ("v26-decentralized", "v28-q7", "v32-aq7-live"):
            kw["cohort_rounds"] = 1
        self.w = World((4,) * 7, full=0, profile=profile, **kw)
        self.path = path
        self.led = Ledger(self.w.genesis, path)
        self.w.reg = self.led.reg
        self.apps = [self.w.new_applicant(f"r{i}") for i in candidates for _ in range(2)]
        self.owner_seed = pq.new_seed()
        self.owner = pq.key_id(pq.public_key(self.owner_seed))
        self.restarts = 0

    # ----------------------------------------------------------- signing
    @property
    def chain(self):
        return self.w.chain

    def certificate(self, body, seats=None, cfg=None, *, phase="commit", key_override=None):
        cfg = cfg or self.w.reg.config()
        q = dict(chain=self.chain, obj=REGISTRY, step=body["step"], parent=body["parent"], version=cfg.version,
                 config=cfg.digest, view=0, phase=phase, value=step_value(body))
        m = qc_message(q)
        seeds = self.w.seat_seeds(cfg)
        seats = sorted(cfg.eligible if seats is None else seats)
        q["sigs"] = [[s, pq.sign((key_override or {}).get(s, seeds[s]), m)] for s in seats]
        return q

    def enact(self, body, seats=None, ready=None):
        return self.led._apply_registry(dict(body=body, ready=ready, qc=self.certificate(body, seats)))

    def step(self, change=None, claim=None, seats=None, ready=None):
        b = self.w.base(change, self.w.round_body())
        if claim:
            b["claims"] = [claim]
        return self.enact(b, seats, ready)

    def reopen(self):
        self.led.close()
        self.led = Ledger(self.w.genesis, self.path)
        self.w.reg = self.led.reg
        self.restarts += 1
        assert not self.led.halted and self.led.supply()["conserved"]

    # ----------------------------------------------------------- history
    def prepare(self, rounds=PREFIX_ROUNDS):
        """Signed history from genesis: admissions, one claim of 2 x 100 atoms."""
        self.step()
        for a in self.apps:
            ch, h = self.w.application(a)
            self.step(ch)
            self.step(dict(kind="admit", app=h, endorsements=self.w.endorse(h, a["cid"])))
        founder = self.w.ops[-1]
        outputs = [dict(amount=100, owner=self.owner)] * 2
        claim = dict(op=founder.op_id, nonce=0, outputs=outputs,
                     sig=pq.sign(founder.payout_seed, messages.claim(self.chain, founder.op_id, 0, outputs)))
        self.step(claim=claim)
        while self.w.reg.s["rounds"] < rounds:
            self.step()
        assert len(self.led.coins) == 2
        return sorted(self.led.coins.values(), key=lambda c: c["id"])

    # ----------------------------------------------------------- coins
    def payment(self, inputs, amount=199, fee=1, nonce="02"):
        tx = coins.make_tx(self.chain, inputs, [dict(owner=self.owner, amount=amount, memo=None)], fee, nonce * 16)
        return coins.sign_tx(tx, {self.owner: self.owner_seed})

    def coin_qc(self, coin, phase, cfg, seats, txid):
        q = dict(chain=self.chain, obj=coin["id"], step=0, parent=coins.coin_digest(coin), version=cfg.version,
                 config=cfg.digest, view=0, phase=phase, value=txid)
        m = qc_message(q)
        seeds = self.w.seat_seeds(cfg)
        q["sigs"] = [[s, pq.sign(seeds[s], m)] for s in sorted(seats)]
        return q


def rejects(action) -> str:
    try:
        action()
    except Reject as e:
        return str(e)
    raise AssertionError("unexpected acceptance")
