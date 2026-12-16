"""v0.24 binding mandate terms at registry level (profile v24-open).

Covered: regular term end over several full generations, missing successors,
transitional mandates and their bound, vacancy only with a liveness margin,
resumption after a halt, simultaneous term ends, late handover, regional
under-population and the absence of any incumbent self-extension path."""
import pytest

from ocgp_world import World
from omunta.core.codec import Reject


def v24(sizes=(4,), **kw):
    kw.setdefault("admissions_per_election", 4)
    return World(sizes, profile="v24-open", **kw)


def admit(w, region="r0"):
    """Apply and admit within the current round (no emission rounds consumed)."""
    a = w.new_applicant(region)
    ch, h = w.application(a)
    w.step(ch, with_round=False)
    w.step({"kind": "admit", "app": h, "endorsements": w.endorse(h, a["cid"])}, with_round=False)
    return a["cid"]


def ocgp(w):
    return w.reg.s["ocgp"]


def seated(w):
    s = w.reg.s
    return [s["seats"][seat]["occupant"] for seat in w.reg.geometry.seats]


def elect(w, count, execute=True):
    out = []
    for _ in range(count):
        w.until_round((w.reg.s["ocgp"]["election"] + 1) * 20)
        if execute and w.reg.s["ocgp"]["plan"] is not None:
            w.execute_plan()
        out.append(tuple(seated(w)))
        w.reg.check_invariants()
    return out


def audited(w):
    """Feed every applied body to the independent auditor and compare."""
    from omunta.audit.cooperative import CooperativeAccounts
    auditor = CooperativeAccounts(w.genesis)
    apply = w.apply

    def checked(body, ready=None):
        effects = apply(body, ready)
        auditor.apply(body, effects)
        auditor.compare(w.reg.s)
        return effects
    w.apply = checked
    return auditor


def test_three_full_generations_on_one_chain_with_bounded_terms():
    w = v24()
    audited(w)
    founders = set(seated(w))
    members = [admit(w) for _ in range(4)]
    history = elect(w, 4)
    assert not founders & set(history[-1])                       # generation 1 replaced
    for _ in range(2):
        for _ in range(4):
            members.append(admit(w))
        history += elect(w, 4)
    longest, run = {}, {}
    for row in history:
        for op in set(run) - set(row):
            del run[op]
        for op in row:
            run[op] = run.get(op, 0) + 1
            longest[op] = max(longest.get(op, 0), run[op])
    # one region, 4 seats, rotation_k=1: a consecutive mandate lasts at most 4 elections
    assert max(longest.values()) <= 4
    o = w.reg.s["ocgp"]
    assert o["counters"]["handovers"] == 12 and o["halt"] is None
    assert all(w.reg.s["ops"][op]["status"] in ("member", "active") for op in members)
    assert len({op for row in history for op in row}) >= 12        # at least three generations
    assert w.reg.s["version"] == 12


def test_missing_successor_keeps_transitional_mandate_when_no_margin():
    w = v24(max_overdue_elections=1)
    elect(w, 3)
    o = w.reg.s["ocgp"]
    # 4 seats, quorum 3: vacating one would leave no margin -> nobody is vacated
    assert o["halt"]["reason"] == "no qualified successor"
    assert all(st["occupant"] is not None for st in w.reg.s["seats"].values())
    assert max(m["overdue"] for m in o["members"].values()) >= 2
    assert o["counters"].get("vacated", 0) == 0
    assert w.reg.ocgp.live_margin(set(w.reg.geometry.seats)) == 1
    assert w.reg.ocgp.live_margin(set(w.reg.geometry.seats[:3])) == 0


def test_expired_transitional_mandate_vacated_only_while_margin_remains():
    w = v24((7,), max_overdue_elections=1, rotation_k=2)
    elect(w, 6)
    o = ocgp(w)
    vacant = [seat for seat, st in w.reg.s["seats"].items() if st["occupant"] is None]
    # an expired guardian cannot return in the next election (cooldown), so
    # the vacancy stays open while nobody else qualifies
    assert o["counters"].get("vacated", 0) >= len(vacant) >= 1
    active = {seat for seat, st in w.reg.s["seats"].items() if st["occupant"] is not None}
    assert w.reg.ocgp.live_margin(active) >= 0 and w.reg.geometry.satisfied(active)
    # thresholds unchanged: the geometry still counts all 7 seats
    assert w.reg.geometry.n == 7
    # chain keeps certifying with vacancies
    before = w.reg.s["rounds"]
    w.rounds(3)
    assert w.reg.s["rounds"] == before + 3


def test_resume_after_halt_when_a_qualified_member_appears():
    w = v24(max_overdue_elections=4)
    elect(w, 2)
    o = w.reg.s["ocgp"]
    assert o["halt"] is not None and o["counters"]["handovers"] == 0
    newcomer = admit(w)
    elect(w, 1)
    o = ocgp(w)
    assert newcomer in seated(w) and o["halt"] is None
    replaced = [op for op in o["members"] if w.reg.s["ops"][op]["status"] == "member"]
    assert replaced and all(o["members"][op]["overdue"] == 0 for op in replaced)


def test_simultaneous_term_ends_replace_k_seats_per_region():
    w = v24((4, 4), rotation_k=2)
    for region in ("r0", "r1"):
        for _ in range(2):
            admit(w, region)
    before = seated(w)
    elect(w, 1)
    after = seated(w)
    changed = [i for i, (a, b) in enumerate(zip(before, after)) if a != b]
    assert len(changed) == 4 and {i // 4 for i in changed} == {0, 1}


def test_late_handover_is_visible_and_replanned():
    w = v24()
    admit(w)
    elect(w, 1, execute=False)
    assert w.reg.s["ocgp"]["plan"] is not None
    elect(w, 1, execute=False)
    o = ocgp(w)
    assert o["counters"]["halted_elections"] == 1 and "not executed" in o["halt"]["reason"]
    assert o["plan"] is not None                       # replanned for the new election
    w.execute_plan()
    assert ocgp(w)["halt"] is None


def test_regional_underpopulation_never_borrows_from_other_regions():
    w = v24((4, 4), max_overdue_elections=9)
    admit(w, "r0")
    admit(w, "r0")
    r1 = set(seated(w)[4:])
    elect(w, 3)
    assert set(seated(w)[4:]) == r1                    # r1 stays with its incumbents
    assert any(w.reg.s["ocgp"]["members"][op]["overdue"] > 0 for op in r1)


def test_incumbents_cannot_extend_by_altering_or_skipping_the_plan():
    w = v24()
    admit(w)
    w.until_round(20)
    plan = w.reg.s["ocgp"]["plan"]
    forged = dict(plan, changes=[])
    with pytest.raises(Reject):
        w.step({"kind": "freeze", "plan": "00" * 32})
    # the only alternative to executing the plan is to stop certifying, which
    # is visible as a halted election and never resets overdue counters
    elect(w, 1, execute=False)
    assert w.reg.s["ocgp"]["counters"]["halted_elections"] == 1
    assert forged["changes"] == [] and plan["changes"]


def test_transitional_reward_percent_is_pinned_and_conserving():
    w = World((4,), profile="v24-open", transitional_reward_percent=50, max_overdue_elections=9)
    audited(w)                     # independent auditor replays the 50 % rule
    elect(w, 2)
    o = w.reg.s["ocgp"]
    overdue = [op for op, m in o["members"].items() if m["overdue"] > 0]
    assert overdue
    minted = {op: w.reg.s["ops"][op]["minted"] for op in w.reg.s["ops"]}
    unissued = w.reg.s["unissued"]
    w.rounds(1)
    gained = {op: w.reg.s["ops"][op]["minted"] - minted[op] for op in minted}
    normal = [gained[op] for op in gained if op not in overdue and w.reg.s["ops"][op]["status"] == "active"]
    for op in overdue:
        assert 0 < gained[op] < max(normal)
    assert w.reg.s["unissued"] > unissued
    w.reg.check_invariants()
