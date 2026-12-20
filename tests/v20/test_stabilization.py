"""Certified fixtures exercise the application message and frame handlers."""
import asyncio
import json
from copy import deepcopy

import pytest

from omunta import devnet
from omunta.core import coins as C, messages as M, params as P, pq
from omunta.core.codec import MAX_WIRE, Reject, encode
from omunta.core.registry import REGISTRY, step_value
from omunta.node.logic import NodeLogic
from omunta.node.transport import Conn
from omunta.wallet.verify import Verifier


class Chain:
    def __init__(self, size=4, params=None, db_path=None):
        self.ops = devnet.make_operators([size])
        self.genesis = devnet.make_genesis(self.ops, params=params or P.accelerated(), start_unix=1000)
        self.node = NodeLogic(self.genesis, db_path=db_path, clock=lambda: 1000)
        self.ledger = self.node.ledger
        self.seed = bytes([82]) * 32
        self.owner = pq.key_id(pq.public_key(self.seed))

    def qc(self, obj, step, parent, value):
        cfg = self.ledger.config()
        chain = self.ledger.chain
        m = M.vote(chain, obj, step, parent, cfg.version, cfg.digest, 0, 'commit', value)
        ops = sorted(self.ops, key=lambda op: op.seat)[:cfg.geometry.flat]
        return {'chain': chain, 'obj': obj, 'step': step, 'parent': parent, 'version': cfg.version,
                'config': cfg.digest, 'view': 0, 'phase': 'commit', 'value': value,
                'sigs': [[op.seat, pq.sign(op.guardian_seed, m)] for op in ops]}

    def round(self, claims=()):
        reg = self.ledger.reg
        slot = reg.s['last_slot'] + 1
        last = reg.s['last']
        m = M.genesis_accept(reg.chain) if last is None else M.vote(
            reg.chain, REGISTRY, last['step'], last['parent'], last['version'], last['config'],
            0, 'commit', last['value'])
        votes = [[op.seat, 0, pq.sign(op.guardian_seed, m)] for op in sorted(self.ops, key=lambda op: op.seat)]
        body = {'chain': reg.chain, 'step': reg.step, 'parent': reg.head, 'version': reg.s['version'],
                'round': {'slot': slot, 'issued_at': slot, 'service': votes, 'probation': []},
                'claims': list(claims), 'fees': [], 'evidence': [], 'change': None}
        record = {'body': body, 'qc': self.qc(REGISTRY, reg.step, reg.head, step_value(body)), 'ready': None}
        self.ledger._apply_registry(record)
        return record

    def fund(self, operators=3):
        self.round()
        claims = []
        for op in self.ops[:operators]:
            outputs = [{'owner': self.owner, 'amount': 100} for _ in range(16)]
            claims.append({'op': op.op_id, 'nonce': 0, 'outputs': outputs,
                           'sig': pq.sign(op.payout_seed, M.claim(self.ledger.chain, op.op_id, 0, outputs))})
        self.round(sorted(claims, key=lambda claim: claim['op']))
        return sorted(self.ledger.coins.values(), key=lambda c: c['id'])

    def decision(self, coin, nonce):
        tx = C.sign_tx(C.make_tx(self.ledger.chain, [coin], [
            {'owner': self.owner, 'amount': coin['amount'], 'memo': None}], 0, f'{nonce:032x}'),
            {self.owner: self.seed})
        return {'coin': coin['id'], 'tx': tx,
                'qc': self.qc(coin['id'], 0, C.coin_digest(coin), C.tx_id(tx))}


def wire_roundtrip(msg):
    async def transport():
        reader = asyncio.StreamReader()

        class Writer:
            def write(self, data):
                reader.feed_data(data)

            async def drain(self):
                pass

        conn = Conn(reader, Writer(), outbound=False, addr=('127.0.0.1', 12345))
        await conn.send(msg)
        return await conn.recv()

    return asyncio.run(transport())


def exchange(target, source, request):
    pages = 0
    while request:
        [(route, result)] = source.handle(request)
        assert route == 'reply'
        pages += 1
        assert pages < 100
        outgoing = target.handle(wire_roundtrip(result))
        request = next((msg for dest, msg in outgoing if dest == 'reply'), None)
    return pages


def test_first_lexicographic_coin_is_found_after_47_decisions_and_restart(tmp_path):
    chain = Chain()
    coins = chain.fund()
    db_path = str(tmp_path / 'ledger.sqlite3')
    late = NodeLogic(chain.genesis, db_path=db_path)
    exchange(late, chain.node, {'t': 'get_registry', 'from': 0})
    for i, coin in enumerate(coins[1:], 1):
        rec = chain.decision(coin, i)
        chain.ledger._apply_coin(rec)
        late.ledger._apply_coin(rec)
    late.ledger.close()
    missing = chain.decision(coins[0], 0)
    chain.ledger._apply_coin(missing)
    legacy_tail = sorted(chain.ledger.spent)[47 - 32:47 + 32]
    assert missing['coin'] not in legacy_tail

    late = NodeLogic(chain.genesis, db_path=db_path)
    assert late.ledger.reg.head == chain.ledger.reg.head
    assert late.ledger.supply()['conserved']  # conservation alone misses an entire zero-fee spend
    request = late._coin_request(len(late.ledger.coin_history), late.ledger.coin_prefixes[-1])
    assert exchange(late, chain.node, request) == 1
    assert chain.ledger.spent == late.ledger.spent
    assert late.status()['coin_sync']['global_completeness'] == 'unknown'
    late.ledger.close()


def test_missing_parent_survives_pages_from_different_peers():
    chain = Chain()
    coin, *_ = chain.fund(1)
    parent = chain.decision(coin, 0)
    child = chain.decision(C.output_coins(parent['tx'])[0], 1)
    late = NodeLogic(chain.genesis)
    exchange(late, chain.node, {'t': 'get_registry', 'from': 0})
    late.handle({'t': 'coin_records', 'from': 0, 'records': [child]})
    assert child['coin'] not in late.ledger.spent and len(late.pending_coins) == 1
    late.handle({'t': 'coin_records', 'from': 0, 'records': [parent]})
    assert len(late.pending_coins) == 0
    assert set(late.ledger.spent) == {parent['coin'], child['coin']}
    assert late.ledger.supply()['conserved']


def test_registry_pages_use_exact_wire_budget_including_envelope():
    chain = Chain(16)
    for _ in range(32):
        chain.round()
    legacy = {'t': 'registry_records', 'from': 0, 'records': chain.ledger.records}
    assert len(json.dumps(legacy, sort_keys=True, separators=(',', ':')).encode()) > MAX_WIRE
    with pytest.raises(Reject, match='message too large'):
        encode(legacy)
    late = NodeLogic(chain.genesis)
    assert exchange(late, chain.node, {'t': 'get_registry', 'from': 0}) >= 3
    assert late.ledger.reg.head == chain.ledger.reg.head


def test_registry_service_recovers_qc_and_fourth_verified_vote(tmp_path):
    path = str(tmp_path / 'service.sqlite3')
    chain = Chain(db_path=path)
    rec = chain.round()
    qc = rec['qc']
    op = next(op for op in chain.ops if op.seat not in dict(qc['sigs']))
    v = {k: val for k, val in qc.items() if k != 'sigs'}
    msg = M.vote(v['chain'], v['obj'], v['step'], v['parent'], v['version'], v['config'],
                 v['view'], v['phase'], v['value'])
    extra = dict(v, seat=op.seat, sig=pq.sign(op.guardian_seed, msg))
    chain.node.handle({'t': 'vote', 'vote': extra})
    chain.node.handle({'t': 'vote', 'vote': extra})
    assert chain.ledger.db.execute('SELECT COUNT(*) FROM registry_service').fetchone()[0] == 1
    chain.ledger.close()
    restored = NodeLogic(chain.genesis, db_path=path)
    assert {seat for seat, _, _ in restored.ledger.service_entries()} == {op.seat for op in chain.ops}
    restored.ledger.close()


def test_wallet_refund_must_match_owner_and_amount_and_spend_must_match_coin(tmp_path):
    chain = Chain()
    original, another, *_ = chain.fund(1)
    a = chain.decision(original, 1)
    tid = C.tx_id(a['tx'])
    verifier = Verifier(str(tmp_path), 'http://127.0.0.1:1', chain.ledger.chain)
    verifier.ledger = chain.ledger
    refund = C.refund_coin(tid, original)
    verifier.tx_cache[tid] = {'tx': a['tx'], 'final': False, 'failed': True, 'committed': {original['id']: tid}}
    assert verifier.verify_coin(refund) == 'verified'
    assert verifier.verify_coin(dict(refund, amount=refund['amount'] + 1)) == 'unverified-origin'
    assert verifier.verify_coin(dict(refund, owner='aa' * 32)) == 'unverified-origin'

    row = {'coin': another, 'status': 'spent', 'spent_by': tid}
    verifier.client.get = lambda _: {'owner': chain.owner, 'coins': [row, deepcopy(row)]}
    [result] = verifier.coins_of([chain.owner, chain.owner])
    assert result['origin'] == 'verified' and result['state'] == 'spent-unverified'


def test_wallet_keeps_a_verified_spend_when_node_later_reports_unspent(tmp_path):
    chain = Chain()
    coin, *_ = chain.fund(1)
    record = chain.decision(coin, 4)
    tid = C.tx_id(record['tx'])
    wallet_dir = str(tmp_path / 'wallet')

    def reply(path):
        if path == '/v1/genesis':
            return {'genesis': chain.genesis}
        if path.startswith('/v1/registry/records'):
            index = int(path.split('from=', 1)[1].split('&', 1)[0])
            return {'from': index, 'total': len(chain.ledger.records), 'records': chain.ledger.records[index:]}
        if path.startswith('/v1/tx/'):
            return {'tx': record['tx'], 'certificates': {coin['id']: record['qc']}}
        return {'owner': chain.owner, 'coins': [{'coin': coin, 'status': 'unspent', 'spent_by': None}]}

    verifier = Verifier(wallet_dir, 'http://127.0.0.1:1', chain.ledger.chain)
    verifier.client.get = reply
    verifier.sync()
    assert verifier._verified_tx(tid)['final']
    verifier.ledger.close()

    restarted = Verifier(wallet_dir, 'http://127.0.0.1:1', chain.ledger.chain)
    restarted.client.get = reply
    restarted.sync()
    [row] = restarted.coins_of([chain.owner])
    assert row['origin'] == 'verified' and row['state'] == 'conflicting-data'
    restarted.ledger.close()


def test_wallet_rechecks_local_sealed_decision_without_fetching_transaction(tmp_path):
    chain = Chain()
    coin, *_ = chain.fund(1)
    record = chain.decision(coin, 4)
    tid = C.tx_id(record["tx"])
    verifier = Verifier(str(tmp_path), "http://127.0.0.1:1", chain.ledger.chain)
    verifier.ledger = chain.ledger
    verifier.client.get = lambda _: pytest.fail("unexpected network fetch")
    chain.ledger._apply_sealed_decisions([record])
    assert verifier._verified_tx(tid)["final"]
    assert verifier._known_spend(coin)["value"] == tid
    verifier.tx_cache.clear()
    chain.ledger.spent[coin["id"]]["qc"] = dict(record["qc"], value="00"*32)
    assert not verifier._verified_tx(tid)["final"]
