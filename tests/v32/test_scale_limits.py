"""SCALE-001a/b: the size limits of the current checkout, measured and pinned.

These tests document limits; they do not endorse them. If a limit is lifted
on purpose (SCALE-001f), update the test together with TODO.md.
"""
import importlib.util
from pathlib import Path

import pytest

from omunta.core.codec import MAX_WIRE, Reject
from omunta.core.quorum import DUAL, MAX_SEATS, Q7, geometry
from omunta.core.rewards import delivery_task_bound

TOOL = Path(__file__).resolve().parents[2] / "tools" / "v32" / "scale_limits.py"
spec = importlib.util.spec_from_file_location("scale_limits", TOOL)
sl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sl)


def regions(sizes):
    return {f"r{i}": [f"r{i}-g{j}" for j in range(n)] for i, n in enumerate(sizes)}


def test_max_seats_is_64():
    assert MAX_SEATS == 64
    geometry(regions((9,) * 7 + (1,)), DUAL)          # 64 seats accepted
    with pytest.raises(Reject):
        geometry(regions((9,) * 7 + (2,)), DUAL)      # 65 seats rejected
    with pytest.raises(Reject):
        geometry(regions((8,) * 7), Q7)               # Q7 only for exactly 7 x 4


def test_frame_limit_is_2_mib():
    assert MAX_WIRE == 2 * 1024 * 1024


@pytest.mark.parametrize("seats,tasks", [(28, 5), (56, 2), (84, 1), (140, 1), (196, 0), (308, 0)])
def test_delivery_task_bound_reproduced(seats, tasks):
    assert delivery_task_bound(seats) == tasks


@pytest.mark.parametrize("seats", [28, 56])
def test_real_signed_receipts_respect_the_analytic_bound(seats):
    from omunta.core import pq
    keys = [pq.keypair() for _ in range(seats)]
    row = sl.measure(seats, keys)
    assert row["analytic_is_upper_bound_of_measurement"]
    assert row["receipts_per_half_frame_N"] == delivery_task_bound(seats)   # 5 and 2: below the standard 4 at 56
