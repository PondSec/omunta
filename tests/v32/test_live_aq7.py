"""Q7-003a: registry transitions in the opt-in live profile."""
import pytest

from omunta.core.codec import Reject
from omunta.core.quorum import Geometry
from omunta.v32.live import POLICY, check_step, layout


def test_live_ladder():
    for a, b in zip(POLICY.ladder, POLICY.ladder[1:]):
        check_step(layout(a), layout(b))
        check_step(layout(b), layout(a))
    for n in POLICY.ladder:
        with pytest.raises(Reject, match="adjacent"):
            check_step(layout(n), layout(n))
    for n in (0, 5, 16, 121, 4.0):
        with pytest.raises(Reject):
            layout(n)
    for i, a in enumerate(POLICY.ladder):
        for b in POLICY.ladder[i + 2:]:
            with pytest.raises(Reject, match="adjacent"):
                check_step(layout(a), layout(b))
            with pytest.raises(Reject, match="adjacent"):
                check_step(layout(b), layout(a))
    with pytest.raises(Reject):
        check_step(layout(4), Geometry(layout(8).regions))
    with pytest.raises(Reject):
        check_step(layout(4), Geometry(layout(8).regions[::-1], "aq7"))


def test_profile_is_genesis_bound():
    from omunta import devnet
    from omunta.core import params as P
    from omunta.core.registry import Registry

    ops = devnet.make_operators([4] * 7)

    def registry(profile, **kwargs):
        params = P.cooperative(profile=profile, **kwargs)
        return Registry(devnet.make_genesis(ops, params=params, start_unix=1000))

    live = registry(P.AQ7_LIVE_PROFILE)
    assert live.geometry == layout(4)
    assert live.params.cohort_cap and live.params.reserve_obligations
    assert P.parse(live.params.wire()) == live.params
    original = dict(live.genesis, params=P.cooperative(profile="v32-adaptive-q7").wire())
    assert live.chain != Registry(original).chain
    with pytest.raises(Reject, match="cohort"):
        registry(P.AQ7_LIVE_PROFILE, cohort_seat_cap=layout(4).min_blocking_keys())


def growth_world():
    """Synthetic post-admission pool with one distinct admission cohort per candidate."""
    from ocgp_world import World
    from omunta.core.params import AQ7_LIVE_PROFILE
    from omunta.ocgp.state import _member

    w = World((4,) * 7, full=0, tasks=1, profile=AQ7_LIVE_PROFILE, cohort_rounds=1)
    s = w.reg.s
    o = s["ocgp"]
    for i in range(84):
        region = f"r{i % 7}"
        a = w.new_applicant(region)
        keys, cid = a["keys"], a["cid"]
        declaration = dict(seat=None, region=region, label="candidate", tags=(), endpoint=None,
                           guardian_key=keys["guardian"], payout_key=keys["payout"], p2p_key=keys["p2p"])
        s["ops"][cid] = w.reg._new_op(declaration, "member", i + 1)
        for role, key in keys.items():
            s["lineage"][key] = [cid, role]
        o["members"][cid] = _member(region, i + 1)
        o["pool"].append(cid)
    for election in range(6, 9):
        for offset in (-4, 0):
            s["rounds"] = 20 * election + offset
            w.reg.ocgp.on_round(s, s["head"])
    return w


def test_live_growth_needs_new_quorum_and_preserves_old_config():
    w = growth_world()
    reg = w.reg
    before = reg.config()
    plan = reg.s["ocgp"]["plan"]
    assert plan["target_n"] == 8 and len(plan["changes"]) == 28
    assert reg.resize_phase() == "freeze"
    with pytest.raises(Reject, match="expected standalone AQ7 freeze"):
        reg.preview(w.base({"kind": "freeze", "plan": plan["hash"]}, rnd=w.round_body()), None)
    w.step({"kind": "freeze", "plan": plan["hash"]}, with_round=False)
    reports = [w.freeze_report(seat, []) for seat in sorted(before.eligible)]
    assert reg.resize_phase() == "seal"
    with pytest.raises(Reject, match="expected standalone AQ7 seal"):
        reg.preview(w.base({"kind": "seal", "plan": plan["hash"]}, rnd=w.round_body()), None)
    w.step({"kind": "seal", "plan": plan["hash"], "reports": reports, "proofs": []}, with_round=False)
    assert reg.resize_phase() == "handover"
    with pytest.raises(Reject, match="expected standalone AQ7 handover"):
        reg.preview(w.base({"kind": "handover", "plan": plan["hash"]}, rnd=w.round_body()), None)
    body = w.base({"kind": "handover", "plan": plan["hash"]})
    ready = w.ready(body)
    assert reg.geometry == layout(4)
    with pytest.raises(Reject, match="readiness"):
        w.apply(body, [row for row in ready if row[0] in before.eligible])
    assert reg.config() == before and reg.geometry == layout(4)
    w.apply(body, ready)
    assert reg.resize_phase() is None
    assert reg.config(0) == before
    assert reg.geometry == reg.ocgp.geometry == reg.config().geometry == layout(8)
    assert len(reg.config().eligible) == 56
    assert all(reg.config().key_of[k] == v for k, v in before.keys)
    w.step()
    reg.check_invariants()


def test_shrink_after_six_shortfalls_and_keep_reserves():
    from ocgp_world import World
    from omunta.core.params import AQ7_LIVE_PROFILE

    w = World((8,) * 7, full=0, tasks=1, profile=AQ7_LIVE_PROFILE)
    s = w.reg.s
    # A previous certified vacancy leaves one region below eight incumbents.
    op = s["seats"]["r0-g0"]["occupant"]
    s["seats"]["r0-g0"]["occupant"] = None
    s["ops"][op].update(status="paused", seat=None)
    s["ocgp"]["members"][op]["mandate_since"] = None
    w.reg.configs.append(w.reg._config(s, 1))
    s["version"] = 1
    for e in range(1, 7):
        for offset in (-4, 0):
            s["rounds"] = 20 * e + offset
            w.reg.ocgp.on_round(s, s["head"])
        if e < 6:
            assert w.reg.resize_phase() is None
    plan = s["ocgp"]["plan"]
    assert plan["target_n"] == 4 and len(plan["vacate"]) == 27
    w.step({"kind": "freeze", "plan": plan["hash"]}, with_round=False)
    reports = [w.freeze_report(seat, []) for seat in sorted(w.reg.config().eligible)]
    w.step({"kind": "seal", "plan": plan["hash"], "reports": reports, "proofs": []}, with_round=False)
    w.step({"kind": "handover", "plan": plan["hash"]}, with_round=False)
    assert w.reg.geometry == layout(4) and len(w.reg.config().eligible) == 28
    for _, cid in plan["vacate"]:
        account = w.reg.s["ops"][cid]
        assert account["seat"] is None and account["exit_until"] >= 120 + w.params.lock_rounds
    w.step()
    w.reg.check_invariants()


def test_snapshot_after_growth_requires_independent_trust(tmp_path):
    from omunta import snapshot
    from omunta.core import pq
    from omunta.core.codec import MAX_WIRE
    from omunta.core.registry import step_value
    from omunta.ledger import Ledger
    from test_resize_replay import certify

    w = growth_world()
    led = Ledger(w.genesis)
    led.reg = w.reg
    w.apply = lambda body, ready=None: certify(w, led, body, ready)
    plan = w.reg.s["ocgp"]["plan"]["hash"]
    w.step({"kind": "freeze", "plan": plan}, with_round=False)
    reports = [w.freeze_report(seat, []) for seat in sorted(w.reg.config().eligible)]
    w.step({"kind": "seal", "plan": plan, "reports": reports, "proofs": []}, with_round=False)
    sealed = snapshot.export(led, compact=True)
    message = snapshot.attestation_message(w.chain, w.reg.step, w.reg.head, *snapshot._digests(sealed))
    sealed["attestations"] = [[seat, pq.sign(seed, message)] for seat, seed in sorted(w.seat_seeds().items())]
    waiting = Ledger(w.genesis, snapshot=sealed)
    assert not waiting.mem_change
    body, successor = waiting.pending_ready_bodies()[0]
    assert successor.geometry == layout(8)
    assert waiting.pending_ready_bodies()[0][1] is successor
    for seat, signature in w.ready(body):
        waiting.add_ready(step_value(body), seat, signature)
    assert waiting.build_registry_body(99999)[0] == body
    waiting.close()
    w.step({"kind": "handover", "plan": plan}, with_round=False)
    w.step()
    snap = snapshot.export(led, compact=True)
    root, coins, configs = snapshot._digests(snap)
    msg = snapshot.attestation_message(w.chain, w.reg.step, w.reg.head, root, coins, configs)
    snap["attestations"] = [[seat, pq.sign(seed, msg)] for seat, seed in sorted(w.seat_seeds().items())]
    assert len(snapshot.live_bytes(snap)) > MAX_WIRE
    with pytest.raises(Reject, match="untrusted"):
        Ledger(w.genesis, snapshot=snap)
    trusted = {w.reg.config().digest}
    with pytest.raises(Reject, match="geometry"):
        snapshot.verify(snap, w.chain, w.reg.config(0), trusted)
    path = str(tmp_path / "restored.db")
    restored = Ledger(w.genesis, path, snapshot=snap, trusted_configs=trusted)
    restored.close()
    reopened = Ledger(w.genesis, path)
    assert reopened.reg.geometry == reopened.reg.ocgp.geometry == layout(8)
    assert reopened.reg.state_root() == root
    reopened.close()
    led.close()
