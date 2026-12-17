"""Decentralization view, /v1/decentralization, explorer allow-list and the
v26 conservative V. Unknown operator facts must never look verified."""
import asyncio
import json
import re
from fractions import Fraction

from ocgp_world import World
from omunta.econ import decentralization as DV, view as EV
from omunta.explorer import server as XS

STATUSES = {"VERIFIED", "MEASURED", "SIMULATED", "CONDITIONAL", "UNKNOWN", "INSUFFICIENT_DATA"}


def w26(**kw):
    return World((4,), profile="v26-decentralized", obligation_rounds=20, evidence_window=20, lock_rounds=200,
                 cohort_rounds=40, admissions_per_election=16, **kw)


def figures(obj):
    if isinstance(obj, dict):
        if set(obj) >= {"status", "value", "source"}:
            yield obj
        for v in obj.values():
            yield from figures(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from figures(v)


def test_every_figure_has_a_known_status_and_a_source():
    w = w26()
    v = DV.view(w.reg)
    figs = list(figures(v))
    assert len(figs) > 30
    for f in figs:
        assert f["status"] in STATUSES and isinstance(f["source"], str) and f["source"]
    json.dumps(v)                                           # serialisable


def test_operators_are_unknown_and_keys_are_not_operators():
    v = DV.view(w26().reg)
    assert v["concentration"]["operators"]["status"] == "UNKNOWN"
    assert v["concentration"]["operators"]["value"] is None
    assert v["concentration"]["organisations_declared"]["status"] == "CONDITIONAL"
    assert "never evidence" in v["note"]
    text = json.dumps(v).lower()
    assert "guaranteed decentral" not in text and "%" not in text


def test_fairness_statistics_need_history():
    v = DV.view(w26().reg)
    assert v["mandates"]["gini"]["status"] == "INSUFFICIENT_DATA"


def test_cohort_figures_on_v26_and_display_only_on_v25():
    v = DV.view(w26().reg)
    assert v["cohorts"]["enforced"]["value"] is True and v["cohorts"]["seat_cap"]["value"] == 1
    assert v["cohorts"]["group_bound"]["status"] == "CONDITIONAL"
    assert v["cohorts"]["genesis_cohort_seats"]["value"] == 4
    w = World((4,), profile="v25-secure", obligation_rounds=20, evidence_window=20, lock_rounds=200)
    v25 = DV.view(w.reg)
    assert v25["cohorts"]["enforced"]["value"] is False and v25["cohorts"]["seat_cap"]["status"] == "UNKNOWN"
    assert "group_bound" not in v25["cohorts"]


def test_quorum_figures_match_the_geometry():
    w = World((4, 4, 4, 4), profile="v26-decentralized", obligation_rounds=20, evidence_window=20,
              lock_rounds=200)
    v = DV.view(w.reg)
    assert v["quorum"]["min_overlap"]["value"] == 6 and v["quorum"]["min_blocking"]["value"] == 4
    assert v["quorum"]["required_available"]["value"] == 13
    assert v["quorum"]["availability_reserve"]["value"] == 3
    assert [r["seats"] for r in v["quorum"]["regions"]] == [4, 4, 4, 4]


def test_v_bounds_and_v26_conservative_uses_dynamic_bound():
    w = World((4, 4, 4, 4), profile="v26-decentralized", obligation_rounds=20, evidence_window=20,
              lock_rounds=200)
    b = DV.v_bounds(w.reg.config().geometry)
    assert (b["v_static"], b["v_dynamic"]) == (Fraction(5, 8), Fraction(1, 4))
    sec = EV.security_view(w.reg, report=EV.load_report(), gain=10 ** 7)
    assert sec["recapture"]["v_lower"] == "1/4" and sec["recapture"]["v_static"] == "5/8"
    assert sec["inputs"]["V"]["CONSERVATIVE"] == "0.250000"
    w25 = World((4, 4, 4, 4), profile="v25-secure", obligation_rounds=20, evidence_window=20, lock_rounds=200)
    sec25 = EV.security_view(w25.reg, report=EV.load_report(), gain=10 ** 7)
    assert sec25["recapture"]["v_lower"] == "5/8"           # historical v0.25 output unchanged


def test_endpoint_and_explorer_allow_list():
    from omunta.ledger import Ledger
    from omunta.node import api

    class Node:
        def __init__(self, led):
            self.ledger = led
    w = w26()
    led = Ledger(w.genesis)
    led.reg = w.reg
    router = api.build(Node(led))
    handler = next(h for m, rx, h in router.routes if m == "GET" and rx.match("/v1/decentralization"))

    class Req:
        path = "/v1/decentralization"
        query = {}
        params = {}
    body = json.loads(asyncio.run(handler(Req())).body)
    assert body["profile"] == "v26-decentralized" and body["seats"]["active"]["value"] == 4
    assert XS.ALLOWED.match("/v1/decentralization")
    assert not XS.ALLOWED.match("/v1/decentralization/x")


def test_explorer_assets_have_both_languages_and_no_green_badge():
    import os
    root = os.path.dirname(XS.__file__)
    js = open(os.path.join(root, "static", "app.js")).read()
    html = open(os.path.join(root, "static", "index.html")).read()
    assert 'id="nav-dec"' in html
    for key in ("Decentralization", "Dezentralisierung", "VERIFIZIERT", "UNZUREICHENDE DATEN", "INSUFFICIENT DATA"):
        assert key in js
    m = re.search(r"const PROV_BADGE = \{([^}]*)\}", js)
    assert m and '"ok"' not in m.group(1)
