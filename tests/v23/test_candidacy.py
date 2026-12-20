"""WAN-003: actual registry checks, separate local test keys and accelerated genesis."""
from types import SimpleNamespace as NS

import pytest

from ocgp_world import World
from omunta import keys as K
from omunta.cli import service_registration
from omunta.core import genesis, pq
from omunta.core.codec import Reject
from omunta.node import candidacy as C
from omunta.node.daemon import Daemon, load_config


def fixture(root):
    w = World((4,) * 7, profile="v32-adaptive-q7", service_admit_interval=1,
              qualification_min_rounds=3, qualification_min_tasks=1)
    seeds = {k: K.ensure_key(root / "keys" / (k + ".key"), k) for k in ("service", "payout", "p2p")}
    op = pq.key_id(pq.public_key(seeds["service"]))
    C.prepare(root, w.chain, op, "r0")
    c = C.load(root, w.chain, seeds["service"], seeds["p2p"])
    return w, seeds, op, c


def test_reboot(tmp_path):
    w, seeds, op, c = fixture(tmp_path)
    with pytest.raises(FileExistsError):
        C.prepare(tmp_path, w.chain, op, "r0")
    with pytest.raises(Reject):
        C.load(tmp_path, "0"*64, seeds["service"], seeds["p2p"])
    with pytest.raises(Reject):
        C.load(tmp_path, w.chain, seeds["service"], pq.new_seed())
    with (tmp_path / "genesis.json").open("wb") as stream:
        genesis.write_file(w.genesis, stream)
    cfg = load_config(None)
    cfg["node"].update(data_dir=str(tmp_path), genesis="genesis.json", fingerprint=w.chain)
    for state in ("created", "resume"):
        d = Daemon(cfg)
        assert d.signer_init == state and d.node.worker.op == op
        assert d.candidate.cid == c.cid and d.p2p_seed == seeds["p2p"]
        assert d.payout.seed == seeds["payout"] and d.node.role() == "full-node"
        if state == "resume":
            assert d.node.signer.locked and d.gate
        d.node.signer.close()
        d.node.ledger.db.close()


def test_enrolment(tmp_path):
    w, seeds, op, c = fixture(tmp_path)
    s = w.reg.s
    ch = service_registration({k: seeds[k] for k in ("service", "payout")}, w.chain, s["step"], s["head"], 50, "test")
    w.step(ch["change"], with_round=False)
    w.rounds(1)
    changes, messages = [], []
    led = NS(reg=w.reg, halted=False, sealed_pending={}, slot=lambda _: w.reg.s["last_slot"],
             submit_change=changes.append)
    d = NS(node=NS(role=lambda: "full-node", worker=NS(op=op), signer=NS(locked=None, paused=False), ledger=led),
           p2p=NS(conns={1: True}), operator=NS(settings=dict(opt_in=False, participate=True)),
           route=messages.extend, payout=NS(ledger=led, config=dict(auto_claim=False)))
    c.tick(d, 1)
    assert c.phase == "disabled"
    d.operator.settings["opt_in"] = True
    led.halted = True
    c.tick(d, 7)
    assert not changes
    led.halted = False
    c.tick(d, 13)
    c.tick(d, 50)
    assert len(changes) == len(messages) == 1
    w.step(changes[0], with_round=False)
    c.tick(d, 90)
    assert c.phase == "awaiting-quorum" and len(changes) == 1
    h = next(iter(w.reg.s["ocgp"]["apps"]))
    with pytest.raises(Reject):
        w.step(dict(kind="admit", app=h, endorsements=[]), with_round=False)
    w.step(dict(kind="admit", app=h, endorsements=w.endorse(h, c.cid)), with_round=False)
    c.tick(d, 100)
    assert c.view(w.reg)["age"] == 0 and c.view(w.reg)["required"] == 3
    assert w.reg.s["ocgp"]["members"][c.cid]["service_op"] == op
    assert not w.reg.ocgp.qualified(w.reg.s, c.cid)
    assert c.phase == "member" and d.node.worker.op != c.cid


def test_launch_age_dormant_and_bound_to_cutoff(monkeypatch):
    from omunta.ocgp import launch_age as a
    p = NS(profile="v32-adaptive-q7", qualification_min_rounds=51840, snapshot_lead=4, election_interval=20)
    assert a.ACTIVATION_CUTOFF is None
    assert a.member_rounds(a.LAUNCH, p, 90000) == 51840
    monkeypatch.setattr(a, "ACTIVATION_CUTOFF", 315)
    assert a.member_rounds(a.LAUNCH, p, 316) == 51840
    monkeypatch.setattr(a, "ACTIVATION_CUTOFF", 316)
    assert a.member_rounds(a.LAUNCH, p, 315) == 51840
    assert a.member_rounds(a.LAUNCH, p, 316) == 288
    assert a.member_rounds("0"*64, p, 316) == 51840
    p.profile = "v24-open"
    assert a.member_rounds(a.LAUNCH, p, 316) == 51840


def test_launch_cohort(monkeypatch):
    from omunta.ocgp import launch_age as a
    w = World((4,) * 7, profile="v32-adaptive-q7", qualification_min_rounds=51840)
    monkeypatch.setattr(a, "LAUNCH", w.chain)
    monkeypatch.setattr(a, "ACTIVATION_CUTOFF", 316)
    s = w.reg.s
    for i in [0, 155, 159, 160]:
        s["ocgp"]["members"][str(i)] = dict(admitted=i)
    s["rounds"] = 315
    assert w.reg.ocgp.cohort_of_fn(s)("160") == 0
    s["rounds"] = 316
    cohort = w.reg.ocgp.cohort_of_fn(s)
    assert cohort("0") != cohort("155") == cohort("159") != cohort("160")


def test_launch_election_after_288_rounds(tmp_path, monkeypatch):
    """Accelerated private genesis. Keep the 100 delivery and 95 percent gates."""
    from omunta.ocgp import launch_age
    from omunta.core import custody, rewards
    from omunta.core.codec import H

    w = World((4,) * 7, full=0, profile="v32-adaptive-q7", service_admit_interval=1,
              qualification_min_rounds=51840, qualification_min_tasks=100)
    monkeypatch.setattr(launch_age, "LAUNCH", w.chain)
    monkeypatch.setattr(launch_age, "ACTIVATION_CUTOFF", 36)
    seeds = {k: K.ensure_key(tmp_path / "keys" / (k + ".key"), k) for k in ("service", "payout")}
    transport = K.ensure_key(tmp_path / "keys" / "p2p.key", "p2p")
    op = pq.key_id(pq.public_key(seeds["service"]))
    C.prepare(tmp_path, w.chain, op, "r0")
    c = C.load(tmp_path, w.chain, seeds["service"], transport)
    w.seed[c.cid] = c.seeds["guardian"]
    s = w.reg.s
    w.step(service_registration(seeds, w.chain, s["step"], s["head"], 50, "test")["change"], with_round=False)
    w.rounds(1)
    w.step(c.application(w.reg), with_round=False)
    h = next(iter(w.reg.s["ocgp"]["apps"]))
    w.step(dict(kind="admit", app=h, endorsements=w.endorse(h, c.cid)), with_round=False)
    admitted = w.reg.s["rounds"]
    while w.reg.s["rounds"] < 300:
        rnd = w.round_body()
        a = w.reg.full_assignment(w.reg.s, rnd["slot"])
        content = a["tasks"][op]["digest"]
        msg = custody.message(a, op, content)
        ack = [rewards.DOMAIN, "received", H(msg)]
        rnd["full_service"] = [dict(op=op, content=content, signature=pq.sign(seeds["service"], msg),
                                    acknowledgments=[[k, pq.sign(v, ack)] for k, v in sorted(w.seat_seeds().items())])]
        w.apply(w.base(rnd=rnd))
        age = w.reg.s["rounds"] - admitted
        if age in (287, 288):
            assert w.reg.ocgp.qualified(w.reg.s, c.cid) == (age == 288)
        if w.reg.s["ocgp"]["plan"]:
            if w.reg.s["rounds"] < 300:
                assert not any(row[2] == c.cid for row in w.reg.s["ocgp"]["plan"]["changes"])
            w.execute_plan()
    assert w.reg.s["ops"][c.cid]["status"] == "active"
    assert w.reg.s["ops"][op]["status"] == "full-reward"


def test_local_prepare_does_not_replace_operator(tmp_path):
    w = World((4,) * 7, full=0, profile="v32-adaptive-q7", service_admit_interval=1)
    seeds = {k: K.ensure_key(tmp_path / "keys" / (k + ".key"), k) for k in ("service", "payout")}
    with (tmp_path / "genesis.json").open("wb") as stream:
        genesis.write_file(w.genesis, stream)
    cfg = load_config(None)
    cfg["node"].update(data_dir=str(tmp_path), genesis="genesis.json", fingerprint=w.chain)
    d = Daemon(cfg)
    op = d.node.worker.op
    assert not d.candidate and not d.operator.settings["opt_in"]
    s = w.reg.s
    w.step(service_registration(seeds, w.chain, s["step"], s["head"], 50, "test")["change"], with_round=False)
    w.rounds(1)
    d.node.ledger.reg = w.reg
    data = dict(chain=w.chain, service=op, region="r2")
    with pytest.raises(Reject):
        d.operator.prepare_candidate(dict(data, service="0"*64))
    assert not (tmp_path / "candidacy").exists()
    res = d.operator.prepare_candidate(data)
    assert res["restart_required"] and d.operator.settings["opt_in"]
    assert d.node.worker.op == op and not d.node.signer and d.payout.seed == seeds["payout"]
    with pytest.raises(Reject):
        d.operator.prepare_candidate(data)
    d.node.ledger.db.close()
    d = Daemon(cfg)
    assert d.candidate.cid == res["credential"] and d.operator.settings["opt_in"]
    assert d.candidate.intent["region"] == "r2"
    d.node.signer.close()
    d.node.ledger.db.close()


def test_guardian_claim_requires_signed_service_destination(tmp_path):
    import sqlite3
    from threading import RLock
    from omunta.wallet import address
    from omunta.node.payout import Scheduler, sign_policy

    w, seeds, op, candidate = fixture(tmp_path)
    dest = address.encode("a"*64)
    config = dict(auto_claim=True, minimum_payout="0.00000001", payout_interval_hours=1,
                  claim_on_maturity=False, payout_address=dest)
    accounts = {
        op: dict(payout=pq.public_key(seeds["payout"])),
        candidate.cid: dict(payout=pq.public_key(candidate.seeds["payout"]), claim_nonce=0,
                            available=123, maturities={})
    }
    db = sqlite3.connect(":memory:")
    ledger = NS(reg=NS(s=dict(ops=accounts, rounds=10), step=10), chain=w.chain, mu=RLock(),
                halted=False, params=w.params, db=db)
    service = Scheduler(ledger, config, seeds["payout"])
    sent = []
    d = NS(payout=service, node=NS(handle=lambda msg, now: msg), route=sent.append)
    candidate.rewards(d, 1)
    assert not sent
    service.install(sign_policy(w.chain, op, dest, 1, seeds["payout"]))
    service.target = address.encode("b"*64)
    candidate.rewards(d, 2)
    assert not sent
    service.target = dest
    candidate.rewards(d, 3)
    candidate.rewards(d, 4)
    assert len(sent) == 1
    assert sent[0]["claim"]["op"] == candidate.cid
    assert sent[0]["claim"]["outputs"] == [dict(owner="a"*64, amount=123)]
    assert service.operator() == op and candidate.pay.interval == 3600
    db.close()


def test_interrupted_setup_keeps_service_identity(tmp_path, monkeypatch):
    op = pq.key_id(pq.public_key(K.ensure_key(tmp_path / "keys/service.key", "service")))
    transport = K.ensure_key(tmp_path / "keys/p2p.key", "p2p")

    def fail(*args):
        raise OSError("test interrupted write")

    monkeypatch.setattr(K, "write_key", fail)
    with pytest.raises(OSError):
        C.prepare(tmp_path, "1"*64, op, "r0")
    assert not (tmp_path / "candidacy").exists()
    assert K.read_key(tmp_path / "keys/p2p.key", "p2p") == transport
