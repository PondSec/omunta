"""v0.32 integration: Heal checkpoints and restore across AQ7 reconfigurations,
exact aq7 coverage planner, returner priority, Vault accounting and PoCC."""
import copy
import itertools as it

import pytest

import epoch_lab as L
from omunta.core.codec import Reject
from omunta.core.quorum import AQ7, Q7, geometry
from omunta.heal.geometry import plan_counts, plan_monotone
from omunta.heal.rejoin import ReturnQueue
from omunta.v32 import epochs as E
from omunta.v32 import heal32 as HX


def g74(rule):
    return geometry({f"r{i}": [f"r{i}-g{j}" for j in range(4)] for i in range(7)}, rule)


def test_monotone_planner_equals_exhaustive_planner_on_7x4():
    for rule in (Q7, AQ7):
        geo = g74(rule)
        for copies in it.product((2, 3, 4), repeat=3):
            c = list(copies) + [4, 4, 3, 2]
            for b in (0, 1, 2):
                a = plan_counts(geo, c, 5, [b] * 7)
                m = plan_monotone(geo, c, 5, [b] * 7)
                assert a["min_available"] == m["min_available"] and a["pass_check"] == m["pass_check"]
                assert geo.accepts_counts(m["witness_online"])


def test_monotone_planner_scales_to_308_seats():
    geo = geometry({f"r{i}": [f"r{i}-g{j}" for j in range(44)] for i in range(7)}, AQ7)
    r = plan_monotone(geo, [44 - 0] * 7, 5, [2] * 7)
    assert r["pass_check"]
    r = plan_monotone(geo, [10] * 7, 5, [2] * 7)
    assert not r["pass_check"]


def _grow(lab):
    for _ in range(20):
        while True:
            lab.step()
            if lab.node.height % E.PERIOD == 0:
                break
        tc, dec = lab.reconfigure()
        if tc:
            return tc


def test_checkpoint_signed_before_reconfiguration_stays_verifiable(tmp_path):
    lab = L.Lab(4, workdir=str(tmp_path))
    lab.step(); lab.step()
    snap, parts, man, root = HX.make_checkpoint(lab.node)
    cfg0 = lab.node.cfg
    sigs = HX.sign_checkpoint([lab.guardian(h) for h in cfg0.holders], L.CHAIN, cfg0, root, man, lab.node.height)
    t1 = _grow(lab)
    # verified with the epoch-0 configuration derived from the lineage
    HX.verify_checkpoint_cert(L.CHAIN, lab.genesis, lab.node.tcs, 0, root, man, snap["height"], sigs)
    with pytest.raises(Reject):
        HX.verify_checkpoint_cert(L.CHAIN, lab.genesis, lab.node.tcs, 1, root, man, snap["height"], sigs)
    # restore from five regions (two regions lost)
    frags = {j: parts[j] for j in (0, 2, 3, 5, 6)}
    node = HX.restore(L.CHAIN, lab.genesis, lab.policy, L.payout_of, man, frags, root)
    assert node.height == snap["height"] and E.state_root(node.state) == E.state_root(snap["state"])
    # a corrupted fragment is refused
    bad = dict(frags); bad[0] = bytes(len(bad[0]))
    with pytest.raises(ValueError):
        HX.restore(L.CHAIN, lab.genesis, lab.policy, L.payout_of, man, bad, root)


def test_restore_during_reconfiguration_from_fragments(tmp_path):
    lab = L.Lab(4, workdir=str(tmp_path))
    for _ in range(8):
        lab.step()
    body, pdig, new, dec = lab.proposal()
    old = lab.node.cfg
    rc = lab.recompute(lab.node)
    commit = E.collect([lab.guardian(h).sign_commit(L.CHAIN, old, body, rc) for h in old.holders])
    lab.node.freeze({"proposal": body, "commit": commit})
    snap, parts, man, root = HX.make_checkpoint(lab.node)
    node = HX.restore(L.CHAIN, lab.genesis, lab.policy, L.payout_of, man, {j: parts[j] for j in range(1, 6)}, root)
    assert node.frozen is not None
    ready = E.collect([lab.guardian(h).sign_ready(L.CHAIN, body, lab.recompute(node)) for h in new.holders])
    node.accept_transition({"proposal": body, "commit": commit, "ready": ready})
    assert node.cfg.n == 8 and node.cfg.epoch == 1


def test_coverage_with_aq7_geometry_after_growth(tmp_path):
    lab = L.Lab(4, workdir=str(tmp_path))
    _grow(lab)
    cfg = lab.node.cfg
    assert cfg.n == 8
    assert HX.coverage(cfg, [8] * 7, 2)["pass_check"]
    assert not HX.coverage(cfg, [3] * 7, 2)["pass_check"]


def test_aq7_returner_priority_lowers_worst_load():
    from omunta.core.certs import ConfigView
    from omunta.core import pq
    geo = geometry({f"r{i}": [f"r{i}-g{j}" for j in range(8)] for i in range(7)}, AQ7)
    keys = tuple((s, pq.public_key(bytes([i]) * 32)) for i, s in enumerate(geo.seats))
    cfg = ConfigView(0, geo, keys, frozenset(geo.seats))
    rj = ReturnQueue(cfg, confirmations=1)
    down = {"r0-g0", "r0-g1", "r0-g2", "r1-g0", "r6-g0"}
    active = set(geo.seats) - down
    for s in ("r0-g0", "r6-g0"):
        rj.request(s, "ab" * 48)
    picked = []
    rj.poll(1, {"r0-g0", "r6-g0"}, active, lambda seat, d: picked.append(seat))
    assert picked == ["r0-g0"]          # region r0 carries the larger capped deficit


def test_vault_accounting_is_untouched_by_reconfiguration(tmp_path):
    """Vault contracts live outside the guardian geometry: storage holders, escrow,
    repair reserve and refunds are conserved while the guardian set grows."""
    from omunta.research import vault as V
    nodes = [V.Node(f"n{i}", f"z{i}") for i in range(16)]           # storage regions are independent of guardian regions
    net = V.Network(nodes)
    keys = V.Keys(bytes(range(32)))
    net.deposit(keys.owner, 10**9)
    aid = net.store(keys, "doc.txt", b"hello vault" * 50, duration=6, fee=600_000)
    lab = L.Lab(4, workdir=str(tmp_path))
    before = None
    for e in range(8):
        net.run_epoch()
        lab.step()
        if e == 3:
            before = (dict(net.paid), dict(net.escrow), dict(net.reserve))
            _grow(lab)
    net.settle(aid)
    total = sum(net.paid.values()) + sum(net.balances.values()) + sum(net.reserve.values()) \
        + sum(net.escrow.values()) + sum(net.refunded.values())
    # the storage fee is paid from the ledger (not from the vault deposit); every atom of
    # deposit + fee ends with a node or back with the owner
    assert total == 10**9 + 600_000                              # nothing burned, nothing created
    assert lab.node.cfg.n == 8 and before is not None
    E.supply_check(lab.node.state)
