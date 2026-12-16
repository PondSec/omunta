import sys
from pathlib import Path
from dataclasses import replace

import pytest
from hypothesis import given, strategies as st

from omunta import devnet
from omunta.core import custody, coins, messages, params, pq, rewards
from omunta.core.codec import MAX_WIRE, Reject, encode
from omunta.http import HTTPError
from omunta.node import api
from omunta.node.logic import NodeLogic
from omunta.node.sync import page

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'v20'))
from test_stabilization import Chain, wire_roundtrip, exchange
from test_weighted_rewards import finalize


@pytest.mark.parametrize('profile,model', [('v21-custody','weighted'), ('v21-custody','weighted-cursor'),
                                           ('v23-cooperative','weighted-cursor')])
def test_disjoint_fragments_ack_quorum_replay_restart(tmp_path, profile, model):
    chain = Chain()
    seeds = [pq.new_seed() for _ in range(2)]
    roster = [dict(service_key=pq.public_key(s), payout_key=pq.public_key(pq.new_seed())) for s in seeds]
    p = replace(params.weighted_experiment(), profile='v21-custody', reward_model=model,
                guardian_weight=50 if model == 'weighted-cursor' else 20)
    if profile == 'v23-cooperative':
        p = params.cooperative(15, weight=50)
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
    full.ledger.close()
    full = NodeLogic(g, service_seed=seeds[0], db_path=db)
    chain.ledger = full.ledger
    assert (1, full.worker.op) in full.ledger.full_receipts
    finalize(chain, 1015)
    from omunta.audit.accounting import Accounts
    audit = Accounts(g)
    for record in chain.ledger.records:
        audit.apply(record['body'])
    audit.compare(chain.ledger.reg.s)
    audit.balances[full.worker.op]['available'] += 1
    with pytest.raises(Reject, match='account mismatch'):
        audit.compare(chain.ledger.reg.s)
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


def test_delayed_evidence_after_retirement_and_censorship(tmp_path):
    from omunta.core import evidence as ev
    from omunta.core.registry import REGISTRY, step_value
    c = Chain(params=params.experiment())
    cert = c.round()['qc']
    op = c.ops[3]
    vote = {k:cert[k] for k in ev.VOTE_FIELDS.split()}
    conflicting = dict(vote, value='fe'*32, view=4)
    proof = ev.make(op.guardian_key, vote, pq.sign(op.guardian_seed, ev.message(vote)),
                    conflicting, pq.sign(op.guardian_seed, ev.message(conflicting)))
    r = c.ledger.reg
    consent = pq.sign(op.guardian_seed,messages.membership(r.chain,'retire',op.op_id,
                                                            dict(step=r.step, version=0)))
    def commit(change, proofs):
        body = dict(chain=r.chain,step=r.step,parent=r.head,version=r.s['version'],round=None,
                    claims=[],fees=[],evidence=proofs,change=change)
        qc = c.qc(REGISTRY,r.step,r.head,step_value(body))
        c.ledger.decided(REGISTRY,r.step,body,None,qc)
    commit(dict(kind='retire',op=op.op_id,consent=consent),[])
    db = str(tmp_path/'observer.db')
    observer = NodeLogic(c.genesis,db_path=db)
    exchange(observer,c.node,dict(t='get_registry', **{'from':0}))
    observer.handle(dict(t='evidence',proof=proof))
    assert len(observer.ledger.mem_evidence)==1 and not r.s['pool']
    observer.ledger.close()
    observer = NodeLogic(c.genesis,db_path=db)
    for i in range(1500):
        c.node.handle(dict(t='evidence',proof={'report':i}))
    assert not c.ledger.mem_evidence and not c.ledger.outbox
    exchange(c.node,observer,dict(t='get_evidence',after=''))
    assert len(c.ledger.mem_evidence)==1 and not r.s['pool']
    amount = r.s['ops'][op.op_id]['locked']
    commit(None,[proof])
    assert r.s['pool']==amount>0 and r.s['ops'][op.op_id]['status']=='banned'
    c.node.handle(dict(t='evidence',proof=proof))
    assert not c.ledger.mem_evidence and r.s['pool']==amount
    observer.ledger.close()


@pytest.mark.parametrize('phase', ['prepare','precommit','commit'])
def test_observed_original_across_restart(tmp_path, phase):
    from omunta.core import evidence
    c = Chain(params=params.experiment(),db_path=str(tmp_path/'votes.db'))
    qc = c.round()['qc']
    op = c.ops[0]
    v = {k:qc[k] for k in evidence.VOTE_FIELDS.split()}
    v['phase'] = phase
    def msg(vote):
        return dict(t='vote',vote=dict(vote,seat=op.seat,sig=pq.sign(op.guardian_seed,evidence.message(vote))))
    c.node.handle(msg(v))
    assert not c.ledger.mem_evidence
    c.ledger.close()
    n = NodeLogic(c.genesis,db_path=str(tmp_path/'votes.db'))
    n.handle(msg(dict(v,view=1,value='ab'*32)))
    if phase != 'commit':
        assert not n.ledger.mem_evidence
        n.handle(msg(dict(v,value='ab'*32)))
    assert len(n.ledger.mem_evidence)==1 and not n.ledger.reg.s['pool']
    n.ledger.close()


def test_registry_sqlite_failure_never_publishes_partial_step(tmp_path):
    import sqlite3
    c = Chain(db_path=str(tmp_path/'atomic.db'))
    root = c.ledger.reg.state_root()
    c.ledger.db.execute("CREATE TRIGGER fail BEFORE INSERT ON registry BEGIN SELECT RAISE(ABORT,'disk fault'); END")
    with pytest.raises(sqlite3.IntegrityError):
        c.round()
    assert c.ledger.reg.state_root() == root
    assert not c.ledger.records and not c.ledger.db.in_transaction
    c.ledger.db.execute('DROP TRIGGER fail')
    c.round()
    assert c.ledger.reg.step == 1
    c.ledger.close()


def test_unlisted_provider_customer_recovery_once(tmp_path):
    from omunta.audit.contract import Buyer, order, deliver
    from omunta.core.codec import sha3
    c = Chain()
    coin, other, *_ = c.fund(1)
    data = encode(c.ledger.records[0]['body'])[:4096]
    seed = pq.new_seed()
    destination = pq.key_id(pq.public_key(pq.new_seed()))
    request = order(c.ledger.chain,c.ledger.reg.head,0,len(data),sha3(data),pq.public_key(seed),destination,42,3)
    path = tmp_path/'customer.db'
    buyer = Buyer(path)
    with pytest.raises(Reject):
        buyer.purchase(request,coin,deliver(request,bytes(len(data)),seed),2,c.seed)
    reply = deliver(request,data,seed)
    tx = buyer.purchase(request,coin,reply,2,c.seed)
    buyer.db.close()
    buyer = Buyer(path)
    assert buyer.purchase(request,coin,reply,2,c.seed)==tx
    alias = pq.new_seed()
    changed = dict(request,provider=pq.public_key(alias))
    with pytest.raises(Reject):
        buyer.purchase(changed,other,deliver(changed,data,alias),2,c.seed)
    with pytest.raises(Reject):
        buyer.purchase(request,coin,reply,4,c.seed)
    # Splitting or moving the range by one byte must not re-sell the same work.
    buyer.db.execute('DROP TABLE ranges')
    buyer.db.close()
    buyer = Buyer(path)
    subrange = dict(changed, offset=1, length=len(data)-1, digest=sha3(data[1:]))
    with pytest.raises(Reject, match='overlapping'):
        buyer.purchase(subrange, other, deliver(subrange, data[1:], alias), 2, c.seed)
    adjacent_data = encode(c.ledger.records[0]['body'])[len(data):len(data)+10]
    assert adjacent_data
    adjacent = dict(changed, offset=len(data), length=len(adjacent_data), digest=sha3(adjacent_data))
    assert buyer.purchase(adjacent, other, deliver(adjacent, adjacent_data, alias), 2, c.seed)
    issued = c.ledger.reg.s['issued']
    qc = c.qc(coin['id'],0,coins.coin_digest(coin),coins.tx_id(tx))
    c.ledger.decided(coin['id'],0,tx,None,qc)
    assert coins.tx_id(tx) in c.ledger.completed
    assert sum(o['amount'] for o in c.ledger.coins.values() if o['owner']==destination)==42
    assert c.ledger.reg.s['issued']==issued and c.ledger.supply()['conserved']
    buyer.db.close()


def test_bounded_history_roundtrip_and_storage_integrity(tmp_path):
    c = Chain(db_path=str(tmp_path/'history.db'))
    history = c.ledger.records
    history.limit = 100000
    items = [c.round() for _ in range(6)]
    assert history.size <= history.limit and len(history.cache)<6
    assert history[-1] == items[-1] and history[::-1] == items[::-1]
    evicted = next(i for i in range(len(history)) if i not in history.cache)
    c.ledger.db.execute('UPDATE registry SET record=? WHERE step=?',(encode(items[(evicted+1)%6]),evicted))
    with pytest.raises(Reject,match='modified'):
        history[evicted]
    c.ledger.close()


def test_offline_claim_exact_binding_restart_and_finality(tmp_path):
    from omunta.node.payout import Scheduler, sign_single
    from omunta.wallet import address

    path = str(tmp_path / 'ledger.sqlite3')
    chain = Chain(params=params.experiment(), db_path=path)
    chain.round()
    op = chain.ops[0]
    dest = address.encode(chain.owner)
    config = dict(payout_address=dest, auto_claim=False, minimum_payout='1',
                  payout_interval_hours=24, claim_on_maturity=False)
    scheduler = Scheduler(chain.ledger, config, offline_op=op.op_id)
    assert scheduler.tick(1000, manual=True) is None
    envelope = sign_single(chain.ledger.chain, op.op_id, dest, 0, '0.01', op.payout_seed)
    for mutation in [dict(chain='00'*32), dict(operator=chain.ops[1].op_id), dict(nonce=False),
                     dict(nonce=1), dict(address=address.encode('ab'*32)), dict(amount='0.02000000'),
                     dict(amount='0.01'), dict(sig='00'), dict(seed='unexpected')]:
        with pytest.raises(Reject):
            scheduler.import_single(envelope | mutation, 1000)
    assert scheduler.status()['history'] == []
    claim = scheduler.import_single(envelope, 1001)
    with pytest.raises(Reject, match='pending'):
        scheduler.import_single(envelope, 1002)
    chain.ledger.close()
    chain.ledger = NodeLogic(chain.genesis, db_path=path).ledger
    scheduler = Scheduler(chain.ledger, config, offline_op=op.op_id)
    assert scheduler.tick(1100) == claim
    chain.round([claim])
    assert scheduler.tick(1101) is None
    assert scheduler.status()['history'][0]['status'] == 'confirmed'
    with pytest.raises(Reject, match='stale'):
        scheduler.import_single(envelope, 1102)
    chain.ledger.close()
