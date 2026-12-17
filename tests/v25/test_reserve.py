"""v0.25 exclusive reserve obligations (profile v25-secure) at registry level.

Every applied step is replayed by the independent auditor
(``audit/reserve.py``) and compared with the registry state."""
import copy
import random

import pytest
from hypothesis import given, settings, strategies as st

from ocgp_world import World
from omunta.audit.reserve import ReserveAccounts
from omunta.core import evidence, params as P, pq
from omunta.core.codec import Reject
from omunta.core.registry import REGISTRY, Registry, step_value


def v25(sizes=(4,), L=5, W=3, lock=12, **kw):
    kw.setdefault("admissions_per_election", 4)
    return World(sizes, profile="v25-secure", obligation_rounds=L, evidence_window=W, lock_rounds=lock, **kw)


def audited(w):
    auditor = ReserveAccounts(w.genesis)
    apply = w.apply
    trace = []

    def checked(body, ready=None):
        before = copy.deepcopy(w.reg.s)
        effects = apply(body, ready)
        auditor.apply(body, effects)
        auditor.compare(w.reg.s)
        trace.append((before, copy.deepcopy(w.reg.s)))
        return effects
    w.apply = checked
    w.trace = trace
    return auditor


def book(w):
    return w.reg.s["reserve"]


def proof_for(w, op):
    last = w.reg.s["last"]
    vote = dict(chain=w.chain, obj=REGISTRY, step=last["step"], parent=last["parent"], version=last["version"],
                config=last["config"], view=0, phase="commit", value=last["value"])
    other = dict(vote, value="ee" * 32)
    return evidence.make(op.guardian_key, vote, pq.sign(op.guardian_seed, evidence.message(vote)),
                         other, pq.sign(op.guardian_seed, evidence.message(other)))


# ------------------------------------------------------------------ params
def test_profile_parameters_are_pinned_and_isolated():
    p = P.cooperative(300, profile="v25-secure")
    assert (p.obligation_rounds, p.evidence_window, p.lock_rounds) == (288, 288, P.LOCK_ROUNDS)
    assert "obligation_rounds" in p.wire()
    with pytest.raises(Reject):            # normative network keeps the full lock horizon
        P.cooperative(300, profile="v25-secure", lock_rounds=12)
    with pytest.raises(Reject):
        P.cooperative(15, profile="v25-secure", obligation_rounds=0)
    with pytest.raises(Reject):
        P.cooperative(15, profile="v25-secure", evidence_window=P.LOCK_ROUNDS + 1)
    with pytest.raises(Reject):            # other profiles cannot carry v25 fields
        P.cooperative(15, profile="v24-open", obligation_rounds=5)
    v24 = P.cooperative(15, profile="v24-open")
    assert "obligation_rounds" not in v24.wire() and "evidence_window" not in v24.wire()
    assert P.parse(p.wire()) == p
    assert P.MAX_SUPPLY_ATOMS == P.cap() and p.reserve_percent == 46 and p.initial_reward == 20 * P.ATOMS


def test_old_profiles_have_no_reserve_book():
    w = World((4,), profile="v24-open")
    assert "reserve" not in w.reg.s and w.reg.reserve is None
    w.rounds(3)
    assert "reserve" not in w.reg.summary()


# ------------------------------------------------------------ obligations
def test_epoch_obligations_are_exclusive_and_cover_every_active_guardian():
    w = v25(L=5, W=3, lock=40)
    audited(w)
    w.rounds(25)
    s = w.reg.s
    b = book(w)
    ops = {o.op_id for o in w.ops}
    # epochs start at rounds 5, 10, 15, 20, 25: deadlines 13, 18, 23, 28, 33
    assert {ob["op"] for ob in b["open"].values()} == ops
    for op in ops:
        mine = [ob for ob in b["open"].values() if ob["op"] == op]
        assert sum(ob["amount"] for ob in mine) == b["bound"].get(op, 0) <= s["ops"][op]["locked"]
        assert len({ob["epoch"] for ob in mine}) == len(mine)          # one per epoch
        for ob in mine:
            assert ob["deadline"] == (ob["epoch"] + 1) * 5 + 3 and ob["earliest_release"] == ob["deadline"] + 1
            assert ob["generation"] == 1 and ob["chain"] == w.chain and ob["version"] == "0.25"
    c = b["counters"]
    assert c["created_atoms"] == c["released_atoms"] + c["confiscated_atoms"] + sum(b["bound"].values())


def released_by_step(before, after, op):
    """Atoms that left ``op``'s locked reserve by maturity in one step."""
    from omunta.core.params import reserve_part
    b, a = before["ops"][op], after["ops"][op]
    if a["status"] == "banned":
        return 0
    held = reserve_part(b["earned"], a["earned"] - b["earned"])
    return b["locked"] + held - a["locked"]


def finalized_in_step(before, after, op):
    return sum(ob["amount"] for ob in after["reserve"]["recent"]
               if ob["op"] == op and ob["status"] == "released" and ob["id"] in before["reserve"]["open"])


def test_matured_reserve_waits_for_the_proof_deadline():
    # lock 4 < epoch 6 + window 6: buckets mature while their reserve is bound
    w = v25(L=6, W=6, lock=4)
    audited(w)
    op = w.ops[0].op_id
    saw_pending = False
    for _ in range(40):
        w.step()
        s = w.reg.s
        o = s["ops"][op]
        pending = sum(v for k, v in o["maturities"].items() if int(k) <= s["rounds"])
        saw_pending |= pending > 0 and o["locked"] >= pending
    c = book(w)["counters"]
    assert saw_pending
    assert c["deferred_releases"] > 0 and c["matured_atoms"] > 0 and c["released"] > 0
    o = w.reg.s["ops"][op]
    assert o["locked"] == sum(o["maturities"].values())


@pytest.mark.parametrize("L,W,lock", [(4, 5, 3), (6, 6, 4), (3, 1, 2), (5, 10, 7)])
def test_no_release_before_deadline_per_operator(L, W, lock):
    w = v25(L=L, W=W, lock=lock)
    audited(w)
    w.rounds(30)
    released_total = 0
    for before, after in w.trace:
        for op in before["ops"]:
            released = released_by_step(before, after, op)
            free = before["ops"][op]["locked"] - before["reserve"]["bound"].get(op, 0)
            assert 0 <= released <= free + finalized_in_step(before, after, op)
            assert after["ops"][op]["locked"] >= after["reserve"]["bound"].get(op, 0)
            released_total += released
    assert released_total == book(w)["counters"]["matured_atoms"] > 0


def test_conviction_confiscates_bound_reserve_once():
    w = v25(L=5, W=3, lock=40)
    auditor = audited(w)
    w.rounds(12)
    bad = w.ops[1]
    s = w.reg.s
    bound = s["reserve"]["bound"][bad.op_id]
    locked = s["ops"][bad.op_id]["locked"]
    assert 0 < bound <= locked
    pool = s["pool"]
    proof = proof_for(w, bad)
    eff = w.apply(dict(w.base(rnd=w.round_body()), evidence=[proof]))
    s = w.reg.s
    assert eff["convictions"][0]["confiscated"] == locked
    assert s["pool"] - pool == locked - sum(o["recycled"] for o in s["ops"].values())
    closed = [ob for ob in book(w)["recent"] if ob["op"] == bad.op_id]
    assert closed and all(ob["status"] == "confiscated" for ob in closed)
    assert sum(ob["amount"] for ob in closed) == bound
    assert bad.op_id not in book(w)["bound"]
    assert not [ob for ob in book(w)["open"].values() if ob["op"] == bad.op_id]
    with pytest.raises(Reject):                         # replay: no double confiscation
        w.apply(dict(w.base(rnd=w.round_body()), evidence=[proof]))
    w.rounds(15)                                        # past every deadline: nothing is released for it
    assert all(ob["status"] == "confiscated" for ob in book(w)["recent"] if ob["op"] == bad.op_id)
    assert w.reg.s["ops"][bad.op_id]["locked"] == 0
    assert auditor.counts["confiscated_atoms"] == bound
    assert w.reg.summary()["burned"] == 0


def test_other_guardians_are_untouched_by_a_conviction():
    w = v25(L=5, W=3, lock=40)
    audited(w)
    w.rounds(12)
    others = {o.op_id: copy.deepcopy([ob for ob in book(w)["open"].values() if ob["op"] == o.op_id])
              for o in w.ops[2:]}
    w.apply(dict(w.base(), evidence=[proof_for(w, w.ops[1])]))
    for op, rows in others.items():
        assert [ob for ob in book(w)["open"].values() if ob["op"] == op] == rows
        assert w.reg.s["ops"][op]["status"] == "active"


def test_handover_keeps_old_obligations_and_binds_the_new_mandate():
    w = v25(L=5, W=30, lock=200)
    audited(w)
    a = w.new_applicant()
    ch, h = w.application(a)
    w.step(ch, with_round=False)
    w.step({"kind": "admit", "app": h, "endorsements": w.endorse(h, a["cid"])}, with_round=False)
    w.until_round(20)
    out = w.reg.s["ocgp"]["plan"]["changes"][0][1]
    before = [ob["id"] for ob in book(w)["open"].values() if ob["op"] == out]
    assert before
    w.execute_plan()
    s = w.reg.s
    assert s["ops"][out]["status"] == "member"
    assert [ob["id"] for ob in book(w)["open"].values() if ob["op"] == out] == before
    new = [ob for ob in book(w)["open"].values() if ob["op"] == a["cid"]]
    assert len(new) == 1 and new[0]["generation"] == 1
    w.rounds(5)        # next boundary: the outgoing member gets no new obligation
    assert [ob["id"] for ob in book(w)["open"].values() if ob["op"] == out] == before
    assert len([ob for ob in book(w)["open"].values() if ob["op"] == a["cid"]]) == 2


def test_evidence_after_handover_still_confiscates_the_old_mandate():
    w = v25(L=5, W=30, lock=200)
    audited(w)
    a = w.new_applicant()
    ch, h = w.application(a)
    w.step(ch, with_round=False)
    w.step({"kind": "admit", "app": h, "endorsements": w.endorse(h, a["cid"])}, with_round=False)
    w.until_round(19)
    out = w.reg.s["seats"][w.reg.geometry.seats[0]]["occupant"]
    founder = next(o for o in w.ops if o.op_id == out)
    proof = proof_for(w, founder)              # vote from the mandate
    w.until_round(20)
    w.execute_plan()
    assert w.reg.s["ops"][out]["status"] == "member"
    bound = w.reg.s["reserve"]["bound"][out]
    w.apply(dict(w.base(rnd=w.round_body()), evidence=[proof]))
    assert w.reg.s["ops"][out]["status"] == "banned"
    conf = [ob for ob in book(w)["recent"] if ob["op"] == out and ob["status"] == "confiscated"]
    assert sum(ob["amount"] for ob in conf) == bound


def test_registry_replay_is_deterministic_across_nodes():
    w = v25(L=4, W=4, lock=6)
    audited(w)
    bodies = []
    apply = w.apply

    def rec(body, ready=None):
        bodies.append((body, ready))
        return apply(body, ready)
    w.apply = rec
    w.rounds(10)
    w.apply(dict(w.base(rnd=w.round_body()), evidence=[proof_for(w, w.ops[2])]))
    w.rounds(10)
    other = Registry(w.genesis)
    for body, ready in bodies:
        other.apply(body, step_value(body), ready)
    assert other.state_root() == w.reg.state_root()
    assert other.s["reserve"] == w.reg.s["reserve"]


def test_reserve_size_never_changes_seats_quorum_or_rotation_order():
    w = v25(L=5, W=3, lock=40)
    for _ in range(3):
        a = w.new_applicant()
        ch, h = w.application(a)
        w.step(ch, with_round=False)
        w.step({"kind": "admit", "app": h, "endorsements": w.endorse(h, a["cid"])}, with_round=False)
    w.until_round(19)
    s = w.reg.s
    cfg = w.reg._config(s, s["version"])
    richer = copy.deepcopy(s)
    for i, (op, o) in enumerate(sorted(richer["ops"].items())):
        o["locked"] += 10 ** 12 * (i + 1)
        o["earned"] += 10 ** 12 * (i + 1)
        o["available"] += 10 ** 11 * (i + 1)
        richer["reserve"]["bound"][op] = o["locked"]
    cfg_rich = w.reg._config(richer, richer["version"])
    assert (cfg.keys, cfg.eligible, cfg.geometry.flat, cfg.digest) == \
        (cfg_rich.keys, cfg_rich.eligible, cfg_rich.geometry.flat, cfg_rich.digest)
    w.until_round(20)
    plan = w.reg.s["ocgp"]["plan"]
    richer = copy.deepcopy(w.reg.s)
    for i, (op, o) in enumerate(sorted(richer["ops"].items())):
        o["locked"] = 10 ** 13 * (len(richer["ops"]) - i)
    e = richer["ocgp"]["election"]
    richer["ocgp"]["plan"] = None
    assert w.reg.ocgp.plan(richer, e)["changes"] == plan["changes"]


# ------------------------------------------------------------- property test
@settings(max_examples=25, deadline=None)
@given(L=st.integers(1, 6), W=st.integers(1, 6), lock=st.integers(1, 10), seed=st.integers(0, 10**6),
       n=st.integers(8, 30))
def test_random_histories_conserve_money_and_match_the_auditor(L, W, lock, seed, n):
    rng = random.Random(seed)
    w = v25(L=L, W=W, lock=lock)
    audited(w)
    convicted = set()
    for _ in range(n):
        if rng.random() < 0.12:
            cand = [o for o in w.ops if o.op_id not in convicted]
            if len(cand) > 3 and w.reg.s["last"] is not None:   # keep a quorum of 3
                bad = rng.choice(cand)
                w.apply(dict(w.base(rnd=w.round_body()), evidence=[proof_for(w, bad)]))
                convicted.add(bad.op_id)
                continue
        w.step()
    s = w.reg.s
    ops = s["ops"].values()
    held = sum(o["available"] + o["locked"] for o in ops)
    fee_backlog = sum(st["fee_ready"] for st in s["seats"].values())
    assert s["issued"] + s["absorbed_fees"] == s["claimed"] + s["pool"] + held + fee_backlog
    assert s["issued"] + s["unissued"] == s["scheduled"]
    for op, o in s["ops"].items():
        assert o["locked"] >= s["reserve"]["bound"].get(op, 0) >= 0
        assert min(o["available"], o["locked"]) >= 0
    for op in convicted:
        assert s["ops"][op]["locked"] == 0 and op not in s["reserve"]["bound"]
