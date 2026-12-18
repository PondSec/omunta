"""POCC-002: PoCC in the consensus path (profile ``v32-pocc``) on the real
registry with ML-DSA signatures and chiapos plots (k = 18, lab parameters).

Covers ticket and plot binding, replica-verified space proofs, the response
deadline, beacon-bound challenges, attested concurrent probes (assigned seat,
complete groups, shared uplink), the household cap, continuous qualification,
the unit-weighted guardian lottery and the separate genesis cohort (ROT-001e).
"""
import copy
from collections import Counter

import pytest

pytest.importorskip("chiapos")

from pocc_world import LAB, MBIT, Plots, PoccWorld  # noqa: E402
from omunta.core import params as P, pq  # noqa: E402
from omunta.core.codec import Reject  # noqa: E402
from omunta.core.registry import Registry  # noqa: E402
from omunta.ocgp import pocc as PO  # noqa: E402
from omunta.research import space_tickets as T  # noqa: E402


@pytest.fixture(scope="module")
def plots(tmp_path_factory):
    return Plots(tmp_path_factory.mktemp("pocc-plots"))


@pytest.fixture(scope="module")
def tickets(plots):
    """Five tickets: a..d with one plot each, e with three plots."""
    out = {n: plots.ticket(1) for n in "abcd"}
    out["e"] = plots.ticket(3)
    return out


def qualify(w, holders, epochs=None):
    for _ in range(epochs or w.reg.params.pocc_probation_epochs):
        w.honest_epoch(holders)
    w.to_epoch_open()                       # closes the last epoch


# ------------------------------------------------------------- parameters
def test_profile_is_genesis_bound_and_defaults_fix_s0_to_one_k32_plot():
    p = P.cooperative(300, profile="v32-pocc")
    assert p.pocc and p.quorum_rule == "aq7" and p.cohort_cap
    assert p.pocc_s0_bytes == T.plot_bytes(32) and p.pocc_min_k == 32 and p.pocc_unit_cap == 10
    assert (p.pocc_probe_lead_seconds, p.pocc_probe_seconds, p.pocc_probe_tolerance_permille) == (4, 20, 30)
    assert P.parse(p.wire()) == p
    w = p.wire()
    w["profile"] = "v32-adaptive-q7"
    with pytest.raises(Reject):
        P.parse(w)                          # PoCC fields are refused in every other profile
    with pytest.raises(Reject, match="PoCC parameters require"):
        P.Params(**{**P.cooperative(300, profile="v32-adaptive-q7").__dict__, "pocc_unit_cap": 3})
    assert "pocc_unit_cap" not in P.cooperative(300, profile="v32-adaptive-q7").wire()


def test_other_profiles_reject_pocc_changes():
    from ocgp_world import World
    w = World((4,) * 7, full=0, profile="v32-adaptive-q7", cohort_rounds=40)
    with pytest.raises(Reject, match="require the v32-pocc profile"):
        w.step({"kind": "pocc_epoch", "epoch": 1, "space": [], "probes": []}, with_round=False)


# ------------------------------------------------------------- ticket binding
def test_ticket_binding_rules(tickets):
    w = PoccWorld()
    a, b = w.admit("r0"), w.admit("r1")
    with pytest.raises(Reject, match="admitted credential"):
        w.step(w.ticket_change("ff" * 32, tickets["a"], "g", guardian_seed=pq.new_seed()), with_round=False)
    bad = w.ticket_change(a, tickets["a"], "g", guardian_seed=pq.new_seed())
    with pytest.raises(Reject, match="guardian signature"):
        w.step(bad, with_round=False)
    with pytest.raises(Reject, match="k >= min_k"):
        w.step(w.ticket_change(a, tickets["a"], "g", plots=[[0, 17]]), with_round=False)
    with pytest.raises(Reject, match="sorted by index"):
        w.step(w.ticket_change(a, tickets["e"], "g", plots=[[1, 18], [0, 18]]), with_round=False)
    w.register(a, tickets["a"], "g")
    with pytest.raises(Reject, match="used by another credential"):
        w.register(b, tickets["a"], "g")    # one ticket key (and so its plots) for one credential
    guardian_pub = w.reg.s["ops"][b]["keys"][-1][0]
    as_ticket = {"pub": guardian_pub, "seed": w.seed[b], "prover": tickets["b"]["prover"]}
    with pytest.raises(Reject, match="guardian key"):
        w.step(w.ticket_change(b, as_ticket, "g", plots=[[0, 18]]), with_round=False)
    # plot ids derive from the ticket key: a foreign plot cannot be named at all
    assert w.book["plot_owner"] == {T.plot_id(tickets["a"]["pub"], 0).hex(): a}


def test_ticket_replay_on_another_head_is_rejected(tickets):
    w = PoccWorld()
    a = w.admit("r0")
    ch = w.ticket_change(a, tickets["a"], "g")
    w.step()
    with pytest.raises(Reject, match="guardian signature"):
        w.step(ch, with_round=False)


# ------------------------------------------------------------- space proofs
def test_units_need_space_and_bandwidth_and_count_from_epoch_plus_two(tickets):
    w = PoccWorld()
    a = w.admit("r0")
    w.to_epoch_open()
    w.register(a, tickets["a"], "ga", settle=False)
    with pytest.raises(Reject, match="without a counting ticket"):
        w.evidence(w.space(a, tickets["a"]))           # registered after the beacon: epoch + 2 only
    w.to_epoch_open()
    with pytest.raises(Reject, match="without a counting ticket"):
        w.evidence(w.space(a, tickets["a"]))           # group fixed before R_{e+2} is revealed (POCC-002d)
    w.to_epoch_open()
    w.evidence(w.space(a, tickets["a"]))               # space only
    w.to_epoch_open()
    w.evidence([], [w.probe("ga", 5 * MBIT, {a: 5 * MBIT})])   # bandwidth only
    w.to_epoch_open()
    assert w.book["history"][a] == [0, 0]
    w.evidence(w.space(a, tickets["a"]), [w.probe("ga", 5 * MBIT, {a: 5 * MBIT})])
    w.to_epoch_open()
    assert w.book["history"][a] == [0, 0, 1]


def test_response_deadline_and_beacon_binding(tickets):
    w = PoccWorld()
    a = w.admit("r0")
    w.register(a, tickets["a"], "ga")
    w.to_epoch_open()
    old_beacon, old_epoch = w.book["beacon"], w.book["epoch"]
    stale = w.space(a, tickets["a"])
    w.step()
    w.step()                                           # two rounds after the beacon
    with pytest.raises(Reject, match="response deadline"):
        w.evidence(stale)
    w.to_epoch_open()
    replay = w.space(a, tickets["a"], beacon=old_beacon, epoch=old_epoch)
    eff = w.evidence(replay)                           # last epoch's proofs fail this epoch's challenges
    assert w.book["counters"]["plots_failed"] == 1 and w.book["cur"]["space"] == {}
    assert eff is not None
    forged = copy.deepcopy(w.space(a, tickets["a"]))
    with pytest.raises(Reject, match="plot proven twice"):
        w.evidence(forged)                             # the plot already got its single chance


def test_forged_and_truncated_proofs_do_not_count(tickets):
    w = PoccWorld()
    a = w.admit("r0")
    w.register(a, tickets["a"], "ga")
    w.to_epoch_open()
    ent = w.space(a, tickets["a"])[0]
    ent["proofs"] = [[j, "00" * (8 * 18)] for j in range(16)]
    w.evidence([ent])
    assert w.book["counters"]["plots_failed"] == 1 and w.book["counters"]["plots_ok"] == 0
    w.to_epoch_open()
    ent = w.space(a, tickets["a"])[0]
    ent["proofs"] = ent["proofs"][:3]                  # fewer than pocc_min_proofs
    w.evidence([ent])
    assert w.book["counters"]["plots_ok"] == 0


# ------------------------------------------------------------- probes
def test_probe_needs_assigned_seat_and_complete_group(tickets):
    w = PoccWorld()
    a, b = w.admit("r0"), w.admit("r1")
    w.register(a, tickets["a"], "shared")
    w.register(b, tickets["b"], "shared")
    w.to_epoch_open()
    cfg = w.reg.config()
    right = w.assigned("shared")
    assert len(right) == 3 and len(set(right)) == 3
    wrong = next(x for x in sorted(cfg.eligible) if x not in right)
    with pytest.raises(Reject, match="assigned seat"):
        w.evidence([], [w.probe("shared", 10 * MBIT, {a: 5 * MBIT, b: 5 * MBIT},
                                reports={wrong: 10 * MBIT, right[0]: 10 * MBIT, right[1]: 10 * MBIT})])
    with pytest.raises(Reject, match="majority"):
        w.evidence([], [w.probe("shared", 10 * MBIT, {a: 5 * MBIT, b: 5 * MBIT}, reports={right[0]: 10 * MBIT})])
    with pytest.raises(Reject, match="every counting member"):
        w.evidence([], [w.probe("shared", 5 * MBIT, {a: 5 * MBIT})])
    good = w.probe("shared", 10 * MBIT, {a: 5 * MBIT, b: 5 * MBIT})
    forged = dict(good, reports=[[good["reports"][0][0], 20 * MBIT, good["reports"][0][2]]] + good["reports"][1:])
    with pytest.raises(Reject, match="prober signature"):
        w.evidence([], [forged])
    w.evidence([], [good])
    with pytest.raises(Reject, match="one probe per uplink group"):
        w.evidence([], [good])


def test_shared_uplink_is_split_never_multiplied(tickets):
    """Two credentials behind one 6 Mbit/s uplink claim 5 Mbit/s each: the
    measured total plus 30 permille is split, so neither reaches B0."""
    w = PoccWorld()
    a, b = w.admit("r0"), w.admit("r1")
    w.register(a, tickets["a"], "home", settle=False)
    w.register(b, tickets["b"], "home")
    w.to_epoch_open()
    w.evidence(w.space(a, tickets["a"]) + w.space(b, tickets["b"]),
               [w.probe("home", 6 * MBIT, {a: 5 * MBIT, b: 5 * MBIT})])
    bw = w.book["cur"]["bw"]
    assert bw[a] + bw[b] <= 6 * MBIT * 1000 // 970 and max(bw.values()) < 5 * MBIT
    w.to_epoch_open()
    assert w.book["history"][a] == w.book["history"][b] == [0]
    # with 10 Mbit/s measured both reach one unit; 9.7 Mbit/s is the tolerance edge
    w.evidence(w.space(a, tickets["a"]) + w.space(b, tickets["b"]),
               [w.probe("home", 9_700_000, {a: 5 * MBIT, b: 5 * MBIT})])
    w.to_epoch_open()
    assert w.book["history"][a] == w.book["history"][b] == [0, 1]


# ------------------------------------------------------------- cap and qualification
def test_household_cap_limits_units_per_credential(tickets):
    w = PoccWorld()
    e = w.admit("r0")
    w.register(e, tickets["e"], "ge")
    qualify(w, {e: tickets["e"]})
    assert w.book["history"][e][-3:] == [2, 2, 2]      # 3 plots and 15 Mbit/s, capped at 2 units
    assert w.reg.ocgp.pocc.units_now(w.reg.s, e) == 2


def test_qualification_needs_the_full_probation_and_restarts_on_new_ticket(tickets, plots):
    w = PoccWorld()
    a = w.admit("r0")
    w.register(a, tickets["a"], "ga")
    qualify(w, {a: tickets["a"]}, epochs=2)
    assert w.book["history"][a] == [1, 1]
    assert not w.reg.ocgp.qualified(w.reg.s, a)        # 2 of 3 probation epochs
    w.honest_epoch({a: tickets["a"]}, advance=False)
    w.to_epoch_open()
    assert w.reg.ocgp.qualified(w.reg.s, a)
    w.register(a, plots.ticket(1), "ga")               # new plots: probation restarts
    assert w.book["history"][a] == [] and not w.reg.ocgp.qualified(w.reg.s, a)


def test_lapse_expires_qualification(tickets):
    w = PoccWorld()
    a = w.admit("r0")
    w.register(a, tickets["a"], "ga")
    qualify(w, {a: tickets["a"]})
    assert w.reg.ocgp.qualified(w.reg.s, a)
    w.to_epoch_open()                                  # an epoch without evidence: availability 1000 permille broken
    assert not w.reg.ocgp.qualified(w.reg.s, a)


def test_self_dealt_service_gives_no_units(tickets):
    """Eigenhandel: a member without plots and probe never qualifies, whatever
    else it does; there is no other path into the PoCC history."""
    w = PoccWorld()
    a = w.admit("r0")
    for _ in range(5):
        w.to_epoch_open()
    assert w.reg.ocgp.pocc.units_now(w.reg.s, a) == 0 and not w.reg.ocgp.qualified(w.reg.s, a)


# ------------------------------------------------------------- lottery and cohorts
def test_lottery_order_is_deterministic_and_proportional():
    weights = {"x": 1, "y": 3, "z": 0}
    first = Counter(PO.order("c", f"root{i}", 1, "r0", weights)[0] for i in range(4000))
    assert set(first) == {"x", "y"}                    # weight 0 is never drawn
    assert 0.70 < first["y"] / 4000 < 0.80             # expected 0.75
    assert PO.order("c", "r", 1, "r0", weights) == PO.order("c", "r", 1, "r0", dict(reversed(weights.items())))
    split = Counter()
    for i in range(4000):                              # splitting weight 3 into 3 x 1 changes nothing
        o = PO.order("c", f"root{i}", 1, "r0", {"x": 1, "y1": 1, "y2": 1, "y3": 1})
        split["y" if o[0].startswith("y") else "x"] += 1
    assert 0.70 < split["y"] / 4000 < 0.80


def test_pocc_qualified_member_wins_seat_unqualified_never(tickets):
    w = PoccWorld()
    a, idle = w.admit("r0"), w.admit("r0")
    w.register(a, tickets["a"], "ga")
    target = (w.reg.s["ocgp"]["election"] + 2) * 20
    while w.reg.s["rounds"] + w.reg.params.pocc_epoch_rounds <= target:
        w.honest_epoch({a: tickets["a"]})              # continuous evidence up to the election
    w.until_round(target)
    plan = w.reg.s["ocgp"]["plan"]
    assert plan is not None and [c[2] for c in plan["changes"]] == [a]
    row = next(r for r in w.reg.s["ocgp"]["snapshot"]["pool"] if r[0] == a)
    assert row[4] == 1                                 # lottery weight recorded at the cutoff
    w.execute_plan()
    assert w.reg.s["ops"][a]["status"] == "active" and w.reg.s["ops"][idle]["status"] == "member"


def test_genesis_cohort_is_separate(tickets):
    w = PoccWorld()
    founders = list(w.reg.s["ocgp"]["members"])
    a = w.admit("r0")                                  # admitted inside the first cohort window
    cohort = w.reg.ocgp.cohort_of_fn(w.reg.s)
    assert {cohort(c) for c in founders} == {PO.GENESIS_COHORT}
    assert cohort(a) == 0
    w2 = PoccWorld(pocc_genesis_cohort=0)
    c2 = w2.reg.ocgp.cohort_of_fn(w2.reg.s)
    assert {c2(c) for c in w2.reg.s["ocgp"]["members"]} == {0}


@pytest.mark.parametrize("profile", P.POCC_PROFILES)
def test_replay_from_genesis_reproduces_pocc_state(tickets, profile):
    w = PoccWorld(profile=profile)
    bodies = []
    apply = w.apply

    def record(body, ready=None):
        bodies.append((copy.deepcopy(body), copy.deepcopy(ready)))
        return apply(body, ready)

    w.apply = record
    a = w.admit("r0")
    w.register(a, tickets["a"], "ga")
    qualify(w, {a: tickets["a"]})
    fresh = Registry(w.genesis)
    from omunta.core.registry import step_value
    for body, ready in bodies:
        fresh.apply(body, step_value(body), ready)
    assert fresh.state_root() == w.reg.state_root()
    assert fresh.s["ocgp"]["pocc"] == w.reg.s["ocgp"]["pocc"]


def test_lab_defaults_are_consistent():
    assert LAB["pocc_s0_bytes"] == T.plot_bytes(18)


# ------------------------------------------------------------- POCC-002a
@pytest.mark.parametrize("lie", ["inflate", "deflate", "withhold"])
def test_one_dishonest_prober_of_three_changes_nothing(tickets, lie):
    """A Sybil group behind 6 Mbit/s claims 2 x B0. One of the three assigned
    probers lies (attests 100 Mbit/s), sabotages an honest member (0) or
    stays silent: the majority value decides."""
    w = PoccWorld()
    a, b, h = w.admit("r0"), w.admit("r1"), w.admit("r2")
    w.register(a, tickets["a"], "sybil", settle=False)
    w.register(b, tickets["b"], "sybil", settle=False)
    w.register(h, tickets["c"], "honest")
    w.to_epoch_open()
    sy, ho = w.assigned("sybil"), w.assigned("honest")
    rs = {sy[0]: 6 * MBIT, sy[1]: 6 * MBIT, sy[2]: 6 * MBIT}
    rh = {ho[0]: 5 * MBIT, ho[1]: 5 * MBIT, ho[2]: 5 * MBIT}
    if lie == "inflate":
        rs[sy[2]] = 100 * MBIT
    elif lie == "deflate":
        rh[ho[2]] = 0
    else:
        del rs[sy[2]], rh[ho[2]]
    space = w.space(a, tickets["a"]) + w.space(b, tickets["b"]) + w.space(h, tickets["c"])
    w.evidence(space, [w.probe("sybil", 0, {a: 5 * MBIT, b: 5 * MBIT}, reports=rs),
                       w.probe("honest", 0, {h: 5 * MBIT}, reports=rh)])
    w.to_epoch_open()
    assert w.book["history"][a] == w.book["history"][b] == [0]
    assert w.book["history"][h] == [1]


def test_two_dishonest_probers_of_three_win(tickets):
    """The bound of POCC-002a: a majority of the assigned probers decides."""
    w = PoccWorld()
    a, b = w.admit("r0"), w.admit("r1")
    w.register(a, tickets["a"], "sybil", settle=False)
    w.register(b, tickets["b"], "sybil")
    w.to_epoch_open()
    sy = w.assigned("sybil")
    w.evidence(w.space(a, tickets["a"]) + w.space(b, tickets["b"]),
               [w.probe("sybil", 0, {a: 5 * MBIT, b: 5 * MBIT},
                        reports={sy[0]: 6 * MBIT, sy[1]: 100 * MBIT, sy[2]: 100 * MBIT})])
    w.to_epoch_open()
    assert w.book["history"][a] == w.book["history"][b] == [1]


def test_majority_total_and_prober_assignment():
    assert PO.majority_total([1, 5, 9], 3) == 5
    assert PO.majority_total([5, 9], 3) == 5
    assert PO.majority_total([0, 4, 5, 6, 100], 5) == 5
    with pytest.raises(Reject, match="majority"):
        PO.majority_total([5], 3)
    seats = PO.prober_seats("c", "b", "g", {"s1", "s2"}, 3)
    assert sorted(seats) == ["s1", "s2"]
    assert PO.prober_seats("c", "b", "g", {f"s{i}" for i in range(28)}, 3) == \
        PO.prober_seats("c", "b", "g", [f"s{i}" for i in reversed(range(28))], 3)


def test_pocc_probers_parameter_is_odd_and_bounded():
    """POCC-002a: default three probers; even or out-of-range counts are rejected at genesis."""
    base = P.cooperative(300, profile="v32-pocc")
    assert base.pocc_probers == 3
    for bad in (0, 2, 4, 17):
        with pytest.raises(Reject, match="probers"):
            P.Params(**{**base.__dict__, "pocc_probers": bad})


@pytest.mark.parametrize("profile, expected", [(P.POCC_PROFILE, 3), (P.STRICT_POCC_PROFILE, 0)])
def test_asymmetric_streams_can_exceed_physical_capacity(tickets, profile, expected):
    """SYBIL-001 counterexample. Synthetic rates, honest extrapolation, no WAN claim."""
    w = PoccWorld(profile=profile)
    holders = {w.admit(f"r{i}"): tickets[n] for i, n in enumerate("abc")}
    groups = {cid: f"g{i}" for i, cid in enumerate(holders)}
    for cid, ticket in holders.items():
        w.register(cid, ticket, groups[cid], settle=False)
    w.to_epoch_open()
    w.to_epoch_open()
    space, probes = [], []
    received = [1_650_000, 1_650_000, 0]
    for cid, ticket in holders.items():
        space.extend(w.space(cid, ticket))
        reports = dict(zip(w.assigned(groups[cid]), [3 * b for b in received]))
        probes.append(w.probe(groups[cid], 0, {cid: 5 * MBIT}, reports=reports))
    w.evidence(space, probes)
    w.to_epoch_open()
    assert len(holders) * sum(received) < 2 * 5 * MBIT
    assert sum(w.book["history"][cid][-1] for cid in holders) == expected


def test_strict_genesis_rejects_tolerance():
    p = P.cooperative(300, profile=P.STRICT_POCC_PROFILE)
    assert p.pocc and p.quorum_rule == "aq7" and P.parse(p.wire()) == p
    with pytest.raises(Reject, match="zero tolerance"):
        P.parse({**p.wire(), "pocc_probe_tolerance_permille": 1})


def test_strict_bandwidth_threshold(tickets):
    w = PoccWorld(profile=P.STRICT_POCC_PROFILE)
    cid = w.admit("r0")
    w.register(cid, tickets["a"], "g")
    for rate, expected in [(7_499_999, 0), (7_500_000, 1)]:
        w.honest_epoch({cid: tickets["a"]}, bw=rate)
        w.to_epoch_open()
        assert w.book["history"][cid][-1] == expected


def test_strict_signed_reports_bound_credit_and_expose_withholding(tickets):
    w = PoccWorld(profile=P.STRICT_POCC_PROFILE)
    cid = w.admit("r0")
    w.register(cid, tickets["a"], "g")
    w.to_epoch_open()
    for rates, credit in [([6, 6, 100], 4), ([6, 6], 2), ([6, 0, 6], 2), ([6, 100, 100], 5)]:
        reports = dict(zip(w.assigned("g"), [r * MBIT for r in rates]))
        w.evidence(probes=[w.probe("g", 0, {cid: 5 * MBIT}, reports=reports)])
        assert w.book["cur"]["bw"][cid] == credit * MBIT
        w.to_epoch_open()
    with pytest.raises(Reject, match="majority"):
        w.evidence(probes=[w.probe("g", 0, {cid: 5 * MBIT}, reports={w.assigned("g")[0]: 100 * MBIT})])


def test_strict_requires_latest_epoch_even_with_probation_slack(tickets):
    with pytest.raises(Reject, match="latest epoch"):
        P.cooperative(profile=P.STRICT_POCC_PROFILE, pocc_validity_epochs=2)
    w = PoccWorld(profile=P.STRICT_POCC_PROFILE, pocc_availability_permille=660)
    a = w.admit("r0")
    w.register(a, tickets["a"], "ga")
    for _ in range(3):
        w.honest_epoch({a: tickets["a"]}, bw=7_500_000)
    w.to_epoch_open()
    assert w.reg.ocgp.pocc.units_now(w.reg.s, a) == 1
    w.to_epoch_open()
    assert w.book["history"][a][-3:] == [1, 1, 0]
    assert w.reg.ocgp.pocc.units_now(w.reg.s, a) == 0


def test_strict_lottery_caps_snapshot_by_current_units(tickets, monkeypatch):
    w = PoccWorld(profile=P.STRICT_POCC_PROFILE, pocc_availability_permille=660)
    a = w.admit("r0")
    w.register(a, tickets["e"], "ga")
    target = (w.reg.s["ocgp"]["election"] + 2) * 20
    seen = []
    order = PO.order

    def capture(chain, seed, election, region, weights):
        if a in weights:
            seen.append(weights[a])
        return order(chain, seed, election, region, weights)

    monkeypatch.setattr(PO, "order", capture)
    while w.reg.s["rounds"] < target - 5:
        rate = 7_500_000 if w.reg.s["rounds"] == target - 10 else 15 * MBIT
        w.honest_epoch({a: tickets["e"]}, bw=rate)
    w.until_round(target)
    pool = w.reg.s["ocgp"]["snapshot"]["pool"]
    assert next(row[4] for row in pool if row[0] == a) == 2
    assert seen and set(seen) == {1}


def test_strict_fifteen_probers_seven_fault_boundary(tickets):
    """SYBIL-001: same seven-seat fault budget as static 7x4 AQ7 availability."""
    w = PoccWorld(profile=P.STRICT_POCC_PROFILE, pocc_probers=15)
    a = w.admit("r0")
    w.register(a, tickets["a"], "g")
    w.to_epoch_open()
    # 8 honest reports at 9 Mbit/s imply 8 * 9/15 = 4.8 Mbit/s.
    # Losing seven reports also demonstrates the cost to honest candidates.
    for rates, expected in [([9] * 8 + [100] * 7, 4_800_000),
                            ([9] * 8, 600_000),
                            ([0] * 7 + [100] * 8, 5_000_000)]:
        seats = w.assigned("g")
        assert len(set(seats)) == 15
        reports = dict(zip(seats, (r * MBIT for r in rates)))
        w.evidence(probes=[w.probe("g", 0, {a: 5 * MBIT}, reports=reports)])
        assert w.book["cur"]["bw"][a] == expected
        w.to_epoch_open()
