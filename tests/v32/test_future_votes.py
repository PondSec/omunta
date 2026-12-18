"""SCALE-001i: early signed votes at the normal AQ7 commit collector."""
from types import SimpleNamespace

import pytest

from epoch_lab import CHAIN, Lab, seed_of
from omunta.consensus import engine as consensus
from omunta.consensus.engine import Ctx, Engine, leader
from omunta.consensus.signer import Signer
from omunta.core import pq
from omunta.core.certs import qc_message
from omunta.core.codec import H
from omunta.core.registry import REGISTRY


@pytest.mark.parametrize("per_region", [8, 12, 16])
def test_early_commit_votes_at_aq7_collector(tmp_path, per_region):
    cfg = Lab(n0=per_region, max_candidates_per_region=per_region, workdir=str(tmp_path)).genesis
    context = Ctx(REGISTRY, 1, H(["parent"]), cfg.view, "registry")
    key = context.obj, context.step
    seats = dict(zip(cfg.view.geometry.seats, cfg.holders, strict=True))
    collector = leader(cfg.view, *key, 0)
    body = {"proposal": "certified value"}
    value = H(body)
    decisions = []
    ready = False

    def lookup(obj, step):
        return context if ready and (obj, step) == key else None

    def validate(obj, step, proposed_body, successor_ready, now, fresh):
        assert (obj, step) == key
        assert proposed_body == body and successor_ready is None
        return H(proposed_body)

    host = SimpleNamespace(chain=CHAIN, context=lookup, config=lambda version: cfg.view,
                           is_future=lambda *args: args == key and not ready,
                           proposal=lambda *args: None, prior_vote=lambda *args: None,
                           record_service_vote=lambda vote: None, validate=validate,
                           decided=lambda *args: decisions.append(args))
    signer = Signer(":memory:", seed_of(seats[collector]), CHAIN)
    try:
        engine = Engine(host, signer)
        fields = engine._vote_fields(context, 0, "commit", value)
        message_to_sign = qc_message(fields)
        messages = []
        for seat, holder in seats.items():
            vote = dict(fields, seat=seat, sig=pq.sign(seed_of(holder), message_to_sign))
            messages.append({"t": "vote", "vote": vote})
        invalid = {"t": "vote", "vote": dict(messages[0]["vote"], sig=messages[1]["vote"]["sig"])}
        assert engine.handle(invalid, now=0) == []
        for message in messages:
            assert engine.handle(message, now=0) == []
            assert engine.handle(message, now=0) == []
        assert engine.buffered == len(messages) + 1
        assert engine.buffer[key] == [invalid]
        assert engine.stats["future_buffer_peak"] == len(messages) + 1
        assert engine.stats["future_buffer_dropped"] == 0

        ready = True
        instance = engine._get(*key)
        instance.proposals[0] = (body, None, value)
        engine.start(*key, now=1)
        assert engine.buffered == 0
        [(obj, step, decided, _, qc)] = decisions
        assert (obj, step, decided) == (*key, body)
        assert cfg.view.geometry.satisfied(seat for seat, _ in qc["sigs"])
    finally:
        signer.close()


def test_full_future_buffer_does_not_allocate_rejected_instances(monkeypatch):
    monkeypatch.setattr(consensus, "MAX_BUFFER", 1)
    host = SimpleNamespace(chain=CHAIN, context=lambda *_: None, is_future=lambda *_: True)
    engine = Engine(host, None)
    for step in (1, 2, 3):
        engine.handle({"t": "vote", "vote": {"obj": REGISTRY, "step": step}}, now=0)
    assert engine.buffered == 1
    assert set(engine.buffer) == {(REGISTRY, 1)}
    assert engine.stats["future_buffer_dropped"] == 2


def test_obsolete_future_instances_release_their_budget():
    current = 0
    key = REGISTRY, 1
    host = SimpleNamespace(chain=CHAIN, context=lambda *_: None, wanted=lambda _: [],
                           is_future=lambda _, step: step > current)
    engine = Engine(host, None)
    engine.handle({"t": "vote", "vote": {"obj": REGISTRY, "step": 1}}, now=0)
    engine.early_registry_commits[key] = {"r0-g0": {"t": "vote"}}
    engine.buffered += 1
    engine.tick(1)
    assert engine.buffered == 2
    current = 2
    engine.tick(2)
    assert engine.buffered == 0
    assert not engine.buffer and not engine.early_registry_commits
