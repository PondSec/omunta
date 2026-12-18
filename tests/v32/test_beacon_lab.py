"""POCC-002e: independently check the actual group family."""
from itertools import combinations

from omunta.v32.beacon_lab import F, GROUPS, N


def test_every_fault_set_leaves_a_private_group_and_a_recovery_holder():
    assert len(set(GROUPS)) == len(GROUPS) == 136
    assert all(len(set(g)) == F + 1 and set(g) <= set(range(N)) for g in GROUPS)
    # A bit is set iff the group avoids this seat. Smaller sets extend to seven.
    avoid = [sum(1 << i for i, g in enumerate(GROUPS) if seat not in g) for seat in range(N)]
    checked = 0
    for a, b, c, d, e, f, g in combinations(avoid, F):
        assert a & b & c & d & e & f & g
        checked += 1
    assert checked == 1_184_040


def test_no_seven_seat_hitting_set_smt():
    import z3

    bad = [z3.Bool(f"fault_{i}") for i in range(N)]
    solver = z3.Solver()
    solver.add(z3.PbLe([(v, 1) for v in bad], F))
    solver.add(*(z3.Or(*(bad[i] for i in group)) for group in GROUPS))
    assert solver.check() == z3.unsat
