"""v0.22 research models: beacon, availability, censorship, participation, aliases, economics."""
import random

import pytest

from omunta.core import params as P
from omunta.research import aliases, availability as A, beacon as B, censorship, economics, participation as PT


def test_beacon_reveals_are_checked_and_degrade_visibly():
    seats = ["g0", "g1", "g2", "g3"]
    secrets = {s: bytes([i]) * 32 for i, s in enumerate(seats)}
    commits = {s: B.commit("c", 5, s, r) for s, r in secrets.items()}
    v, status, used = B.beacon("c", 5, commits, secrets, b"p", 3)
    assert status == "ok" and used == seats
    bad = dict(secrets, g1=b"x" * 32)
    v2, status2, used2 = B.beacon("c", 5, commits, bad, b"p", 3)
    assert status2 == "ok" and "g1" not in used2 and v2 != v
    v3, status3, _ = B.beacon("c", 5, commits, {"g0": secrets["g0"]}, b"p", 3)
    assert status3 == "degraded"


def test_assignment_is_deterministic_and_verifiable():
    nodes = [f"n{i}" for i in range(28)]
    assert B.assign(b"v" * 32, 9, nodes, 4) == B.assign(b"v" * 32, 9, list(reversed(nodes)), 4)
    assert len(set(B.assign(b"v" * 32, 9, nodes, 4))) == 4


def test_single_withholder_bias_is_bounded():
    r = B.withholding_bias(400, 28, 4, 1, 1)
    assert r["fair_share"] == pytest.approx(4 / 28)
    # one withholder can at most pick the better of two outcomes per epoch
    assert r["biased_share"] <= 1 - (1 - r["fair_share"]) ** 2 + 0.05
    assert r["biased_share"] > r["honest_share"]


def test_fairness_includes_joiners_and_mixed_mode_bounds_starvation():
    pure = B.fairness(200, 4, 4, 28, {50: 4})
    mixed = B.fairness(200, 4, 4, 28, {50: 4}, mode="mixed")
    assert pure["joiner_rate_mean"] == pytest.approx(pure["initial_rate_mean"], rel=0.35)
    assert mixed["longest_unassigned_max"] < pure["longest_unassigned_max"]


def rep(obs, ok=True, ref=True, group=None):
    return {"observer": obs, "group": group or obs, "target_ok": ok, "reference_ok": ref}


@pytest.mark.parametrize("reports,expected", [
    ([], "observers-unavailable"),
    ([rep("a")], "insufficient-coverage"),
    ([rep("a"), rep("b"), rep("c")], "up"),
    ([rep("a", False), rep("b", False), rep("c", False)], "down"),
    ([rep("a", False, False), rep("b", False, False), rep("c")], "partition"),
    ([rep("a", True), rep("b", False), rep("c", True, group="a")], "insufficient-coverage"),
    ([rep("a", True), rep("b", False), rep("c", True), rep("d", False)], "disputed"),
])
def test_availability_classes(reports, expected):
    assert A.classify_period(reports, assigned_observers={"a", "b", "c", "d"}, quorum=3, min_observers=3) == expected


def test_silence_is_never_success_and_maintenance_is_budgeted():
    q = A.qualification(["insufficient-coverage"] * 100, [(0, 0)] * 100)
    assert not q["qualified"] and q["availability"] is None and q["task_success"] is None
    good = A.qualification(["up"] * 98 + ["maintenance"] * 2, [(1, 1)] * 100)
    assert good["qualified"]
    abuse = A.qualification(["up"] * 80 + ["maintenance"] * 20, [(1, 1)] * 100)
    assert not abuse["qualified"]
    assert A.classify_tasks(0, 0) == "no-demand"


def test_censorship_bounds_and_blocking_set():
    honest = censorship.simulate(4, 3, 1)
    assert honest["never"] == 0 and honest["max_views"] < 30
    receipts = censorship.simulate(4, 3, 1, item="receipt", rule=False)
    assert 0.15 < receipts["loss_share"] < 0.35
    assert censorship.simulate(4, 3, 1, item="receipt", rule=True)["loss_share"] == 0
    blocked = censorship.simulate(4, 3, 2)
    assert blocked["included"] == 0 and blocked["never"] == blocked["trials"]


def test_open_participation_join_earn_claim_exit_conserves():
    p = PT.Participation(capacity=32)
    bonds = 0
    for i in range(28):
        p.register(f"g{i}", PT.BOND, 0)
        bonds += PT.BOND
        for _ in range(PT.WINDOW):
            p.observe(f"g{i}", "up")
    p.update(1)
    assert len(p.eligible()) == 28
    p.register("new", PT.BOND, 100)
    bonds += PT.BOND
    with pytest.raises(ValueError):
        p.register("new", PT.BOND, 100)
    rng = random.Random(1)
    got = 0
    for step in range(101, 600):
        if step < 100 + PT.WINDOW + 1:
            p.observe("new", "up")
        p.update(step)
        chosen = p.round(step, rng.randbytes(32), 2_000_000_000 // 2, 4, delivered=set(p.eligible()))
        got += "new" in chosen
    assert p.nodes["new"].state == "eligible" and got > 0 and p.nodes["new"].earned > 0
    assert p.claim("new") > 0
    p.exit("new", 700)
    p.update(700 + PT.LOCK)
    assert p.nodes["new"].bond == 0 and p.conserved(bonds)


def test_alias_concentration_matches_admission_rights():
    r = aliases.assignment_share(28, 1500, 4, 400)
    assert r["expected"] == pytest.approx(1500 / 1528, abs=1e-4) and r["alias_share"] > 0.95
    capped = aliases.assignment_share(28, 1500, 4, 400, capacity=256)
    assert capped["honest_admitted"] == 0           # FIFO capacity can be captured by early aliases
    fair = aliases.assignment_share(28, 1500, 4, 400, capacity=256, alias_first=False)
    assert fair["honest_admitted"] == 28 and fair["alias_share"] < 0.95


def test_economics_cap_epochs_and_zero_issuance_after_epoch_30():
    rows = economics.epoch_rows()
    assert rows[-1]["cumulative_supply_atoms"] == P.MAX_SUPPLY_ATOMS
    assert rows[30]["reward_per_slot_atoms"] > 0 and rows[31]["reward_per_slot_atoms"] == 0
    post = economics.operate(31, guardians=16, full_nodes=28, tasks=4, tx_per_day=0, fee_per_tx=0.001,
                             service_omunta_per_day=0, recycle_pool_omt=0)
    assert post["full_node_omunta_per_year"] == 0 and not post["new_issuance"]
    shared = economics.operate(31, guardians=16, full_nodes=28, tasks=4, tx_per_day=100_000, fee_per_tx=0.001,
                               service_omunta_per_day=10, recycle_pool_omt=0, fee_share_full_percent=30)
    assert shared["full_node_omunta_per_year"] > 0
