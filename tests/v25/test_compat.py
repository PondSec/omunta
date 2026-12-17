"""v0.25 must not change any existing history.

The fixture was recorded with the v0.24 code base (dev @ cc9536c): a
v24-open chain with an admission, a certified guardian handover, a
conviction with confiscation and further rounds. Replaying its bodies with
the v0.25 code must reproduce every state root and every balance."""
import json
import os

from omunta.audit.cooperative import CooperativeAccounts
from omunta.core import genesis as G
from omunta.core.registry import Registry, step_value

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "v24-open-history.json")


def test_v24_history_replays_byte_identically():
    data = json.load(open(FIXTURE))
    g = data["genesis"]
    G.validate(g)                          # v0.24 genesis still valid, same fingerprint
    reg = Registry(g)
    auditor = CooperativeAccounts(g)
    assert reg.reserve is None and "reserve" not in reg.s
    for rec in data["records"]:
        eff = reg.apply(rec["body"], step_value(rec["body"]), rec["ready"])
        auditor.apply(rec["body"], eff)
        auditor.compare(reg.s)
        assert reg.state_root() == rec["root"]
        summary = reg.summary()
        assert {k: summary[k] for k in rec["summary"]} == rec["summary"]
    assert any(rec["body"]["evidence"] for rec in data["records"])
    assert any((rec["body"]["change"] or {}).get("kind") == "handover" for rec in data["records"])
