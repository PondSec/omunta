import pytest

from omunta.core import messages as M, params as P, pq
from omunta.core.codec import Reject
from helpers import Driver


def test_first_round_pays_54_46_to_serving_seats_only():
    d = Driver((4,))
    eff = d.apply(d.body(seats={"r0-g0", "r0-g1", "r0-g2"}))
    s = d.reg.summary()
    assert eff["round"]["reward"] == 20 * P.ATOMS
    assert s["issued"] == 15 * P.ATOMS and s["unissued"] == 5 * P.ATOMS
    o = d.reg.s["ops"][d.by_seat["r0-g0"].op_id]
    assert o["minted"] == 5 * P.ATOMS
    assert o["locked"] == 5 * P.ATOMS * 46 // 100 and o["available"] == 5 * P.ATOMS * 54 // 100
    d.reg.check_invariants()


def test_duplicate_or_old_slot_rejected():
    d = Driver((4,))
    d.apply(d.body())
    with pytest.raises(Reject, match="slot"):
        d.apply(d.body(slot=0))


def test_catch_up_bounded_two_rounds_per_slot():
    d = Driver((4,))
    d.apply(d.body(slot=0, issued_at=3))
    d.apply(d.body(slot=1, issued_at=3))
    with pytest.raises(Reject, match="too many rounds"):
        d.apply(d.body(slot=2, issued_at=3))
    with pytest.raises(Reject, match="catch-up window"):
        d.apply(d.body(slot=2, issued_at=2 + d.reg.params.catchup_window + 1))


def test_claim_converts_credit_atomically_and_nonce_blocks_replay():
    d = Driver((4,))
    d.run_rounds(2)
    op = d.ops[0]
    o = d.reg.s["ops"][op.op_id]
    amount = o["available"]
    outs = [{"owner": pq.key_id(op.payout_key), "amount": amount}]
    c = {"op": op.op_id, "nonce": 0, "outputs": outs,
         "sig": pq.sign(op.payout_seed, M.claim(d.chain, op.op_id, 0, outs))}
    eff = d.apply(d.body(round_=False, claims=[c]))
    assert eff["coins"][0]["amount"] == amount and o is not d.reg.s["ops"][op.op_id]
    assert d.reg.s["ops"][op.op_id]["available"] == 0
    with pytest.raises(Reject, match="nonce"):
        d.apply(d.body(round_=False, claims=[c]))


def test_claim_cannot_exceed_available_or_use_guardian_key():
    d = Driver((4,))
    d.run_rounds(1)
    op = d.ops[0]
    avail = d.reg.s["ops"][op.op_id]["available"]
    outs = [{"owner": pq.key_id(op.payout_key), "amount": avail + 1}]
    c = {"op": op.op_id, "nonce": 0, "outputs": outs,
         "sig": pq.sign(op.payout_seed, M.claim(d.chain, op.op_id, 0, outs))}
    with pytest.raises(Reject, match="exceeds"):
        d.apply(d.body(round_=False, claims=[c]))
    outs = [{"owner": pq.key_id(op.payout_key), "amount": 1}]
    c = {"op": op.op_id, "nonce": 0, "outputs": outs,
         "sig": pq.sign(op.guardian_seed, M.claim(d.chain, op.op_id, 0, outs))}
    with pytest.raises(Reject, match="payout key"):
        d.apply(d.body(round_=False, claims=[c]))


def test_reserve_released_after_lock_rounds():
    d = Driver((4,))
    L = d.reg.params.lock_rounds
    d.run_rounds(1)
    o = lambda: d.reg.s["ops"][d.ops[0].op_id]
    first_locked = o()["locked"]
    d.run_rounds(L - 1)
    assert o()["locked"] == first_locked * L  # nothing matured yet
    d.run_rounds(1)
    assert o()["locked"] == first_locked * L  # round L releases round 0's tranche, adds new one
    d.reg.check_invariants()


def test_empty_step_rejected_and_header_bound():
    d = Driver((4,))
    with pytest.raises(Reject, match="empty"):
        d.apply(d.body(round_=False))
    b = d.body()
    b["parent"] = "00" * 32
    with pytest.raises(Reject, match="parent"):
        d.apply(b)
