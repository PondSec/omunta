"""Development network material.

Generates **insecure, locally generated test keys** for several operators on
one machine. Such a network is explicitly *not* a set of independent
operators. Keys are never written into images; callers decide where each
operator's secrets are stored (one directory or volume per operator).
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field

from .core import genesis as G, messages as M, pq
from .core.certs import ConfigView, qc_message
from .core.params import Params, accelerated


@dataclass
class Operator:
    seat: str
    region: str
    label: str
    guardian_seed: bytes
    payout_seed: bytes
    p2p_seed: bytes
    tags: list = field(default_factory=list)
    endpoint: dict | None = None

    @property
    def guardian_key(self) -> str:
        return pq.public_key(self.guardian_seed)

    @property
    def payout_key(self) -> str:
        return pq.public_key(self.payout_seed)

    @property
    def p2p_key(self) -> str:
        return pq.public_key(self.p2p_seed)

    @property
    def op_id(self) -> str:
        return pq.key_id(self.guardian_key)

    def declaration(self, network: str) -> dict:
        return G.make_declaration(network, self.seat, self.region, self.label, self.guardian_seed,
                                  self.payout_seed, self.p2p_seed, self.tags, self.endpoint)


def layout(sizes: list[int], prefix: str = "r") -> list[tuple[str, str]]:
    out = []
    for i, n in enumerate(sizes):
        for j in range(n):
            out.append((f"{prefix}{i}", f"{prefix}{i}-g{j}"))
    return out


def make_operators(sizes: list[int], endpoints: dict | None = None, tags: dict | None = None) -> list[Operator]:
    ops = []
    for region, seat in layout(sizes):
        ops.append(Operator(seat, region, f"devnet {seat}", os.urandom(32), os.urandom(32), os.urandom(32),
                            (tags or {}).get(seat, []), (endpoints or {}).get(seat)))
    return ops


def make_genesis(ops: list[Operator], *, network: str = "omunta-devnet", params: Params | None = None,
                 start_unix: int | None = None, full_rewards: list | None = None) -> dict:
    params = params or accelerated()
    start = int(time.time()) if start_unix is None else start_unix
    return G.assemble(network, params, start, [o.declaration(network) for o in ops], os.urandom(32).hex(),
                      full_rewards=full_rewards)


def sign_qc(cfg: ConfigView, seeds_by_seat: dict, *, chain, obj, step, parent, view, phase, value, seats=None) -> dict:
    q = {"chain": chain, "obj": obj, "step": step, "parent": parent, "version": cfg.version,
         "config": cfg.digest, "view": view, "phase": phase, "value": value, "sigs": []}
    seats = sorted(seats if seats is not None else cfg.eligible)
    q["sigs"] = [[s, pq.sign(seeds_by_seat[s], qc_message(q))] for s in seats]
    return q


def genesis_service(chain: str, ops: list[Operator], seats=None) -> list:
    chosen = [o for o in ops if seats is None or o.seat in seats]
    return [[o.seat, 0, pq.sign(o.guardian_seed, M.genesis_accept(chain))] for o in sorted(chosen, key=lambda o: o.seat)]
