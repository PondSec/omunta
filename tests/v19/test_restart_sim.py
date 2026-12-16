"""Crash safety and recovery with persistent ledgers and signer journals."""
from omunta.core import params as P
from simkit import Net, wallet


def test_full_restart_keeps_balances_and_continues(tmp_path):
    n = Net((4,), seed=31, tmpdir=str(tmp_path))
    n.run(16)
    seed, key = wallet()
    amt = n.claim("r0-g2", key)
    n.run(6)
    before = {name: (node.ledger.reg.step, node.ledger.supply(), node.ledger.balances(key)["total_unspent"])
              for name, node in n.net.nodes.items()}
    for name in list(n.net.nodes):
        n.restart(name)
    for name, node in n.net.nodes.items():
        step, supply, bal = before[name]
        assert node.ledger.reg.step == step and node.ledger.supply() == supply and bal == amt
    n.run(20)
    assert min(s for s, _ in n.heads().values()) > max(b[0] for b in before.values()) and n.agree()


def test_abrupt_crash_of_single_guardian_then_restart(tmp_path):
    n = Net((4,), seed=32, tmpdir=str(tmp_path))
    n.run(9.3)          # mid-instance
    n.net.crash("r0-g0")
    n.run(8)
    n.restart("r0-g0")
    n.run(20)
    assert n.agree() and n.node("r0-g0").ledger.reg.step >= n.node("r0-g1").ledger.reg.step - 1


def test_new_full_node_syncs_and_verifies_history(tmp_path):
    n = Net((4,), seed=33)
    n.run(30)
    n.net.add("late", n.make("late", None))
    n.run(10)
    late = n.node("late").ledger
    assert late.reg.step >= n.node("r0-g0").ledger.reg.step - 1
    assert late.supply()["conserved"] and n.agree()


def test_view_timeout_independent_of_round_length(tmp_path):
    """Regression: with 300 s rounds a lost first proposal cost 150 s (timeout = rs/2)."""
    from omunta import devnet
    from omunta.node.logic import NodeLogic
    ops = devnet.make_operators([4])
    from omunta.core.params import Params
    g = devnet.make_genesis(ops, params=Params())   # normative testnet profile, 300 s rounds
    n = NodeLogic(g, db_path=str(tmp_path / "l.sqlite3"), guardian_seed=ops[0].guardian_seed)
    assert g["params"]["round_seconds"] == 300
    assert n.engine.base_timeout <= 8.0 and n.sync_interval <= 30.0
