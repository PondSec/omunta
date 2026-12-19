"""SYBIL-002. Exhaustive cycle checks, including wraparound."""
from collections import Counter

import pytest

from omunta.v32.control_rotation import allocation, plan


@pytest.mark.parametrize("size", [42, 43, 48, 49, 56, 97])
def test_equal_service_fixed_slots_and_cooldown(size):
    order = [str(i) for i in range(size)]
    first = plan(order, 0)
    period = first["period"]
    assert plan(order, period) == first
    counts = Counter()
    for t in range(period):
        current, following, later = [plan(order, t + i)["regions"] for i in range(3)]
        assert len(current) == 7 and all(len(row) == 4 for row in current)
        active = {d for row in current for d in row}
        assert len(active) == 28
        counts.update(active)
        for before, after in zip(current, following):
            assert [i for i in range(4) if before[i] != after[i]] == [t % 4]
        departed = active - {d for row in following for d in row}
        assert len(departed) == 7
        assert departed.isdisjoint(d for row in later for d in row)
    assert counts == dict.fromkeys(order, 28 * period // size)


def test_refuse_incomplete_or_ambiguous_orders():
    order = [str(i) for i in range(42)]
    for invalid in [order[:-1], order + ["0"], order + [" "], order + [None], "x" * 42]:
        with pytest.raises(ValueError):
            plan(invalid, 0)
    for t in [-1, True, 0.5]:
        with pytest.raises(ValueError):
            plan(order, t)


@pytest.fixture
def roster():
    return [[f"d{i}", f"unit{i}", f"key{i}"] for i in range(43)]


def test_recheck_only_scheduled_nominees(roster):
    initial = allocation(roster, roster, 0)
    # Departing nominees can lose eligibility without blocking successors.
    next_term = allocation(roster, roster[7:35][::-1], 1, initial)
    assert [r[0] for r in next_term["seats"]] == roster[28:35]
    with pytest.raises(ValueError, match="missing"):
        allocation(roster, roster[:34], 1, initial)


@pytest.mark.parametrize("column", range(3))
def test_no_aliases_or_substitutions(roster, column):
    changed = [r[:] for r in roster]
    changed[0][column] = "replacement"
    with pytest.raises(ValueError, match="changed"):
        allocation(roster, changed, 0)
    changed[0][column] = changed[1][column]
    for frozen, eligible in [(changed, roster), (roster, changed)]:
        with pytest.raises(ValueError, match="duplicate"):
            allocation(frozen, eligible, 0)


def test_refuse_wrong_predecessor(roster):
    prior = allocation(roster, roster, 0)
    for t, previous in [(0, prior), (1, None), (1, dict(prior, seats=prior["seats"][::-1])), (2, prior)]:
        with pytest.raises(ValueError, match="previous"):
            allocation(roster, roster, t, previous)


def test_bind_waiting_list_and_absolute_term(roster):
    prior = allocation(roster, roster, 0)
    reordered = roster[:35] + roster[35:][::-1]
    with pytest.raises(ValueError, match="previous"):
        allocation(reordered, reordered, 1, prior)
    with pytest.raises(ValueError, match="previous"):
        allocation(roster, roster, 1 + prior["period"], prior)
    with pytest.raises(ValueError, match="previous"):
        allocation(roster, roster, 1, dict(prior, election=False))


def test_planner_handover_and_fault_budget(tmp_path, roster):
    import json
    import subprocess
    import sys
    from pathlib import Path

    tool = Path(__file__).resolve().parents[2] / "tools/v32/plan_control_rotation.py"
    source = tmp_path / "source.json"
    previous = tmp_path / "previous.json"
    source.write_text(json.dumps(roster))

    def run(probers, faults, term, *extra):
        return subprocess.run([sys.executable, str(tool), str(source), str(source),
                               "--probers", str(probers), "--faults", str(faults),
                               "--election", str(term), *extra], text=True, capture_output=True)

    initial = run(15, 7, 0)
    assert initial.returncode == 0, initial.stderr
    previous.write_text(initial.stdout)
    second = run(15, 7, 1, "--previous", str(previous))
    assert json.loads(second.stdout)["election"] == 1
    assert run(3, 1, 0).returncode == 0
    for bad in [run(15, 8, 0), run(3, 2, 0), run(15, 7, 1), run(15, -1, 0)]:
        assert bad.returncode == 2 and not bad.stdout
    previous.write_text('{"election":0,' + initial.stdout[1:])
    assert "duplicate JSON field" in run(15, 7, 1, "--previous", str(previous)).stderr
