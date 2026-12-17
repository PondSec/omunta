"""v0.26 must not change any existing history.

The fixture was recorded with the v0.25 code base (dev @ cb94dba, see
tools/v26/record_v25_fixture.py): a v25-secure chain with admissions, three
certified handovers, a conviction with confiscation and further rounds.
Replaying it with the v0.26 code must reproduce every state root."""
import json
import os

from omunta.audit.reserve import ReserveAccounts
from omunta.core import genesis as G
from omunta.core.registry import Registry, step_value

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "v25-secure-history.json")


def test_v25_secure_history_replays_byte_identically():
    data = json.load(open(FIXTURE))
    g = data["genesis"]
    assert G.validate(g)["chain"] == G.fingerprint(g)        # same fingerprint as recorded
    reg = Registry(g)
    auditor = ReserveAccounts(g)
    assert not reg.params.cohort_cap and "cohort_rounds" not in g["params"]
    for rec in data["records"]:
        eff = reg.apply(rec["body"], step_value(rec["body"]), rec["ready"])
        auditor.apply(rec["body"], eff)
        auditor.compare(reg.s)
        assert reg.state_root() == rec["root"]
    kinds = [(r["body"]["change"] or {}).get("kind") for r in data["records"]]
    assert kinds.count("handover") == 3 and any(r["body"]["evidence"] for r in data["records"])
