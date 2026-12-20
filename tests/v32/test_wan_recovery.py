"""WAN-003: local resource policy, never a relaxation of proof validation."""
from types import SimpleNamespace as NS
from unittest.mock import Mock

from omunta.ledger import Ledger
from omunta.node.logic import NodeLogic
from omunta.node import custody


def ledger():
    led = Ledger.__new__(Ledger)
    led._freeze_budget = None
    led.reg = NS(ocgp=True, s={"version": 0, "ocgp": {"plan": {"hash": "plan"}, "freeze": None}})
    led.spent = {i: {"qc": {"version": 0, "data": "a" * 140000}} for i in range(16)}
    return led


def test_proposal_guard_is_version_scoped():
    led = ledger()
    assert led.ocgp_change() is None
    assert "deferred" in led.ocgp_transport_blocker
    led.reg.s["version"] = 1
    assert led.ocgp_change() == {"kind": "freeze", "plan": "plan"}
    led.spent.update({i: {"qc": {"version": 1, "data": "a" * 140000}} for i in range(16, 32)})
    assert led.ocgp_change() is None


def test_certified_freeze_still_durable_without_repeated_journal_reads():
    led = ledger()
    led.reg.s["ocgp"]["freeze"] = dict(step=10, version=0, sealed=False)
    led.config = lambda: NS(seat_of_key={"pub": "seat"}, eligible={"seat"})
    signer = Mock(public="pub")
    signer.coin_frozen.side_effect = [-1, 0]
    obj = NS(ledger=led, signer=signer, sent_freeze=set())
    for _ in range(2):
        assert NodeLogic._freeze_duty(obj) == []
    signer.freeze_coins.assert_called_once_with(0)
    signer.sign_ocgp.assert_not_called()
    assert not obj.sent_freeze


def test_changed_assignment_drops_previous_receipt(monkeypatch):
    led = NS(reg=NS(step=3), halted=False, params=NS(custody=True, profile="v32-adaptive-q7"),
             full_receipts={}, records=[{"body": {}}])
    w = custody.Worker(led)
    w.op, w.seed = "op", b"fixture"
    task = dict(id="old", digest="digest", index=0)
    w.assignment = lambda now: dict(slot=1, tasks={"op": task})
    monkeypatch.setattr(custody.C, "split", lambda *args: [b"data"])
    monkeypatch.setattr(custody.C, "message", lambda *args: b"msg")
    monkeypatch.setattr(custody.pq, "sign", lambda *args: "sig")
    assert w.send(10)
    w.journal[1].update(acks=20, receipt=True)
    task["id"] = "new"
    assert w.send(10.01)
    assert w.journal[1] == dict(task="new", acks=0, sent=1, receipt=False)


def test_rejected_report_backoff_expires(monkeypatch):
    from omunta.node import logic
    from omunta.core.codec import Reject

    led = ledger()
    led.spent.clear()
    led.reg.s["ocgp"]["freeze"] = dict(step=10, version=0, sealed=False, plan="plan")
    led.config = lambda: NS(seat_of_key={"pub": "seat"}, eligible={"seat"}, version=0, digest="config")
    signer = Mock(public="pub")
    signer.freeze_coins.return_value = []
    signer.sign_ocgp.side_effect = Reject("test rejection")
    obj = NS(ledger=led, signer=signer, sent_freeze=set(), chain="chain", freeze_retry=(None, 0))
    clock = Mock()
    monkeypatch.setattr(logic, "time", clock)
    for t, count in [(0, 1), (1, 1), (29, 1), (30, 2)]:
        clock.monotonic.return_value = t
        assert NodeLogic._freeze_duty(obj) == []
        assert signer.freeze_coins.call_count == count
        assert not obj.sent_freeze
