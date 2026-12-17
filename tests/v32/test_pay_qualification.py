"""PAY-001c: the closed-form assignment count equals the implemented assignment rule."""
import importlib.util
from pathlib import Path

import pytest

from omunta.core.rewards import assignment_ids

TOOL = Path(__file__).resolve().parents[2] / "tools" / "v32" / "pay_qualification.py"
spec = importlib.util.spec_from_file_location("pay_qualification", TOOL)
pq_tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pq_tool)


@pytest.mark.parametrize("pool,width", [(1, 4), (3, 4), (4, 4), (10, 4), (12, 8), (97, 4), (100, 8), (256, 6)])
def test_closed_form_matches_assignment_ids(pool, width):
    roster = {f"{i:064x}": None for i in range(pool)}
    keys = sorted(roster)
    first, rounds = 5, 3 * pool + 7
    hits = {k: 0 for k in keys}
    for slot in range(first, first + rounds):
        for k in assignment_ids(roster, slot, width):
            hits[k] += 1
    for i, k in enumerate(keys):
        assert pq_tool.assignments(i, pool, width, first, rounds) == hits[k]


@pytest.mark.parametrize("pool,width", [(10, 4), (97, 4), (100, 8), (6, 4)])
def test_bounds_bracket_the_real_worst_member(pool, width):
    roster = {f"{i:064x}": None for i in range(pool)}
    keys = sorted(roster)
    lo, hi = pq_tool.rounds_to_qualify(pool, width)
    hits, done, slot = {k: 0 for k in keys}, {}, 1
    while len(done) < pool:
        for k in assignment_ids(roster, slot, width):
            hits[k] += 1
            if hits[k] == pq_tool.MIN_TASKS and k not in done:
                done[k] = slot
        slot += 1
    worst = max(done.values())
    assert lo <= worst <= hi


def test_capacity_limits():
    assert pq_tool.QUAL_ROUNDS * 4 == 207_360
    rows = {(r["pool"], r["tasks_per_round"]): r for r in [pq_tool.row(p, w) for w in (4, 8) for p in pq_tool.POOLS]}
    assert rows[(1024, 4)]["qualifies_within_51840_rounds"] == "ja"
    assert rows[(2073, 4)]["qualifies_within_51840_rounds"] == "ja"
    assert rows[(4096, 4)]["qualifies_within_51840_rounds"] == "nein"
    assert rows[(65536, 8)]["qualifies_within_51840_rounds"] == "nein"
