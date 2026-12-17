"""v0.28 Q7 with the *existing* checkpoint path (snapshot.verify/restore and
ocgp.checkpoint.verify_checkpoint). The distributed recovery of dev-quorum is
not part of dev-q7; see docs/v028/RECOVERY-INTEGRATION.md.

Checked: a Q7 snapshot is validated with its own (historical) configuration
and rule; 2+2+2 missing attestations suffice, 2+2+2+2 do not; a stripped or
swapped rule is refused; a correctly signed but older snapshot can never
replace a newer final state (import only into an empty ledger).
"""
import json

import pytest

from q7_lab import SignedLab, down_seats
from omunta import snapshot
from omunta.core.certs import ConfigView
from omunta.core.codec import H, Reject
from omunta.core.quorum import Geometry
from omunta.ledger import Ledger
from omunta.ocgp.checkpoint import verify_checkpoint


def changed_lab(tmp_path):
    """Q7 network after one guardian change under 2+2+2 failures."""
    lab = SignedLab("v28-q7", str(tmp_path / "db"))
    w = lab.w
    lab.prepare()
    old = w.reg.config()
    down = down_seats("2220000")
    live = sorted(old.eligible - down)
    lab.enact(w.base(None, w.round_body()), live)
    plan = w.reg.s["ocgp"]["plan"]["hash"]
    lab.enact(w.base(dict(kind="freeze", plan=plan)), live)
    lab.enact(w.base(dict(kind="seal", plan=plan, reports=[w.freeze_report(s, []) for s in live], proofs=[])), live)
    hb = w.base(dict(kind="handover", plan=plan))
    new = w.reg.successor(hb)
    signers = sorted(s for s in new.eligible if s in live or new.key_of[s] != old.key_of[s])
    lab.enact(hb, live, w.ready(hb, signers))
    lab.enact(w.base(None, w.round_body()), signers)
    return lab, signers


def attested(lab, seats):
    snap = snapshot.export(lab.led)
    seeds = lab.w.seat_seeds(lab.w.reg.config())
    snap["attestations"] = sorted(snapshot.attest(snap, s, seeds[s]) for s in seats)
    return snap


def test_q7_snapshot_uses_its_own_configuration(tmp_path):
    lab, signers = changed_lab(tmp_path)
    try:
        w = lab.w
        cur = w.reg.config()
        assert cur.version == 1 and cur.geometry.rule == "q7"
        g0 = w.reg.config(0)
        snap = attested(lab, signers)                       # 2+2+2 old seats still missing: 22 attest
        parsed = snapshot.verify(snap, w.chain, g0, trusted={cur.digest})
        assert parsed["configs"][1] == cur
        # without trusting the newer configuration the snapshot is refused (no freshness from old keys)
        with pytest.raises(Reject, match="not locally trusted"):
            snapshot.verify(snap, w.chain, g0)
        # 2+2+2+2: not a q7 quorum of attestations
        assert len(signers) == 28                            # the six failed seats were replaced
        few = attested(lab, [s for s in signers if s not in down_seats("2222000")])
        with pytest.raises(Reject, match="attestations do not satisfy"):
            snapshot.verify(few, w.chain, g0, trusted={cur.digest})
        # rule stripped from the carried configurations: different digests / not genesis
        stripped = json.loads(json.dumps(snap))
        for c in stripped["registry"]["configs"]:
            c.pop("quorum")
        with pytest.raises(Reject):
            snapshot.verify(stripped, w.chain, g0, trusted={cur.digest})
        # a dual twin of the genesis configuration is not the genesis configuration
        twin = ConfigView(0, Geometry(g0.geometry.regions), g0.keys, g0.eligible)
        with pytest.raises(Reject, match="first configuration differs"):
            snapshot.verify(snap, w.chain, twin, trusted={cur.digest})
        # import into a fresh ledger, then re-verify supply and configuration
        fresh = Ledger(w.genesis, snapshot=snap, trusted_configs={cur.digest})
        try:
            assert fresh.reg.head == w.reg.head and fresh.config().digest == cur.digest
            assert fresh.supply()["conserved"] and fresh.config().geometry.rule == "q7"
        finally:
            fresh.close()
    finally:
        lab.led.close()


def test_older_signed_snapshot_never_replaces_newer_finality(tmp_path):
    lab, signers = changed_lab(tmp_path)
    try:
        w = lab.w
        cur = w.reg.config()
        old_snap = attested(lab, signers)
        step_old = old_snap["step"]
        for _ in range(2):
            lab.enact(w.base(None, w.round_body()), signers)
        assert lab.led.reg.step > step_old
        # restore refuses any non-empty ledger: the newer final state stays
        parsed = snapshot.verify(old_snap, w.chain, w.reg.config(0), trusted={cur.digest})
        with pytest.raises(Reject, match="empty ledger"):
            snapshot.restore(lab.led, old_snap, parsed)
        assert lab.led.reg.step > step_old
        # a node restored from the old snapshot accepts the newer certified records
        fresh = Ledger(w.genesis, snapshot=old_snap, trusted_configs={cur.digest})
        try:
            for rec in list(lab.led.records)[step_old:]:
                fresh._apply_registry(rec)
            assert fresh.reg.head == lab.led.reg.head
            # and it can never step back: re-delivering the older anchor record changes nothing
            head, step = fresh.reg.head, fresh.reg.step
            try:
                fresh._apply_registry(lab.led.records[step_old - 1])
            except Reject:
                pass
            assert (fresh.reg.head, fresh.reg.step) == (head, step)
        finally:
            fresh.close()
    finally:
        lab.led.close()


def test_offline_checkpoint_verifier_on_q7(tmp_path):
    lab, signers = changed_lab(tmp_path)
    try:
        w = lab.w
        snap = attested(lab, signers)
        pin = H(snap)
        slot = w.reg.s["last_slot"]
        now = w.genesis["start_unix"] + slot * w.params.round_seconds + 5
        res = verify_checkpoint(w.genesis, snap, pin=pin, now=now)
        assert res["conserved"] and res["configuration"] == w.reg.config().digest
        with pytest.raises(Reject, match="stale"):
            verify_checkpoint(w.genesis, snap, pin=pin,
                              now=now + 1 + w.params.checkpoint_max_age * w.params.round_seconds)
        with pytest.raises(Reject, match="pin"):
            verify_checkpoint(w.genesis, snap, pin="00" * 32, now=now)
    finally:
        lab.led.close()
