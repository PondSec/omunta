"""v0.24 open service pool at registry level: registration rules, queue,
admission pace, inactivity, exit and emission invariance under many keys."""
import pytest

from ocgp_world import World
from omunta.cli import service_registration
from omunta.core import pq, rewards
from omunta.core.codec import Reject
from omunta.ocgp import service as SV


def world(**kw):
    kw.setdefault("service_admit_interval", 1)
    return World((4,), profile="v24-open", **kw)


def reg(w, seeds=None, step=None, head=None, expires=None, label="n"):
    seeds = seeds or {"service": pq.new_seed(), "payout": pq.new_seed()}
    s = w.reg.s
    msg = service_registration(seeds, w.chain, s["step"] if step is None else step,
                               s["head"] if head is None else head,
                               s["rounds"] + 50 if expires is None else expires, label)
    return msg["change"], pq.key_id(pq.public_key(seeds["service"])), seeds


def test_registration_queue_and_paced_admission():
    w = world(service_admit_interval=2)
    ops = []
    for _ in range(3):
        ch, op, _ = reg(w)
        w.step(ch, with_round=False)
        ops.append(op)
    sp = w.reg.s["service_pool"]
    assert [q[0] for q in sp["queue"]] == ops and all(w.reg.s["ops"][o]["status"] == "service-pending" for o in ops)
    w.rounds(6)
    sp = w.reg.s["service_pool"]
    assert set(ops) <= set(sp["active"]) and sp["counters"]["admitted"] == 1 + 3
    # pace: never more than one admission per two rounds
    assert w.reg.s["ops"][ops[1]]["admitted_round"] - w.reg.s["ops"][ops[0]]["admitted_round"] >= 2


def test_registration_binding_and_replay_rules():
    w = world()
    w.rounds(2)
    ch, op, seeds = reg(w)
    w.step(ch, with_round=False)
    with pytest.raises(Reject, match="account exists|used before"):
        w.step(reg(w, seeds)[0], with_round=False)
    with pytest.raises(Reject, match="another history"):
        w.step(reg(w, head="11" * 32)[0], with_round=False)
    old_step = w.reg.s["step"]
    w.rounds(3)
    # a recent certified step is fine, an unknown future one is not
    w.step(reg(w, step=old_step, head=w.reg.vote_contexts[old_step][1])[0], with_round=False)
    with pytest.raises(Reject, match="recent certified step"):
        w.step(reg(w, step=w.reg.s["step"] + 1)[0], with_round=False)
    bad, _, _ = reg(w)
    bad["sigs"]["payout"] = bad["sigs"]["service"]
    with pytest.raises(Reject, match="payout"):
        w.step(bad, with_round=False)
    guardian_key = w.reg.s["ops"][w.ops[0].op_id]["keys"][-1][0]
    dup, _, _ = reg(w)
    dup["registration"]["service_key"] = guardian_key
    with pytest.raises(Reject):
        w.step(dup, with_round=False)


def test_queue_is_bounded_and_expires():
    w = world(service_queue_max=2, service_pool_max=1)
    for _ in range(2):
        w.step(reg(w, expires=w.reg.s["rounds"] + 3)[0], with_round=False)
    with pytest.raises(Reject, match="queue full"):
        w.step(reg(w)[0], with_round=False)
    w.rounds(5)
    sp = w.reg.s["service_pool"]
    assert sp["queue"] == [] and sp["counters"]["expired"] >= 1


def test_inactive_member_leaves_without_penalty_and_keeps_balance():
    w = world(service_inactivity=3)
    roster = sorted(w.reg.full_operators)
    assert w.reg.s["service_pool"]["active"] == roster
    w.rounds(12)          # the harness never delivers
    o = w.reg.s["ops"][roster[0]]
    assert o["status"] == "service-exited" and o["penalty"] == 0
    assert w.reg.s["service_pool"]["counters"]["inactive"] == 1
    w.reg.check_invariants()


def test_exit_requires_the_service_key():
    w = world()
    ch, op, seeds = reg(w)
    w.step(ch, with_round=False)
    step = w.reg.s["step"]
    forged = {"kind": "service_exit", "op": op, "step": step,
              "sig": pq.sign(pq.new_seed(), SV.exit_message(w.chain, op, step))}
    with pytest.raises(Reject, match="exit not signed"):
        w.step(forged, with_round=False)
    ok = dict(forged, sig=pq.sign(seeds["service"], SV.exit_message(w.chain, op, step)))
    w.step(ok, with_round=False)
    assert w.reg.s["ops"][op]["status"] == "service-exited" and op not in w.reg.s["service_pool"]["active"]


def test_many_identities_create_no_extra_emission_and_no_vote():
    w = world(service_pool_max=64)
    budgets = []
    for k in range(24):
        w.step(reg(w)[0], with_round=False)
        size = len(w.reg.s["service_pool"]["active"])      # pool used by the next round
        w.rounds(1)
        b = w.reg.s["last_reward_budget"]
        budgets.append((size, b["guardian_budget"], b["full_budget"]))
    limit = w.params.full_task_limit
    stable = {(g, f) for size, g, f in budgets if size >= limit}
    assert len(stable) == 1                                   # independent of the number of keys
    amount = budgets[-1][1] + budgets[-1][2]
    p = w.params
    assert p.reward_model == "split-cursor"
    assert rewards.budgets(amount, 4, limit, p.reward_model, p.guardian_weight, p.guardian_floor_percent) == stable.pop()
    assert stable == set() and budgets[-1][1] == amount * p.guardian_floor_percent // 100
    s = w.reg.s
    assert s["issued"] + s["unissued"] == s["scheduled"]
    occupants = {st["occupant"] for st in s["seats"].values()}
    assert not occupants & set(s["service_pool"]["active"])
    assert w.reg.config().geometry.n == 4


def test_upgrade_grace_and_authenticated_rejoin(monkeypatch):
    from copy import deepcopy
    from omunta.core.registry import Registry

    w = world(service_inactivity=2)
    monkeypatch.setenv("OMUNTA_RESEARCH_SEAL_REFS", w.chain)
    w.reg = Registry(w.genesis)
    ch, op, keys = reg(w)
    w.step(ch, with_round=False)
    w.rounds(2)
    sp = w.reg.s["service_pool"]
    assert sp["misses"][op] == 1
    # Marker installation itself is covered by the signed handover simulation.
    sp["upgrade_until"] = -1
    w.rounds(4)
    sp = w.reg.s["service_pool"]
    end = sp["upgrade_until"]
    assert (end - 2) * w.params.round_seconds == 48 * 3600
    assert sp["misses"][op] == 1 and w.reg.s["ops"][op]["earned"] == 0
    w.slot = end - 2
    w.step()
    assert w.reg.s["service_pool"]["misses"][op] == 1
    w.step()
    prev = deepcopy(w.reg.s["ops"][op])
    assert prev["status"] == SV.EXITED

    def request(pair):
        s = w.reg.s
        return service_registration(pair, w.chain, s["step"], s["head"],
                                    s["rounds"] + 20, "", rejoin=True)["change"]

    good = request(keys)
    with pytest.raises(Reject, match="original keys"):
        w.step(request(dict(keys, payout=pq.new_seed())), with_round=False)
    for k in keys:
        bad = deepcopy(good)
        bad["sigs"][k] = bad["sigs"]["service" if k == "payout" else "payout"]
        with pytest.raises(Reject, match="rejoin signatures"):
            w.step(bad, with_round=False)
    w.step()
    with pytest.raises(Reject, match="current certified head"):
        w.step(good, with_round=False)
    prev = deepcopy(w.reg.s["ops"][op])
    w.step(request(keys), with_round=False)
    assert w.reg.s["ops"][op] == dict(prev, status=SV.PENDING)
    with pytest.raises(Reject, match="exited"):
        w.step(request(keys), with_round=False)
    w.step()
    assert w.reg.s["ops"][op]["status"] == SV.SERVING
    assert w.reg.s["service_pool"]["misses"][op] == 0
    assert w.reg.s["service_pool"]["upgrade_until"] == end
    w.reg.check_invariants()
