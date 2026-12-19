"""Global single-unit elections using the actual cooperative state machine."""
import copy

import pytest

pytest.importorskip("chiapos")
from pocc_world import Plots, PoccWorld
from omunta.core import params as P
from omunta.core.codec import Reject
from omunta.core.registry import Registry, step_value


def test_unit_profile_is_explicit_and_strict():
    p = P.cooperative(profile=P.UNIT_POCC_PROFILE)
    assert P.parse(p.wire()) == p and p.pocc and not p.cohort_cap
    for field, value in dict(pocc_unit_cap=2, rotation_k=2, pocc_probers=3, pocc_validity_epochs=2,
                             pocc_probe_tolerance_permille=1, pocc_genesis_cohort=1, cohort_seat_cap=1).items():
        with pytest.raises(Reject):
            P.parse({**p.wire(), field: value})
    assert P.cooperative(profile=P.STRICT_POCC_PROFILE).cohort_cap


def test_global_units_reach_certified_handover(tmp_path):
    w = PoccWorld(profile=P.UNIT_POCC_PROFILE)
    other = Registry(w.genesis)
    apply = w.apply

    def mirror(body, ready=None):
        effect = apply(body, ready)
        other.apply(copy.deepcopy(body), step_value(body), copy.deepcopy(ready))
        return effect

    w.apply = mirror
    plots = Plots(tmp_path)
    a, b, idle = [w.admit("r6") for _ in range(3)]
    holders = {a: plots.ticket(), b: plots.ticket()}
    for cid, ticket in holders.items():
        w.register(cid, ticket, cid[:12], settle=False)
    with pytest.raises(Reject, match="one plot"):
        w.step(w.ticket_change(a, holders[a], "more", plots=[[0, 18], [1, 18]]), with_round=False)
    w.to_epoch_open()
    target = (w.reg.s["ocgp"]["election"] + 2) * 20
    while w.reg.s["rounds"] < target - 5:
        w.honest_epoch(holders, bw=10_000_000)
    w.until_round(target)
    plan = w.reg.s["ocgp"]["plan"]
    assert {cid for _, _, cid in plan["changes"]} == {a, b}
    assert len({w.reg.geometry.region_of[s] for s, _, _ in plan["changes"]}) == 2
    assert w.reg.ocgp.plan(w.reg.s, plan["election"]) == plan
    state = copy.deepcopy(w.reg.s)
    snapshot = state["ocgp"]["snapshot"]
    draw = w.reg.ocgp._unit_draw
    term = plan["election"]
    winners = draw(state, snapshot, term)
    assert set(winners) == {a, b}
    # Neither a preferred region nor admission order buys a different draw.
    snapshot["pool"].reverse()
    for cid in holders:
        state["ocgp"]["members"][cid]["region"] = "r0"
    assert draw(state, snapshot, term) == winners
    # Keep the units numerically qualified while changing the binding.
    state["ocgp"]["pocc"]["tickets"][a]["group"] = "other"
    assert draw(state, snapshot, term) == [b]
    state["ocgp"]["pocc"]["history"][b][-1] = 0
    assert draw(state, snapshot, term) == []
    state["ocgp"]["pocc"]["history"][b][-1] = 1
    state["ocgp"]["members"][b]["cooldown_until"] = term
    assert draw(state, snapshot, term) == []
    with pytest.raises(Reject, match="awaiting handover"):
        w.register(a, holders[a], "again", settle=False)
    with pytest.raises(Reject):
        w.step({"kind": "freeze", "plan": "0" * 64})
    w.execute_plan()
    assert w.reg.config().digest == other.config().digest
    assert w.reg.state_root() == other.state_root()
    w.reg.check_invariants()
    assert w.reg.s["ops"][idle]["status"] == "member"
    for seat, _, cid in plan["changes"]:
        assert w.reg.s["seats"][seat]["occupant"] == cid
        assert w.reg.config().key_of[seat] == w.reg.s["ops"][cid]["keys"][-1][0]


def test_contested_global_draw_replaces_one_per_region(tmp_path):
    w = PoccWorld(profile=P.UNIT_POCC_PROFILE, pocc_probation_epochs=1)
    plots = Plots(tmp_path)
    holders = {w.admit("r0"): plots.ticket() for _ in range(8)}
    for cid, ticket in holders.items():
        w.register(cid, ticket, cid[:12], settle=False)
    target = (w.reg.s["ocgp"]["election"] + 2) * 20
    w.until_round(target - 15)
    for _ in range(2):
        w.honest_epoch(holders, bw=10_000_000)
    w.until_round(target)
    state = w.reg.s
    plan = state["ocgp"]["plan"]
    changes = plan["changes"]
    assert len(changes) == 7
    assert {w.reg.geometry.region_of[s] for s, _, _ in changes} == set(dict(w.reg.geometry.regions))
    ranking = w.reg.ocgp._unit_draw(state, state["ocgp"]["snapshot"], plan["election"])
    assert set(ranking) == set(holders)
    assert [cid for _, _, cid in changes] == ranking[:7]
    w.execute_plan()
    assert w.reg.s["ops"][ranking[-1]]["status"] == "member"
    assert all(w.reg.s["ops"][cid]["status"] == "active" for cid in ranking[:7])
    assert len(w.reg.config().eligible) == 28
