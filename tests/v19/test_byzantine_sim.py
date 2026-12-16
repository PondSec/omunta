"""Byzantine behaviour with real signatures: equivocation -> proof-carrying
gossip -> certified conviction -> confiscation into the recycling pool."""
import copy
import random

from omunta.core import evidence as ev, pq
from omunta.core.registry import REGISTRY
from simkit import Net


def equivocator(n, seat):
    """Adversary filter: the guardian at ``seat`` additionally sends a second,
    conflicting PREPARE vote (same view) to everybody."""
    op = n.op(seat)

    def f(src, dst, msg):
        if src == seat and msg.get("t") == "vote" and msg["vote"]["phase"] == "prepare" \
                and msg["vote"]["obj"] == REGISTRY and not msg.get("_evil"):
            v = dict(msg["vote"], value="ab" * 32)
            v["sig"] = pq.sign(op.guardian_seed, ev.message(v))
            for other in n.net.nodes:
                n.net._send(src, other, {"t": "vote", "vote": v, "_evil": True})
        return msg
    return f


def test_equivocation_detected_gossiped_and_convicted():
    n = Net((4,), seed=21)
    n.run(10)
    bad = n.op("r0-g3")
    locked = n.node("r0-g0").ledger.reg.s["ops"][bad.op_id]["locked"]
    assert locked > 0
    n.net.filters.append(equivocator(n, "r0-g3"))
    n.run(12)
    n.net.filters.clear()
    n.run(10)
    for name, node in n.net.nodes.items():
        led = node.ledger
        o = led.reg.s["ops"][bad.op_id]
        assert o["status"] == "banned", name
        assert o["locked"] == 0 and o["penalty"] >= locked
        assert led.reg.summary()["burned"] == 0
        assert led.supply()["conserved"]
        assert "r0-g3" not in led.config().eligible
    assert n.agree()


def test_million_accusations_without_proof_do_nothing():
    n = Net((4,), seed=22)
    n.run(6)
    bad = {"t": "evidence", "proof": {"key": n.op("r0-g1").guardian_key, "a": {"vote": {}, "sig": "00"},
                                       "b": {"vote": {}, "sig": "00"}}}
    for _ in range(2000):
        n.net.submit("full0", bad)
    n.run(6)
    assert all(not node.ledger.reg.summary()["banned"] for node in n.net.nodes.values())


def test_tampering_relays_cannot_stop_or_corrupt_honest_guardians():
    n = Net((4,), seed=23, full_nodes=12)   # 12 relays vs 4 guardians -> 75 % of nodes malicious
    relays = {f"full{i}" for i in range(12)}
    rng = random.Random(5)

    def tamper(src, dst, msg):
        if src in relays:
            m = copy.deepcopy(msg)
            if "vote" in m and isinstance(m["vote"], dict):
                m["vote"]["value"] = "cd" * 32
            if "qc" in m and isinstance(m["qc"], dict):
                m["qc"]["value"] = "ef" * 32
            return m if rng.random() < 0.5 else None
        return msg
    n.net.filters.append(tamper)
    n.run(30)
    assert min(n.node(o.seat).ledger.reg.step for o in n.ops) >= 8
    assert n.agree()
