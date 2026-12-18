"""v0.26 rotation simulator (research model): agreement with the consensus
selection rule, fast/slow equivalence, FIFO closed form, the cohort-cap
invariant and the fairness property F1 together with its counterexample."""
import random

import pytest

from omunta.ocgp import selection as SEL
from omunta.research import rotation26 as RS


def _drive(sim, arrivals, elections):
    trace = []
    for e in range(elections):
        for r, adv in arrivals.get(e, ()):
            sim.arrive(r, adv)
        trace.append(tuple(sim.step()))
    return trace


def _scenario(seed, sizes, model):
    rng = random.Random(seed)
    arr = {}
    for e in range(120):
        for _ in range(rng.randrange(0, 4)):
            arr.setdefault(e, []).append((rng.randrange(len(sizes)), rng.choice((0, 0, 1, 2))))
    return arr


@pytest.mark.parametrize("seed", range(12))
@pytest.mark.parametrize("model", ["F", "D"])
def test_fast_index_equals_reference_scan(seed, model):
    sizes = random.Random(seed).choice([(4,), (4, 4, 4, 4), (7,), (3, 3, 2)])
    arr = _scenario(seed, sizes, model)
    a = RS.Simulator(sizes, model=model, cap=1 + seed % 2, cohort_rounds=60, admissions=2, fast=True)
    b = RS.Simulator(sizes, model=model, cap=1 + seed % 2, cohort_rounds=60, admissions=2, fast=False)
    assert _drive(a, arr, 160) == _drive(b, arr, 160)
    assert a.seats == b.seats


class ConsensusRuleSim(RS.Simulator):
    """Model F with the successor choice delegated to the consensus function
    ``omunta.ocgp.selection.select`` on the materialised FIFO list."""

    def select(self, region, slots, rnd):
        if not slots:
            return []
        cands = list(self.candidates_iter(region, rnd))
        changes, unfilled = SEL.select(slots, cands, self.cohort, self._work, self._cap_e)
        by_seat = {seat: inc for seat, _, inc in changes}
        return [by_seat.get(seat) for seat, _ in slots]


@pytest.mark.parametrize("seed", range(10))
def test_simulator_f_equals_consensus_select(seed):
    sizes = random.Random(seed).choice([(4, 4, 4, 4), (5, 5, 4, 4), (7,)])
    arr = _scenario(seed + 100, sizes, "F")
    cap = 1 + seed % 3
    a = RS.Simulator(sizes, model="F", cap=cap, cohort_rounds=40, admissions=3)
    b = ConsensusRuleSim(sizes, model="F", cap=cap, cohort_rounds=40, admissions=3)
    assert _drive(a, arr, 160) == _drive(b, arr, 160)


def test_fifo_closed_form_equal_tenure():
    """FIFO with k = 1, one region of n seats and a pool of P waiting
    credentials: after warm-up every credential serves n elections per cycle
    of n + P elections (tenure share n / (n + P))."""
    for n, P in ((4, 12), (7, 30)):
        sim = RS.Simulator((n,), model="A", cohort_rounds=2016)
        for _ in range(P):
            sim.arrive(0)
        for _ in range(P + 10):
            sim.step()
        start = {c: sim.tenure(c) for c in range(len(sim.members))}
        cycle = n + P
        for _ in range(3 * cycle):
            sim.step()
        gained = {c: sim.tenure(c) - start[c] for c in start}
        assert set(gained.values()) == {3 * n}


def test_cohort_cap_invariant_and_block_bound():
    """Model F: a block of 64 credentials admitted in one cohort holds at most
    ``cap`` seats at any time (Satz K1 with span 0), FIFO holds all of them."""
    sizes = (4, 4, 4, 4)
    peak = {}
    for model in ("A", "F"):
        sim = RS.Simulator(sizes, model=model, cap=1, cohort_rounds=40, admissions=16)
        for e in range(30):
            sim.arrive(e % 4, 0)
            sim.step()
        for r in range(4):
            for _ in range(16):
                sim.arrive(r, 2)
        best = 0
        for _ in range(200):
            sim.step()
            best = max(best, sum(sim.camp_region))
            if model == "F":
                assert sim.max_cohort_seats(exclude_founders=True) <= 1
        peak[model] = best
    assert peak["A"] == 16
    assert peak["F"] <= SEL.max_seats_for_span(0, 40, 1)


def test_f1_finite_wait_with_enough_cohorts():
    """F1 holds when new cohorts keep arriving and the pool is bounded
    (arrival rate below the rotation rate): every admitted credential gets a
    mandate within a bounded number of elections."""
    sim = RS.Simulator((4,), model="F", cap=1, cohort_rounds=20, admissions=1)
    for e in range(800):
        if e % 8 == 0:
            sim.arrive(0)
        sim.step()
    late = [m for m in sim.members if m.cid not in sim.founders and m.admitted_election < 700]
    assert late and all(m.first_mandate_election is not None for m in late)
    assert max(m.first_mandate_election - m.admitted_election for m in late) <= 100


def test_f1_counterexample_single_cohort():
    """Minimal assumption for F1: with only one cohort besides the genesis,
    cap 1 admits exactly one newcomer; all other founders stay in office
    (transitional) and the rest of the cohort waits without bound until a
    new cohort arrives."""
    sim = RS.Simulator((4,), model="F", cap=1, cohort_rounds=10 ** 6, admissions=8)
    for _ in range(8):
        sim.arrive(0)
    for _ in range(50):
        sim.step()
    newcomers = [m for m in sim.members if m.cid not in sim.founders]
    # cohort 0 contains founders and newcomers alike (cohort_rounds is huge):
    # nobody is replaced except through the cap, which is already exceeded
    assert sum(m.first_mandate_election is not None for m in newcomers) == 0
    sim2 = RS.Simulator((4,), model="F", cap=1, cohort_rounds=40, admissions=8)
    for _ in range(3):                          # leave the genesis cohort (rounds 0..39)
        sim2.step()
    for _ in range(8):
        sim2.arrive(0)                          # all admitted in one election -> one cohort
    for _ in range(100):
        sim2.step()
    elected = sum(m.first_mandate_election is not None for m in sim2.members if m.cid not in sim2.founders)
    assert elected == 1                       # one cohort -> one seat
    assert sim2.founder_seats() == 3           # transitional founders keep the rest
    for _ in range(3):                         # three new cohorts restore F1
        sim2.arrive(0)
        for _ in range(3):
            sim2.step()
    for _ in range(40):
        sim2.step()
    # every cohort, the genesis cohort included, is now at or below the cap:
    # the founders' transitional surplus is gone, rotation proceeds
    assert max(sim2.cohort_count.values()) == 1 and sim2.founder_seats() <= 1
    assert all(m.first_mandate_election is not None for m in sim2.members[-3:])


def test_metrics():
    assert RS.gini([1, 1, 1, 1]) == 0
    assert RS.gini([0, 0, 0, 4]) == pytest.approx(0.75)
    assert RS.hhi([1, 1, 1, 1]) == pytest.approx(0.25)
    assert RS.nakamoto({"a": 5, "b": 3, "c": 2}, 6) == 2
    assert RS.stride(10) % 10 and __import__("math").gcd(RS.stride(10), 10) == 1


def test_weighted_sortition_uses_capacity_and_picks_distinct_credentials(monkeypatch):
    sim = RS.Simulator((4,), model="weighted", k=2, admissions=3)
    weights = []

    def clock(weight):
        weights.append(weight)
        return 1 / weight

    monkeypatch.setattr(sim.rng, "expovariate", clock)
    for units in (1, 8, 4):
        sim.arrive(0, capacity_units=units)
    assert weights == []
    selected = [incoming for _, _, incoming in sim.step()]
    assert weights == [1, 8, 4]
    assert [sim.members[c].capacity_units for c in selected] == [8, 4]


@pytest.mark.parametrize("model", ["capped-sortition", "capped-weighted"])
def test_capped_lotteries_apply_cap_across_regions(model):
    sim = RS.Simulator((4, 4), model=model, cap=1, cohort_rounds=20, admissions=2, seed=7)
    sim.step()  # First admissions below are outside the genesis cohort.
    for region in (0, 1):
        sim.arrive(region, capacity_units=1)
        sim.arrive(region, capacity_units=8)
    changes = sim.step()
    assert len(changes) == 1
    assert sim.cohort_count == {0: 7, 1: 1}
    assert sim.members[changes[0][2]].region == 0


@pytest.mark.parametrize("units", [0, -1, 1.5, True])
def test_simulator_rejects_invalid_capacity(units):
    sim = RS.Simulator((4,), model="weighted")
    with pytest.raises(ValueError, match="positive integer"):
        sim.arrive(0, capacity_units=units)


@pytest.mark.parametrize("model", ["A", "B", "D", "F"])
def test_queue_compaction_does_not_change_decisions(model):
    """Compaction only drops entries that can never be valid again."""
    rng = random.Random(5)
    arr = {}
    for e in range(400):
        for _ in range(rng.randrange(0, 3)):
            arr.setdefault(e, []).append((rng.randrange(4), rng.choice((0, 1, 2)), rng.randrange(5, 60)))

    def run(compact_every):
        sim = RS.Simulator((4, 4, 4, 4), model=model, cap=1, cohort_rounds=60, admissions=2,
                           compact_every=compact_every)
        trace = []
        for e in range(400):
            for r, adv, stay in arr.get(e, ()):
                sim.arrive(r, adv, stay=stay)
            trace.append(tuple(sim.step()))
        return trace, sim.seats
    assert run(0) == run(7)
