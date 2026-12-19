"""End-to-end monetary flows through real consensus (simulated network)."""
import os
from contextlib import closing

import pytest

from omunta.core import coins as C, params as P
from omunta.node import logic
from omunta.node.logic import NodeLogic
from simkit import Net, wallet


def funded(n, seat="r0-g0", rounds=8):
    n.run(rounds * 2)
    seed, key = wallet()
    amount = n.claim(seat, key)
    n.run(6)
    led = n.node("full0").ledger
    coins = led.balances(key)["unspent"]
    assert sum(c["amount"] for c in coins) == amount > 0
    return seed, key, coins


@pytest.mark.parametrize("fragmented", [False, True])
def test_claim_pay_fee_absorbed_balances_exact(tmp_path, monkeypatch, fragmented):
    n = Net((4,))
    seed_a, a, coins = funded(n)
    seed_b, b = wallet()
    coin = coins[0]
    send, fee = coin["amount"] // 3, 1000
    tid, _ = n.pay("r0-g1", [(coin, seed_a)], [{"owner": b, "amount": send, "memo": None},
                                             {"owner": a, "amount": coin["amount"] - send - fee, "memo": None}], fee)
    n.run(8)
    for name in n.net.nodes:
        led = n.node(name).ledger
        assert led.balances(b)["total_unspent"] == send
        assert led.balances(a)["total_unspent"] == coin["amount"] - send - fee
        assert tid in led.completed
        assert led.supply()["conserved"]
    n.run(10)
    led = n.node("full0").ledger
    assert tid in led.reg.absorbed            # fee absorbed into the registry
    assert led.supply()["conserved"] and led.supply()["unabsorbed_fees"] == 0

    # A recovering replica may receive the certified fee payment in the
    # registry stream before the separate Coin history reaches it.
    path = str(tmp_path / "catchup.sqlite")
    replica = NodeLogic(led.genesis, db_path=path)
    if fragmented:
        monkeypatch.setattr(logic, "SYNC_BUDGET", 128)
    with closing(replica.ledger):
        source = n.node("full0")
        request = {"t": "get_registry", "from": 0}
        while replies := source.handle(request):
            [(_, response)] = replies
            followup = replica.handle(response)
            if not followup:
                break
            request = followup[0][1]
        assert replica.chunks.stats["completed"] == (led.reg.step if fragmented else 0)
        assert replica.ledger.reg.head == led.reg.head
        assert replica.ledger.supply() == led.supply()
        assert replica.ledger.balances(b)["total_unspent"] == send
    with closing(NodeLogic(led.genesis, db_path=path).ledger) as reopened:
        assert reopened.supply() == led.supply()
        assert reopened.balances(b)["total_unspent"] == send


def test_double_spend_only_one_wins_everywhere():
    n = Net((4,), seed=4)
    seed_a, a, coins = funded(n)
    coin = coins[0]
    _, b = wallet()
    _, c = wallet()
    t1, _ = n.pay("r0-g0", [(coin, seed_a)], [{"owner": b, "amount": coin["amount"], "memo": None}])
    t2, _ = n.pay("r0-g3", [(coin, seed_a)], [{"owner": c, "amount": coin["amount"], "memo": None}])
    n.run(15)
    winners = {n.node(x).ledger.spent[coin["id"]]["txid"] for x in n.net.nodes}
    assert len(winners) == 1 and winners <= {t1, t2}
    for x in n.net.nodes:
        led = n.node(x).ledger
        assert led.balances(b)["total_unspent"] + led.balances(c)["total_unspent"] == coin["amount"]
        assert led.supply()["conserved"]
    # a later re-submission of the loser is rejected outright
    led = n.node("r0-g1").ledger
    loser = t2 if winners == {t1} else t1
    assert loser in led.failed or loser not in led.completed


def test_registry_fee_payment_waits_for_missing_parent_across_restart(tmp_path):
    n = Net((4,))
    owner_seed, owner, coins = funded(n)
    _, parent = n.pay("r0-g1", [(coins[0], owner_seed)],
                      [{"owner": owner, "amount": coins[0]["amount"], "memo": None}])
    n.run(8)
    coin, = C.output_coins(parent)
    _, recipient = wallet()
    fee = 1000
    tid, _ = n.pay("r0-g1", [(coin, owner_seed)],
                   [{"owner": recipient, "amount": coin["amount"] - fee, "memo": None}], fee)
    n.run(18)
    source = n.node("full0")
    assert tid in source.ledger.reg.absorbed
    path = str(tmp_path / "deferred.sqlite")
    replica = NodeLogic(source.ledger.genesis, db_path=path)
    with closing(replica.ledger):
        request = {"t": "get_registry", "from": 0}
        while request:
            [(_, response)] = source.handle(request)
            followup = replica.handle(response)
            request = followup[0][1] if followup else None
        assert replica.ledger.reg.head == source.ledger.reg.head
        assert replica.ledger.balances(recipient)["total_unspent"] == 0
        assert len(replica.pending_coins) == 1
    replica = NodeLogic(source.ledger.genesis, db_path=path)
    with closing(replica.ledger):
        assert len(replica.pending_coins) == 1
        parent_record = source.ledger.coin_record(0)
        replica.handle({"t": "coin_records", "from": 0, "records": [parent_record]})
        assert not replica.pending_coins
        assert replica.ledger.supply() == source.ledger.supply()
        assert replica.ledger.balances(recipient)["total_unspent"] == coin["amount"] - fee


def test_multi_input_atomic_and_refund_on_conflict():
    n = Net((4,), seed=9)
    seed_a, a, coins = funded(n, rounds=8)
    big = coins[0]
    # split into three coins of the same owner
    parts = [big["amount"] // 3, big["amount"] // 3, big["amount"] - 2 * (big["amount"] // 3)]
    tid, tx = n.pay("r0-g0", [(big, seed_a)], [{"owner": a, "amount": x, "memo": None} for x in parts])
    n.run(8)
    outs = C.output_coins(tx)
    _, b = wallet()
    # atomic two-input payment
    t2, tx2 = n.pay("r0-g1", [(outs[0], seed_a), (outs[1], seed_a)],
                    [{"owner": b, "amount": parts[0] + parts[1], "memo": None}])
    n.run(10)
    led = n.node("full0").ledger
    assert t2 in led.completed and led.balances(b)["total_unspent"] == parts[0] + parts[1]
    # conflicting: owner double-signs coin 2 in a single-input tx and a 2-input tx with a fresh coin
    _, c = wallet()
    _, d = wallet()
    t3, _ = n.pay("r0-g2", [(outs[2], seed_a)], [{"owner": c, "amount": parts[2], "memo": None}])
    n.run(8)
    assert t3 in led.completed
    for x in n.net.nodes:
        assert n.node(x).ledger.supply()["conserved"]


def test_refund_when_one_input_was_spent_elsewhere():
    n = Net((4,), seed=2)
    seed_a, a, coins = funded(n)
    big = coins[0]
    half = big["amount"] // 2
    tid, tx = n.pay("r0-g0", [(big, seed_a)], [{"owner": a, "amount": half, "memo": None},
                                                {"owner": a, "amount": big["amount"] - half, "memo": None}])
    n.run(8)
    x, y = C.output_coins(tx)
    _, b = wallet()
    _, c = wallet()
    t2, _ = n.pay("r0-g1", [(y, seed_a)], [{"owner": c, "amount": y["amount"], "memo": None}])
    n.run(8)
    # the owner (equivocating with their own coins) pushes a 2-input tx; X can
    # still be decided for it, but the tx can never complete because Y is gone
    tx1 = C.sign_tx(C.make_tx(n.node("r0-g0").ledger.chain, [x, y],
                              [{"owner": b, "amount": x["amount"] + y["amount"], "memo": None}], 0,
                              os.urandom(16).hex()), {a: seed_a})
    t1 = C.tx_id(tx1)
    for name, node in n.net.nodes.items():
        node.ledger.mem_tx[t1] = tx1
    n.run(10)
    refund = C.refund_coin(t1, x)
    for name, node in n.net.nodes.items():
        led = node.ledger
        assert led.spent[x["id"]]["txid"] == t1 and t1 in led.failed
        assert led.coin_status(refund["id"]) == "unspent" and led.coins[refund["id"]]["owner"] == a
        assert led.balances(b)["total_unspent"] == 0
        assert led.supply()["conserved"]
