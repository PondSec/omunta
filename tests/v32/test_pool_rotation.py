"""PAY-001g: FIFO admission under saturation, including independent replay."""
import pytest

from ocgp_world import World
from omunta.audit.cooperative import CooperativeAccounts
from omunta.cli import service_registration
from omunta.core import params, pq
from omunta.core.codec import H, Reject

PROFILE = "v32-service-rotation"


def register(w, expiry):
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
