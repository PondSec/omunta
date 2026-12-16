import asyncio
from copy import deepcopy

import pytest

from omunta.audit import assignments as A
from omunta.core import evidence as ev, params as P, pq
from omunta.core.codec import Reject, decode
from omunta.core.registry import REGISTRY
from omunta.node.logic import NodeLogic
from omunta.node.p2p import P2P
from omunta.node.payout import Scheduler, sign_policy
from omunta.node.transport import Conn
from omunta.wallet import address
from test_stabilization import Chain, wire_roundtrip


def test_chain_profiles_pin_timing_and_keep_observation_out_of_supply():
    legacy = Chain()
    conservative = Chain(params=P.Params(profile='v20-conservative'))
    experimental = Chain(params=P.experiment())
    assert len({c.ledger.chain for c in (legacy, conservative, experimental)}) == 3
    assert conservative.ledger.params.round_seconds == 300
    assert experimental.ledger.params.recycle_rounds == 105_120
    assert experimental.ledger.params.lock_rounds == 51_840
    ledger = experimental.ledger
    body, _ = ledger.proposal(REGISTRY, 0, experimental.genesis['start_unix'] + 15 * 10)
    assert body['round']['slot'] == body['round']['issued_at'] == 10
    body['round']['slot'] -= 1
    with pytest.raises(Reject, match='skips missed slots'):
        ledger.reg.preview(body)


def test_clean_audit_accepts_copied_result_and_never_credits_it():
    chain = Chain(params=P.Params(profile='v20-conservative'))
    for _ in range(4):
        chain.round()
    snap = A.freeze(chain.ledger, 0, 4)
    seeds = [bytes([j]) * 32 for j in (20, 21)]
    roster = {pq.key_id(pq.public_key(seed)): (0, pq.public_key(seed)) for seed in seeds}
    seed_by_op = dict(zip(roster, seeds))
    tasks = list(A.assignments(snap, roster, '03' * 32, (5, 6, 8), {A.MONEY: 1, A.VOTES: 1}, 200))
    secret = '04' * 32
    experiment = A.ObservationRound(snap, tasks, lambda: chain.ledger.reg.s['rounds'],
                                    A.digest('challenge-secret', secret))
    chain.round()
    leaves_by_id = {}
    for task in tasks:
        rows = [decode(snap.rows[i]) for i in task['indices']]
        leaves = [A.result(row, reuse=True) for row in rows]
        assert leaves == [A.result(row) for row in rows]
        tree = A.levels(leaves)
        bound = A.commitment(task, leaves, '08' * 32)
        seed = seed_by_op[task['operator']]
        sig = pq.sign(seed, [A.DOMAIN, 'commit-signed', task['id'], bound])
        experiment.commit(task['id'], bound, sig)
        leaves_by_id[task['id']] = (seed, leaves, tree)
    with pytest.raises(Reject, match='challenge window'):
        experiment.challenge(secret, 3)
    chain.round()
    samples = experiment.challenge(secret, 3)
    before = chain.ledger.supply()
    for task in tasks:
        task_id = task['id']
        seed, leaves, tree = leaves_by_id[task_id]
        root = tree[-1][0]
        sign = pq.sign(seed, [A.DOMAIN, 'reveal-signed', task_id, experiment.challenge_seed, root, '08' * 32])
        proofs = [(leaves[i], A.opening(tree, i)) for i in samples[task_id]]
        with pytest.raises(Reject, match='challenge selection'):
            experiment.reveal(task_id, '08' * 32, root, proofs[:1], sign)
        receipt = experiment.reveal(task_id, '08' * 32, root, proofs, sign)
        assert receipt['hypothetical_atoms'] == 100
        assert receipt['payable_atoms'] == receipt['qualification_credit'] == 0
        with pytest.raises(Reject, match='window or replay'):
            experiment.reveal(task_id, '08' * 32, root, proofs, sign)
    assert chain.ledger.supply() == before


def test_unverified_flood_and_embedded_evidence_never_leave_the_receiver(tmp_path):
    chain = Chain(params=P.Params(profile='v20-conservative'), db_path=str(tmp_path / 'ledger.sqlite3'))
    cert = chain.round()['qc']
    op = chain.ops[0]
    vote = {k: cert[k] for k in ev.VOTE_FIELDS.split()}
    other = dict(vote, view=1, value='fe' * 32)
    proof = ev.make(op.guardian_key, vote, pq.sign(op.guardian_seed, ev.message(vote)),
                    other, pq.sign(op.guardian_seed, ev.message(other)))
    forged = deepcopy(proof)
    forged['b']['sig'] = '00' * pq.DSA_SIG

    async def receive(msg, conn):
        chain.node.handle(msg, 1000)

    overlay = P2P(chain=chain.ledger.chain, p2p_seed=bytes(32), data_dir=str(tmp_path),
                  listen_host='127.0.0.1', listen_port=0, bootstrap=[], allow_private=True,
                  advertise=None, on_message=receive, role='full-node', check_relay=chain.node.check_relay)
    remote = Conn(None, None, outbound=False, addr=('127.0.0.1', 12345))
    remote.peer_key = 'test-connection'
    forwarded = []
    overlay._flood = lambda *args, **kwargs: forwarded.append(args[0])
    for msg in ({'t': 'evidence', 'proof': forged},
                {'t': 'proposal', 'body': {'evidence': [forged]}},
                {'t': 'audit-report', 'accusation': 'no original statement'}):
        asyncio.run(overlay._receive(remote, wire_roundtrip({'t': 'flood', 'ttl': 5, 'm': msg})))
    assert not forwarded and not chain.ledger.mem_evidence and not chain.ledger.outbox
    assert not chain.ledger.reg.s['convictions'] and chain.ledger.reg.s['pool'] == 0

    good = wire_roundtrip({'t': 'flood', 'ttl': 5, 'm': {'t': 'evidence', 'proof': proof}})
    asyncio.run(overlay._receive(remote, good))
    asyncio.run(overlay._receive(remote, good))
    assert not forwarded and len(chain.ledger.mem_evidence) == len(chain.ledger.outbox) == 1
    assert chain.ledger.db.execute('SELECT COUNT(*) FROM evidence').fetchone()[0] == 1
    assert chain.ledger.reg.s['pool'] == 0 and not chain.ledger.reg.s['convictions']
    chain.ledger.close()
    restarted = NodeLogic(chain.genesis, db_path=str(tmp_path / 'ledger.sqlite3'))
    assert len(restarted.ledger.outbox) == 1
    restarted.ledger.close()


def test_scheduled_claim_requires_signed_policy_and_reconciles_after_reboot(tmp_path):
    path = str(tmp_path / 'ledger.sqlite3')
    chain = Chain(params=P.experiment(), db_path=path)
    chain.round()
    op = chain.ops[0]
    to = address.encode(chain.owner)
    cfg = {'payout_address': to, 'auto_claim': True, 'minimum_payout': '1.00000000',
           'payout_interval_hours': 24, 'claim_on_maturity': False}
    scheduler = Scheduler(chain.ledger, cfg, op.payout_seed)
    assert scheduler.tick(1000) is None
    policy = sign_policy(chain.ledger.chain, op.op_id, to, 1, op.payout_seed)
    scheduler.install(policy)
    with pytest.raises(Reject, match='policy nonce'):
        scheduler.install(policy)
    claim = scheduler.tick(1000)
    assert claim['nonce'] == 0 and scheduler.status()['history'][0]['status'] == 'pending'
    new_policy = sign_policy(chain.ledger.chain, op.op_id, address.encode('aa' * 32), 2, op.payout_seed)
    with pytest.raises(Reject, match='pending claim'):
        scheduler.install(new_policy)
    chain.ledger.close()
    restored = NodeLogic(chain.genesis, db_path=path)
    chain.ledger = restored.ledger
    scheduler = Scheduler(chain.ledger, cfg, op.payout_seed)
    assert scheduler.tick(1100) == claim
    record = chain.round([claim])
    assert scheduler.tick(1101) is None
    assert scheduler.status()['history'][0]['registry_step'] == record['body']['step']
    assert scheduler.status()['history'][0]['status'] == 'confirmed'
    assert chain.ledger.reg.s['ops'][op.op_id]['claim_nonce'] == 1
    scheduler.install(new_policy)
    assert scheduler.tick(300_000) is None
    assert 'awaits' in scheduler.status()['error']
    chain.ledger.close()
