"""ECON-001a: the monetary defaults named in the master brief, checked against the code.

Each assertion pins a value that a profile actually uses; a deliberate change
needs a new genesis-bound profile, PROTOCOL.md, CHANGELOG.md and TODO.md.
"""
import pytest

from omunta.core import params as P
from tools.v32.economics import operating_costs_30y


def test_emission_schedule():
    assert P.INITIAL_REWARD == 20 * P.ATOMS            # 20 OMT per emission round
    assert P.ROUND_SECONDS == 300
    assert P.HALVING_INTERVAL == 420_420
    assert P.reward(0) == P.reward(420_419) == 20 * P.ATOMS
    assert P.reward(420_420) == 10 * P.ATOMS            # first halving, exactly at the boundary
    assert P.reward(P.last_rewarded_slot()) == 1 and P.reward(P.last_rewarded_slot() + 1) == 0
    assert P.cap() == P.MAX_SUPPLY_ATOMS == 1_681_679_994_534_540


def test_scheduled_between_is_exact_across_halvings():
    a, b = 420_000, 841_000                             # crosses the first and second halving
    assert P.scheduled_between(a, b) == sum(P.reward(s) for s in range(a, b))


def test_reserve_and_binding():
    assert P.RESERVE_PERCENT == 46                      # 54/46 split of every guardian credit
    assert P.LOCK_ROUNDS == 51_840                      # 180 days at 300 s
    assert P.LOCK_ROUNDS * P.ROUND_SECONDS == 180 * 86_400


def test_v24_guardian_share_is_60_percent():
    assert P.V24_GUARDIAN_SHARE == 60                   # 60/40 guardian / full-node budget
    p = P.cooperative(profile="v24-open")
    assert p.reward_model == "split-cursor" and p.guardian_floor_percent == 60


def test_service_pool_defaults():
    d = P.V24_DEFAULTS
    assert (d["service_pool_max"], d["service_queue_max"], d["service_inactivity"]) == (1024, 256, 8)
    p = P.cooperative(profile="v24-open")
    assert (p.qualification_min_tasks, p.qualification_percent, p.qualification_min_rounds) == (100, 95, 51_840)
    assert p.full_task_limit == 4


def test_cost_decline_leaves_energy_prices_constant():
    monthly = {"storage": 2, "upload": 5, "energy": 7}
    assert operating_costs_30y(monthly, 0) == {"storage": 720, "upload": 1800, "energy": 2520}
    assert operating_costs_30y(monthly, 1) == {"storage": 24, "upload": 60, "energy": 2520}
    cost = operating_costs_30y(monthly, 0.10)
    closed_form = (1 - 0.9**30) / 0.10
    assert cost["storage"] == pytest.approx(24 * closed_form)
    assert cost["upload"] == pytest.approx(60 * closed_form)
    assert cost["energy"] == 2520
