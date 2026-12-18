import asyncio

import pytest

from epoch_lab import CHAIN, Lab, seed_of
from omunta.core import pq
from omunta.core.certs import check_qc, qc_message
from omunta.core.codec import H, MAX_WIRE, Reject, canonical, encode
from omunta.core.registry import REGISTRY
from omunta.node.transport import Conn
from omunta.v32 import cert_parts as parts, decision_batch
from omunta.v32.cert_transfer import CertificateSource, receive_certificate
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
    first, other, spare = cfg.view.geometry.seats[:3]
    round_number = 22
    offer = parts.announcement(cfg, msg, round_number, first, len(sigs), pin)
    signature = pq.sign(seed_of(cfg.holders[0]), offer)
    other_offer = parts.announcement(cfg, msg, round_number, other, len(sigs), pin)
    other_signature = pq.sign(seed_of(cfg.holders[1]), other_offer)
    spare_offer = parts.announcement(cfg, msg, round_number, spare, len(sigs), pin)
    spare_signature = pq.sign(seed_of(cfg.holders[2]), spare_offer)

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
    with pytest.raises(Reject, match="download slots full"):
        downloads.open(spare, len(sigs), pin, spare_signature)
    downloads.add(first, frames[0])
    assert downloads.buffered_bytes(first) == len(frames[0])
    assert downloads.buffered_bytes(other) == 0
    with pytest.raises(Reject, match="incomplete"):
        downloads.finish(first)
    with pytest.raises(Reject, match="no download"):
        downloads.add(first, frames[1])
    downloads.open(spare, len(sigs), pin, spare_signature)
    downloads.abort(spare)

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


@pytest.mark.parametrize("registry", [False, True])
def test_large_certificate_reconnects_over_peer_frames(tmp_path, registry):
    epoch = Lab(n0=48, max_candidates_per_region=48, workdir=str(tmp_path)).genesis
    cfg = epoch.view if registry else epoch
    qc = {"chain": CHAIN, "obj": REGISTRY, "step": 10, "parent": H(["head"]), "version": epoch.view.version,
          "config": epoch.view.digest, "view": 0, "phase": "commit", "value": H(["record"])}
    msg = qc_message(qc) if registry else decision_batch.statement(CHAIN, epoch, 10, H(["head"]), [[H([1]), H([2])]])
    sigs = sign(epoch, msg)
    seat = epoch.view.geometry.seats[0]
    offer = CertificateSource(cfg, msg, 10, seat, seed_of(epoch.holders[0]), sigs)
    if registry:
        lab_pin, _ = parts.split(epoch, msg, sigs)
        assert offer.offer["pin"] != lab_pin
    with pytest.raises(Reject, match="certificate request"):
        offer.respond({"t": "aq7_cert_get", "pin": H(["foreign pin"]), "i": 0})

    async def exchange():
        requests = []
        replies = []
        downloads = parts.RoundDownloads(cfg, msg, 10)

        async def serve(reader, writer):
            peer = Conn(reader, writer, outbound=False, addr=writer.get_extra_info("peername"))
            indices = []
            requests.append(indices)
            try:
                await peer.send(offer.offer)
                for _ in offer.frames:
                    request = await peer.recv(timeout=5)
                    indices.append(request["i"])
                    if len(requests) == 1 and len(indices) == 2:
                        return
                    reply = offer.respond(request)
                    replies.append(len(encode(reply)))
                    await peer.send(reply)
            finally:
                peer.close()
                await writer.wait_closed()

        async def retrieve(address):
            reader, writer = await asyncio.open_connection(*address)
            peer = Conn(reader, writer, outbound=True, addr=address)
            try:
                return await receive_certificate(peer, downloads, seat, timeout=5, resume=registry)
            finally:
                peer.close()
                await writer.wait_closed()

        async with await asyncio.start_server(serve, "127.0.0.1", 0) as server:
            address = server.sockets[0].getsockname()
            with pytest.raises(asyncio.IncompleteReadError):
                await retrieve(address)
            if registry:
                assert downloads.buffered_bytes(seat) == len(offer.frames[0])
                changed = H(["different retry pin"])
                alternative = parts.announcement(cfg, msg, 10, seat, len(sigs), changed)
                with pytest.raises(Reject, match="different retry offer"):
                    downloads.open(seat, len(sigs), changed, pq.sign(seed_of(epoch.holders[0]), alternative), resume=True)
            else:
                with pytest.raises(Reject, match="no download"):
                    downloads.buffered_bytes(seat)
            assembled = await retrieve(address)
            assert assembled == sigs
            if registry:
                check_qc(dict(qc, sigs=assembled), cfg, chain=CHAIN, obj=REGISTRY, step=10,
                         parent=qc["parent"], phase="commit", value=qc["value"])

        assert requests == [[0, 1], list(range(int(registry), len(offer.frames)))]
        assert max(replies) < MAX_WIRE // 2

    asyncio.run(exchange())
