"""v0.28 profile ``v28-q7``: binding of the Q7 rule to genesis, configuration
digest and signed messages; isolation of all other profiles; certificate
checks with real ML-DSA signatures (positive and negative, both rules)."""
import json
import os
import subprocess
import sys

import pytest

from ocgp_world import World
from omunta import devnet, snapshot
from omunta.core import genesis as G, messages as M, params as P, pq
from omunta.core.certs import ConfigView, check_qc, check_ready, check_sigs, qc_message, ready_message
from omunta.core.codec import H, Reject
from omunta.core.quorum import AQ7, DUAL, Q7, Geometry, geometry
from omunta.core.registry import REGISTRY, Registry

SEVEN = (4,) * 7


def q7_world(**kw):
    kw.setdefault("cohort_rounds", 40)
    return World(SEVEN, full=0, profile="v28-q7", **kw)


# ------------------------------------------------------------------ profile
def test_v28_q7_profile_equals_v26_except_rule():
    a = P.cooperative(15, profile="v28-q7").wire()
    b = P.cooperative(15, profile="v26-decentralized").wire()
    assert a.pop("profile") == "v28-q7" and b.pop("profile") == "v26-decentralized"
    assert a == b                      # economics, admission, cohort cap, election policy unchanged
    p = P.cooperative(15, profile="v28-q7")
    assert p.quorum_rule == Q7 and p.cohort_cap and p.reserve_obligations and p.open_service
    assert P.parse(p.wire()) == p
    for prof in P.PROFILES:
        if prof != "v28-q7":
            assert P.Params.__dataclass_fields__ and (prof in P.Q7_PROFILES) is False


def test_cooperative_genesis_rules_by_profile():
    # every AQ7 profile (also the later delivery-batch profile) needs 7 regions x n seats
    special = {"v28-q7": Q7, **{prof: AQ7 for prof in P.AQ7_PROFILES}}
    assert special.keys() <= set(P.COOP_PROFILES)
    for prof in P.COOP_PROFILES:
        if prof in special:
            assert World(SEVEN, full=0, profile=prof).reg.geometry.rule == special[prof]
            continue
        w = World((4, 4, 4), full=0, profile=prof)
        assert w.reg.geometry.rule == DUAL
        assert "quorum" not in w.reg.config().wire()
    assert Registry(devnet.make_genesis(devnet.make_operators([4]))).geometry.rule == DUAL


def test_unknown_profile_is_rejected():
    w = q7_world()
    g = json.loads(json.dumps(w.genesis))
    g["params"]["profile"] = "v28-q8"
    with pytest.raises(Reject, match="parameter|profile"):
        G.validate(g)


@pytest.mark.parametrize("sizes", [(4,) * 6, (4,) * 8, (4, 4, 4, 4, 4, 4, 3), (5, 4, 4, 4, 4, 4, 3), (4,)])
def test_q7_genesis_needs_exactly_seven_by_four(sizes):
    ops = devnet.make_operators(list(sizes))
    with pytest.raises(Reject, match="exactly 7 regions with 4 seats"):
        devnet.make_genesis(ops, params=P.cooperative(15, profile="v28-q7"), start_unix=1000, full_rewards=[])


def test_rule_is_bound_into_genesis_and_configuration():
    w = q7_world()
    reg = w.reg
    cfg = reg.config()
    assert reg.geometry.rule == Q7 and cfg.wire()["quorum"] == Q7
    # the same seats and keys under the dual rule give a different digest
    twin = ConfigView(cfg.version, Geometry(cfg.geometry.regions), cfg.keys, cfg.eligible)
    assert twin.digest != cfg.digest and "quorum" not in twin.wire()
    assert twin.geometry.digest != cfg.geometry.digest
    # changing the profile in genesis changes the chain id
    g = json.loads(json.dumps(w.genesis))
    g["params"]["profile"] = "v26-decentralized"
    parsed = G.validate(g)
    assert parsed["chain"] != reg.chain and parsed["geometry"].rule == DUAL


def test_dual_bytes_and_digests_are_historical():
    """The dual configuration wire has no new field and the digests use the
    pre-v0.28 formulas (compat fixtures in tests/v25, tests/v26 replay full
    histories byte-identically on top of this)."""
    regions = {f"r{i}": [f"r{i}-g{j}" for j in range(4)] for i in range(3)}
    g = geometry(regions)
    assert g.digest == H(["OMUNTA/v0.19/geometry", g.wire()])
    ops = devnet.make_operators([4, 4, 4])
    reg = Registry(devnet.make_genesis(ops))
    cfg = reg.config()
    assert set(cfg.wire()) == {"version", "geometry", "keys", "eligible"}
    assert cfg.digest == H([M.PROTOCOL, "config", {"version": cfg.version, "geometry": cfg.geometry.wire(),
                                                    "keys": [[s, k] for s, k in cfg.keys],
                                                    "eligible": sorted(cfg.eligible)}])


# ------------------------------------------------------------- certificates
def _qc(w, cfg, seats, *, seeds=None, value="ab" * 32, step=0, parent=None, obj=REGISTRY):
    parent = parent or w.reg.head
    q = dict(chain=w.chain, obj=obj, step=step, parent=parent, version=cfg.version, config=cfg.digest, view=0,
             phase="commit", value=value)
    m = qc_message(q)
    seeds = seeds or w.seat_seeds(w.reg.config())
    q["sigs"] = [[s, pq.sign(seeds[s], m)] for s in sorted(seats)]
    return q


def _check(w, q, cfg):
    return check_qc(q, cfg, chain=w.chain, obj=REGISTRY, step=0, parent=w.reg.head, phase="commit")


def _live(missing):
    return sorted(f"r{i}-g{j}" for i in range(7) for j in range(4) if j >= missing[i])


def test_q7_accepts_222_and_dual_twin_rejects_same_signers():
    w = q7_world()
    cfg = w.reg.config()
    twin = ConfigView(cfg.version, Geometry(cfg.geometry.regions), cfg.keys, cfg.eligible)
    live = _live((2, 2, 2, 0, 0, 0, 0))
    _check(w, _qc(w, cfg, live), cfg)
    with pytest.raises(Reject, match="quorum rule"):
        _check(w, _qc(w, twin, live), twin)
    # 3+3+1+1: dual floor accepts, q7 refuses
    live = _live((3, 3, 1, 1, 0, 0, 0))
    _check(w, _qc(w, twin, live), twin)
    with pytest.raises(Reject, match="quorum rule"):
        _check(w, _qc(w, cfg, live), cfg)


def test_wrong_profile_binding_in_both_directions():
    w = q7_world()
    cfg = w.reg.config()
    twin = ConfigView(cfg.version, Geometry(cfg.geometry.regions), cfg.keys, cfg.eligible)
    full = sorted(cfg.eligible)
    with pytest.raises(Reject, match="certificate configuration"):
        _check(w, _qc(w, twin, full), cfg)        # dual-bound certificate in a q7 network
    with pytest.raises(Reject, match="certificate configuration"):
        _check(w, _qc(w, cfg, full), twin)        # q7-bound certificate under a dual configuration
    # READY likewise binds the new configuration digest (and so the rule)
    m = ready_message(w.chain, 0, w.reg.head, "ab" * 32, cfg)
    seeds = w.seat_seeds(cfg)
    sigs = [[s, pq.sign(seeds[s], m)] for s in full]
    check_ready(sigs, cfg, chain=w.chain, step=0, parent=w.reg.head, value="ab" * 32)
    with pytest.raises(Reject, match="invalid signature"):
        check_ready(sigs, twin, chain=w.chain, step=0, parent=w.reg.head, value="ab" * 32)


def test_negative_signature_sets():
    w = q7_world()
    cfg = w.reg.config()
    live = _live((2, 2, 2, 0, 0, 0, 0))
    q = _qc(w, cfg, live)
    dup = dict(q, sigs=q["sigs"] + q["sigs"][:1])
    with pytest.raises(Reject, match="duplicate or unsorted"):
        _check(w, dup, cfg)
    unsorted = dict(q, sigs=list(reversed(q["sigs"])))
    with pytest.raises(Reject, match="duplicate or unsorted"):
        _check(w, unsorted, cfg)
    seeds = dict(w.seat_seeds(cfg))
    seeds["r3-g0"] = seeds["r4-g0"]                # foreign key for a seat
    with pytest.raises(Reject, match="invalid signature"):
        _check(w, _qc(w, cfg, live, seeds=seeds), cfg)
    stranger = dict(q, sigs=q["sigs"] + [["r9-g0", q["sigs"][0][1]]])
    with pytest.raises(Reject):
        _check(w, stranger, cfg)
    with pytest.raises(Reject, match="certificate value"):
        check_qc(q, cfg, chain=w.chain, obj=REGISTRY, step=0, parent=w.reg.head, phase="commit", value="cd" * 32)
    with pytest.raises(Reject, match="certificate instance"):
        check_qc(q, cfg, chain=w.chain, obj=REGISTRY, step=1, parent=w.reg.head, phase="commit")
    with pytest.raises(Reject, match="certificate configuration"):
        _check(w, dict(q, version=1), cfg)
    # signatures are verified before the quorum decision: 22 valid + 1 bad fails
    bad = dict(q, sigs=[[s, sig if s != "r6-g3" else q["sigs"][0][1]] for s, sig in q["sigs"]])
    with pytest.raises(Reject, match="invalid signature"):
        _check(w, bad, cfg)
    # 2+2+2+2 missing: valid signatures, but not a q7 quorum
    with pytest.raises(Reject, match="quorum rule"):
        _check(w, _qc(w, cfg, _live((2, 2, 2, 2, 0, 0, 0))), cfg)


def test_ineligible_seat_does_not_count_and_geometry_does_not_shrink():
    w = q7_world()
    cfg = w.reg.config()
    reduced = ConfigView(cfg.version, cfg.geometry, cfg.keys, frozenset(cfg.eligible - {"r3-g0", "r3-g1"}))
    assert reduced.geometry.n == 28                        # banned/failed seats stay in the denominator
    live = _live((2, 2, 2, 0, 0, 0, 0))
    with pytest.raises(Reject, match="not eligible"):
        _check(w, _qc(w, reduced, live), reduced)
    assert reduced.capacity() and reduced.geometry.satisfied(reduced.eligible)
    # 2+2+2 failed on top of the two ineligible r3 seats leaves 20 signers, score 7: no quorum
    ok = [s for s in live if s not in ("r3-g0", "r3-g1")]
    with pytest.raises(Reject, match="quorum rule"):
        _check(w, _qc(w, reduced, ok), reduced)
    assert check_sigs(reduced, _qc(w, reduced, ok)["sigs"],
                      qc_message(dict(_qc(w, reduced, ok), sigs=None))) == set(ok)


# ----------------------------------------------------------------- snapshot
def test_snapshot_config_wire_binds_rule():
    w = q7_world()
    cfg = w.reg.config()
    back = snapshot.config_from_wire(cfg.wire())
    assert back == cfg and back.digest == cfg.digest
    stripped = {k: v for k, v in cfg.wire().items() if k != "quorum"}
    assert snapshot.config_from_wire(stripped).digest != cfg.digest
    with pytest.raises(Reject):
        snapshot.config_from_wire(dict(cfg.wire(), quorum="dual"))      # non-canonical
    with pytest.raises(Reject):
        snapshot.config_from_wire(dict(cfg.wire(), quorum="q8"))
    with pytest.raises(Reject):
        snapshot.config_from_wire(dict(stripped, quorum=Q7, extra=1))


# ------------------------------------------------------------- diagnostics
def test_analysis_reports_unsupported_instead_of_wrong_numbers():
    w = q7_world()
    a = w.reg.geometry.analysis()
    assert a["quorum_rule"] == Q7 and a["regional_threshold"] is None and a["local_thresholds"] is None
    assert a["combined_min_conflict_keys"] == 10 and a["min_blocking_keys"] == 8
    assert "regional_threshold" in a["unsupported"]
    from omunta.econ import concentration
    prof = concentration.quorum_profile(w.reg.geometry)
    assert prof["regional_threshold"] is None and prof["max_non_quorum"] == 20 and prof["min_blocking_keys"] == 8
    assert all(r["live_without_region"] for r in prof["region_loss"])
    from omunta.ocgp import security
    assert security.bounds(w.reg.geometry)["min_quorum_size"] == 19
    with pytest.raises(Reject, match="nicht unterstützt"):
        w.reg.geometry.regional  # noqa: B018


def test_admission_tag_limit_unchanged_by_rule():
    w = q7_world()
    d = World(SEVEN, full=0, profile="v26-decentralized", cohort_rounds=40)
    assert w.reg._tag_limit() == d.reg._tag_limit() == 5
    # cohort cap check of v26 still holds against the larger q7 blocking bound
    assert w.reg.params.cohort_seat_cap < w.reg.geometry.min_blocking_keys()


def test_cli_devnet_builds_q7_genesis(tmp_path):
    env = dict(os.environ)
    out = subprocess.check_output([sys.executable, "-m", "omunta.cli", "devnet", "init", "--dir", str(tmp_path / "net"),
                                   "--sizes", "4,4,4,4,4,4,4", "--full-nodes", "0", "--profile", "v28-q7",
                                   "--round-seconds", "2", "--qualification-min-rounds", "0",
                                   "--qualification-min-tasks", "0"], env=env)
    state = json.loads(out)
    assert state["profile"] == "v28-q7" and len(state["nodes"]) == 28
    g = json.load(open(tmp_path / "net" / state["nodes"][0] / "genesis.json"))
    assert Registry(g).geometry.rule == Q7
    bad = subprocess.run([sys.executable, "-m", "omunta.cli", "devnet", "init", "--dir", str(tmp_path / "bad"),
                          "--sizes", "4,4,4,4", "--full-nodes", "0", "--profile", "v28-q7"], env=env,
                         capture_output=True, text=True)
    assert bad.returncode != 0 and "exactly 7 regions" in (bad.stderr + bad.stdout)
