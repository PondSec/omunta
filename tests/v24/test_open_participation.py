"""v0.24 open participation: a completely new participant joins a running
network without capital, earns from certified custody work, builds a service
record, applies, and takes a guardian seat through the regular election.

Real NodeLogic, ML-DSA signers, SQLite ledgers and custody workers in the
deterministic simulator. The genesis has *no* Full Node roster. Qualification
values are scaled to a lab horizon but are not disabled (min tasks > 0,
min rate 90 %, min member age > 0)."""
import pytest

from omunta import devnet, sim
from omunta.audit.cooperative import CooperativeAccounts
from omunta.cli import service_registration
from omunta.core import coins, messages as M, params as P, pq
from omunta.ledger import Ledger
from omunta.node.logic import NodeLogic
from omunta.ocgp import messages as OM


def lab_params(profile="v24-open", **kw):
    values = dict(qualification_min_tasks=3, qualification_percent=90, qualification_min_rounds=4,
                  service_admit_interval=1, service_inactivity=8)
    values.update(kw)
    return P.cooperative(15, profile=profile, tasks=4, **values)


class Lab:
    def __init__(self, tmp_path, profile="v24-open", sizes=(4,), **kw):
        self.params = lab_params(profile, **kw)
        self.ops = devnet.make_operators(list(sizes))
        self.genesis = devnet.make_genesis(self.ops, params=self.params, start_unix=1000, full_rewards=[])
        self.net = sim.SimNet(start=1000)
        self.tmp = tmp_path
        self.seeds = {op.seat: (op.guardian_seed, None) for op in self.ops}
        self.seeds["observer"] = (None, None)
        for name in self.seeds:
            self.net.add(name, self.open(name))
        self.observer = self.net.nodes["observer"].ledger

    def open(self, name):
        g, svc = self.seeds[name]
        return NodeLogic(self.genesis, db_path=str(self.tmp / (name + ".ledger")), guardian_seed=g,
                         signer_path=str(self.tmp / (name + ".signer")), clock=self.net.clock, base_timeout=1,
                         name=name, service_seed=svc)

    def join(self, name):
        """A new person: fresh keys, no coins, starts a node on the running network."""
        keys = {k: pq.new_seed() for k in ("service", "payout", "guardian", "gpayout", "p2p")}
        self.seeds[name] = (keys["guardian"], keys["service"])
        self.net.add(name, self.open(name))
        return keys

    def until(self, check, seconds=200):
        deadline = self.net.t + seconds
        while not check() and self.net.t < deadline:
            self.net.run(self.net.t + 0.25)
        assert check(), (self.net.t, self.observer.reg.summary().get("service_pool"),
                         self.observer.reg.summary().get("ocgp"))

    def node(self, name):
        return self.net.nodes[name]

    def register(self, name, keys, label="new operator"):
        led = self.node(name).ledger
        msg = service_registration({"service": keys["service"], "payout": keys["payout"]}, led.chain,
                                   led.reg.step, led.reg.head, led.reg.s["rounds"] + 60, label)
        self.net.submit(name, msg)
        return pq.key_id(pq.public_key(keys["service"]))

    def apply(self, name, keys, region="r0"):
        led = self.observer
        s = led.reg.s
        svc = pq.key_id(pq.public_key(keys["service"]))
        seeds = {"guardian": keys["guardian"], "payout": keys["gpayout"], "p2p": keys["p2p"]}
        body = {"credential": None, "region": region, "keys": {k: pq.public_key(v) for k, v in seeds.items()},
                "endpoint": None, "label": name, "registry_head": s["head"], "epoch": s["ocgp"]["election"],
                "expires": s["rounds"] + 30, "service": svc, "disclosure": None}
        m = OM.application(led.chain, body)
        sigs = {k: pq.sign(v, m) for k, v in seeds.items()}
        sigs["service"] = pq.sign(keys["service"], m)
        self.net.submit("observer", {"t": "change", "change": {"kind": "apply", "application": body, "sigs": sigs}})
        return OM.application_hash(led.chain, body), pq.key_id(body["keys"]["guardian"])

    def audit(self):
        auditor = CooperativeAccounts(self.genesis)
        archive = Ledger(self.genesis)
        for record in self.observer.records:
            effects = archive._apply_registry(record)
            auditor.apply(record["body"], effects)
            auditor.compare(archive.reg.s)
        for node in self.net.nodes.values():
            assert node.ledger.supply()["conserved"]
        return archive


def test_new_participant_joins_earns_qualifies_and_becomes_guardian(tmp_path):
    lab = Lab(tmp_path)
    lab.until(lambda: lab.observer.reg.step >= 3)
    # 1-3: install, generate own keys, synchronise a running chain (no roster entry, no coins)
    keys = lab.join("newbie")
    newbie = lab.node("newbie")
    lab.until(lambda: newbie.ledger.reg.step >= lab.observer.reg.step - 1 >= 3)
    assert newbie.role() == "full-node" and newbie.ledger.reg.pool(newbie.ledger.reg.s) == {}
    # 4: register without capital
    svc = lab.register("newbie", keys)
    lab.until(lambda: svc in lab.observer.reg.s["ops"])
    acct = lambda: lab.observer.reg.s["ops"][svc]
    assert acct()["status"] in ("service-pending", "full-reward") and acct()["available"] == 0
    # 5-7: admitted at the pinned pace, receives tasks, earns only for certified deliveries
    lab.until(lambda: acct()["status"] == "full-reward")
    lab.until(lambda: acct()["service"] >= 4 and acct()["minted"] > 0, 400)
    assert acct()["service"] <= acct()["assigned"]
    assert acct()["locked"] > 0                      # 46 % reserve applies to service income too
    # a payout to a fresh wallet with the payout key
    wallet = pq.new_seed()
    owner = pq.key_id(pq.public_key(wallet))
    amount = acct()["available"]
    outs = [{"owner": owner, "amount": amount}]
    claim = {"op": svc, "nonce": 0, "outputs": outs,
             "sig": pq.sign(keys["payout"], M.claim(lab.observer.chain, svc, 0, outs))}
    lab.net.submit("observer", {"t": "claim", "claim": claim})
    lab.until(lambda: any(c["owner"] == owner for c in lab.observer.coins.values()))
    # 8-9: the certified service record qualifies a regular guardian application
    assert lab.observer.reg.ocgp.service_record_ok(lab.observer.reg.s, svc)
    app, cid = lab.apply("newbie", keys)
    lab.until(lambda: app in lab.observer.reg.s["ocgp"]["apps"])
    for op in lab.ops[:3]:
        e = lab.node(op.seat).endorse(app, cid, "accept", "ok")
        lab.net.route(op.seat, [("all", e)])
    lab.until(lambda: cid in lab.observer.reg.s["ocgp"]["members"])
    assert lab.observer.reg.s["ocgp"]["members"][cid]["service_op"] == svc
    # the service account itself never holds a vote
    assert svc not in {lab.observer.reg.s["seats"][x]["occupant"] for x in lab.observer.reg.s["seats"]}
    # regular election, freeze, seal, READY, handover
    lab.until(lambda: newbie.seat() is not None, 900)
    assert lab.observer.reg.s["ops"][cid]["status"] == "active"
    lab.until(lambda: all(n.ledger.reg.step >= lab.observer.reg.step - 1 for n in lab.net.nodes.values()))
    archive = lab.audit()
    assert archive.reg.s["service_pool"]["counters"]["admitted"] == 1


def test_service_record_is_bound_and_cannot_be_borrowed(tmp_path):
    lab = Lab(tmp_path)
    lab.until(lambda: lab.observer.reg.step >= 2)
    keys = lab.join("a")
    svc = lab.register("a", keys)
    lab.until(lambda: lab.observer.reg.s["ops"].get(svc, {}).get("status") == "full-reward")
    s = lab.observer.reg.s
    # someone else references the same service account without its key
    other = {k: pq.new_seed() for k in ("guardian", "gpayout", "p2p", "service")}
    seeds = {"guardian": other["guardian"], "payout": other["gpayout"], "p2p": other["p2p"]}
    body = {"credential": None, "region": "r0", "keys": {k: pq.public_key(v) for k, v in seeds.items()},
            "endpoint": None, "label": "thief", "registry_head": s["head"], "epoch": s["ocgp"]["election"],
            "expires": s["rounds"] + 30, "service": svc, "disclosure": None}
    m = OM.application(lab.observer.chain, body)
    sigs = {k: pq.sign(v, m) for k, v in seeds.items()}
    sigs["service"] = pq.sign(other["service"], m)
    with pytest.raises(Exception, match="proof of possession of service"):
        lab.observer.submit_change({"kind": "apply", "application": body, "sigs": sigs})
    del sigs["service"]
    with pytest.raises(Exception, match="proof of possession"):
        lab.observer.submit_change({"kind": "apply", "application": body, "sigs": sigs})


def test_objective_profile_admits_by_record_without_endorsement(tmp_path):
    lab = Lab(tmp_path, profile="v24-objective")
    lab.until(lambda: lab.observer.reg.step >= 2)
    keys = lab.join("b")
    svc = lab.register("b", keys)
    acct = lambda: lab.observer.reg.s["ops"].get(svc, {})
    lab.until(lambda: acct().get("service", 0) >= 3, 500)
    app, cid = lab.apply("b", keys)
    # no endorsement is sent: the FIFO head with a qualifying record is admitted automatically
    lab.until(lambda: cid in lab.observer.reg.s["ocgp"]["members"], 120)
    d = [x for x in lab.observer.reg.s["ocgp"]["decisions"] if x.get("cred") == cid and x["outcome"] == "admitted"]
    assert d and d[0]["endorsers"] == [] and d[0]["reasons"] == {"objective": 1}
    lab.audit()
