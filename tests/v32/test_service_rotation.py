"""PAY-001d: research prototype of a rotating service pool (no consensus change)."""
import random

import pytest

from omunta.research.service_rotation import RotatingPool

BUDGET = 8 * 10**8 + 3        # odd atoms: remainder handling is exercised


def always(m, r):
    return True


def run(pool, rounds, delivers=always):
    for _ in range(rounds):
        pool.run_round(BUDGET, delivers)
    pool.check(BUDGET * rounds)


def test_without_rotation_a_full_pool_starves_newcomers():
    """Reproduces the v0.24 behaviour (PAY-001g): stable full pool, nobody gets in."""
    p = RotatingPool(active_max=20, width=4, term_tasks=None)
    for i in range(30):
        p.register(f"m{i:03d}")
    run(p, 2000)
    assert all(p.rec[f"m{i:03d}"]["state"] == "queued" for i in range(20, 30))
    assert all(p.rec[f"m{i:03d}"]["assigned"] == 0 for i in range(20, 30))


@pytest.mark.parametrize("active,queued,width,term", [(20, 10, 4, 5), (100, 50, 4, 10), (64, 200, 8, 4)])
def test_rotation_bounds_waiting_and_serves_everybody(active, queued, width, term):
    p = RotatingPool(active_max=active, width=width, term_tasks=term)
    n = active + queued
    for i in range(n):
        p.register(f"m{i:04d}")
    rounds = 6 * (n * term) // width
    run(p, rounds)
    served = [r["delivered"] for r in p.rec.values()]
    assert min(served) > 0                                   # every member came to work
    # measured maximum wait vs. throughput estimate q*term/W (+ one cycle of the active set)
    bound = queued * term // width + term * -(-active // width) + 1
    assert max(p.waits) <= bound
    # fairness: delivered work differs by at most one term + one task between members
    assert max(served) - min(served) <= term + 1


def test_missing_assignment_is_not_a_miss_and_misses_evict():
    p = RotatingPool(active_max=10, width=2, term_tasks=None, inactivity=3)
    for i in range(10):
        p.register(f"m{i}")
    bad = "m3"
    run(p, 100, delivers=lambda m, r: m != bad)
    assert p.rec[bad]["state"] == "inactive" and p.rec[bad]["misses"] == 3
    # members that were simply not assigned in a round never accumulated misses
    assert all(r["misses"] == 0 for m, r in p.rec.items() if m != bad)


def test_no_demand_and_exit_conserve_atoms():
    p = RotatingPool(active_max=5, width=4, term_tasks=3)
    run(p, 5)                                                # empty pool: all unissued
    assert p.unissued == 5 * BUDGET and p.paid == 0
    for i in range(8):
        p.register(f"m{i}")
    rnd = random.Random(1)
    total = 5 * BUDGET
    for r in range(300):
        if r == 50:
            p.exit("m2")
        if r == 120:
            p.register("m2")                                 # re-entry after exit
        p.run_round(BUDGET, lambda m, rr: rnd.random() < 0.9)
        total += BUDGET
    p.check(total)


def test_ui_view_has_no_invented_numbers():
    p = RotatingPool(active_max=4, width=2, term_tasks=2)
    for i in range(6):
        p.register(f"m{i}")
    run(p, 3)
    v = p.view("m5")
    assert v["status"] in ("queued", "active")
    assert set(v) >= {"status", "assigned", "confirmed_work", "paid_atoms", "last_task_round", "next_task_in_rounds"}
    q = [m for m in p.queue][0]
    assert p.view(q)["next_task_in_rounds"] == "unknown"     # not computable while queued
