import sys
from pathlib import Path
from dataclasses import replace

import pytest
from hypothesis import given, strategies as st

from c3t import devnet
from c3t.core import custody, coins, messages, params, pq, rewards
from c3t.core.codec import MAX_WIRE, Reject, encode
from c3t.http import HTTPError
from c3t.node import api
from c3t.node.logic import NodeLogic
from c3t.node.sync import page

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'v20'))
from test_stabilization import Chain, wire_roundtrip, exchange
from test_weighted_rewards import finalize


def test_disjoint_fragments_ack_quorum_replay_restart(tmp_path):
    chain = Chain()
    seeds = [pq.new_seed() for _ in range(2)]
    roster = [dict(service_key=pq.public_key(s), payout_key=pq.public_key(pq.new_seed())) for s in seeds]
    p = replace(params.weighted_experiment(), profile='v21-custody')
    g = devnet.make_genesis(chain.ops, params=p, start_unix=1000, full_rewards=roster)
    db = str(tmp_path / 'ledger.db')
    full = NodeLogic(g, service_seed=seeds[0], db_path=db)
    chain.ledger = full.ledger
    for op in chain.ops:
        chain.ledger.add_genesis_accept(op.seat, pq.sign(op.guardian_seed, messages.genesis_accept(full.chain)))
    finalize(chain, 1000)
    guardians = [NodeLogic(g, guardian_seed=op.guardian_seed) for op in chain.ops]
    second = NodeLogic(g, service_seed=seeds[1])
    for node in guardians + [second]:
        exchange(node, full, {'t': 'get_registry', 'from': 0})
    _, fragment = full.worker.send(1001)[0]
    _, other = second.worker.send(1001)[0]
    assert fragment['data'] != other['data']
    assert guardians[0].handle(dict(fragment, data=other['data']), 1001) == []
    acks = [wire_roundtrip(node.handle(wire_roundtrip(fragment), 1001)[0][1]) for node in guardians]
    for ack in [acks[0], acks[0], acks[1]]:
        assert full.handle(ack, 1002) == []
    assert not full.ledger.full_receipts
    _, receipt = full.handle(acks[2], 1002)[0]
    assert full.handle(acks[3], 1002) == []
    assert guardians[0].handle(receipt, 1002)
    assert not guardians[0].handle(receipt, 1002)
    finalize(chain, 1015)
    op = full.worker.op
    assert full.ledger.reg.s['ops'][op]['assigned'] == 1
    assert full.ledger.reg.s['ops'][op]['service'] == 1
    assert full.ledger.reg.s['ops'][second.worker.op]['minted'] == 0
    assert full.ledger.reg.s['ops'][op]['minted'] > 0
    root = full.ledger.reg.state_root()
    full.ledger.close()
    restored = NodeLogic(g, service_seed=seeds[0], db_path=db)
    assert restored.ledger.reg.state_root() == root
    assert not restored.handle(receipt, 1016)
    assert restored.ledger.supply()['conserved']
    restored.ledger.close()


def test_refund_across_incomplete_peers_and_two_restarts(tmp_path):
    c = Chain()
    a, b, *rest = c.fund()
    tx = coins.sign_tx(coins.make_tx(c.ledger.chain, [a, b],
        [dict(owner=c.owner, amount=200, memo=None)], 0, 'ab'*16), {c.owner: c.seed})
    tid = coins.tx_id(tx)
    left = dict(coin=a['id'], tx=tx, qc=c.qc(a['id'], 0, coins.coin_digest(a), tid))
    right = c.decision(b, 3)
    child = c.decision(coins.refund_coin(tid, a), 4)
    db = str(tmp_path / 'late.db')
    late = NodeLogic(c.genesis, db_path=db)
    exchange(late, c.node, {'t':'get_registry', 'from':0})
    def receive(records):
        late.handle(wire_roundtrip({'t':'coin_records', 'from':0, 'records':records}))
    for i in range(0, len(rest), 16):
        receive([c.decision(x, i+j) for j, x in enumerate(rest[i:i+16])])
    receive([child, left])
    assert len(late.pending_coins) == 1
    late.ledger.close()
    late = NodeLogic(c.genesis, db_path=db)
    assert len(late.pending_coins) == 1
    receive([right])
    late.ledger.close()
    late = NodeLogic(c.genesis, db_path=db)
    assert not late.pending_coins and tid in late.ledger.failed
    assert child['coin'] in late.ledger.spent and len(late.ledger.spent) == 49
    assert late.ledger.supply()['conserved']
    assert late.status()['coin_sync']['global_completeness'] == 'unknown'
    late.ledger.close()


def test_oversized_history_stops_at_cursor():
    huge = {'x': '0'*MAX_WIRE}
    result = page(lambda i: huge, lambda i,m,b: dict(next=i, more=m, blocked=b, records=[]), 7, 9)
    assert result == dict(next=7, more=False, blocked=True, records=[])
    with pytest.raises(HTTPError) as error:
        api.jsonr(huge)
    assert error.value.status == 413
    with pytest.raises(Reject):
        encode(huge)


@given(st.integers(0, 2_000_000_000), st.integers(1,181), st.integers(0,100000),
       st.sampled_from(rewards.WEIGHTS), st.integers(0,60))
def test_budget(amount, guardians, tasks, weight, floor):
    g, f = rewards.budgets(amount, guardians, tasks, 'weighted', weight, floor)
    assert g+f == amount and g*100 >= amount*floor and f >= 0


@pytest.mark.parametrize('bad', ['²', '٢', '１２', '1.²'])
def test_non_ascii_amount_is_protocol_rejection(bad):
    with pytest.raises(Reject):
        params.parse_amount(bad)
