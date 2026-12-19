"""ROT-001e: an applicant admitted inside the genesis cohort waits as long as
any founder still holds a transitional seat in another region (rule F, cap 1).

The v26 simulator's rule F makes the same choices as the consensus function
``ocgp.selection.select`` (tests/v26/test_simulator.py), so the finding applies
to the profile ``v26-decentralized``. No rule is changed here."""
from omunta.research import rotation26 as RS


def _run(region0_arrivals_from, model="F", genesis_cohort=False):
    sim = RS.Simulator((4, 4), model=model, cap=1, cohort_rounds=200, interval=20, admissions=1,
                       genesis_cohort=genesis_cohort)
    sim.arrive(1, 0)                         # admitted in election 1 at round 0: genesis cohort
    sim.step()
    x = sim.members[-1]
    assert sim.cohort(x.cid) == 0 and x.cid not in sim.founders
    assert sim.cohort(next(iter(sim.founders))) == (-1 if genesis_cohort else 0)
    for e in range(2, 400):
        if e % 10 == 0:
            sim.arrive(1, 0)                 # later cohorts keep arriving in region 1
            if e >= region0_arrivals_from:
                sim.arrive(0, 0)
        sim.step()
    return sim, x


def test_genesis_cohort_applicant_is_blocked_by_transitional_founders_elsewhere():
    sim, x = _run(region0_arrivals_from=10 ** 9)          # region 0 never gets an applicant
    assert x.first_mandate_election is None                 # 399 elections without a mandate
    assert [r for r, c in sim.seats if c in sim.founders] == [0, 0, 0, 0]
    # region 1 was fully renewed by later cohorts, the early applicant was always skipped
    assert all(c not in sim.founders and c != x.cid for r, c in sim.seats if r == 1)


def test_wait_ends_only_after_the_last_founders_leave_the_cohort():
    sim, x = _run(region0_arrivals_from=200)
    assert x.first_mandate_election is not None and x.first_mandate_election > 300
    assert x.first_mandate_election - x.admitted_election > 300


def test_separate_genesis_cohort_ends_the_wait():
    """Rule of v32-pocc (``pocc_genesis_cohort = 1``): founders form their own
    cohort. The same scenario gives the early applicant a mandate at once,
    both under F and under the unit-weighted lottery with the same cap."""
    for model in ("F", "capped-weighted"):
        sim, x = _run(region0_arrivals_from=10 ** 9, model=model, genesis_cohort=True)
        assert x.first_mandate_election is not None
        assert x.first_mandate_election - x.admitted_election <= 2
        # the founder cohort still only shrinks: no founder ever re-enters
        assert sim.max_cohort_seats() <= 1
