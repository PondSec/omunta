"""Exercise the experimental distribution through message intake and replay."""
import asyncio

import pytest

from omunta import devnet
from omunta.core import genesis as G, messages as M, params as P, pq, rewards
from omunta.core.codec import H, Reject
from omunta.core.registry import REGISTRY, step_value
from omunta.node.logic import NodeLogic
from test_stabilization import Chain, wire_roundtrip


def weighted_chain(tmp_path, model='weighted', weight=20, floor=40):
    seeds = [bytes([j]) * 32 for j in (73, 74, 75, 76)]
    service = [pq.public_key(seeds[0]), pq.public_key(seeds[2])]
    roster = [{'service_key': service[0], 'payout_key': pq.public_key(seeds[1])},
              {'service_key': service[1], 'payout_key': pq.public_key(seeds[3])}]
    chain = Chain()
    chain.genesis = devnet.make_genesis(chain.ops, params=P.weighted_experiment(model=model, weight=weight, floor=floor),
                                        start_unix=1000, full_rewards=roster)
    chain.node = NodeLogic(chain.genesis, db_path=str(tmp_path / 'ledger.sqlite3'), clock=lambda: 1015)
    chain.ledger = chain.node.ledger
    for op in chain.ops:
        chain.ledger.add_genesis_accept(op.seat, pq.sign(op.guardian_seed, M.genesis_accept(chain.ledger.chain)))
    return chain, seeds, list(map(pq.key_id, service))


def finalize(chain, now):
    reg = chain.ledger.reg
    body, ready = chain.ledger.proposal(REGISTRY, reg.step, now)
    cert = chain.qc(REGISTRY, reg.step, reg.head, step_value(body))
    chain.ledger.decided(REGISTRY, reg.step, body, ready, cert)
    return body


def signed_receipt(chain, op, seed, signers=3):
    reg = chain.ledger.reg
    a = reg.full_assignment(reg.s, 1)
    message = rewards.delivery_message(a['chain'], a['parent'], a['step'], a['slot'], op, a['content'], a['config'])
    signed = [rewards.DOMAIN, 'received', H(message)]
    acknowledgments = [[g.seat, pq.sign(g.guardian_seed, signed)]
                       for g in sorted(chain.ops, key=lambda g: g.seat)[:signers]]
    return {'slot': 1, 'receipt': {'op': op, 'content': a['content'], 'signature': pq.sign(seed, message),
                                   'acknowledgments': acknowledgments}}


@pytest.mark.parametrize('model,expected_guardians', [('weighted', 1_951_219_512), ('fixed-70-30', 1_400_000_000)])
def test_verified_weighted_credits_are_once_only_and_certified(tmp_path, model, expected_guardians):
    chain, seeds, full = weighted_chain(tmp_path, model=model)
    finalize(chain, 1000)
    reg = chain.ledger.reg
    assert reg.s['last_reward_budget']['full_assigned'] == 0
    assert all(reg.s['ops'][op]['minted'] == 0 for op in full)
    denied = signed_receipt(chain, full[0], seeds[0], signers=2)
    assert chain.node.handle(wire_roundtrip({'t': 'full_delivery', 'delivery': denied}), 1015) == []
    receipt = signed_receipt(chain, full[0], seeds[0])
    msg = wire_roundtrip({'t': 'full_delivery', 'delivery': receipt})
    assert chain.node.handle(msg, 1015) == [('all', msg)]
    assert chain.node.handle(msg, 1015) == []
    assert reg.s['ops'][full[0]]['minted'] == 0
    body = finalize(chain, 1015)
    assert len(body['round']['full_service']) == 1
    last = reg.summary()['reward_policy']['last']
    assert last['guardian_budget'] == expected_guardians
    assert last['full_budget'] == P.INITIAL_REWARD - expected_guardians
    assert last['full_delivered'] == 1 and last['full_assigned'] == 2
    paid = last['full_paid']
    full_accounts = reg.s['ops']
    assert full_accounts[full[0]]['minted'] == paid > 0 and full_accounts[full[1]]['minted'] == 0
    assert full_accounts[full[0]]['locked'] == paid * 46 // 100
    assert full_accounts[full[0]]['available'] == paid - paid * 46 // 100
    assert min(map(int, full_accounts[full[0]]['maturities'])) >= P.LOCK_ROUNDS
    assert reg.s['scheduled'] == reg.s['issued'] + reg.s['unissued']
    assert chain.ledger.supply()['conserved']
    assert chain.node.handle(msg, 1030) == []
    snapshot = reg.state_root()
    chain.ledger.close()
    restored = NodeLogic(chain.genesis, db_path=str(tmp_path / 'ledger.sqlite3'))
    assert restored.ledger.reg.state_root() == snapshot
    assert restored.ledger.reg.s['ops'][full[0]]['minted'] == paid
    restored.ledger.close()


def test_floor_and_aliases_do_not_create_new_economic_rights(tmp_path):
    chain, seeds, full = weighted_chain(tmp_path)
    assert rewards.budgets(2_000_000_000, 1000, 100_000, 'weighted', 20, 40) == (800_000_000, 1_200_000_000)
    assert rewards.budgets(1, 1000, 100_000, 'weighted', 20, 40) == (1, 0)
    assert rewards.budgets(0, 1000, 100_000, 'weighted', 20, 40) == (0, 0)
    finalize(chain, 1000)
    alias = pq.key_id(pq.public_key(bytes([80]) * 32))
    not_admitted = signed_receipt(chain, alias, seeds[0])
    assert chain.node.handle({'t': 'full_delivery', 'delivery': not_admitted}, 1015) == []
    same_key = chain.genesis['full_rewards'][0]
    with pytest.raises(Reject, match='reward key reused'):
        G.validate(dict(chain.genesis, full_rewards=[same_key, same_key]))
    mutated = dict(chain.genesis, params=dict(chain.genesis['params'], guardian_weight=30))
    assert G.fingerprint(mutated) != G.fingerprint(chain.genesis)
    assert chain.ledger.reg.full_assignment(chain.ledger.reg.s, 1)['operators'] == sorted(full)
    chain.ledger.close()
