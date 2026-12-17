"""Sybil limits of the 7x4 geometry and the v24-open admission rules.

What is tested is what the registry can actually enforce: one service record
backs at most one open application or membership, a record cannot be used
without its key, and quorum bounds in seats. What it cannot enforce is also
asserted explicitly: separate records of one economic operator are accepted.
Nothing here claims Sybil resistance; counts are seats, not people.
"""
import pytest

from omunta import devnet
from omunta.core import params, pq
from omunta.core.codec import Reject
from omunta.core.registry import Registry
from omunta.ocgp import messages, security
from omunta.ocgp.state import Cooperative

G = security.lab_geometry([4] * 7)


def region(i):
    return {f"r{i}-g{j}" for j in range(4)}


def test_seat_bounds_of_the_fixed_geometry():
    b = security.bounds(G)
    assert b["min_quorum_size"] == 19 and b["min_conflict_keys"] == 10 and b["min_blocking_keys"] == 6
    # one operator per complete region: two such operators (8 seats) can neither
    # certify alone nor block the other 20 seats; three regions can block
    two = region(0) | region(1)
    assert not security.unilateral_certificate_possible(G, two) and not security.can_block(G, two)
    assert security.can_block(G, region(0) | region(1) | region(2))
    # regional concentration is cheaper than whole regions: 2+2+2 seats block
    spread = {"r0-g0", "r0-g1", "r1-g0", "r1-g1", "r2-g0", "r2-g1"}
    assert security.can_block(G, spread)
    assert not security.can_block(G, spread - {"r2-g1"})
    # 18 seats never certify alone; 19 seats with 5 local majorities do
    many = set(G.seats) - region(5) - region(6) - {"r4-g3"} | set()
    assert len(many) == 19 and security.unilateral_certificate_possible(G, many)
    assert not security.unilateral_certificate_possible(G, set(sorted(many)[:18]))


@pytest.mark.parametrize("per_election", [1, 2, 4])
def test_capture_time_in_elections(per_election):
    """Worst case: every admission of the operator is accepted and nothing is removed."""
    out = {}
    for name, threshold in (("block", 6), ("conflict", 10), ("certify", 19)):
        out[name] = security.capture_series(0, 40, B=per_election, threshold=threshold)["first_reaching_threshold"]
    assert out["block"] == -(-6 // per_election)
    assert out["conflict"] == -(-10 // per_election)
    assert out["certify"] == -(-19 // per_election)


def _world(service_count):
    services = [pq.new_seed() for _ in range(service_count)]
    g = devnet.make_genesis(devnet.make_operators([4] * 7),
                            params=params.cooperative(15, profile="v24-open", qualification_min_tasks=3),
                            start_unix=1000,
                            full_rewards=[dict(service_key=pq.public_key(s), payout_key=pq.public_key(pq.new_seed()))
                                          for s in services])
    reg = Registry(g)
    return reg, Cooperative(reg), services


def _application(reg, region_, service_seed, svc, expires=10):
    s = reg.s
    keys = {k: pq.new_seed() for k in ("guardian", "payout", "p2p")}
    a = dict(credential=None, region=region_, keys={k: pq.public_key(v) for k, v in keys.items()}, endpoint=None,
             label="fixture", registry_head=s["head"], epoch=s["ocgp"]["election"], expires=expires, service=svc,
             disclosure=None)
    msg = messages.application(reg.chain, a)
    return dict(kind="apply", application=a, sigs={k: pq.sign(v, msg) for k, v in dict(keys, service=service_seed).items()})


def test_separate_records_of_one_operator_are_not_detectable():
    """Two service records held by the same economic operator: the registry
    accepts both (keys, IPs, locations and self-declarations prove nothing)."""
    reg, oc, services = _world(2)
    s = reg.s
    svcs = [pq.key_id(pq.public_key(x)) for x in services]
    oc.change(s, _application(reg, "r0", services[0], svcs[0]), 0)
    oc.change(s, _application(reg, "r0", services[1], svcs[1]), 0)
    assert len(s["ocgp"]["apps"]) == 2          # documented limit, not a defence


def test_one_record_one_assignment_and_no_use_without_key():
    reg, oc, services = _world(1)
    s = reg.s
    svc = pq.key_id(pq.public_key(services[0]))
    with pytest.raises(Reject, match="proof of possession"):
        oc.change(s, _application(reg, "r2", pq.new_seed(), svc), 0)        # borrowing without the key
    oc.change(s, _application(reg, "r1", services[0], svc), 0)
    with pytest.raises(Reject, match="service record already linked"):
        oc.change(s, _application(reg, "r2", services[0], svc), 0)          # passing it on while linked
    assert len(s["ocgp"]["apps"]) == 1 and len(reg.config().eligible) == 28


def test_registry_seats_are_unchanged_by_applications():
    reg, oc, services = _world(3)
    s = reg.s
    before = reg.config().digest
    for i, sd in enumerate(services):
        oc.change(s, _application(reg, f"r{i}", sd, pq.key_id(pq.public_key(sd))), 0)
    assert reg.config().digest == before        # applications never change seats or thresholds
