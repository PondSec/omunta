"""v0.24 handover recovery on real NodeLogic, signers and SQLite.

The v0.23 limitation was: freeze reports and READY signatures are sent once
and kept in memory, so a partitioned or restarted guardian could block the
generation change forever. v0.24 persists them until the handover and lets
every node pull what it lacks (``get_ocgp``).
"""
import pytest

from omunta import sim
from omunta.node.logic import NodeLogic
from ocgp_world import World

HANDOVER = ("freeze_report", "ready")


class Lab:
    def __init__(self, tmp_path, *, pull=True):
        self.tmp = tmp_path
        self.pull = pull
        self.world = World(full=0)
        self.net = sim.SimNet(start=1000)
        self.applicant = self.world.new_applicant()
        self.seeds = {op.seat: op.guardian_seed for op in self.world.ops}
        self.seeds["successor"] = self.applicant["seeds"]["guardian"]
        self.seeds["observer"] = None
        for name in self.seeds:
            self.net.add(name, self.open(name))

    @property
    def observer(self):
        return self.net.nodes["observer"].ledger

    def open(self, name):
        node = NodeLogic(self.world.genesis, db_path=str(self.tmp / (name + ".ledger")),
                         guardian_seed=self.seeds[name], signer_path=str(self.tmp / (name + ".signer")),
                         clock=self.net.clock, base_timeout=1)
        if not self.pull:
            node.ocgp_pull_interval = float("inf")
        return node

    def restart(self, name):
        old = self.net.nodes[name]
        old.ledger.close()
        if old.signer:
            old.signer.close()
        self.net.restart(name, self.open(name))
        return self.net.nodes[name]

    def until(self, check, seconds=100):
        deadline = self.net.t + seconds
        while not check() and self.net.t < deadline:
            self.net.run(self.net.t + 0.25)
        return check()

    def admit_successor(self):
        world, net = self.world, self.net
        assert self.until(lambda: all(n.ledger.reg.step >= 1 for n in net.nodes.values()))
        world.reg = self.observer.reg
        change, app = world.application(self.applicant)
        net.submit("observer", {"t": "change", "change": change})
        assert self.until(lambda: all(app in net.nodes[op.seat].ledger.reg.s["ocgp"]["apps"] for op in world.ops))
        for op in world.ops[:3]:
            net.route(op.seat, [("all", net.nodes[op.seat].endorse(app, self.applicant["cid"], "accept", "ok"))])
        assert self.until(lambda: self.applicant["cid"] in self.observer.reg.s["ocgp"]["members"])

    def freeze(self):
        return self.observer.reg.s["ocgp"]["freeze"]

    def guardians(self):
        return [op.seat for op in self.world.ops]

    def close(self):
        for node in self.net.nodes.values():
            node.ledger.close()
            if node.signer:
                node.signer.close()


@pytest.fixture
def lab(tmp_path, request):
    lab = Lab(tmp_path, pull=getattr(request, "param", True))
    yield lab
    lab.close()


def _partition_handover_messages(lab, seconds):
    """Drop every freeze report and READY broadcast for a window that opens
    with the first freeze report, as if the guardians were cut apart."""
    window = {}

    def drop(_src, _dst, msg):
        if msg.get("t") not in HANDOVER:
            return msg
        start = window.setdefault("start", lab.net.t)
        return None if lab.net.t < start + seconds else msg

    lab.net.filters.append(drop)
    assert lab.until(lambda: lab.freeze() is not None, 400)
    return window


@pytest.mark.parametrize("lab", [False], indirect=True)
def test_without_pull_a_lost_freeze_report_round_blocks_the_seal(lab):
    """Negative control: this is the v0.23 behaviour (reports sent once)."""
    lab.admit_successor()
    _partition_handover_messages(lab, 15)
    assert not lab.until(lambda: lab.observer.config().version == 1, 60)
    assert not lab.freeze()["sealed"]
    # each guardian only knows its own report
    for seat in lab.guardians():
        assert set(lab.net.nodes[seat].ledger.freeze_reports) == {seat}


def test_pull_recovers_freeze_reports_and_ready_after_partition(lab):
    lab.admit_successor()
    _partition_handover_messages(lab, 15)
    assert lab.until(lambda: lab.observer.config().version == 1, 90)
    assert lab.until(lambda: all(n.ledger.config().version == 1 for n in lab.net.nodes.values()), 30)
    assert lab.net.nodes["successor"].seat() in lab.observer.config().eligible
    assert lab.observer.supply()["conserved"]


def test_restart_of_every_node_after_reports_keeps_them(lab):
    lab.admit_successor()
    _partition_handover_messages(lab, 0)
    guardians = lab.guardians()
    floor = lab.observer.config().geometry
    assert lab.until(lambda: all(len(lab.net.nodes[s].ledger.freeze_reports) == len(guardians)
                                 for s in guardians) or lab.freeze() is None or lab.freeze()["sealed"], 30)
    if lab.freeze() is None or lab.freeze()["sealed"]:
        pytest.skip("seal certified before the restart point")
    known = {s: set(lab.net.nodes[s].ledger.freeze_reports) for s in guardians}
    for name in list(lab.net.nodes):
        lab.restart(name)
    for s in guardians:
        assert set(lab.net.nodes[s].ledger.freeze_reports) == known[s], "reports reloaded from disk"
        assert floor.satisfied(sorted(known[s]))
    assert lab.until(lambda: lab.observer.config().version == 1, 90)


def test_restart_after_seal_before_handover(lab):
    lab.admit_successor()
    assert lab.until(lambda: (lab.freeze() or {}).get("sealed"), 400)
    for name in list(lab.net.nodes):
        lab.restart(name)
    assert lab.until(lambda: all(n.ledger.config().version == 1 for n in lab.net.nodes.values()), 90)
    # pending rows are cleared once the handover is certified
    for node in lab.net.nodes.values():
        assert node.ledger.aux.execute("SELECT COUNT(*) FROM ocgp_pending").fetchone()[0] == 0


def test_late_full_node_syncs_through_the_generation_change(lab, tmp_path):
    lab.admit_successor()
    assert lab.until(lambda: lab.observer.config().version == 1, 450)
    assert lab.until(lambda: lab.observer.reg.s["rounds"] >= 22, 60)
    lab.seeds["late"] = None
    lab.net.add("late", lab.open("late"))
    late = lab.net.nodes["late"].ledger
    assert lab.until(lambda: late.reg.step >= lab.observer.reg.step - 1 and late.config().version == 1, 90)
    k = late.reg.step - 1
    assert late.records[k] == lab.observer.records[k]
    assert late.supply()["conserved"]


def test_testnet_genesis_cannot_claim_a_mainnet_name():
    from omunta.core import genesis as G
    from omunta.core.codec import Reject
    world = World(full=0)
    g = dict(world.genesis, network="omunta-mainnet")
    with pytest.raises(Reject, match="mainnet"):
        G.validate(g)
    # same declarations under another network name give another chain id
    other = dict(world.genesis, network="omunta-testnet-b")
    assert G.fingerprint(other) != G.fingerprint(world.genesis)
