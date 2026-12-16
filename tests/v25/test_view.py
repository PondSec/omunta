"""v0.25 economic-security view and node API endpoint."""
import asyncio
import json

from ocgp_world import World
from omunta.core.quorum import geometry
from omunta.econ import concentration as Q, view as EV

REPORT = {"scope": "lab-sim", "chain": None, "planned_per_group": 42, "alpha_total": "0.05",
          "groups": {g: {"successes": 42, "valid": 42, "aborted": 0} for g in "ABCD"},
          "v_observed": {"mean": [1, 1], "min": [1, 1]}, "model": {"P": "9/10", "V": "4/5"}}


def v25():
    w = World((4,), profile="v25-secure", obligation_rounds=5, evidence_window=3, lock_rounds=40)
    w.rounds(12)
    return w


def test_lab_report_never_marks_this_network_as_measured():
    w = v25()
    v = EV.security_view(w.reg, report=REPORT, gain=10**6)
    assert v["status"] == "INSUFFICIENT_DATA" and not v["green"]
    assert any("not on this network" in r for r in v["reasons"])
    assert v["results"]["GUARANTEED"]["display"] == "0.000000"
    assert v["conditional_guarantee"]["verified"] is False


def test_matching_field_report_can_reach_observed_status():
    w = v25()
    rep = dict(REPORT, scope="this-network", chain=w.chain)
    v = EV.security_view(w.reg, report=rep, gain=10**6)
    assert v["status"] == "OBSERVED_TARGET_MET" and v["green"]
    v = EV.security_view(w.reg, report=rep, gain=10**12)
    assert v["status"] == "BELOW_TARGET" and not v["green"]


def test_unknown_gain_or_missing_report_is_never_green():
    w = v25()
    for rep, gain in ((None, None), (REPORT, None), (None, 10**6)):
        v = EV.security_view(w.reg, report=rep, gain=gain)
        assert not v["green"] and v["status"] in ("UNKNOWN", "INSUFFICIENT_DATA")


def test_profile_without_binding_reports_unknown_reserve():
    w = World((4,), profile="v24-open")
    w.rounds(3)
    v = EV.security_view(w.reg, report=REPORT, gain=10**6)
    assert v["inputs"]["R"] is None and v["status"] in ("UNKNOWN", "INSUFFICIENT_DATA") and not v["green"]
    t = EV.reserve_totals(w.reg)
    assert t["obligation_bound"] is None and t["exclusive_binding"] is False


def test_reserve_totals_balance():
    w = v25()
    t = EV.reserve_totals(w.reg)
    assert t["locked"] == t["unallocated"] + t["obligation_bound"]
    assert t["total_earned"] == t["available"] + t["locked"] + t["claimed"] + t["confiscated"]


def test_max_non_quorum_matches_brute_force():
    from itertools import product
    for sizes in ([4], [5], [7], [4, 4, 4, 4], [3, 4, 5], [4, 7, 4, 7], [4, 4, 4, 4, 4]):
        g = geometry({f"r{i}": [f"r{i}-g{j}" for j in range(k)] for i, k in enumerate(sizes)})
        best = 0
        for counts in product(*(range(k + 1) for k in sizes)):
            signers = [f"r{i}-g{j}" for i, c in enumerate(counts) for j in range(c)]
            if not g.satisfied(signers):
                best = max(best, len(signers))
        assert Q.max_non_quorum(g) == best, sizes


def test_economics_endpoint_serves_the_view():
    from omunta.node import api

    class Node:
        def __init__(self, led):
            self.ledger = led
            self.econ_report = REPORT

    from omunta.ledger import Ledger
    w = v25()
    led = Ledger(w.genesis)
    led.reg = w.reg
    router = api.build(Node(led))
    handler = next(h for m, rx, h in router.routes if m == "GET" and rx.match("/v1/economics"))

    class Req:
        path = "/v1/economics"
        query = {"gain": ["1000000"]}
        params = {}
    resp = asyncio.run(handler(Req()))
    body = json.loads(resp.body)
    assert body["profile"] == "v25-secure" and body["security"]["gain"] == 1_000_000
    assert body["reserve"]["exclusive_binding"] and body["obligations"]
