"""v0.22 independent accounting across retirement, snapshots and lineages."""
import copy
import os
import sys
from dataclasses import replace

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "v20"))
from test_stabilization import Chain  # noqa: E402
from test_weighted_rewards import finalize  # noqa: E402

from omunta import devnet  # noqa: E402
from omunta.audit.dynamic import DynamicAccounts, coin_supply  # noqa: E402
from omunta.core import messages, params, pq  # noqa: E402
from omunta.core.codec import Reject  # noqa: E402
from omunta.core.registry import REGISTRY, step_value  # noqa: E402
from omunta.node.logic import NodeLogic  # noqa: E402


@pytest.fixture
def custody():
    chain = Chain()
    roster = [dict(service_key=pq.public_key(pq.new_seed()), payout_key=pq.public_key(pq.new_seed())) for _ in range(3)]
    p = replace(params.weighted_experiment(), profile="v21-custody", reward_model="weighted-cursor", guardian_weight=50)
    g = devnet.make_genesis(chain.ops, params=p, start_unix=1000, full_rewards=roster)
    node = NodeLogic(g)
    chain.node, chain.ledger, chain.genesis = node, node.ledger, g
    for op in chain.ops:
        chain.ledger.add_genesis_accept(op.seat, pq.sign(op.guardian_seed, messages.genesis_accept(node.chain)))
    return chain


def retire(chain, op):
    r = chain.ledger.reg
    consent = pq.sign(op.guardian_seed, messages.membership(r.chain, "retire", op.op_id,
                                                            dict(step=r.step, version=r.s["version"])))
    body = dict(chain=r.chain, step=r.step, parent=r.head, version=r.s["version"], round=None, claims=[], fees=[],
                evidence=[], change=dict(kind="retire", op=op.op_id, consent=consent))
    chain.ledger.decided(REGISTRY, r.step, body, None, chain.qc(REGISTRY, r.step, r.head, step_value(body)))


def test_retirement_snapshot_start_and_full_audit_agree(custody):
    chain = custody
    for t in (1000, 1015, 1030):
        finalize(chain, t)
    snap_state = copy.deepcopy(chain.ledger.reg.s)
    snap_step = chain.ledger.reg.step
    retire(chain, chain.ops[3])
    for t in (1045, 1060, 1075):
        finalize(chain, t)
    records = [chain.ledger.records[i]["body"] for i in range(chain.ledger.reg.step)]
    full = DynamicAccounts(chain.genesis)
    for b in records:
        full.apply(b)
    full.compare(chain.ledger.reg.s)
    assert full.history and full.history[0][1] == "retire"
    assert full.status[chain.ops[3].op_id] == "retired"
    pruned = DynamicAccounts.from_snapshot(chain.genesis, snap_state)
    for b in records[snap_step:]:
        pruned.apply(b)
    pruned.compare(chain.ledger.reg.s)
    # the retired seat earns nothing after retirement, the exit tail keeps its reserve locked
    op = chain.ops[3].op_id
    assert chain.ledger.reg.s["ops"][op]["locked"] == full.balances[op]["locked"] > 0
    full.balances[op]["available"] += 1
    with pytest.raises(Reject, match="account mismatch"):
        full.compare(chain.ledger.reg.s)


def test_auditor_rejects_gaps_and_unknown_changes(custody):
    chain = custody
    finalize(chain, 1000)
    a = DynamicAccounts(chain.genesis)
    body = chain.ledger.records[0]["body"]
    with pytest.raises(Reject, match="gap"):
        a.apply(dict(body, step=5))
    with pytest.raises(Reject, match="not supported"):
        a.apply(dict(body, change={"kind": "nominate"}))


def test_rotation_keeps_balances_on_the_operator_lineage(custody):
    chain = custody
    finalize(chain, 1000)
    finalize(chain, 1015)
    a = DynamicAccounts(chain.genesis)
    for i in range(2):
        a.apply(chain.ledger.records[i]["body"])
    op = chain.ops[0].op_id
    before = dict(a.balances[op])
    a._change({"kind": "rotate", "op": op, "new_key": pq.public_key(pq.new_seed())}, 2)
    assert dict(a.balances[op]) == before and len(a.lineage[op]) == 2


def test_coin_reconciliation_counts_pending_payments():
    chain = Chain()
    coins = chain.fund(1)
    from omunta.core import coins as C
    owner = [{"owner": chain.owner, "amount": coins[0]["amount"] + coins[1]["amount"], "memo": None}]
    tx = C.sign_tx(C.make_tx(chain.ledger.chain, coins[:2], owner, 0, "1" * 32), {chain.owner: chain.seed})
    chain.ledger._apply_coin({"coin": coins[0]["id"], "tx": tx,
                              "qc": chain.qc(coins[0]["id"], 0, C.coin_digest(coins[0]), C.tx_id(tx))})
    out = coin_supply(chain.ledger)
    assert out == {"conserved": True, "in_flight_transactions": 1, "in_flight_atoms": coins[0]["amount"]}
