"""ECON-001: halving and reserve scenarios beyond the first halving.

* every halving boundary and the end of emission, exact sums against a brute
  force over the boundary windows;
* the 46 % reserve under cumulative rounding with credits from every halving
  era down to 1-atom rewards: no atom lost or created;
* the certified registry across the second halving and the end of emission
  (reward 0): scheduled = issued + unissued and the money identity hold at
  every step, nothing is burned, replay restores the same state.
"""
from hypothesis import given, settings, strategies as st

from helpers import Driver
from omunta.core import messages as M, params as P, pq
from omunta.core.registry import REGISTRY, step_value
from omunta.ledger import Ledger
from test_econ_conservation import money

HALVINGS = P.INITIAL_REWARD.bit_length()


def test_every_halving_boundary_and_end_of_emission():
    for k in range(1, HALVINGS + 1):
        b = k * P.HALVING_INTERVAL
        assert P.reward(b) == P.reward(b - 1) >> 1
        assert P.scheduled_between(b - 5, b + 5) == sum(P.reward(s) for s in range(b - 5, b + 5))
    end = P.last_rewarded_slot()
    assert P.scheduled_between(0, end + 1) == P.cap() == P.MAX_SUPPLY_ATOMS
    assert P.scheduled_between(end + 1, end + 10 ** 9) == 0
    assert P.reward(end) == 1 and end + 1 == HALVINGS * P.HALVING_INTERVAL


def test_issued_share_after_30_years_and_era_lengths():
    """One era is 420,420 rounds of 300 s = 1,459.8 days. After 30 years
    (365.25 days each) 7 eras are complete and the 8th is in progress."""
    rounds_30y = 30 * 36525 * 288 // 100
    eras, rest = divmod(rounds_30y, P.HALVING_INTERVAL)
    assert (eras, P.HALVING_INTERVAL * 300 // 86_400) == (7, 1459)
    issued = P.scheduled_between(0, rounds_30y)
    assert issued == P.MAX_SUPPLY_ATOMS - P.scheduled_between(rounds_30y, P.last_rewarded_slot() + 1)
    assert issued == 1_671_867_187_500_000                     # 99.42 % of the cap within 30 years


@settings(max_examples=300, deadline=None)
@given(st.lists(st.tuples(st.integers(0, HALVINGS), st.integers(1, 100)), min_size=1, max_size=60))
def test_reserve_cumulative_rounding_over_all_eras(credits):
    """Credits taken from random halving eras (share 1..100 % of the reward,
    1-atom rewards included): the locked parts always sum to
    floor(total * 46 / 100) and locked + available equals every credit."""
    earned = locked = 0
    for era, share in credits:
        r = P.reward(min(era * P.HALVING_INTERVAL, P.last_rewarded_slot()))
        amount = max(1, r * share // 100)
        part = P.reserve_part(earned, amount)
        assert 0 <= part <= amount
        earned += amount
        locked += part
        assert locked == earned * P.RESERVE_PERCENT // 100
    assert earned - locked == earned - earned * 46 // 100


def test_one_atom_credits_lock_every_reserve_atom_eventually():
    earned = locked = 0
    for _ in range(100):
        locked += P.reserve_part(earned, 1)
        earned += 1
    assert locked == 46


def _stepper(d, ledger, records, scheduled):
    def step(**kw):
        b = d.body(**kw)
        cfg = d.reg.config()
        value = step_value(b)
        message = M.vote(d.chain, REGISTRY, b["step"], b["parent"], cfg.version, cfg.digest, 0, "commit", value)
        sigs = [[seat, pq.sign(d.seed_of_seat_key(cfg, seat), message)] for seat in sorted(cfg.eligible)]
        qc = dict(chain=d.chain, obj=REGISTRY, step=b["step"], parent=b["parent"], version=cfg.version,
                  config=cfg.digest, view=0, phase="commit", value=value, sigs=sigs)
        record = {"body": b, "qc": qc, "ready": None}
        ledger._apply_registry(record)
        records.append(record)
        if b["round"] is not None:
            d.slot = b["round"]["slot"]
            scheduled[0] += P.reward(d.slot)
        s = d.reg.s
        assert s["scheduled"] == s["issued"] + s["unissued"] == scheduled[0]
        lhs, rhs = money(d.reg)
        assert lhs == rhs
        supply = ledger.supply()
        assert supply["sum"] == supply["issued"] and supply["burned"] == 0
    return step


def test_registry_conservation_across_second_halving_and_end_of_emission(tmp_path):
    d = Driver((4,), params=P.accelerated())
    ledger = Ledger(d.g)
    d.reg = ledger.reg
    records, scheduled = [], [0]
    step = _stepper(d, ledger, records, scheduled)
    step()
    step(slot=2 * P.HALVING_INTERVAL - 2)
    for i in range(4):
        step(seats=sorted(d.reg.config().eligible)[:3] if i % 2 else None)
    assert P.reward(d.slot) == P.INITIAL_REWARD >> 2
    end = P.last_rewarded_slot()
    step(slot=end - 1)
    for i in range(5):                                        # last two rewarded rounds, then reward 0
        step(seats=sorted(d.reg.config().eligible)[:2] if i == 1 else None)
    assert P.reward(d.slot) == 0 and d.slot > end
    issued_at_end = d.reg.s["issued"] + d.reg.s["unissued"]
    step()
    assert d.reg.s["issued"] + d.reg.s["unissued"] == issued_at_end    # no emission after the last slot
    replay = Ledger(d.g, str(tmp_path / "replay.sqlite"))
    for record in records:
        replay._apply_registry(record)
    try:
        assert replay.reg.s == ledger.reg.s and replay.supply() == ledger.supply()
        replay.reg.check_invariants()
    finally:
        replay.close()
