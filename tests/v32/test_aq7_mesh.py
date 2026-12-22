"""Q7-003: peer discovery in a dense local multi-process mesh."""
import hashlib
import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from omunta.core import pq
from omunta.core.codec import Reject, encode
from omunta.node import bootstrap as B, p2p


def test_endpoint_relay_is_bounded_and_authenticated():
    seed = pq.new_seed()
    announcement = B.announce("chain", seed, "127.1.0.1", 9645, 1, time.time())
    source = Mock()
    peers = {str(i): Mock() for i in range(56)}
    peers["source"] = source
    node = SimpleNamespace(chain="chain", key="self", allow_private=True, allow_loopback=True,
                           registry_view=lambda: ({}, set()), addrbook=B.AddressBook(None),
                           stats={"announcements": 0}, conns=peers, routing="v24", fanout=4,
                           _penalise=Mock())
    p2p.P2P._endpoint(node, source, dict(announcement, sig="00"))
    node._penalise.assert_called_once()
    assert not node.addrbook.ann
    for _ in range(2):
        p2p.P2P._endpoint(node, source, announcement)
    assert sum(c.enqueue.call_count for c in peers.values()) == 4
    source.enqueue.assert_not_called()
    for c in peers.values():
        if c.enqueue.called:
            c.enqueue.assert_called_once_with(announcement, encode(announcement))


def test_cached_key_id_preserves_validation():
    pub = pq.public_key(pq.new_seed())
    for _ in range(2):
        assert pq.key_id(pub) == hashlib.sha3_256(bytes.fromhex(pub)).hexdigest()
    for invalid in ([], pub.upper(), pub[:-2], "z" * len(pub)):
        with pytest.raises(Reject):
            pq.key_id(invalid)
