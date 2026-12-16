"""Certified guardian lifecycle: retire, nominate, probation, activate,
rotate, evict. Old commit + new readiness for every new key."""
import os

import pytest

from omunta import devnet
from omunta.core import messages as M, pq
from omunta.core.codec import Reject
from helpers import Driver, ready_sigs


def retire(d, op):
    body = {"version": d.reg.s["version"], "step": d.reg.step}
    return {"kind": "retire", "op": op.op_id,
            "consent": pq.sign(op.guardian_seed, M.membership(d.chain, "retire", op.op_id, body))}


def candidate(d, seat, region="r0", tags=()):
    c = devnet.Operator(seat, region, "candidate", os.urandom(32), os.urandom(32), os.urandom(32), list(tags))
    return c, {"kind": "nominate", "seat": seat, "application": c.declaration(d.g["network"])}


def probation_receipt(d, c):
    last = d.reg.s["last"]
    return [[c.op_id, pq.sign(c.guardian_seed, M.probation(d.chain, last["step"], last["value"]))]]


def test_full_replacement_lifecycle():
    d = Driver((4,))
    d.run_rounds(2)
    leaver = d.ops[3]
    d.apply(d.body(change=retire(d, leaver)))
    assert "r0-g3" not in d.reg.config().eligible and d.reg.s["version"] == 1
    d.run_rounds(d.reg.params.rotation_cooldown)
    c, nom = candidate(d, "r0-g3")
    d.apply(d.body(change=nom))
    assert d.reg.s["ops"][c.op_id]["status"] == "candidate"
    d.extra_seeds[c.op_id] = c.guardian_seed
    # cannot activate before probation
    with pytest.raises(Reject, match="probation"):
        d.apply(d.body(round_=False, change={"kind": "activate", "op": c.op_id}))
    for _ in range(d.reg.params.probation_rounds):
        d.apply(d.body(probation=probation_receipt(d, c)))
    o = d.reg.s["ops"][c.op_id]
    assert o["minted"] > 0 and o["locked"] > 0 and o["recycled"] == 0
    body = d.body(round_=False, change={"kind": "activate", "op": c.op_id})
    with pytest.raises(Reject, match="readiness"):
        d.apply(body)
    d.apply(body, ready_sigs(d, body))
    assert d.reg.config().key_of["r0-g3"] == c.guardian_key and "r0-g3" in d.reg.config().eligible
    d.run_rounds(1)
    assert d.reg.s["ops"][c.op_id]["last_service_round"] == d.reg.s["rounds"] - 1
    d.reg.check_invariants()


def test_retirement_blocked_if_it_would_destroy_quorum_capacity():
    d = Driver((4,))
    d.apply(d.body(change=retire(d, d.ops[0])))
    with pytest.raises(Reject, match="capacity"):
        d.apply(d.body(round_=False, change=retire(d, d.ops[1])))


def test_nomination_requires_vacancy_fresh_keys_and_pacing():
    d = Driver((4,))
    _, nom = candidate(d, "r0-g0")
    with pytest.raises(Reject, match="vacant"):
        d.apply(d.body(change=nom))
    d.apply(d.body(change=retire(d, d.ops[0])))
    c, nom = candidate(d, "r0-g0")
    nom["application"] = d.ops[1].declaration(d.g["network"])
    nom["application"]["seat"] = "r0-g0"
    with pytest.raises(Reject):
        d.apply(d.body(change=nom))
    c, nom = candidate(d, "r0-g0")
    with pytest.raises(Reject, match="cooldown"):
        d.apply(d.body(change=nom))


def test_key_rotation_needs_both_signatures_and_new_readiness():
    d = Driver((4,))
    d.run_rounds(1)
    op = d.ops[0]
    new_seed = os.urandom(32)
    nk = pq.public_key(new_seed)
    body = {"new_key": nk, "version": d.reg.s["version"], "step": d.reg.step}
    m = M.membership(d.chain, "rotate", op.op_id, body)
    ch = {"kind": "rotate", "op": op.op_id, "new_key": nk, "consent": pq.sign(op.guardian_seed, m),
          "pop": pq.sign(new_seed, m)}
    bad = dict(ch, pop=pq.sign(os.urandom(32), m))
    with pytest.raises(Reject, match="possession"):
        d.apply(d.body(round_=False, change=bad))
    b = d.body(round_=False, change=ch)
    d.extra_seeds[op.op_id] = new_seed
    d.apply(b, ready_sigs(d, b))
    assert d.reg.config().key_of[op.seat] == nk
    minted = d.reg.s["ops"][op.op_id]["minted"]
    d.run_rounds(1)
    # one seat, one share: rotation never multiplies rewards
    assert d.reg.s["ops"][op.op_id]["minted"] - minted == 5 * 10**8
    assert d.reg.op_of_key(op.guardian_key) == op.op_id   # lineage kept


def test_inactive_guardian_eviction_is_not_a_punishment():
    d = Driver((4,))
    d.run_rounds(1)
    lazy = d.ops[2]
    serving = {o.seat for o in d.ops if o is not lazy}
    with pytest.raises(Reject, match="inactive"):
        d.apply(d.body(round_=False, change={"kind": "evict", "op": lazy.op_id}))
    d.run_rounds(d.reg.params.inactivity_rounds, seats=serving)
    locked = d.reg.s["ops"][lazy.op_id]["locked"]
    d.apply(d.body(round_=False, change={"kind": "evict", "op": lazy.op_id}))
    o = d.reg.s["ops"][lazy.op_id]
    assert o["status"] == "evicted" and o["penalty"] == 0 and o["locked"] == locked
    assert d.reg.summary()["pool"] == 0


def test_dependency_tag_limit_enforced_on_admission():
    d = Driver((4, 4, 4, 4))
    limit = d.reg._tag_limit()
    assert limit == 3
    for i in range(limit):
        d.reg.s["ops"][d.ops[i].op_id]["tags"] = ["provider:same"]
    d.apply(d.body(change=retire(d, d.ops[15])))
    d.run_rounds(d.reg.params.rotation_cooldown)
    c, nom = candidate(d, d.ops[15].seat, region="r3", tags=["provider:same"])
    with pytest.raises(Reject, match="dependency"):
        d.apply(d.body(change=nom))
