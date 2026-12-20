"""WAN-003: one registry step, real signed messages, staggered local deadlines."""
from collections import deque
from dataclasses import replace
from types import SimpleNamespace

import pytest

from epoch_lab import CHAIN, Lab, seed_of
from omunta.consensus.engine import Ctx, Engine
from omunta.consensus.signer import Signer
from omunta.core.codec import H
from omunta.core.registry import REGISTRY


@pytest.mark.parametrize("gap", [0, 1, 2, 4, None])
def test_rejoin_staggered_registry(tmp_path, gap):
    genesis = Lab(max_candidates_per_region=4, workdir=str(tmp_path)).genesis
    seats = dict(zip(genesis.view.geometry.seats, genesis.holders, strict=True))
    active = [s for n, s in enumerate(seats) if n % 4 and n != 1]
    early = {active[n] for n in (0, 1, 2, 9, 14, 15, 17)}
    cfg = replace(genesis.view, eligible=frozenset(active))
    assert len(active) == 20 and cfg.geometry.satisfied(active)
    ctx = Ctx(REGISTRY, 426, H(["parent"]), cfg, "registry")
    key = ctx.obj, ctx.step
    decisions = []
    host = SimpleNamespace(chain=CHAIN, is_future=lambda *a: False, context=lambda *a: ctx, config=lambda version: cfg,
                           params=SimpleNamespace(cooperative=False), wanted=lambda now: [key],
                           proposal=lambda *a: ({"time": a[-1]}, None), prior_vote=lambda *a: None,
                           record_service_vote=lambda vote: None, validate=lambda *a, **kw: H(a[2]),
                           decided=lambda *a: decisions.append(a))
    engines = {}
    queue = deque()
    try:
        for seat in active:
            signer = Signer(":memory:", seed_of(seats[seat]), CHAIN)
            local = host
            if gap is None:
                # A stale queue starts seven timers before the next 300 s slot.
                local = SimpleNamespace(**vars(host))
                local.wanted = lambda now, s=seat: [key] if s in early or now >= 300 else []
                local.proposal = lambda obj, step, now: ({"time": now}, None) if now >= 300 else None
            else:
                signer.enter_view(*key, 18 + gap if seat in early else 18)
            engines[seat] = Engine(local, signer, base_timeout=8 if gap is None else 1)
        for now in range(0, 1601 if gap is None else 145, 4):
            for seat, engine in engines.items():
                queue.extend((seat, dst, msg) for dst, msg in engine.tick(now))
            while queue:
                source, dst, msg = queue.popleft()
                for seat in active if dst == "guardians" else [dst]:
                    if seat != source and seat in engines:
                        out = engines[seat].handle(msg, now)
                        queue.extend((seat, d, m) for d, m in out)
            if decisions:
                break
        assert len(decisions) == len(active)
        if gap != 0:
            assert any(e.stats.get("registry_waits") for e in engines.values())
        assert len({H(d[2]) for d in decisions}) == 1
        for *_, qc in decisions:
            assert cfg.geometry.satisfied(s for s, _ in qc["sigs"])
    finally:
        for engine in engines.values():
            engine.signer.close()


def test_isolated_guardian_waits_only_once(tmp_path):
    genesis = Lab(max_candidates_per_region=4, workdir=str(tmp_path)).genesis
    cfg = genesis.view
    ctx = Ctx(REGISTRY, 426, H(["parent"]), cfg, "registry")
    host = SimpleNamespace(chain=CHAIN, context=lambda *a: ctx, wanted=lambda now: [(REGISTRY, 426)])
    signer = Signer(":memory:", seed_of(genesis.holders[0]), CHAIN)
    try:
        signer.enter_view(REGISTRY, 426, 20)
        engine = Engine(host, signer, base_timeout=1)
        engine.tick(0)
        instance = engine.inst[REGISTRY, 426]
        engine.tick(16)
        assert instance.view == 20
        assert instance.deadline == 32
        engine.tick(32)
        assert instance.view == 21
        assert engine.stats["registry_waits"] == 1
    finally:
        signer.close()
