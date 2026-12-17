import pytest

from epoch_lab import CHAIN, Lab
from omunta.core.codec import H, MAX_WIRE, Reject, canonical, encode
from omunta.v32 import cert_parts as parts, decision_batch
from test_decision_batch import sign


def test_large_cert_round_trip():
    cfg = Lab(n0=48, max_candidates_per_region=48).genesis
    msg = decision_batch.statement(CHAIN, cfg, 10, H(["head"]), [[H([1]), H([2])]])
    sigs = sign(cfg, msg)
    with pytest.raises(Reject, match="message too large"):
        encode(sigs)
    pin, frames = parts.split(cfg, msg, sigs)
    assert max(map(len, frames)) <= parts.LIMIT < MAX_WIRE
    with pytest.raises(Reject):
        parts.Receiver(cfg, msg, len(sigs) + 1, pin)
    rx = parts.Receiver(cfg, msg, len(sigs), pin)
    rx.add(frames[0])
    for bad in (frames[0], b"x" * (parts.LIMIT + 1), encode([99, []]), encode([1, []])):
        with pytest.raises(Reject):
            rx.add(bad)
    with pytest.raises(Reject, match="incomplete"):
        rx.finish()
    rx.abort()
    with pytest.raises(Reject, match="closed"):
        rx.add(frames[1])
    fresh = parts.Receiver(cfg, msg, len(sigs), pin)
    for frame in reversed(frames):
        fresh.add(frame)
    assert fresh.finish() == sigs

    altered = canonical(frames[0])
    altered[1][0][1] = sigs[1][1]
    frames[0] = encode(altered)
    for expected, reason in [(pin, "foreign parts"),
                             (parts._pin(cfg, msg, len(sigs), frames), "invalid signature")]:
        rx = parts.Receiver(cfg, msg, len(sigs), expected)
        for frame in frames:
            rx.add(frame)
        with pytest.raises(Reject, match=reason):
            rx.finish()
