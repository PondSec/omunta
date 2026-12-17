"""ECON-001b (part): atom-exact conservation across a halving and a replay restart.

Covers: scheduled = sum of rewards of certified rounds across the first
halving, issued + unissued = scheduled, the registry money identity, missed
service (unearned shares stay unissued, never burned or redistributed) and a
restart by deterministic replay from genesis. Not yet covered here:
guardian changes, recovery from checkpoints (see TODO.md ECON-001b).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "v19"))

from helpers import Driver  # noqa: E402

from omunta.core import params as P  # noqa: E402
from omunta.core.registry import Registry, step_value  # noqa: E402


def money(reg):
    s = reg.s
    ops = s["ops"].values()
    held = sum(o["available"] + o["locked"] for o in ops)
    backlog = sum(st["fee_ready"] for st in s["seats"].values())
    return s["issued"] + s["absorbed_fees"], s["claimed"] + s["pool"] + held + backlog


def test_conservation_across_halving_and_replay():
    d = Driver((4,), params=P.accelerated())
    bodies = []

    def step(**kw):
        b = d.body(**kw)
        d.apply(b)
        bodies.append(b)

    for _ in range(3):
        step()
    certified = [0, 1, 2]
    step(slot=P.HALVING_INTERVAL - 3)
    certified.append(P.HALVING_INTERVAL - 3)
    for i in range(6):
        seats = sorted(d.reg.config().eligible)[:3] if i % 2 else None   # one seat misses service
        step(seats=seats)
        certified.append(d.slot)
    s = d.reg.s
    assert s["scheduled"] == sum(P.reward(x) for x in certified)
    assert P.reward(certified[-1]) == P.reward(certified[4]) // 2          # crossed the halving
    assert s["issued"] + s["unissued"] == s["scheduled"]
    assert s["unissued"] > 0                                               # missed shares stay unissued
    lhs, rhs = money(d.reg)
    assert lhs == rhs
    d.reg._check(s)                                                        # full registry invariants

    fresh = Registry(d.g)                                                  # restart: replay from genesis
    for b in bodies:
        fresh.apply(b, step_value(b), None)
    assert fresh.s == d.reg.s
    assert money(fresh) == money(d.reg)
