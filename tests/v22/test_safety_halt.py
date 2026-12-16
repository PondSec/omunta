"""G10: two valid conflicting finality certificates -> persistent safety halt, also after restart."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "v20"))
from test_stabilization import Chain  # noqa: E402

from omunta.core.registry import REGISTRY, step_value  # noqa: E402
from omunta.ledger import SafetyHalt  # noqa: E402
from omunta.node.logic import NodeLogic  # noqa: E402


def test_conflicting_registry_certificates_halt_persistently(tmp_path):
    db = str(tmp_path / "ledger.sqlite3")
    c = Chain(4, db_path=db)
    first = c.round()
    c.round()
    body = dict(first["body"], round=dict(first["body"]["round"], issued_at=first["body"]["round"]["issued_at"] + 1))
    rival = {"body": body, "qc": c.qc(REGISTRY, 0, body["parent"], step_value(body)), "ready": None}
    assert step_value(body) != step_value(first["body"])
    with pytest.raises(SafetyHalt):
        c.ledger._apply_registry(rival)
    assert "registry" in c.ledger.halted
    assert any(e["type"] == "SAFETY_HALT" for e in c.ledger.events)
    again = NodeLogic(c.genesis, db_path=db, clock=lambda: 1000).ledger
    assert "registry" in again.halted and "conflicting finality" in again.halted["registry"]
    assert again.reg.step == 2                       # no further registry progress is attempted


def test_invalid_rival_certificate_does_not_halt(tmp_path):
    c = Chain(4)
    first = c.round()
    c.round()
    body = dict(first["body"], round=dict(first["body"]["round"], issued_at=first["body"]["round"]["issued_at"] + 1))
    qc = c.qc(REGISTRY, 0, body["parent"], step_value(body))
    qc["sigs"] = qc["sigs"][:1]                       # below quorum: no valid certificate
    assert c.ledger._apply_registry({"body": body, "qc": qc, "ready": None}) == {}
    assert not c.ledger.halted


def test_conflicting_coin_certificates_halt_that_coin_after_restart(tmp_path):
    db = str(tmp_path / "ledger.sqlite3")
    c = Chain(4, db_path=db)
    coins = c.fund(1)
    coin = coins[0]
    c.ledger._apply_coin(c.decision(coin, 0))
    with pytest.raises(SafetyHalt):
        c.ledger._apply_coin(c.decision(coin, 1))
    assert coin["id"] in c.ledger.halted
    again = NodeLogic(c.genesis, db_path=db, clock=lambda: 1000).ledger
    assert coin["id"] in again.halted
    other = coins[1]
    again._apply_coin(c.decision(other, 2))          # other coins stay live
    assert other["id"] in again.spent
