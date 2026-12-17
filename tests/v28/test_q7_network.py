"""v0.28 Q7 on the network simulator, from genesis (no pre-loaded history).

Two representative runs are part of the regression (about 8 minutes each on
a 4-core container); the full scenario matrix (seeds, partitions, successor
failures, dual comparison) runs with tools/v28/netlab.py and is recorded in
research/v28/netlab/ and docs/v028/ABSCHLUSSBERICHT.md. These runs show
actual consensus progress, not only static quorum availability.
"""
from q7_netlab import run


def test_q7_change_with_222_failures_from_genesis(tmp_path):
    r = run("v28-q7", 17, "222", tmp_path)
    assert r["advanced"] and r["version"] == 1 and r["paid"] and r["unique"] and r["conserved"]
    assert r["carried_v1"] and r["completed_once"] and r["audited"]
    assert r["newseat"] == "r0-g0" and r["old_holder_seat_after_return"] is None


def test_q7_waits_safely_with_332_failures(tmp_path):
    r = run("v28-q7", 25, "332", tmp_path)
    assert not r["advanced"] and r["version"] == 0 and not r["paid"]
    assert not r["capacity_old"] and r["wait"]["capacity_old"]["kind"] == "quorum-capacity-missing"
    assert r["unique"] and r["conserved"]
