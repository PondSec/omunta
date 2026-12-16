"""H1 (signer part): a frozen signer releases no coin vote for the frozen
configuration, survives restarts, and only signs freeze reports afterwards."""
import pytest

from omunta.consensus.signer import Signer, SignOnceViolation
from omunta.core import pq
from omunta.core.codec import Reject
from omunta.core.registry import REGISTRY
from omunta.ocgp import messages as OM

CHAIN = "ab" * 32


def vote(obj, version, phase="prepare", view=0, value="cd" * 32):
    return {"chain": CHAIN, "obj": obj, "step": 0, "parent": "ee" * 32, "version": version,
            "config": "ff" * 32, "view": view, "phase": phase, "value": value}


def test_freeze_blocks_coin_votes_persistently(tmp_path):
    seed = pq.new_seed()
    path = str(tmp_path / "s.db")
    s = Signer(path, seed, CHAIN)
    coin = "11" * 32
    high = {"view": 0, "value": "cd" * 32, "version": 2}
    s.vote(vote(coin, 2), high=high, high_body={"body": 1, "ready": None})
    states = s.freeze_coins(2)
    assert [(o, st) for o, st, _, _ in states] == [(coin, 0)]
    with pytest.raises(SignOnceViolation, match="frozen"):
        s.vote(vote("22" * 32, 2))
    with pytest.raises(SignOnceViolation, match="frozen"):
        s.vote(vote(coin, 1, view=3))
    # registry votes of the frozen configuration continue (seal and handover steps)
    s.vote(vote(REGISTRY, 2))
    # the identical journalled vote may be returned again (reveals nothing new)
    assert s.vote(vote(coin, 2))
    s.close()
    s = Signer(path, seed, CHAIN)
    with pytest.raises(SignOnceViolation, match="frozen"):
        s.vote(vote("33" * 32, 2))
    s.vote(vote("33" * 32, 3))  # the next configuration may vote


def test_freeze_report_only_after_freezing(tmp_path):
    s = Signer(str(tmp_path / "s.db"), pq.new_seed(), CHAIN)
    m = OM.freeze_report(CHAIN, 4, "00" * 32, 9, "11" * 32, [])
    with pytest.raises(Reject, match="before freezing"):
        s.sign_ocgp(m)
    s.freeze_coins(4)
    assert pq.verify(s.public, m, s.sign_ocgp(m))
    with pytest.raises(Reject, match="domain"):
        s.sign_ocgp(["OMUNTA/v0.19", CHAIN, "vote"])
    with pytest.raises(Reject, match="chain"):
        s.sign_ocgp([OM.D_ENDORSEMENT, "99" * 32])


def test_freeze_retains_precommit_qc_even_without_prepare(tmp_path):
    seed = pq.new_seed()
    path = str(tmp_path / "witness.db")
    obj = "22" * 32
    # The Engine has already verified the QC before calling the signer.
    lock = vote(obj, 0, "precommit")
    body = {"body": {"tx": "test fixture"}, "ready": None}
    signer = Signer(path, seed, CHAIN)
    signer.vote(vote(obj, 0, "commit"),
                lock={"view": 0, "value": lock["value"]}, commit_witness=(lock, body))
    signer.close()
    signer = Signer(path, seed, CHAIN)
    try:
        assert signer.load_state(obj, 0)["high"] is None
        assert signer.freeze_coins(0) == [(obj, 0, lock, body)]
    finally:
        signer.close()
