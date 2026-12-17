"""v0.31 vault: key backup, Shamir recovery, repair, retrieval after device loss."""
import itertools
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

from omunta.core.codec import Reject                        # noqa: E402
from omunta.research import vault as V                      # noqa: E402


@pytest.fixture(scope="module")
def keys():
    return V.Keys.new()


def test_paper_code_roundtrip_and_typo(keys):
    code = V.paper_code(keys.master)
    assert V.from_paper_code(code) == keys.master
    assert V.from_paper_code(code.lower().replace("-", " ")) == keys.master
    i = 7
    typo = code[:i] + ("0" if code[i] != "0" else "1") + code[i + 1:]
    with pytest.raises(Reject):
        V.from_paper_code(typo)


def test_same_master_same_keys(keys):
    again = V.Keys(V.from_paper_code(V.paper_code(keys.master)))
    assert (again.kem_pub, again.dsa_pub, again.owner) == (keys.kem_pub, keys.dsa_pub, keys.owner)


def test_shamir_any_three_of_five(keys):
    shares = V.split_master(keys.master, 3, 5)
    for c in itertools.combinations(shares, 3):
        assert V.join_master(list(c)) == keys.master
    with pytest.raises(Reject):
        V.join_master(shares[:2])
    with pytest.raises(Reject):
        V.join_master([shares[0], shares[0], shares[1]])


def test_shares_of_two_splits_do_not_mix(keys):
    a, b = V.split_master(keys.master, 3, 5), V.split_master(keys.master, 3, 5)
    with pytest.raises(Reject):
        V.join_master([a[0], a[1], b[2]])


def test_two_shares_do_not_determine_a_byte(keys):
    # With t=2 one share is uniformly random: over many splits the first byte takes many values.
    seen = {V._unb32(V.split_master(keys.master, 2, 3)[0], 5 + V.MASTER + 3)[5] for _ in range(200)}
    assert len(seen) > 100


def network(n_nodes=40, regions=20):
    return V.Network([V.Node(f"n{i}", f"r{i % regions}") for i in range(n_nodes)])


def test_device_loss_repair_and_restore(keys):
    net = network()
    doc = os.urandom(150_000)
    aid = net.store(keys, "Grundbuch.pdf", doc, duration=30, fee=420_000)
    shares = V.split_master(keys.master, 3, 5)
    restored = V.Keys(V.join_master([shares[4], shares[0], shares[2]]))
    assert net.my_anchors(restored) == [aid]
    tx = net.ledger[aid]
    roots_before = list(tx["roots"])
    gone = net.holders[aid][:6]                       # six of fourteen holders vanish
    for h in gone:
        net.nodes[h].online = False
    repairs = sum(net.run_epoch()["repairs"] for _ in range(3))
    assert repairs == 6 and tx["roots"] == roots_before
    assert not set(gone) & set(net.holders[aid])
    regions = [net.nodes[h].region for h in net.holders[aid]]
    assert len(set(regions)) == len(regions)
    for h in net.holders[aid][:6]:                    # six more fail later: still 8 left
        net.nodes[h].online = False
    assert net.retrieve(restored, aid) == ("Grundbuch.pdf", doc)


def test_corrupted_fragment_is_ignored(keys):
    net = network()
    doc = os.urandom(60_000)
    aid = net.store(keys, "a.txt", doc, duration=5, fee=70_000)
    node = net.nodes[net.holders[aid][0]]
    frag, levels = node.store[(aid, 0)]
    node.store[(aid, 0)] = (bytes(len(frag)), levels)
    assert net.retrieve(keys, aid) == ("a.txt", doc)
    assert net.run_epoch()["passed"] == 13


def test_too_many_offline_fails_cleanly(keys):
    net = network()
    aid = net.store(keys, "b", b"x" * 1000, duration=5, fee=70_000)
    for h in net.holders[aid][:7]:
        net.nodes[h].online = False
    with pytest.raises(Reject):
        net.retrieve(keys, aid)


def test_other_owner_sees_nothing_and_cannot_read(keys):
    net = network()
    aid = net.store(keys, "c", b"secret" * 100, duration=5, fee=70_000)
    other = V.Keys.new()
    assert net.my_anchors(other) == []
    with pytest.raises(Exception):
        net.retrieve(other, aid)


def test_unearned_payment_is_burned_not_redistributed(keys):
    net = network()
    aid = net.store(keys, "d", os.urandom(5000), duration=10, fee=140_000)
    net.nodes[net.holders[aid][0]].online = False
    net.run_epoch()
    assert sum(net.paid.values()) + net.burned == 140_000 // 10


def test_loss_model_orders_codes():
    p52 = V.loss_probability(5, 7, 0.005, 3)
    p814 = V.loss_probability(8, 14, 0.005, 3)
    assert 0 < p814 < p52 < 1
    assert V.loss_probability(5, 7, 0.005, 1) < p52
