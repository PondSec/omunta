"""v0.28 Q7: guardian change with an open two-input payment, real signature
checks and a persistent ledger (SQLite), for both profiles.

Each successful case reopens the database after freeze, seal, handover and
payment completion, replays the whole history into an independent auditor
and checks seven rejections (Labor 6.2) plus extra negative cases. This is a
controlled test (scripted signers, planned replacement candidates); it shows
certificate validity and state handling, NOT consensus progress over a
network (see test_q7_network.py for that).
"""
import pytest

from q7_lab import SignedLab, down_seats, rejects
from omunta.audit.cooperative import CooperativeAccounts
from omunta.core import coins, pq
from omunta.core.certs import ready_message
from omunta.core.registry import step_value
from omunta.core.registry import REGISTRY
from omunta.ledger import Ledger
from omunta.ocgp.transition import CAPACITY, capacity_diagnosis, transition_wait

CASES = [
    # profile, failed seats per region, expected progress, replaced failed seats
    ("v28-q7", "2220000", True, 6),
    ("v28-q7", "2221000", True, 6),
    ("v28-q7", "4400000", True, 4),
    ("v28-q7", "4410000", True, 5),
    ("v28-q7", "3320000", False, None),
    ("v28-q7", "2222000", False, None),
    ("v26-decentralized", "2220000", False, None),
    ("v26-decentralized", "4400000", True, 4),
]


@pytest.mark.parametrize("profile,pattern,progress,replaced", CASES)
def test_guardian_change_with_open_payment(tmp_path, profile, pattern, progress, replaced):
    lab = SignedLab(profile, str(tmp_path / "db"))
    w = lab.w
    try:
        inputs = lab.prepare()
        payment = lab.payment(inputs)
        tid = coins.tx_id(payment)
        old = w.reg.config()
        assert old.geometry.rule == ("q7" if profile == "v28-q7" else "dual")
        down = down_seats(pattern)
        live = sorted(old.eligible - down)
        # first input final, second only precommitted before the failure
        q1 = lab.coin_qc(inputs[0], "commit", old, old.eligible, tid)
        q2 = lab.coin_qc(inputs[1], "precommit", old, old.eligible, tid)
        lab.led._apply_coin(dict(coin=inputs[0]["id"], tx=payment, qc=q1))
        assert tid not in lab.led.completed
        cap = capacity_diagnosis(old, live)
        b = w.base(None, w.round_body())
        if not progress:
            # the remaining seats cannot certify anything: safe wait, no change of rule or membership
            assert not cap["capacity"] and cap["kind"] == CAPACITY and cap["missing"]
            msg = rejects(lambda: lab.enact(b, live))
            assert "quorum rule" in msg
            lab.reopen()
            assert w.reg.s["rounds"] == 19 and w.reg.config().version == 0 and tid not in lab.led.completed
            assert transition_wait(w.reg, reachable=live)["capacity_old"]["kind"] == CAPACITY
            return
        assert cap["capacity"]
        lab.enact(b, live)
        plan = w.reg.s["ocgp"]["plan"]["hash"]
        assert transition_wait(w.reg)["phase"] == "await-freeze"
        lab.enact(w.base(dict(kind="freeze", plan=plan)), live)
        lab.reopen()                                                    # restart after freeze
        assert w.reg.s["ocgp"]["freeze"] is not None
        blocked = [rejects(lambda: lab.led.validate(inputs[1]["id"], 0, payment, None, 1500))]  # fresh proposal during freeze
        claims = sorted([[q[k] for k in ("obj", "step", "parent", "version", "view", "phase", "value")] for q in (q1, q2)])
        proofs = [dict(qc=q, body=payment) for q in (q1, q2)]
        reports = [w.freeze_report(s, claims) for s in live]
        wait = transition_wait(w.reg, freeze_reports=[r[0] for r in reports[:18]])
        assert wait["phase"] == "await-seal" and not wait["reports"]["satisfied"]
        seal = dict(kind="seal", plan=plan, reports=reports, proofs=proofs)
        checks = [
            rejects(lambda: w.reg.preview(w.base(dict(seal, proofs=proofs[:1])))),     # incomplete evidence
            rejects(lambda: w.reg.preview(w.base(dict(seal, reports=reports[:18])))),  # only 18 reports
            rejects(lambda: w.reg.preview(w.base(dict(seal, reports=reports + reports[:1])))),  # duplicate reporter
        ]
        lab.enact(w.base(seal), live)
        lab.reopen()                                                    # restart after seal
        cid = inputs[1]["id"]
        assert w.reg.s["ocgp"]["carry"][cid]["value"] == tid
        hb = w.base(dict(kind="handover", plan=plan))
        new = w.reg.successor(hb)
        assert new.version == 1 and new.geometry == old.geometry       # same seats, same rule
        ready_seats = sorted(s for s in new.eligible if s in live or new.key_of[s] != old.key_of[s])
        ready = w.ready(hb, ready_seats)
        wait = transition_wait(w.reg, ready_signers=ready_seats[:18])
        assert wait["phase"] == "await-ready" and not wait["ready"]["satisfied"]
        assert transition_wait(w.reg, ready_signers=ready_seats)["ready"]["satisfied"]
        checks += [
            rejects(lambda: w.reg.preview(hb, ready[:18])),                                     # only 18 READY
            rejects(lambda: w.reg.preview(w.base(dict(kind="handover", plan="ff" * 32)), ready)),  # wrong plan
            rejects(lambda: w.reg.preview(hb, None)),                                           # no READY at all
            rejects(lambda: w.reg.preview(hb, ready + ready[:1])),                              # duplicate READY
        ]
        # READY signed for the old configuration (wrong config) is refused
        m_old = ready_message(w.chain, hb["step"], hb["parent"], step_value(hb), old)
        seeds_old = w.seat_seeds(old)
        old_ready = [[s, pq.sign(seeds_old[s], m_old)] for s in live]
        checks.append(rejects(lambda: lab.led._apply_registry(dict(body=hb, ready=old_ready, qc=lab.certificate(hb, live)))))
        lab.enact(hb, live, ready)
        lab.reopen()                                                    # restart after handover
        assert w.reg.s["version"] == 1 and w.reg.s["ocgp"]["carry"][cid]["value"] == tid
        removed = len({old.key_of[s] for s in down} - set(new.key_of.values()))
        assert removed == replaced
        # stale registry message for the already decided step, competing spend
        blocked.append(rejects(lambda: lab.led.validate(REGISTRY, hb["step"], hb, ready, 1500)))
        other = lab.payment([inputs[1]], amount=99, nonce="03")
        assert coins.check_tx(other, w.chain) != tid
        blocked.append(rejects(lambda: lab.led.validate(cid, 0, other, None, 1500)))
        assert lab.led.validate(cid, 0, payment, None, 1500) == tid    # carried value still allowed
        # late re-delivery of the first commit, double delivery of the second
        lab.led._apply_coin(dict(coin=inputs[0]["id"], tx=payment, qc=q1))
        assert tid not in lab.led.completed
        # a conflicting commit with only 18 new-configuration signers is refused
        other_tid = coins.tx_id(other)
        wrong = lab.coin_qc(inputs[1], "commit", new, ready_seats[:18], other_tid)
        checks.append(rejects(lambda: lab.led._apply_coin(dict(coin=cid, tx=other, qc=wrong))))
        q3 = lab.coin_qc(inputs[1], "commit", new, ready_seats, tid)
        lab.led._apply_coin(dict(coin=cid, tx=payment, qc=q3))
        lab.led._apply_coin(dict(coin=cid, tx=payment, qc=q3))
        lab.reopen()                                                    # restart after payment completion
        led = lab.led
        assert tid in led.completed and len(led.completed) == 1 and len(led.spent) == 2
        assert led.completed[tid] == 1                                  # fee of exactly one atom
        out = [c for c in led.coins.values() if c["owner"] == lab.owner and c["id"] not in led.spent]
        assert sum(c["amount"] for c in out) == 199
        assert led.supply()["conserved"]
        # independent replay of every record (auditor + fresh ledger)
        audit = CooperativeAccounts(w.genesis)
        archive = Ledger(w.genesis)
        try:
            for rec in led.records:
                effects = archive._apply_registry(rec)
                audit.apply(rec["body"], effects)
                audit.compare(archive.reg.s)
            assert archive.reg.state_root() == led.reg.state_root()
        finally:
            archive.close()
        # the replaced former guardians have no current vote
        for seat in down:
            if new.key_of[seat] != old.key_of[seat]:
                op = old.key_of[seat]
                assert op not in new.key_of.values()
        assert len(checks) == 9 and all(checks) and len(blocked) == 3 and lab.restarts == 4
    finally:
        lab.led.close()


def test_returning_former_guardian_has_no_vote(tmp_path):
    lab = SignedLab("v28-q7", str(tmp_path / "db"))
    w = lab.w
    try:
        lab.prepare()
        old = w.reg.config()
        down = down_seats("2220000")
        live = sorted(old.eligible - down)
        lab.enact(w.base(None, w.round_body()), live)
        plan = w.reg.s["ocgp"]["plan"]["hash"]
        lab.enact(w.base(dict(kind="freeze", plan=plan)), live)
        reports = [w.freeze_report(s, []) for s in live]
        lab.enact(w.base(dict(kind="seal", plan=plan, reports=reports, proofs=[])), live)
        hb = w.base(dict(kind="handover", plan=plan))
        new = w.reg.successor(hb)
        ready_seats = sorted(s for s in new.eligible if s in live or new.key_of[s] != old.key_of[s])
        lab.enact(hb, live, w.ready(hb, ready_seats))
        assert w.reg.config().version == 1
        # the old r0-g0 key signs a certificate for seat r0-g0 in the new configuration
        b = w.base(None, w.round_body())
        seeds_old = w.seat_seeds(old)
        forged = lab.certificate(b, sorted(w.reg.config().eligible), key_override={"r0-g0": seeds_old["r0-g0"]})
        msg = rejects(lambda: lab.led._apply_registry(dict(body=b, ready=None, qc=forged)))
        assert "invalid signature" in msg
        # the former guardians alone (old config, old keys) cannot sign anything for version 1
        cert_old = lab.certificate(b, sorted(old.eligible), cfg=old)
        assert "configuration" in rejects(lambda: lab.led._apply_registry(dict(body=b, ready=None, qc=cert_old)))
    finally:
        lab.led.close()


def test_second_regular_change_after_q7_change(tmp_path):
    """Two consecutive transitions: a Q7 change under 2+2+2 failures, then a
    regular change at the next election; rule and geometry stay those of
    genesis, the failed seats stay failed throughout."""
    lab = SignedLab("v28-q7", str(tmp_path / "db"))
    w = lab.w
    try:
        lab.prepare(rounds=19)
        genesis_cfg = w.reg.config()
        down = down_seats("2220000")

        def signers(cfg):
            return sorted(s for s in cfg.eligible if s not in down or cfg.key_of[s] != genesis_cfg.key_of[s])

        lab.enact(w.base(None, w.round_body()), signers(w.reg.config()))
        for n in (1, 2):
            o = w.reg.s["ocgp"]
            assert o["plan"] is not None and o["plan"]["changes"], o["halt"]
            plan = o["plan"]["hash"]
            cur = w.reg.config()
            lab.enact(w.base(dict(kind="freeze", plan=plan)), signers(cur))
            reports = [w.freeze_report(s, []) for s in signers(cur)]
            lab.enact(w.base(dict(kind="seal", plan=plan, reports=reports, proofs=[])), signers(cur))
            hb = w.base(dict(kind="handover", plan=plan))
            new = w.reg.successor(hb)
            lab.enact(hb, signers(cur), w.ready(hb, signers(new)))
            lab.reopen()
            assert w.reg.config().version == n and w.reg.config().geometry == genesis_cfg.geometry
            if n == 1:
                for region in ("r3", "r4"):          # two further candidates for the next election
                    a = w.new_applicant(region)
                    ch, h = w.application(a)
                    lab.enact(w.base(ch), signers(w.reg.config()))
                    cfg = w.reg.config()
                    lab.enact(w.base(dict(kind="admit", app=h,
                                          endorsements=w.endorse(h, a["cid"], seats=signers(cfg)))), signers(cfg))
                while w.reg.s["rounds"] < 40:
                    lab.enact(w.base(None, w.round_body()), signers(w.reg.config()))
        assert w.reg.s["ocgp"]["counters"]["handovers"] == 2
        assert lab.led.supply()["conserved"]
    finally:
        lab.led.close()


@pytest.mark.parametrize("profile", ["v28-q7", "v32-aq7-live"])
def test_conflicting_old_commit_beyond_fault_bound_halts_visibly(tmp_path, profile):
    """Outside the fault assumption: 22 old seats sign a commit for a value
    that contradicts their own sealed precommit. The base ledger (v0.26
    behaviour, unchanged) accepts a well-formed historical commit; the later
    commit of the carried value then triggers a visible SafetyHalt. Never two
    final spends of one input. Documented in docs/v028/ABSCHLUSSBERICHT.md."""
    from omunta.ledger import SafetyHalt
    lab = SignedLab(profile, str(tmp_path / "db"))
    w = lab.w
    try:
        inputs = lab.prepare()
        payment = lab.payment(inputs)
        tid = coins.tx_id(payment)
        old = w.reg.config()
        live = sorted(old.eligible - down_seats("2220000"))
        q2 = lab.coin_qc(inputs[1], "precommit", old, old.eligible, tid)
        lab.enact(w.base(None, w.round_body()), live)
        plan = w.reg.s["ocgp"]["plan"]["hash"]
        lab.enact(w.base(dict(kind="freeze", plan=plan)), live)
        claim = [[q2[k] for k in ("obj", "step", "parent", "version", "view", "phase", "value")]]
        reports = [w.freeze_report(s, claim) for s in live]
        lab.enact(w.base(dict(kind="seal", plan=plan, reports=reports, proofs=[dict(qc=q2, body=payment)])), live)
        hb = w.base(dict(kind="handover", plan=plan))
        new = w.reg.successor(hb)
        rs = sorted(s for s in new.eligible if s in live or new.key_of[s] != old.key_of[s])
        lab.enact(hb, live, w.ready(hb, rs))
        other = lab.payment([inputs[1]], amount=99, nonce="03")
        forged = lab.coin_qc(inputs[1], "commit", old, live, coins.tx_id(other))
        if profile == "v32-aq7-live":
            cid = inputs[1]["id"]
            with pytest.raises(SafetyHalt):
                lab.led._apply_coin(dict(coin=cid, tx=other, qc=forged))
            assert cid not in lab.led.spent and coins.tx_id(other) not in lab.led.completed
            lab.led.close()
            lab.led = Ledger(w.genesis, lab.path)
            assert cid in lab.led.halted and cid not in lab.led.spent
            with pytest.raises(SafetyHalt):
                lab.led._apply_coin(dict(coin=cid, tx=payment, qc=lab.coin_qc(inputs[1], "commit", new, rs, tid)))
            return
        lab.led._apply_coin(dict(coin=inputs[1]["id"], tx=other, qc=forged))
        q3 = lab.coin_qc(inputs[1], "commit", new, rs, tid)
        with pytest.raises(SafetyHalt):
            lab.led._apply_coin(dict(coin=inputs[1]["id"], tx=payment, qc=q3))
        assert lab.led.halted and tid not in lab.led.completed
        assert sum(1 for t in lab.led.completed if t in (tid, coins.tx_id(other))) == 1
    finally:
        lab.led.close()
