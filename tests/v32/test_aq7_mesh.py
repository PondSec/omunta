"""Q7-003: peer discovery in a dense local multi-process mesh."""
import hashlib

import pytest

from omunta.core import pq
from omunta.core.codec import Reject


def test_cached_key_id_preserves_validation():
    pub = pq.public_key(pq.new_seed())
    for _ in range(2):
        assert pq.key_id(pub) == hashlib.sha3_256(bytes.fromhex(pub)).hexdigest()
    for invalid in ([], pub.upper(), pub[:-2], "z" * len(pub)):
        with pytest.raises(Reject):
            pq.key_id(invalid)
