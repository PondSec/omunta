"""Consensus behaviour of real node logic under faults (deterministic sim)."""
import pytest

from simkit import Net


def test_progress_agreement_and_conservation_4():
    n = Net((4,))
    n.run(30)
    steps = {s for s, _ in n.heads().values()}
    assert min(steps) >= 10 and n.agree()
    for node in n.net.nodes.values():
        assert node.ledger.supply()["conserved"]


def test_reference_16_guardians_4_regions():
    n = Net((4, 4, 4, 4), seed=3)
    n.run(20)
    assert min(s for s, _ in n.heads().values()) >= 6 and n.agree()
    assert n.node("full0").ledger.reg.geometry.min_conflict_keys() == 6


def test_one_guardian_crash_tolerated_and_unpaid():
    n = Net((4,))
    n.run(6)
    n.net.crash("r0-g3")
    before = n.node("r0-g0").ledger.reg.step
    n.run(20)
    assert n.node("r0-g0").ledger.reg.step >= before + 5 and n.agree()
    led = n.node("r0-g0").ledger
    minted = led.reg.s["ops"][n.op("r0-g3").op_id]["minted"]
    n.run(10)
    assert led.reg.s["ops"][n.op("r0-g3").op_id]["minted"] == minted


def test_two_of_four_down_halts_without_threshold_reduction_then_recovers():
    n = Net((4,))
    n.run(6)
    n.net.crash("r0-g2")
    n.net.crash("r0-g3")
    n.run(2)
    stuck = n.node("r0-g0").ledger.reg.step
    n.run(20)
    assert n.node("r0-g0").ledger.reg.step <= stuck + 1   # at most an in-flight decision
    assert n.node("r0-g0").ledger.reg.geometry.flat == 3
    n.restart("r0-g2")
    n.run(40)
    assert n.node("r0-g0").ledger.reg.step > stuck + 2 and n.agree()


def test_partition_never_forks_and_heals():
    n = Net((4,), seed=7)
    n.run(6)
    n.net.partition(["r0-g0", "r0-g1"], ["r0-g2", "r0-g3", "full0"])
    n.run(20)
    assert n.agree()
    n.net.heal()
    n.run(40)
    assert n.agree()
    assert len({s for s, _ in n.heads().values()}) <= 2


def test_lossy_network_with_latency():
    n = Net((4,), seed=11, loss=0.15, latency=(0.02, 0.3))
    n.run(60)
    assert min(s for s, _ in n.heads().values()) >= 5 and n.agree()


def test_view_changes_happen_when_leaders_crash_repeatedly():
    n = Net((4,), seed=5)
    n.run(4)
    for k in range(3):
        n.net.crash("r0-g1")
        n.run(8)
        n.restart("r0-g1")
        n.run(4)
    assert n.agree()
    assert sum(node.engine.stats["views"] for node in n.net.nodes.values()) > 0
