"""Q7-003a: durable successor readiness after a certified seal."""
import pytest

from omunta.consensus.signer import Signer, SignOnceViolation
from omunta.core import messages as M, pq
from omunta.core.codec import Reject


def test_resize_ready_survives_restart(tmp_path):
    path = str(tmp_path / "votes.db")
    seed, chain = pq.new_seed(), "01" * 32
    msg = M.ready(chain, 42, "02" * 32, "03" * 32, 2, "04" * 32)
    signer = Signer(path, seed, chain)
    signature = signer.sign_resize_ready(msg)
    signer.close()
    signer = Signer(path, seed, chain, create=False)
    try:
        assert signer.sign_resize_ready(msg) == signature
        assert pq.verify(signer.public, msg, signature)
        for index in (4, 5, 6, 7):
            other = msg.copy()
            other[index] = 3 if index == 6 else "05" * 32
            with pytest.raises(SignOnceViolation):
                signer.sign_resize_ready(other)
        with pytest.raises(Reject):
            signer.sign_resize_ready(M.ready("ff" * 32, *msg[3:]))
        msg[3] += 1
        assert pq.verify(signer.public, msg, signer.sign_resize_ready(msg))
    finally:
        signer.close()
