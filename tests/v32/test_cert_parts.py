import pytest

from epoch_lab import CHAIN, Lab, seed_of
from omunta.core import pq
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


def test_authenticated_source_and_round_bound_downloads(tmp_path):
    cfg = Lab(n0=8, max_candidates_per_region=8, workdir=str(tmp_path)).genesis
    msg = decision_batch.statement(CHAIN, cfg, 10, H(["head"]), [[H([1]), H([2])]])
    sigs = sign(cfg, msg)
    pin, frames = parts.split(cfg, msg, sigs)
    first, other = cfg.view.geometry.seats[:2]
    round_number = 22
    offer = parts.announcement(cfg, msg, round_number, first, len(sigs), pin)
    signature = pq.sign(seed_of(cfg.holders[0]), offer)
    other_offer = parts.announcement(cfg, msg, round_number, other, len(sigs), pin)
    other_signature = pq.sign(seed_of(cfg.holders[1]), other_offer)

    downloads = parts.RoundDownloads(cfg, msg, round_number)
    with pytest.raises(Reject, match="announcement signature"):
        downloads.open(other, len(sigs), pin, signature)
    with pytest.raises(Reject, match="announcement signature"):
        downloads.open(first, len(sigs), H(["wrong pin"]), signature)
    with pytest.raises(Reject, match="announcement signature"):
        parts.RoundDownloads(cfg, msg, round_number + 1).open(first, len(sigs), pin, signature)

    downloads.open(first, len(sigs), pin, signature)
    downloads.open(other, len(sigs), pin, other_signature)
    with pytest.raises(Reject, match="already downloading"):
        downloads.open(first, len(sigs), pin, signature)
    downloads.add(first, frames[0])
    assert downloads.buffered_bytes(first) == len(frames[0])
    assert downloads.buffered_bytes(other) == 0
    with pytest.raises(Reject, match="incomplete"):
        downloads.finish(first)
    with pytest.raises(Reject, match="no download"):
        downloads.add(first, frames[1])

    downloads.open(first, len(sigs), pin, signature)
    for frame in reversed(frames):
        downloads.add(first, frame)
    assert downloads.buffered_bytes(first) <= len(frames) * parts.LIMIT
    assert downloads.finish(first) == sigs
    downloads.add(other, frames[0])
    downloads.abort(other)
    downloads.open(other, len(sigs), pin, other_signature)
    assert downloads.buffered_bytes(other) == 0
    downloads.close()
    with pytest.raises(Reject, match="no download"):
        downloads.add(other, frames[0])
    with pytest.raises(Reject, match="round closed"):
        downloads.open(first, len(sigs), pin, signature)
