"""PAY-001g: FIFO admission under saturation, including independent replay."""
import pytest

from ocgp_world import World
from omunta.audit.cooperative import CooperativeAccounts
from omunta.cli import service_registration
from omunta.core import custody, params, pq, rewards
from omunta.core.codec import H, Reject

PROFILE = "v32-service-rotation"


def register(w, expiry, keys=None):
    if keys is None:
        keys = {k: pq.new_seed() for k in ("service", "payout")}
    s = w.reg.s
    request = service_registration(keys, w.chain, s["step"], s["head"], expiry, "lab")
    w.step(request["change"], with_round=False)
    return pq.key_id(pq.public_key(keys["service"]))


def test_fifo_at_capacity():
    w = World(profile=PROFILE, full=2, service_pool_max=2, service_queue_max=2,
              service_admit_interval=2)
    audit = CooperativeAccounts(w.genesis)
    apply = w.apply

    def checked(body, ready=None):
        effect = apply(body, ready)
        audit.apply(body, effect)
        state = w.reg.s
        audit.compare(state)
        pool = state["service_pool"]
        assert audit.svc_active == pool["active"]
        assert audit.svc_queue == [[op, until] for op, _, until in pool["queue"]]
        assert audit.svc_misses == pool["misses"]
        return effect

    w.apply = checked
    founders = w.reg.s["service_pool"]["active"][:]
    first = register(w, 2)
    with pytest.raises(Reject, match="expires before"):
        register(w, 3)
    second = register(w, 4)
    for r, member in enumerate([first, second, *founders], 1):
        w.rounds(2)
        pool = w.reg.s["service_pool"]
        assert len(pool["active"]) == len(pool["queue"]) == 2
        assert w.reg.s["ops"][member]["admitted_round"] == 2 * r
        assert member in pool["active"]
        assert pool["counters"]["inactive"] == pool["counters"]["expired"] == 0
    # Empty delivery sets must still trigger inactivity across rotations.
    w.rounds(8)
    assert w.reg.s["service_pool"]["counters"]["inactive"] > 0


def test_saturated_pool_with_certified_deliveries():
    w = World(profile=PROFILE, full=0, tasks=2, service_pool_max=2, service_queue_max=2,
              service_admit_interval=2)
    audit = CooperativeAccounts(w.genesis)
    apply = w.apply
    last_body = None

    def checked(body, ready=None):
        nonlocal last_body
        effects = apply(body, ready)
        audit.apply(body, effects)
        audit.compare(w.reg.s)
        last_body = body
        return effects

    w.apply = checked
    keys = {}

    def enroll(expiry):
        member = {k: pq.new_seed() for k in ("service", "payout")}
        op = register(w, expiry, member)
        keys[op] = member["service"]
        return op

    def deliver_round():
        rnd = w.round_body()
        cfg = w.reg.config()
        assignment = w.reg.full_assignment(w.reg.s, rnd["slot"])
        fragments = custody.split(last_body, len(assignment["tasks"]))
        for op, task in sorted(assignment["tasks"].items()):
            digest = H([custody.DOMAIN, fragments[task["index"]].hex()])
            msg = custody.message(assignment, op, digest)
            ack = [rewards.DOMAIN, "received", H(msg)]
            rnd["full_service"].append({
                "op": op, "content": digest, "signature": pq.sign(keys[op], msg),
                "acknowledgments": [[seat, pq.sign(seed, ack)] for seat, seed in sorted(w.seat_seeds(cfg).items())],
            })
        effects = w.apply(w.base(rnd=rnd))
        assert effects["round"]["full_delivered"] == assignment["operators"]
        budget = w.reg.s["last_reward_budget"]
        if assignment["operators"]:
            assert budget["full_paid"] == budget["full_budget"] > 0

    founders = (enroll(2), enroll(4))
    for _ in range(4):
        deliver_round()
    pool = w.reg.s["service_pool"]
    assert pool["active"] == sorted(founders)
    registered_at = w.reg.s["rounds"]
    entrants = (enroll(6), enroll(8))
    first_admitted, first_paid = {}, {}
    before = {op: w.reg.s["ops"][op]["service"] for op in keys}
    for _ in range(48):
        deliver_round()
        state = w.reg.s
        pool = state["service_pool"]
        assert len(pool["active"]) == len(pool["queue"]) == 2
        for op in entrants:
            if op in pool["active"]:
                first_admitted.setdefault(op, state["rounds"])
            if state["ops"][op]["minted"]:
                first_paid.setdefault(op, state["rounds"])
    assert [first_admitted[op] - registered_at for op in entrants] == [2, 4]
    assert [first_paid[op] - registered_at for op in entrants] == [3, 5]
    delivered = [state["ops"][op]["service"] - before[op] for op in keys]
    assert delivered == [24, 24, 24, 24]
    assert pool["counters"]["inactive"] == pool["counters"]["expired"] == pool["counters"]["exited"] == 0


def test_genesis_capacity_and_legacy_saturation():
    with pytest.raises(Reject, match="rotation genesis capacity"):
        World(profile=PROFILE, full=2, service_pool_max=1)
    w = World(profile="v26-decentralized", service_pool_max=1)
    op = register(w, 2)
    w.rounds(3)
    assert w.reg.s["ops"][op]["status"] == "service-exited"


def test_legacy_parameter_bytes():
    old = ("v23-cooperative", "v24-open", "v24-objective", "v25-secure",
           "v26-decentralized", "v28-q7", "v32-adaptive-q7")
    # Canonical parameter digest measured before adding the profile, 5b70f2c.
    assert H([params.cooperative(15, profile=p).wire() for p in old]) == (
        "04ae805f9224b837a46742a7a0552aef3a33839665f9bcc512b0d956cd4fe300")
    p = params.cooperative(15, profile=PROFILE)
    assert params.parse(p.wire()) == p
    assert p.quorum_rule == "dual"
