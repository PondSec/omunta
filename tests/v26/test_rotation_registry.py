"""v26-decentralized on the real registry (no network): cohort cap,
founders, generations, key rotation, transparent halts, determinism,
money and reserve invariants. The v25-secure runs are the control."""
import copy

import pytest

from ocgp_world import World
from omunta.audit.reserve import ReserveAccounts
from omunta.core import pq
from omunta.core.codec import Reject
from omunta.core.registry import Registry, step_value
from omunta.ocgp import messages as OM, selection as SEL


def world(profile="v26-decentralized", sizes=(4,), W=40, cap=1, **kw):
    kw.setdefault("admissions_per_election", 16)
    extra = dict(cohort_rounds=W, cohort_seat_cap=cap) if profile == "v26-decentralized" else {}
    return World(sizes, profile=profile, obligation_rounds=20, evidence_window=20, lock_rounds=200, **extra, **kw)


def admit_at(w, region="r0"):
    a = w.new_applicant(region)
    ch, h = w.application(a)
    w.step(ch, with_round=False)
    w.step({"kind": "admit", "app": h, "endorsements": w.endorse(h, a["cid"])}, with_round=False)
    return a["cid"]


def seated(w):
    s = w.reg.s
    return [s["seats"][x]["occupant"] for x in w.reg.geometry.seats]


def elections(w, count, check=None):
    hist = []
    for _ in range(count):
        w.until_round((w.reg.s["ocgp"]["election"] + 1) * 20)
        if w.reg.s["ocgp"]["plan"] is not None:
            w.execute_plan()
        if check:
            check(w)
        hist.append(seated(w))
    return hist


def cohorts_of(w, ops):
    m = w.reg.s["ocgp"]["members"]
    return [SEL.cohort(m[o]["admitted"], w.reg.params.cohort_rounds) for o in ops if o is not None]


def build(profile, block_first=6, w=None):
    """Honest members admitted one per 20 rounds, then 4 credentials of one
    group in one burst (same round), then more honest members."""
    w = w or world(profile)
    group = set()
    for _ in range(block_first):
        admit_at(w)
        w.rounds(20)
    for _ in range(4):
        group.add(admit_at(w))
    for _ in range(8):
        w.rounds(20)
        admit_at(w)
    return w, group


def test_block_group_capped_in_v26_but_takes_every_seat_in_v25():
    w25, g25 = build("v25-secure")
    w26, g26 = build("v26-decentralized")
    max25 = max(sum(o in g25 for o in seats) for seats in elections(w25, 30))
    max26 = max(sum(o in g26 for o in seats) for seats in elections(w26, 30))
    assert max25 == 4                       # v0.25 FIFO: the whole configuration
    assert max26 == 1                       # v0.26: one cohort, cap 1
    # K1: same admission round -> span 0 -> cap * 1
    assert max26 <= SEL.max_seats_for_span(0, 40, 1)


def test_cap_invariant_holds_after_every_handover():
    w, _ = build("v26-decentralized")

    def check(w):
        counts = {}
        for c in cohorts_of(w, seated(w)):
            counts[c] = counts.get(c, 0) + 1
        for c, v in counts.items():
            assert c == 0 or v <= 1        # only the genesis cohort may exceed the cap
    elections(w, 40, check)


def test_genesis_cohort_shrinks_to_cap_after_first_term():
    w, _ = build("v26-decentralized")
    hist = elections(w, 12)
    founders = set(o.op_id for o in w.ops)
    term = 4                                # 4 seats, rotation_k 1
    for seats in hist[term:]:
        assert sum(o in founders for o in seats) <= 1


def test_three_generations_all_founders_out_and_reserve_book_consistent():
    w = world()
    auditor = ReserveAccounts(w.genesis)
    apply = w.apply

    def checked(body, ready=None):
        eff = apply(body, ready)
        auditor.apply(body, eff)
        auditor.compare(w.reg.s)
        w.reg.reserve.check(w.reg.s)
        return eff
    w.apply = checked
    build("v26-decentralized", block_first=10, w=w)
    elections(w, 14)
    o = w.reg.s["ocgp"]
    assert o["counters"]["handovers"] >= 12
    founders = set(op.op_id for op in w.ops)
    assert not founders & set(seated(w))
    # money conservation is a consensus check of every step (registry._check)
    # and the independent auditor above recomputed every balance
    w.reg.check_invariants()
    assert auditor is not None


def test_unfilled_slot_keeps_incumbent_and_reports_cohort_cap():
    w = world()
    w.rounds(45)                            # leave the genesis cohort (rounds 0..39)
    # four credentials in ONE cohort (same round): only one may enter
    for _ in range(4):
        admit_at(w)
    hist = elections(w, 6)
    o = w.reg.s["ocgp"]
    founders = set(op.op_id for op in w.ops)
    assert all(len([x for x in seats if x not in founders]) <= 1 for seats in hist)
    assert len([x for x in hist[-1] if x not in founders]) == 1
    assert o["halt"] is not None and o["halt"]["reason"] == "cohort cap: no admissible successor"
    assert o["halt"]["overdue"]                             # visible transitional mandates
    assert all(x is not None for x in hist[-1])            # no seat left empty
    assert w.reg.geometry.flat == 3                         # thresholds unchanged
    assert o["halt"] is None or o["halt"]["reason"] in ("cohort cap: no admissible successor",
                                                        "no qualified successor")
    plans = [r for r in w.reg.s["ocgp"]["decisions"]]       # decisions stay bounded
    assert len(plans) <= 64


def test_cohort_is_bound_to_credential_not_key():
    w = world()
    w.rounds(45)
    a = admit_at(w)
    m = w.reg.s["ocgp"]["members"][a]
    before = (m["admitted"], SEL.cohort(m["admitted"], 40))
    s = w.reg.s
    new = pq.new_seed()
    nk = pq.public_key(new)
    pop = pq.sign(new, OM.member_request(w.chain, a, "pop", {"new_key": nk, "step": s["step"]}))
    body = {"version": s["version"], "step": s["step"], "new_key": nk, "pop": pop}
    sig = pq.sign(w.seed[a], OM.member_request(w.chain, a, "rotate-key", body))
    w.step({"kind": "member", "cred": a, "action": "rotate-key", "body": body, "sig": sig})
    w.seed[a] = new
    m = w.reg.s["ocgp"]["members"][a]
    assert (m["admitted"], SEL.cohort(m["admitted"], 40)) == before
    # pause and resume: back of the queue, same cohort
    s = w.reg.s
    for action in ("pause", "resume"):
        s = w.reg.s
        body = {"version": s["version"], "step": s["step"], "new_key": None, "pop": None}
        w.step({"kind": "member", "cred": a, "action": action, "body": body,
                "sig": pq.sign(w.seed[a], OM.member_request(w.chain, a, action, body))})
    m = w.reg.s["ocgp"]["members"][a]
    assert m["admitted"] == before[0] and m["queue_since"] > before[0]
    assert w.reg.op_of_key(nk) == a                       # same credential, new key


def test_full_replay_from_genesis_is_byte_identical():
    w = world()
    bodies = []
    apply = w.apply

    def rec(body, ready=None):
        bodies.append((copy.deepcopy(body), ready))
        return apply(body, ready)
    w.apply = rec
    for _ in range(5):
        admit_at(w)
        w.rounds(20)
    elections(w, 8)
    other = Registry(w.genesis)
    plans = []
    for body, ready in bodies:
        other.apply(body, step_value(body), ready)
        plans.append((other.s["ocgp"]["plan"] or {}).get("hash"))
    assert other.state_root() == w.reg.state_root()
    assert other.s["ocgp"] == w.reg.s["ocgp"]
    assert any(plans)


def test_plan_with_modified_selection_is_rejected():
    """Incumbents cannot freeze a plan other than the derived one."""
    w = world()
    for _ in range(3):
        admit_at(w)
        w.rounds(20)
    w.until_round((w.reg.s["ocgp"]["election"] + 1) * 20)
    plan = w.reg.s["ocgp"]["plan"]
    assert plan is not None and "cohort_blocked" in plan
    with pytest.raises(Reject):
        w.step({"kind": "freeze", "plan": "00" * 32})


def test_reserve_size_never_changes_the_v26_plan():
    """F4: wealth gives no selection weight (the cohort rule reads no reserve)."""
    w, _ = build("v26-decentralized")
    elections(w, 3)
    w.until_round((w.reg.s["ocgp"]["election"] + 1) * 20)
    plan = w.reg.s["ocgp"]["plan"]
    assert plan is not None
    richer = copy.deepcopy(w.reg.s)
    for i, (op, o) in enumerate(sorted(richer["ops"].items())):
        o["locked"] = 10 ** 13 * (len(richer["ops"]) - i)
        o["available"] = 10 ** 12 * i
    e = richer["ocgp"]["election"]
    richer["ocgp"]["plan"] = None
    assert w.reg.ocgp.plan(richer, e)["changes"] == plan["changes"]


def test_v25_profile_plans_are_unchanged_by_v26_code():
    """Control: v25-secure keeps plain FIFO (no cohort field in the plan)."""
    w, group = build("v25-secure")
    w.until_round((w.reg.s["ocgp"]["election"] + 1) * 20)
    plan = w.reg.s["ocgp"]["plan"]
    assert plan is None or "cohort_blocked" not in plan


def test_key_rotation_of_a_sitting_guardian_is_refused_and_term_ends():
    """F7/F8: a sitting guardian cannot swap its key (only through a
    handover), so a key change can neither reset its term nor its
    liability; the term ends on schedule."""
    w = world()
    w.rounds(45)
    for _ in range(6):
        admit_at(w)
        w.rounds(40)
    elections(w, 3)
    founders = set(op.op_id for op in w.ops)
    g = next(x for x in seated(w) if x not in founders)
    m = w.reg.s["ocgp"]["members"][g]
    before = (m["mandate_since"], m["admitted"], m["queue_since"])
    s = w.reg.s
    new = pq.new_seed()
    nk = pq.public_key(new)
    pop = pq.sign(new, OM.member_request(w.chain, g, "pop", {"new_key": nk, "step": s["step"]}))
    body = {"version": s["version"], "step": s["step"], "new_key": nk, "pop": pop}
    sig = pq.sign(w.seed[g], OM.member_request(w.chain, g, "rotate-key", body))
    with pytest.raises(Reject, match="only through a handover"):
        w.step({"kind": "member", "cred": g, "action": "rotate-key", "body": body, "sig": sig})
    m = w.reg.s["ocgp"]["members"][g]
    assert (m["mandate_since"], m["admitted"], m["queue_since"]) == before
    hist = elections(w, 5)                  # one term = 4 elections
    assert any(g not in seats for seats in hist)


def test_insufficient_participants_are_reported_without_lowering_thresholds():
    """F10: no candidates at all -> visible halt, overdue incumbents,
    unchanged quorum thresholds and seat count."""
    w = world()
    geo = w.reg.geometry
    before = (geo.n, geo.flat, geo.regional, tuple(geo.local), geo.min_blocking_keys())
    genesis_seats = seated(w)
    assert elections(w, 6) == [genesis_seats] * 6
    o = w.reg.s["ocgp"]
    assert o["halt"] is not None and o["halt"]["reason"] == "no qualified successor"
    assert o["halt"]["overdue"]
    _, incumbent = o["halt"]["overdue"][0]
    assert o["members"][incumbent]["overdue"] == 6
    assert o["members"][incumbent]["mandate_since"] == 0
    assert o["members"][incumbent]["mandates"] == 1
    geo = w.reg.geometry
    assert (geo.n, geo.flat, geo.regional, tuple(geo.local), geo.min_blocking_keys()) == before
    assert all(x is not None for x in seated(w))


def test_late_application_waits_for_the_next_snapshot():
    w = world()
    w.until_round(w.reg.ocgp.cutoff(3))
    snapshot = w.reg.s["ocgp"]["snapshot"]
    late = admit_at(w)
    assert w.reg.ocgp.qualified(w.reg.s, late)
    assert all(row[0] != late for row in snapshot["pool"])

    before = seated(w)
    assert elections(w, 1) == [before]
    o = w.reg.s["ocgp"]
    assert o["plan"] is None
    assert o["halt"]["reason"] == "no qualified successor"
    assert o["members"][late]["mandates"] == 0

    assert late in elections(w, 1)[0]
    o = w.reg.s["ocgp"]
    assert any(row[0] == late for row in o["snapshot"]["pool"])
    assert o["members"][late]["mandates"] == 1
    assert o["halt"] is None


def test_regular_mandate_ends_on_turn_and_credential_must_cool():
    w = world(W=20)
    w.until_round(25)
    first = admit_at(w)
    assert first in elections(w, 1)[0]
    first_handover = w.reg.s["ocgp"]["members"][first]["mandate_since"]
    assert first_handover == w.reg.s["rounds"]

    # One new qualified successor from a distinct cohort for each of the
    # next four elections. A region with four seats serves one turn each.
    for turn in range(1, 5):
        admit_at(w)
        occupied = elections(w, 1)[0]
        assert (first in occupied) == (turn < 4)
    assert w.reg.s["rounds"] - first_handover == 80

    o = w.reg.s["ocgp"]
    m = o["members"][first]
    assert first not in seated(w)
    assert m["mandate_since"] is None and m["mandates"] == 1
    assert m["cooldown_until"] == o["election"] + 1
    assert w.reg.ocgp.cooling(m, o["election"] + 1)
    assert not w.reg.ocgp.cooling(m, o["election"] + 2)
    assert first not in elections(w, 1)[0]
