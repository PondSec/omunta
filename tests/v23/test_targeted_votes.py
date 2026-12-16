from types import SimpleNamespace
from omunta.node.daemon import Daemon
from ocgp_world import World


def test_precommit_routes_to_leader_and_witness_then_falls_back():
    world = World()
    node = SimpleNamespace(ledger=SimpleNamespace(reg=world.reg))
    daemon = Daemon.__new__(Daemon)
    daemon.node = node
    daemon.cfg = {"p2p": {"targeted_votes": True}}
    keys = [op.p2p_key for op in world.ops]
    sent, flooded = [], []
    daemon.p2p = SimpleNamespace(
        conns={key: SimpleNamespace(closed=False, key=key) for key in keys},
        send=lambda peer, message: sent.append((peer.key, message)) or True,
        broadcast=flooded.append)
    cfg = world.reg.config()
    message = {"t": "vote", "vote": {"version": cfg.version, "config": cfg.digest,
               "seat": world.ops[0].seat, "phase": "precommit", "step": 0, "view": 0}}
    target = world.ops[1].seat
    daemon.route([(target, message)])
    assert [key for key, _ in sent] == keys[1:3] and not flooded
    daemon.p2p.conns[keys[2]].closed = True
    daemon.route([(target, message)])
    assert flooded == [message]
    daemon.p2p.conns[keys[2]].closed = False
    commit = dict(message, vote=dict(message["vote"], phase="commit"))
    daemon.route([(target, commit)])
    daemon.cfg["p2p"]["targeted_votes"] = False
    daemon.route([(target, message)])
    assert flooded == [message, commit, message]
