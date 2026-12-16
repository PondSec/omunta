"""Shared fixtures for v0.19 tests: a registry driven with real ML-DSA
service signatures, without the networked consensus engine."""
from omunta import devnet
from omunta.core import messages as M, pq
from omunta.core.registry import REGISTRY, Registry, step_value


class Driver:
    def __init__(self, sizes=(4,), params=None, start=1_000_000):
        self.ops = devnet.make_operators(list(sizes))
        self.g = devnet.make_genesis(self.ops, params=params, start_unix=start)
        self.reg = Registry(self.g)
        self.chain = self.reg.chain
        self.by_seat = {o.seat: o for o in self.ops}
        self.slot = -1
        self.extra_seeds = {}   # op id -> current guardian seed (rotations, candidates)

    def seed_of_seat_key(self, cfg, seat):
        key = cfg.key_of[seat]
        for o in self.ops:
            if o.guardian_key == key:
                return o.guardian_seed
        for seed in self.extra_seeds.values():
            if pq.public_key(seed) == key:
                return seed
        raise KeyError(seat)

    def service(self, seats=None):
        last = self.reg.s["last"]
        if last is None:
            cfg = self.reg.config()
            chosen = sorted(s for s in cfg.eligible if seats is None or s in seats)
            return [[s, 0, pq.sign(self.seed_of_seat_key(cfg, s), M.genesis_accept(self.chain))] for s in chosen]
        cfg = self.reg.config(last["version"])
        chosen = sorted(s for s in cfg.eligible if seats is None or s in seats)
        out = []
        for s in chosen:
            m = M.vote(self.chain, REGISTRY, last["step"], last["parent"], last["version"], last["config"], 0,
                       "commit", last["value"])
            out.append([s, 0, pq.sign(self.seed_of_seat_key(cfg, s), m)])
        return out

    def body(self, round_=True, seats=None, evidence=(), fees=(), claims=(), change=None, slot=None,
             issued_at=None, probation=()):
        rnd = None
        if round_:
            sl = self.slot + 1 if slot is None else slot
            rnd = {"slot": sl, "issued_at": sl if issued_at is None else issued_at,
                   "service": self.service(seats), "probation": list(probation)}
        return {"chain": self.chain, "step": self.reg.step, "parent": self.reg.head,
                "version": self.reg.s["version"], "round": rnd, "evidence": list(evidence),
                "fees": list(fees), "claims": list(claims), "change": change}

    def apply(self, body, ready=None):
        eff = self.reg.apply(body, step_value(body), ready)
        if body["round"] is not None:
            self.slot = body["round"]["slot"]
        return eff

    def run_rounds(self, k, seats=None):
        for _ in range(k):
            self.apply(self.body(seats=seats))


def ready_sigs(d, body, extra_seeds=()):
    """READY signatures of the successor configuration for ``body``."""
    from omunta.core.certs import ready_message
    from omunta.core.registry import step_value
    cfg = d.reg.successor(body)
    m = ready_message(d.chain, body["step"], body["parent"], step_value(body), cfg)
    out = []
    for seat in sorted(cfg.eligible):
        out.append([seat, pq.sign(d.seed_of_seat_key(cfg, seat), m)])
    return out
