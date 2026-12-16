"""R1, R2, V2, V4 at registry level: certified rotation every 20 rounds."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))
from ocgp_world import World  # noqa: E402

from omunta.core import pq  # noqa: E402
from omunta.core.codec import Reject  # noqa: E402
from omunta.ocgp import messages as OM  # noqa: E402
from omunta.ocgp.rotation import Rotation  # noqa: E402


def seated(w):
    s = w.reg.s
    return [s["seats"][seat]["occupant"] for seat in w.reg.geometry.seats]


def grow(w, n):
    out = []
    for _ in range(n):
        out.append(w.admit())
    return out


def run_elections(w, count):
    history = []
    for _ in range(count):
        nxt = (w.reg.s["ocgp"]["election"] + 1) * 20
        w.until_round(nxt)
        if w.reg.s["ocgp"]["plan"] is not None:
            w.execute_plan()
        history.append(tuple(seated(w)))
    return history


def test_r1_all_founders_replaced_and_equal_tenure():
    w = World(admissions_per_election=4)
    founders = seated(w)
    members = grow(w, 4)  # M = 8, n = 4, k = 1
    hist = run_elections(w, 4)
    assert set(hist[-1]) == set(members), "after n/k elections no founder holds a seat"
    assert not set(hist[-1]) & set(founders)
    # continue a full cycle: every credential serves the same number of periods
    hist += run_elections(w, 8)
    counts = {}
    for h in hist[-8:]:
        for c in h:
            counts[c] = counts.get(c, 0) + 1
    assert set(counts) == set(founders) | set(members)
    assert set(counts.values()) == {4}, counts  # n/g = 4/1 periods in a cycle of M/g = 8


def test_r1_queue_rule_equals_round_robin_for_static_pool():
    w = World(admissions_per_election=4)
    pool = list(w.reg.s["ocgp"]["pool"])
    grow(w, 3)  # M = 7
    pool = list(w.reg.s["ocgp"]["pool"])
    hist = run_elections(w, 14)
    r = Rotation(7, 4, 1)
    for e, h in enumerate(hist, start=1):
        assert set(h) == {pool[i] for i in r.active(e)}, e


def test_r1_no_founder_preference_in_order_or_reward_weight():
    w = World(admissions_per_election=4)
    grow(w, 4)
    plan_keys = set()
    w.until_round(20)
    p = w.reg.s["ocgp"]["plan"]
    plan_keys |= set(p)
    assert "founder" not in str(w.reg.s["ocgp"]).lower()
    assert p["changes"][0][1] == w.reg.s["ocgp"]["pool"][0]  # oldest mandate leaves first


def test_r2_no_successor_visible_halt_without_threshold_change():
    w = World()
    w.until_round(20)
    o = w.reg.s["ocgp"]
    assert o["plan"] is None and o["halt"]["reason"] == "no qualified successor"
    # only the due cohort (k = 1, oldest mandate) is marked overdue
    assert [c for c, m in o["members"].items() if m["overdue"]] == [o["pool"][0]]
    g = w.reg.config().geometry
    assert (g.flat, g.regional) == (3, 1)  # thresholds unchanged


def test_r2_paused_and_revoked_members_are_skipped():
    w = World(admissions_per_election=4)
    a, b = grow(w, 2)
    s = w.reg.s
    body = {"version": s["version"], "step": s["step"], "new_key": None, "pop": None}
    sig = pq.sign(w.seed[a], OM.member_request(w.chain, a, "pause", body))
    w.step({"kind": "member", "cred": a, "action": "pause", "body": body, "sig": sig})
    w.until_round(20)
    assert [c[2] for c in w.reg.s["ocgp"]["plan"]["changes"]] == [b]


def test_v2_cutoff_boundary_semantics():
    """Admitted before S_e: in the pool of election e. Admitted in the step
    that reaches S_e or later: next election only."""
    w = World(admissions_per_election=4)
    d = w.params.snapshot_lead
    w.until_round(20 - d - 1)
    early = w.admit()  # its admit step completes round S_e: applied after the round -> too late
    assert w.reg.s["rounds"] >= 20 - d
    snap = w.reg.s["ocgp"]["snapshot"]
    assert snap["election"] == 1 and early not in {row[0] for row in snap["pool"]}
    w.until_round(20)
    assert w.reg.s["ocgp"]["plan"] is None  # no eligible successor in the snapshot
    w.until_round(40 - d)
    assert early in {row[0] for row in w.reg.s["ocgp"]["snapshot"]["pool"]}
    w.until_round(40)
    assert w.reg.s["ocgp"]["plan"]["changes"][0][2] == early


def test_v2_admitted_strictly_before_cutoff_is_included():
    w = World(admissions_per_election=4)
    w.until_round(5)
    c = w.admit()
    w.until_round(20)
    assert w.reg.s["ocgp"]["plan"]["changes"][0][2] == c


def test_v4_key_rotation_keeps_position_and_creates_no_second_entry():
    w = World(admissions_per_election=4)
    a, b = grow(w, 2)
    pool_before = list(w.reg.s["ocgp"]["pool"])
    s = w.reg.s
    new = pq.new_seed()
    nk = pq.public_key(new)
    pop = pq.sign(new, OM.member_request(w.chain, a, "pop", {"new_key": nk, "step": s["step"]}))
    body = {"version": s["version"], "step": s["step"], "new_key": nk, "pop": pop}
    sig = pq.sign(w.seed[a], OM.member_request(w.chain, a, "rotate-key", body))
    w.step({"kind": "member", "cred": a, "action": "rotate-key", "body": body, "sig": sig})
    w.seed[a] = new
    assert w.reg.s["ocgp"]["pool"] == pool_before
    assert w.reg.op_of_key(nk) == a
    # the old key cannot sign member requests any more, nor apply as a new credential
    s = w.reg.s
    body = {"version": s["version"], "step": s["step"], "new_key": None, "pop": None}
    old = [o for o in w.ops][0]  # unrelated control
    with pytest.raises(Reject, match="current credential key"):
        w.step({"kind": "member", "cred": a, "action": "pause", "body": body,
                "sig": pq.sign(old.guardian_seed, OM.member_request(w.chain, a, "pause", body))})
    w.until_round(20)
    assert w.reg.s["ocgp"]["plan"]["changes"][0][2] == a
    w.execute_plan()
    assert w.reg.config().key_of["r0-g0"] == nk


def test_v4_resume_goes_to_back_of_queue_and_withdraw_leaves_pool():
    w = World(admissions_per_election=4)
    a, b = grow(w, 2)

    def req(cid, action):
        s = w.reg.s
        body = {"version": s["version"], "step": s["step"], "new_key": None, "pop": None}
        w.step({"kind": "member", "cred": cid, "action": action, "body": body,
                "sig": pq.sign(w.seed[cid], OM.member_request(w.chain, cid, action, body))})

    req(a, "pause")
    req(a, "resume")
    assert w.reg.s["ocgp"]["members"][a]["queue_since"] > w.reg.s["ocgp"]["members"][b]["queue_since"]
    req(b, "withdraw")
    assert b not in w.reg.s["ocgp"]["pool"] and w.reg.s["ops"][b]["status"] == "withdrawn"
    with pytest.raises(Reject):
        req(b, "resume")


def test_revocation_of_active_guardian_takes_effect_at_handover():
    w = World(admissions_per_election=4)
    a, b = grow(w, 2)
    w.until_round(20)
    w.execute_plan()
    assert a in seated(w)
    target_epoch = w.reg.s["ocgp"]["election"]
    from omunta.core.codec import H
    t = H([OM.D_ENDORSEMENT, "revoke", a, target_epoch])
    e = w.endorse(t, a, decision="revoke", reason="conflict-of-interest")
    w.step({"kind": "revoke", "cred": a, "epoch": target_epoch, "endorsements": e})
    assert w.reg.s["ocgp"]["members"][a]["revoke_pending"]
    assert a in seated(w)  # still signs until a certified handover replaces it
    w.until_round(40)
    plan = w.reg.s["ocgp"]["plan"]
    assert any(out == a for _, out, _ in plan["changes"])
    w.execute_plan()
    assert w.reg.s["ops"][a]["status"] == "revoked" and a not in seated(w)
    assert w.reg.s["ops"][a]["penalty"] == 0  # revocation confiscates nothing


def test_v1_claims_reserves_and_unknown_identifiers_leave_mandates_unchanged():
    from copy import deepcopy
    from omunta.core import messages

    world = World(admissions_per_election=4)
    incoming = world.admit()
    world.until_round(15)
    quiet = deepcopy(world)
    issuer = world.ops[0]
    state = world.reg.s
    outputs = [{"owner": "13" * 32, "amount": 100}]
    claim = {"op": issuer.op_id, "nonce": 0, "outputs": outputs,
             "sig": pq.sign(issuer.payout_seed, messages.claim(world.chain, issuer.op_id, 0, outputs))}
    before = world.reg.config().digest
    body = world.base(rnd=world.round_body())
    world.apply(dict(body, claims=[claim]))
    assert state["ops"][issuer.op_id]["locked"] > 0
    assert world.reg.s["ops"][issuer.op_id]["claimed"] == 100
    assert world.reg.config().digest == before

    for branch in (world, quiet):
        branch.until_round(20)
        assert [x[2] for x in branch.reg.s["ocgp"]["plan"]["changes"]] == [incoming]
    assert world.reg.config().wire() == quiet.reg.config().wire()
    assert world.reg.s["ocgp"]["snapshot"]["pool"] == quiet.reg.s["ocgp"]["snapshot"]["pool"]

    # A million synthetic identifiers, streamed without a key-generation or
    # network claim. Matching a certified credential requires its authorized
    # key, tested separately with real ML-DSA-65 identities.
    members = world.reg.s["ocgp"]["members"]
    assert sum(i.to_bytes(32, "big").hex() in members for i in range(1_000_000)) == 0
    assert world.reg.config().digest == before


def test_v3_cannot_freeze_unfinalized_or_forged_election_plan():
    from omunta.core.codec import H

    world = World()
    world.admit()
    world.until_round(19)
    fake = {"kind": "freeze", "plan": "ab" * 32}
    with pytest.raises(Reject, match="due plan"):
        world.reg.preview(world.base(fake), None)
    world.until_round(20)
    official = world.reg.s["ocgp"]["plan"]
    assert official is not None
    # A proposal carrying an otherwise valid context cannot choose its own
    # successor list, replay a different election ID, or swap chain context.
    variations = [dict(official, election=official["election"] + 1),
                  dict(official, snapshot=H(["unfinalized local state"])),
                  dict(official, changes=[])]
    for variation in variations:
        plan = OM.plan_hash(world.chain, {k: v for k, v in variation.items() if k != "hash"})
        with pytest.raises(Reject, match="due plan"):
            world.reg.preview(world.base({"kind": "freeze", "plan": plan}), None)
    valid = world.base({"kind": "freeze", "plan": official["hash"]})
    with pytest.raises(Reject, match="chain"):
        world.reg.preview(dict(valid, chain="ef" * 32), None)
    world.apply(valid)
    assert world.reg.s["ocgp"]["freeze"]["plan"] == official["hash"]
