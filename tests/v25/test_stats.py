"""v0.25 exact one-sided Clopper-Pearson bounds and trial independence audit."""
from fractions import Fraction as F
from math import comb

import pytest

from omunta.econ import stats as S
from omunta.econ.esi import EconError

A = S.bonferroni("0.05", 4)


def test_bonferroni_alpha_per_group():
    assert A == F(1, 80) == F("0.0125")


def test_all_successes_closed_form():
    low = S.clopper_pearson_lower(42, 42, A)
    assert low == S.all_success_lower(42, A)
    assert S.decimal(low) == "0.900924"
    # 41 of 41 is below the 0.90 planning value, 42 of 42 above
    assert S.clopper_pearson_lower(41, 41, A) < F(9, 10) <= low


def tail(n, s, p):
    return sum(comb(n, k) * p ** k * (1 - p) ** (n - k) for k in range(s, n + 1))


@pytest.mark.parametrize("s,n", [(41, 42), (40, 42), (21, 42), (1, 42), (5, 10), (168, 168), (160, 168)])
def test_general_lower_bound_is_exact_on_the_grid(s, n):
    low = S.clopper_pearson_lower(s, n, A)
    step = F(1, 10 ** S.DIGITS)
    assert tail(n, s, low) <= A < tail(n, s, low + step)


def test_reference_values_against_beta_quantiles():
    # scipy.stats.beta.ppf(0.0125, 41, 2) = 0.857450226845...; (40, 3) = 0.820186904309...
    assert S.decimal(S.clopper_pearson_lower(41, 42, A)) == "0.857450"
    assert S.decimal(S.clopper_pearson_lower(40, 42, A)) == "0.820186"


def test_edge_counts():
    assert S.clopper_pearson_lower(0, 42, A) == 0
    assert S.clopper_pearson_upper(42, 42, A) == 1
    up = S.clopper_pearson_upper(0, 42, A)
    assert (1 - up) ** 42 <= A
    with pytest.raises(EconError):
        S.clopper_pearson_lower(43, 42, A)
    with pytest.raises(EconError):
        S.clopper_pearson_lower(1, 2, 0.05)


def test_group_bounds_take_the_minimum():
    b = S.group_bounds({"A": (42, 42), "B": (41, 42), "C": (42, 42), "D": (42, 42)})
    assert b["combined_lower"] == b["groups"]["B"]["lower"]
    assert b["alpha_group"] == F(1, 80)


def test_repeated_deterministic_runs_are_not_independent_evidence():
    trials = [{"id": "a", "group": "A", "seed": 1, "config": "c", "fingerprint": "x"},
              {"id": "b", "group": "A", "seed": 1, "config": "c", "fingerprint": "x"},
              {"id": "c", "group": "A", "seed": 2, "config": "c", "fingerprint": "x"}]
    audit = S.independence_audit(trials)
    assert [t["id"] for t in audit["kept"]] == ["a", "c"]
    assert audit["duplicates"] == [["b", "a"]]
    assert audit["identical_traces"] == [["c", "a"]]
    with pytest.raises(EconError):
        S.independence_audit(trials + [dict(trials[0])])
