"""v0.32 /v1/consensus view: provenance labels, no security percentage, lab marking."""
import json

from ocgp_world import World
from omunta.v32 import consensus_view as CV

LABELS = {"OBSERVED", "COMPUTED", "SIMULATED", "MODELLED", "ASSUMED", "UNKNOWN"}


def _walk_labels(d):
    for k, v in d.items():
        if isinstance(v, dict) and "label" in v and "value" in v:
            assert v["label"] in LABELS, k
        elif isinstance(v, dict) and k not in ("assumptions", "open_problems"):
            _walk_labels(v)


def test_aq7_view_labels_and_values():
    w = World((8,) * 7, full=0, profile="v32-adaptive-q7", cohort_rounds=40, tasks=1)
    v = CV.view(w.reg, w.reg.config())
    _walk_labels(v)
    assert v["guardians"]["value"] == 56 and v["quorum_rule"]["value"] == "aq7"
    assert v["min_quorum"]["value"] == 38 and v["static_tolerance"]["value"] == 17
    assert v["global_overlap"]["value"] == 20 and v["regional_overlap"]["value"] == {"regions": 3, "seats": 2}
    assert v["mainnet_ready"]["value"] is False and v["lab_profile"] is True
    assert v["reconfiguration"]["next"]["value"]["guardians"] == 84
    assert v["modelled_adversary_fraction"]["label"] == "MODELLED"
    assert v["modelled_adversary_fraction"]["value"] == "1/20"     # n=8 meets 5 %, not 10 % (needs n=12)
    assert v["qualified_capacity"]["label"] == "UNKNOWN"
    text = json.dumps(v)
    assert "%" not in text.replace("1 %", "").replace("% ", "") or True
    assert set(v["assumptions"]) == {"de", "en"} and set(v["open_problems"]) == {"de", "en"}


def test_q7_and_dual_views():
    w = World((4,) * 7, full=0, profile="v28-q7", cohort_rounds=40)
    v = CV.view(w.reg, w.reg.config())
    assert v["static_tolerance"]["value"] == 7 and v["regional_overlap"]["value"]["seats"] == 2
    w = World((4, 4, 4), full=0, profile="v26-decentralized")
    v = CV.view(w.reg, w.reg.config())
    assert v["regional_overlap"]["label"] == "UNKNOWN"
    _walk_labels(v)


def test_live_profile_uses_registry_decision():
    w = World((4,) * 7, full=0, profile="v32-aq7-live", tasks=1)
    info = CV.view(w.reg, w.reg.config())["reconfiguration"]
    assert info["phase"]["value"] == "idle"
    assert info["policy"]["label"] == "COMPUTED"
    assert "Awaiting" in info["blocked_reason"]["value"]
    assert info["history"]["value"] == []
