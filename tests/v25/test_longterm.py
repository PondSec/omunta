"""Long-term economic simulation (tools/v25/longterm_sim.py): exact supply and reserve invariants."""
import importlib.util
import os

from omunta.core import params as P

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location("longterm_sim", os.path.join(ROOT, "tools", "v25", "longterm_sim.py"))
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)


def test_full_emission_reaches_the_cap_exactly():
    end = P.last_rewarded_slot() + 1
    assert P.scheduled_between(0, end) == P.MAX_SUPPLY_ATOMS
    g, f = S.guardian_budget(0, end)
    assert g + f == P.MAX_SUPPLY_ATOMS
    assert P.reward(end) == 0


def test_reserve_never_releases_into_bound_obligations():
    # simulate() asserts issued + unissued == scheduled, locked == sum(buckets) and locked >= bound every day
    out = S.simulate("none", 400, sample_every=50)
    last = out["final"]
    assert last["issued"] + last["unissued"] == last["scheduled"]
    assert 0 < last["current_epoch_bound"] <= last["bound"] <= last["guardian_locked"]
    # after 180 days the first buckets mature; matured + locked equals 46 % of everything earned
    assert last["matured"] > 0
    assert last["matured"] + last["guardian_locked"] == last["earned"] * 46 // 100


def test_without_fees_the_reserve_goes_to_zero_after_the_last_emission():
    days = (P.last_rewarded_slot() + 1) // S.L + S.LOCK_DAYS + 5
    out = S.simulate("none", days, sample_every=10 ** 9)
    assert out["final"]["guardian_locked"] == 0
    assert out["final"]["issued"] <= P.MAX_SUPPLY_ATOMS


def test_confiscation_moves_the_whole_locked_reserve_once():
    out = S.simulate("very_low", 60, confiscate_day=30, sample_every=1)
    day30 = next(r for r in out["rows"] if r["day"] == 30)
    assert day30["guardian_locked"] == 0
    assert out["confiscated_pool"] > 0
