"""Economic invariants over long horizons, including the end of emission."""
import pytest

from omunta.core import params as P
from omunta.core.codec import Reject
from helpers import Driver
from test_discipline import conflicting_commits

END = P.last_rewarded_slot()


def totals(reg):
    s = reg.s
    ops = s["ops"].values()
    return {"available": sum(o["available"] for o in ops), "locked": sum(o["locked"] for o in ops),
            "pool": s["pool"], "claimed": s["claimed"], "issued": s["issued"], "unissued": s["unissued"],
            "scheduled": s["scheduled"]}


def test_issued_plus_unissued_equals_schedule_over_many_rounds():
    d = Driver((4,), params=P.accelerated())
    for i in range(60):
        seats = None if i % 7 else sorted(d.reg.config().eligible)[:3]   # sometimes one seat misses service
        d.apply(d.body(seats=seats))
        t = totals(d.reg)
        assert t["issued"] + t["unissued"] == t["scheduled"] == P.scheduled_between(0, d.slot + 1)
        assert t["issued"] <= P.MAX_SUPPLY_ATOMS


def test_skipped_slots_are_never_minted_later():
    d = Driver((4,), params=P.accelerated())
    d.run_rounds(3)
    issued = d.reg.s["issued"]
    skipped = d.reg.s["skipped_slots"]
    d.apply(d.body(slot=d.slot + 50))            # 49 slots without a certified round
    t = totals(d.reg)
    assert t["issued"] == issued + P.reward(d.slot)  # only the current round pays
    assert d.reg.s["skipped_slots"] == skipped + 49  # the gap is recorded, never back-filled
    assert t["issued"] + t["unissued"] < P.scheduled_between(0, d.slot + 1)
    with pytest.raises(Reject):                    # no going back to fill the gap
        d.apply(d.body(slot=d.slot - 10))


def test_catch_up_window_bounds_issued_at():
    d = Driver((4,), params=P.accelerated())
    d.run_rounds(2)
    w = d.reg.params.catchup_window
    with pytest.raises(Reject):
        d.apply(d.body(slot=d.slot + 1, issued_at=d.slot + 2 + w))
    d.apply(d.body(slot=d.slot + 1, issued_at=d.slot + 1 + w))


def test_emission_ends_exactly_and_network_keeps_working():
    d = Driver((4,), params=P.accelerated())
    d.apply(d.body(slot=END - 2))
    paid = []
    for _ in range(6):
        before = d.reg.s["issued"]
        d.apply(d.body())
        paid.append(d.reg.s["issued"] - before)
    assert paid[:2] == [P.reward(END - 1), P.reward(END)] == [1, 1]
    assert paid[2:] == [0, 0, 0, 0]
    t = totals(d.reg)
    # only certified rounds are scheduled: the 3 rounds at END-2..END paid 1 atom each
    assert t["issued"] + t["unissued"] == t["scheduled"] == 3 <= P.cap()
    assert d.reg.s["skipped_slots"] == END - 2
    assert d.reg.s["rounds"] == 7                 # certified rounds continue after emission


def test_recycling_after_emission_conserves_and_respects_cap():
    params = P.accelerated()
    d = Driver((4,), params=params)
    d.apply(d.body(slot=END - 40))
    d.run_rounds(39)                              # build reserves while rewards are tiny but > 0
    d.run_rounds(5)                               # emission over
    victim = d.ops[1]
    d.apply(d.body(round_=False, evidence=[conflicting_commits(d, victim, step=3)]))
    t0 = totals(d.reg)
    assert d.reg.s["ops"][victim.op_id]["status"] == "banned"
    conserved = t0["available"] + t0["locked"] + t0["pool"] + t0["claimed"]
    pools = [t0["pool"]]
    for _ in range(params.recycle_rounds + 10):
        d.apply(d.body())
        t = totals(d.reg)
        assert t["available"] + t["locked"] + t["pool"] + t["claimed"] == conserved   # no mint, no burn
        assert pools[-1] - t["pool"] <= params.recycle_cap                           # cap per round
        assert d.reg.s["issued"] == t0["issued"]
        pools.append(t["pool"])
    assert d.reg.s["ops"][victim.op_id]["recycled"] == 0   # the banned identity earns nothing


def test_reward_split_54_46_on_every_credit():
    d = Driver((4,), params=P.accelerated())
    d.run_rounds(d.reg.params.lock_rounds - 1)    # nothing has matured yet
    for o in d.reg.s["ops"].values():
        earned = o["minted"] + o["fees"] + o["recycled"]
        assert earned > 0
        assert o["locked"] == earned * P.RESERVE_PERCENT // 100
        assert o["available"] == earned - o["locked"]
    d.run_rounds(30)                               # later: releases move locked -> available, nothing else
    for o in d.reg.s["ops"].values():
        earned = o["minted"] + o["fees"] + o["recycled"]
        assert o["available"] + o["locked"] + o["claimed"] + o["penalty"] == earned
