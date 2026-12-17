"""Profile v26-decentralized: parameters pinned to the genesis, isolation of
old profiles, CLI genesis, and the cap/geometry rule."""
import pytest

from ocgp_world import World
from omunta import devnet
from omunta.core import genesis as G, params as P, pq
from omunta.core.codec import Reject
from omunta.core.registry import Registry


def test_defaults_and_wire():
    p = P.cooperative(15, profile="v26-decentralized")
    assert (p.cohort_rounds, p.cohort_seat_cap) == (2016, 1)
    w = p.wire()
    assert w["cohort_rounds"] == 2016 and w["cohort_seat_cap"] == 1
    # v26 keeps every v25 guarantee: reserve obligations and the open service pool
    assert p.reserve_obligations and p.open_service and p.cooperative and p.cohort_cap
    assert P.parse(w) == p


def test_old_profiles_do_not_carry_cohort_fields():
    for prof in ("v23-cooperative", "v24-open", "v24-objective", "v25-secure"):
        p = P.cooperative(15, profile=prof)
        assert "cohort_rounds" not in p.wire() and not p.cohort_cap
        with pytest.raises(Reject):
            P.Params(**{**p.wire(), "cohort_rounds": 2016, "cohort_seat_cap": 1})


@pytest.mark.parametrize("field,value", [("cohort_rounds", 0), ("cohort_rounds", P.V26_MAX_COHORT_ROUNDS + 1),
                                         ("cohort_seat_cap", 0), ("cohort_seat_cap", 65)])
def test_parameter_ranges(field, value):
    with pytest.raises(Reject):
        P.cooperative(15, profile="v26-decentralized", **{field: value})


def test_missing_field_rejected_on_parse():
    w = P.cooperative(15, profile="v26-decentralized").wire()
    del w["cohort_seat_cap"]
    with pytest.raises(Reject):
        P.parse(w)


def test_parameters_are_bound_into_the_genesis_fingerprint():
    ops = devnet.make_operators([4])
    roster = [dict(service_key=pq.public_key(pq.new_seed()), payout_key=pq.public_key(pq.new_seed()))]
    fps = set()
    for W, cap in ((2016, 1), (2017, 1), (288, 1)):
        p = P.cooperative(15, profile="v26-decentralized", cohort_rounds=W, cohort_seat_cap=cap,
                          qualification_min_rounds=0, qualification_min_tasks=0)
        decl = [o.declaration("omunta-devnet") for o in ops]
        g = G.assemble("omunta-devnet", p, 1000, decl, "00" * 32, full_rewards=roster)
        again = G.assemble("omunta-devnet", p, 1000, decl, "00" * 32, full_rewards=roster)
        assert G.fingerprint(g) == G.fingerprint(again)          # deterministic
        fps.add(G.fingerprint(g))
        assert G.validate(g)["chain"] == G.fingerprint(g)
    assert len(fps) == 3                                           # every parameter changes the chain id


def test_cap_must_stay_below_min_blocking():
    # [4]: min_blocking 2 -> cap 1 allowed, cap 2 rejected
    World((4,), profile="v26-decentralized", cohort_seat_cap=1)
    with pytest.raises(Reject, match="minimum blocking"):
        World((4,), profile="v26-decentralized", cohort_seat_cap=2)
    # [4,4,4,4]: min_blocking 4 -> cap 3 allowed
    World((4, 4, 4, 4), profile="v26-decentralized", cohort_seat_cap=3)
    with pytest.raises(Reject, match="minimum blocking"):
        World((4, 4, 4, 4), profile="v26-decentralized", cohort_seat_cap=4)


def test_no_founder_flag_and_genesis_cohort_is_ordinary():
    w = World((4,), profile="v26-decentralized")
    members = w.reg.s["ocgp"]["members"]
    assert all(m["admitted"] == 0 for m in members.values())
    assert all(set(m) <= {"region", "admitted", "queue_since", "mandate_since", "mandates", "overdue",
                          "revoke_pending", "service_op", "cooldown_until"} for m in members.values())


def test_cli_builds_v26_genesis_with_pinned_cohort_parameters(tmp_path):
    import json
    import subprocess
    import sys
    out = subprocess.check_output([sys.executable, "-m", "omunta.cli", "devnet", "init", "--dir", str(tmp_path / "net"),
                                   "--sizes", "4", "--full-nodes", "1", "--profile", "v26-decentralized",
                                   "--round-seconds", "2", "--cohort-rounds", "40", "--cohort-seat-cap", "1",
                                   "--qualification-min-rounds", "0", "--qualification-min-tasks", "0"],
                                  env={**__import__("os").environ})
    state = json.loads(out)
    g = json.load(open(tmp_path / "net" / state["nodes"][0] / "genesis.json"))
    assert g["params"]["profile"] == "v26-decentralized"
    assert g["params"]["cohort_rounds"] == 40 and g["params"]["cohort_seat_cap"] == 1
    Registry(g)
