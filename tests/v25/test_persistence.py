"""v25 reserve obligations on real NodeLogic, signers and SQLite: restart and replay."""
from omunta import devnet, sim
from omunta.core import params as P, pq
from omunta.node.logic import NodeLogic


def _lab(tmp_path):
    params = P.cooperative(1, profile="v25-secure", obligation_rounds=4, evidence_window=4, lock_rounds=12,
                           qualification_min_rounds=0, qualification_min_tasks=0)
    ops = devnet.make_operators([4])
    roster = [dict(service_key=pq.public_key(pq.new_seed()), payout_key=pq.public_key(pq.new_seed()))]
    genesis = devnet.make_genesis(ops, params=params, start_unix=1000, full_rewards=roster)
    net = sim.SimNet(seed=7, start=1000.0)
    seeds = {o.seat: o.guardian_seed for o in ops}
    seeds["observer"] = None

    def make(name):
        s = seeds[name]
        return NodeLogic(genesis, db_path=str(tmp_path / f"{name}.ledger"), guardian_seed=s,
                         signer_path=str(tmp_path / f"{name}.signer") if s else ":memory:",
                         clock=net.clock, base_timeout=1, name=name)
    for name in seeds:
        net.add(name, make(name))
    return net, make


def _until(net, check, seconds):
    end = net.t + seconds
    while not check() and net.t < end:
        net.run(net.t + 0.25)
    return check()


def test_obligations_survive_restart_and_replay_identically(tmp_path):
    net, make = _lab(tmp_path)
    obs = lambda: net.nodes["observer"].ledger  # noqa: E731
    assert _until(net, lambda: obs().reg.s["reserve"]["counters"]["released"] > 0, 120), \
        "an obligation reached its deadline and was released"
    before = obs().reg.s["reserve"]
    step, root = obs().reg.step, obs().reg.state_root()
    obs().close()
    net.restart("observer", make("observer"))
    again = obs()
    assert again.reg.step == step
    assert again.reg.state_root() == root
    assert again.reg.s["reserve"] == before
    again.reg.check_invariants()
    # every guardian derived the same reserve book
    assert _until(net, lambda: len({n.ledger.reg.state_root() for n in net.nodes.values()
                                    if n.ledger.reg.step == again.reg.step}) == 1
                  and all(n.ledger.reg.step >= step + 2 for n in net.nodes.values()), 60)
    assert obs().supply()["conserved"]
