"""No-Mercy discipline, recycling and conservation in the registry."""
import os

import pytest

from omunta.core import evidence as ev, messages as M, pq
from omunta.core.codec import Reject
from omunta.core.registry import REGISTRY
from helpers import Driver


def conflicting_commits(d, op, step=5, view_a=0, view_b=3, phase_b="commit"):
    cfg = d.reg.config()
    base = {"chain": d.chain, "obj": REGISTRY, "step": step, "parent": "11" * 32,
            "version": cfg.version, "config": cfg.digest, "phase": "commit"}
    a = dict(base, view=view_a, value="aa" * 32)
    b = dict(base, view=view_b, value="bb" * 32, phase=phase_b)
    sa = pq.sign(op.guardian_seed, ev.message(a))
    sb = pq.sign(op.guardian_seed, ev.message(b))
    return ev.make(op.guardian_key, a, sa, b, sb)


def test_view_change_votes_are_not_fraud():
    d = Driver((4,))
    p = conflicting_commits(d, d.ops[0], phase_b="prepare")
    p["a"]["vote"]["phase"] = "prepare"
    p["a"]["sig"] = pq.sign(d.ops[0].guardian_seed, ev.message(p["a"]["vote"]))
    with pytest.raises(Reject, match="not a forbidden"):
        ev.verify(p, d.chain)


def test_conviction_confiscates_locked_reserve_into_pool_without_burn():
    d = Driver((4,))
    d.run_rounds(3)
    victim = d.ops[1]
    before = d.reg.summary()
    locked = d.reg.s["ops"][victim.op_id]["locked"]
    avail = d.reg.s["ops"][victim.op_id]["available"]
    proof = conflicting_commits(d, victim)
    eff = d.apply(d.body(round_=False, evidence=[proof]))
    s = d.reg.summary()
    assert eff["convictions"][0]["confiscated"] == locked > 0
    assert s["pool"] == locked and s["burned"] == 0
    assert s["issued"] == before["issued"]                       # supply unchanged
    assert d.reg.s["ops"][victim.op_id]["available"] == avail    # unlocked credit not seized
    assert victim.op_id in s["banned"]
    assert "r0-g1" not in d.reg.config().eligible                # cannot authorize
    assert d.reg.config().geometry.flat == 3                     # threshold unchanged
    with pytest.raises(Reject, match="replay|already"):
        d.apply(d.body(round_=False, evidence=[proof]))


def test_banned_guardian_service_not_counted_and_rewards_forfeited():
    d = Driver((4,))
    d.run_rounds(1)
    victim = d.ops[2]
    d.apply(d.body(round_=False, evidence=[conflicting_commits(d, victim)]))
    minted = d.reg.s["ops"][victim.op_id]["minted"]
    d.run_rounds(2)
    assert d.reg.s["ops"][victim.op_id]["minted"] == minted


def test_recycling_pays_back_exactly_over_horizon_with_conservation():
    d = Driver((4,))
    d.run_rounds(4)
    victim = d.ops[3]
    d.apply(d.body(round_=False, evidence=[conflicting_commits(d, victim)]))
    pool0 = d.reg.s["pool"]
    R = d.reg.params.recycle_rounds
    d.run_rounds(R + 2)
    s = d.reg.summary()
    # the banned seat's quota stays in the pool (not reassigned to others)
    assert 0 < s["pool"] < pool0
    assert s["recycled"] + s["pool"] == pool0
    d.reg.check_invariants()


def test_random_accusation_without_valid_signature_has_no_effect():
    d = Driver((4,))
    d.run_rounds(1)
    p = conflicting_commits(d, d.ops[0])
    p["b"]["sig"] = os.urandom(3309).hex()
    for _ in range(50):
        with pytest.raises(Reject):
            d.apply(d.body(round_=False, evidence=[p]))
    assert d.reg.summary()["banned"] == []


def test_evidence_from_unknown_key_rejected():
    d = Driver((4,))
    stranger = type("X", (), {})()
    stranger.guardian_seed = os.urandom(32)
    stranger.guardian_key = pq.public_key(stranger.guardian_seed)
    with pytest.raises(Reject, match="not a guardian key"):
        d.apply(d.body(round_=False, evidence=[conflicting_commits(d, stranger)]))
