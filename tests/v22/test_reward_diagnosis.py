"""v0.22: per-round reasons for missing Full Node rewards, without accusations."""
from omunta.node.custody import REASONS, diagnose

OP = "aa" * 32


def ev(step, slot, assigned, delivered):
    return {"type": "registry", "step": step,
            "effects": {"round": {"slot": slot, "full_assigned": assigned, "full_delivered": delivered}}}


def test_reasons_are_separated():
    events = [ev(1, 10, [OP], [OP]), ev(2, 11, [OP], []), ev(3, 12, [OP], []), ev(4, 13, [OP], []),
              ev(5, 14, [OP], []), ev(6, 15, ["bb" * 32], []), {"type": "registry", "step": 7, "effects": {"round": None}}]
    journal = {12: {"sent": 3, "acks": 0, "receipt": False}, 13: {"sent": 1, "acks": 2, "receipt": False},
               14: {"sent": 1, "acks": 3, "receipt": True}}
    d = diagnose(events, journal, OP)
    assert [r["reason"] for r in d["rounds"]] == ["receipt-not-included", "too-few-acknowledgments",
                                                    "no-acknowledgment", "not-sent", "paid"]
    assert d["counts"] == {"paid": 1, "not-sent": 1, "no-acknowledgment": 1, "too-few-acknowledgments": 1,
                           "receipt-not-included": 1}
    assert all(r["de"] and r["en"] for r in d["rounds"])
    assert "unknown, not failed" in d["note"]


def test_unassigned_rounds_are_not_reported_and_limit_holds():
    events = [ev(i, i, [OP], [OP]) for i in range(100)] + [ev(200, 200, ["bb" * 32], [])]
    d = diagnose(events, {}, OP, limit=10)
    assert d["observed_rounds"] == 10 and d["rounds"][0]["slot"] == 99
    assert set(REASONS) >= set(d["counts"])
