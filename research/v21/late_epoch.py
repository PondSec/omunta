"""Reproduce the low-emission allocation in signed registry transitions.

A logical time jump skips prior emission. All workers share a ledger in
one process. This tests actual accounting, not transport or independence.
"""
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import sys

from omunta import devnet
from omunta.audit.accounting import Accounts
from omunta.core import messages, params, pq
from omunta.ledger import Ledger
from omunta.node.custody import Worker

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'tests/v20'))
from test_stabilization import Chain
from test_weighted_rewards import finalize


def experiment(model):
    c = Chain()
    seeds = [pq.new_seed() for _ in range(32)]
    roster = [dict(service_key=pq.public_key(seed), payout_key=pq.public_key(pq.new_seed())) for seed in seeds]
    policy = replace(params.weighted_experiment(), profile='v21-custody', reward_model=model)
    genesis = devnet.make_genesis(c.ops, params=policy, start_unix=1000, full_rewards=roster)
    c.ledger = ledger = Ledger(genesis)
    replay = Accounts(genesis)
    workers = {pq.key_id(pq.public_key(seed)): Worker(ledger, seed) for seed in seeds}
    guardians = [Worker(ledger) for _ in c.ops]
    for g in c.ops:
        ledger.add_genesis_accept(g.seat, pq.sign(g.guardian_seed, messages.genesis_accept(ledger.chain)))
    for i in range(33):
        slot = 29*params.HALVING_INTERVAL+i
        now = 1000+slot*policy.round_seconds
        if i:
            for op in ledger.reg.full_assignment(ledger.reg.s, slot)['operators']:
                worker = workers[op]
                _, fragment = worker.send(now)[0]
                for receiver, g in zip(guardians, c.ops):
                    _, ack = receiver.receive(fragment, now, g.seat, g.guardian_seed)[0]
                    if worker.collect(ack, now):
                        break
            assert len(ledger.full_receipts) == 4
        body = finalize(c, now)
        replay.apply(body)
        replay.compare(ledger.reg.s)
        assert ledger.supply()['conserved']
    accounts = [ledger.reg.s['ops'][op] for op in workers]
    assert all(a['assigned'] == a['service'] == 4 for a in accounts)
    paid = Counter(a['minted'] for a in accounts)
    assert paid == ({0: 24, 4: 8} if model == 'weighted' else {1: 32})
    return dict(model=model, era=29, deliveries=128, recipients_by_atoms=dict(sorted(paid.items())),
                scheduled=ledger.reg.s['scheduled'], issued=ledger.reg.s['issued'],
                verified_steps=replay.step, conserved=True)


if __name__ == '__main__':
    print(json.dumps([experiment(m) for m in ['weighted', 'weighted-cursor']]))
