"""v26 on real NodeLogic, signers and SQLite: certified rounds, restart and replay."""
from omunta import devnet, sim
from omunta.core import params as P, pq
from omunta.node.logic import NodeLogic


def _lab(tmp_path):
    params = P.cooperative(1, profile="v26-decentralized", obligation_rounds=4, evidence_window=4, lock_rounds=12,
                           cohort_rounds=40, qualification_min_rounds=0, qualification_min_tasks=0)
    ops = devnet.make_operators([4])
    roster = [dict(service_key=pq.public_key(pq.new_seed()), payout_key=pq.public_key(pq.new_seed()))]
    genesis = devnet.make_genesis(ops, params=params, start_unix=1000, full_rewards=roster)
    net = sim.SimNet(seed=11, start=1000.0)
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


def test_v26_network_certifies_restarts_and_replays_identically(tmp_path):
    net, make = _lab(tmp_path)
    obs = lambda: net.nodes["observer"].ledger  # noqa: E731
    assert _until(net, lambda: obs().reg.s["rounds"] >= 24, 120)
    assert obs().reg.params.profile == "v26-decentralized"
    step, root = obs().reg.step, obs().reg.state_root()
    ocgp, reserve = obs().reg.s["ocgp"], obs().reg.s["reserve"]
    obs().close()
    net.restart("observer", make("observer"))
    again = obs()
    assert again.reg.step == step and again.reg.state_root() == root
    assert again.reg.s["ocgp"] == ocgp and again.reg.s["reserve"] == reserve
    again.reg.check_invariants()
    assert _until(net, lambda: len({n.ledger.reg.state_root() for n in net.nodes.values()
                                    if n.ledger.reg.step == again.reg.step}) == 1
                  and all(n.ledger.reg.step >= step + 2 for n in net.nodes.values()), 60)
    assert obs().supply()["conserved"]
