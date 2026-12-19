"""SYBIL-002. Exhaustive cycle checks, including wraparound."""
from collections import Counter

import pytest

from omunta.v32.control_rotation import plan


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
