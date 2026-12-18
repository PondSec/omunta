from omunta.core.aq7 import min_blocking
from tools.v32.rot_compare import RULES, arrivals_for, measure
from tools.v32.rot_horizon import row


def test_308_seat_horizon_and_blocking_threshold():
    baseline = row(308, 1, 2016)
    assert baseline["full_diversity_weeks"] == 307
    assert baseline["founders_out_weeks"] == 308
    assert baseline["aq7_min_blocking"] == min_blocking(44) == 93
    assert baseline["k1_seats_of_group_admitted_within_one_week"] == 2
    short_window = row(308, 8, 288)
    assert short_window["full_diversity_weeks"] == 5.43
    assert short_window["one_week_k1_below_aq7_min_blocking"]
    assert row(64, 1, 2016)["aq7_min_blocking"] is None


def test_comparison_reuses_arrivals_and_accounts_for_every_submission():
    arrivals = arrivals_for(4, 11)
    rows = [measure((4,) * 7, 4, 11, arrivals, rule) for rule in RULES]
    assert len({result["arrival_sha256"] for result in rows}) == 1
    assert {result["admitted"] for result in rows} == {len(arrivals)}
    for result in rows:
        assert result["served"] + result["unelected"] == len(arrivals)
        assert (result["longest_pending_wait_elections"] is None) == (result["unelected"] == 0)
    assert rows[-1] == measure((4,) * 7, 4, 11, arrivals, RULES[-1])


def test_wait_starts_at_submission_even_with_admission_backlog():
    result = measure((4,) * 7, 1, 11, [(1, 0, 1)] * 3, "A")
    assert result["served"] == 3
    # Two elections in the admission backlog and two more in the seat queue.
    assert result["longest_observed_completed_wait_elections"] == 4
    assert result["longest_pending_wait_elections"] is None

    pending = measure((4,) * 7, 1, 11, [(100, 0, 1)] * 3, "A")
    assert pending["admitted"] == 1 and pending["unelected"] == 2
    assert pending["longest_pending_wait_elections"] == 0
