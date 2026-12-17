"""v0.25 Economic Security Index: reference cases, rounding, unknowns, categories."""
import json
import os
from fractions import Fraction as F

import pytest
from hypothesis import given, settings, strategies as st

from omunta.econ import esi as E

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
P9, V8 = F(9, 10), F(4, 5)


def model(x):
    return E.Estimate(x, "MODEL")


# ------------------------------------------------------------ reference cases
def test_case_a_minimum_reserve():
    b = E.required_reserve(G=E.omt("0.1"), C=0, P=P9, V=V8, target=10)
    assert b.state == "OK" and b.atoms == E.omt("1.38888889")


def test_case_b_esi():
    r = E.calculate_esi(C=0, R=E.omt("1.4"), P=model(P9), V=model(V8), G=E.omt("0.1"), category="MODEL")
    assert r.value == F(1008, 100) and r.display() == "10.080000"


def test_case_c_maximum_covered_gain():
    b = E.maximum_covered_gain(R=E.omt("0.46"), C=0, P=P9, V=V8, target=10)
    assert b.atoms == E.omt("0.03312")


@pytest.mark.parametrize("reserve", [0, 1, E.omt("0.46"), E.omt("999"), E.MAX_AMOUNT])
def test_case_d_zero_probability_is_never_improved_by_reserve(reserve):
    r = E.calculate_esi(C=0, R=reserve, P=model(0), V=model(V8), G=E.omt("0.1"), category="MODEL")
    assert r.value == 0
    assert E.required_reserve(G=E.omt("0.1"), C=0, P=0, V=V8).state == "INFEASIBLE"
    assert E.maximum_covered_gain(R=reserve, C=0, P=0, V=V8).atoms == 0


def test_zero_probability_with_unknown_reserve_counts_cost_only():
    r = E.calculate_esi(C=50, R=None, P=model(0), V=model(V8), G=100, category="MODEL")
    assert r.value == F(1, 2)


def test_historical_sixteen_scenarios_reproduce():
    rows = json.load(open(os.path.join(ROOT, "research", "v23", "service-capacity.json")))["deterrence"]
    vals = []
    for x in rows:
        p = F(x["detect_bps"], 10_000) * F(x["enforce_bps_conditional"], 10_000)
        v = F(x["retained_penalty_bps"], 10_000)
        vals.append(E.calculate_esi(C=x["cost_atoms"], R=x["reserve_atoms"], P=model(p), V=model(v),
                                    G=x["profit_atoms"], category="MODEL").value)
    vals.sort()
    assert len(vals) == 16
    assert vals[0] == F(146, 10_000) and vals[-1] == F(3736, 100)
    assert (vals[7] + vals[8]) / 2 == F(469, 1000)
    assert sum(v > 1 for v in vals) == 5 and sum(v >= 10 for v in vals) == 1


def test_historical_999_omt_is_not_a_universal_minimum():
    # the required reserve scales with the gain; nothing pins 999 OMT
    small = E.required_reserve(G=E.omt("0.01"), P=P9, V=V8).atoms
    large = E.required_reserve(G=E.omt("100"), P=P9, V=V8).atoms
    assert small < E.omt("999") < large


# ------------------------------------------------------------------- rounding
@settings(max_examples=400, deadline=None)
@given(g=st.integers(1, 10**12), c=st.integers(0, 10**10),
       p=st.fractions(F(1, 1000), 1, max_denominator=10_000), v=st.fractions(F(1, 1000), 1, max_denominator=10_000),
       t=st.integers(1, 50))
def test_required_reserve_is_the_smallest_sufficient_amount(g, c, p, v, t):
    b = E.required_reserve(G=g, C=c, P=p, V=v, target=t)
    r = b.atoms
    if r is None or r > E.MAX_AMOUNT:
        return
    esi = lambda reserve: (c + reserve * p * v) / g
    assert esi(r) >= t
    if r > 0:
        assert esi(r - 1) < t                      # rounded up, never more than needed by one atom
    cov = E.maximum_covered_gain(R=r, C=c, P=p, V=v, target=t).atoms
    assert cov >= g                                # consistent with the reverse direction


@settings(max_examples=300, deadline=None)
@given(r=st.integers(0, E.MAX_AMOUNT), c=st.integers(0, 10**9),
       p=st.fractions(0, 1, max_denominator=1000), v=st.fractions(0, 1, max_denominator=1000), t=st.integers(1, 40))
def test_covered_gain_rounds_down(r, c, p, v, t):
    g = E.maximum_covered_gain(R=r, C=c, P=p, V=v, target=t).atoms
    assert g * t <= c + r * p * v < (g + 1) * t
    pen = E.effective_penalty(R=r, P=p, V=v).atoms
    assert pen <= r * p * v < pen + 1


def test_display_rounds_down():
    r = E.Result("MODEL", F(2, 3))
    assert r.display(3) == "0.666"


# ------------------------------------------------------------------- unknowns
@pytest.mark.parametrize("field", ["C", "R", "P", "V", "G"])
def test_unknown_input_stays_unknown(field):
    kw = dict(C=0, R=E.omt("1"), P=model(P9), V=model(V8), G=E.omt("0.1"))
    kw[field] = None
    r = E.calculate_esi(category="MODEL", **kw)
    assert r.value is None and field in r.missing


def test_zero_gain_is_undefined_not_infinite_security():
    r = E.calculate_esi(C=0, R=1, P=model(P9), V=model(V8), G=0, category="MODEL")
    assert r.value is None and "G = 0" in r.note
    assert E.required_reserve(G=0, P=P9, V=V8).atoms == 0


@pytest.mark.parametrize("bad", [0.9, True, "abc", F(11, 10), F(-1, 10), -1])
def test_probabilities_reject_floats_and_out_of_range(bad):
    with pytest.raises(E.EconError):
        E.fraction(bad)


@pytest.mark.parametrize("bad", [-1, E.MAX_AMOUNT + 1, 1.0, True, "5"])
def test_amounts_reject_contradictions_and_overflow(bad):
    with pytest.raises(E.EconError):
        E.calculate_esi(C=0, R=bad, P=model(P9), V=model(V8), G=1, category="MODEL")


def test_categories_cannot_be_mixed():
    with pytest.raises(E.CategoryMix):
        E.calculate_esi(C=0, R=1, P=E.Estimate(P9, "MODEL"), V=E.Estimate(V8, "OBSERVED"), G=1,
                        category="MODEL")
    with pytest.raises(E.CategoryMix):
        E.evaluate_security_status({"MODEL": E.Result("OBSERVED", F(20))})


def test_guaranteed_value_needs_assumptions():
    with pytest.raises(E.EconError):
        E.Estimate(F(1), "GUARANTEED")
    assert E.Estimate(F(0), "GUARANTEED").value == 0


# --------------------------------------------------------------- budget
def ob(i, op="a", amount=10, deadline=100, status="open"):
    return {"id": f"o{i}", "op": op, "amount": amount, "deadline": deadline, "status": status}


def test_security_budget_counts_each_obligation_once_and_only_while_valid():
    rows = [ob(1), ob(2, amount=5, deadline=50), ob(3, status="released"), ob(4, status="confiscated"),
            ob(5, op="b", amount=7), ob(6, amount=3, deadline=20)]
    out = E.available_security_budget(rows, at_round=30, min_deadline=60)
    assert out["bound"] == 17 and out["counted"] == 2
    assert out["expired"] == 1 and out["expired_atoms"] == 3
    assert out["early_deadline"] == 1 and out["closed"] == 2
    assert E.available_security_budget(rows, at_round=30, op="b")["bound"] == 7
    with pytest.raises(E.EconError):
        E.available_security_budget([ob(1), ob(1)], at_round=0)
    with pytest.raises(E.EconError):
        E.available_security_budget([ob(1, amount=-1)], at_round=0)
    with pytest.raises(E.EconError):
        E.available_security_budget([ob(1, status="weird")], at_round=0)


def test_coalition_reserve_uses_the_smallest_members():
    assert E.coalition_reserve({"a": 5, "b": 1, "c": 3}, 2) == 4
    assert E.coalition_reserve({"a": 5}, 2) is None


# ----------------------------------------------------------------- status
def res(cat, v):
    return E.Result(cat, None if v is None else F(v))


def test_status_precedence_and_no_green_for_unknown():
    a = E.evaluate_security_status({"MODEL": res("MODEL", None)})
    assert a.status == "UNKNOWN" and not a.green
    a = E.evaluate_security_status({"MODEL": res("MODEL", 12)})
    assert a.status == "MODEL_TARGET_MET" and not a.green
    a = E.evaluate_security_status({"MODEL": res("MODEL", 3)})
    assert a.status == "BELOW_TARGET"
    a = E.evaluate_security_status({"MODEL": res("MODEL", 12), "CONSERVATIVE": res("CONSERVATIVE", 11)},
                                   measurement="incomplete")
    assert a.status == "INSUFFICIENT_DATA" and not a.green
    a = E.evaluate_security_status({"MODEL": res("MODEL", 12), "CONSERVATIVE": res("CONSERVATIVE", 11)},
                                   measurement="complete")
    assert a.status == "OBSERVED_TARGET_MET" and a.green
    a = E.evaluate_security_status({"MODEL": res("MODEL", 12), "CONSERVATIVE": res("CONSERVATIVE", 9)},
                                   measurement="complete")
    assert a.status == "BELOW_TARGET" and not a.green


def test_guaranteed_status_requires_verified_assumptions():
    results = {"GUARANTEED": res("GUARANTEED", 20), "MODEL": res("MODEL", 20)}
    unverified = E.Estimate(F(1), "GUARANTEED", assumptions=("A1",), verified=False)
    assert E.evaluate_security_status(results, guarantee=unverified).status == "MODEL_TARGET_MET"
    verified = E.Estimate(F(1), "GUARANTEED", assumptions=("A1",), verified=True)
    assert E.evaluate_security_status(results, guarantee=verified).status == "GUARANTEED"
