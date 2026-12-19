"""v0.32 profile ``v32-adaptive-q7``: rule binding, isolation from v28-q7 and
all other profiles, certificates with real ML-DSA signatures."""
import asyncio
import json
from hashlib import sha3_256
from io import BytesIO

import pytest

from ocgp_world import World
from omunta import devnet, snapshot
from omunta.core import genesis as G, params as P, pq
from omunta.core.certs import ConfigView, check_qc, qc_message
from omunta.core.codec import H, MAX_WIRE, Reject, encode
from omunta.core.quorum import AQ7, DUAL, Q7, Geometry, geometry
from omunta.core.registry import REGISTRY, Registry
from omunta.ocgp.transition import capacity_diagnosis
from omunta.http import HTTPError, Request
from omunta.node.api import build
from omunta.node.daemon import load_genesis
from omunta.node.logic import NodeLogic


def aq7_world(n=4, *, profile="v32-adaptive-q7", **kw):
    kw.setdefault("cohort_rounds", 40)
    # delivery receipts carry up to N+1 ML-DSA signatures; the 2 MiB frame allows
    # delivery_task_bound(56) = 2 tasks per round (scaling finding, docs/v32/aq7/SCALING.md)
    if n >= 8:
        kw.setdefault("tasks", 1)
    return World((n,) * 7, full=0, profile=profile, **kw)


def test_profile_equals_v28_except_rule():
    a = P.cooperative(15, profile="v32-adaptive-q7").wire()
    b = P.cooperative(15, profile="v28-q7").wire()
    assert a.pop("profile") == "v32-adaptive-q7" and b.pop("profile") == "v28-q7"
    assert a == b
    p = P.cooperative(15, profile="v32-adaptive-q7")
    assert p.quorum_rule == AQ7 and p.cohort_cap and p.reserve_obligations
    assert P.parse(p.wire()) == p
    assert {"v32-adaptive-q7", P.AQ7_BATCH_PROFILE, P.POCC_PROFILE} <= set(P.AQ7_PROFILES)
    assert all(P.cooperative(15, profile=name).quorum_rule == AQ7 for name in P.AQ7_PROFILES)
    assert not set(P.AQ7_PROFILES) & set(P.Q7_PROFILES)


@pytest.mark.parametrize("sizes", [(4,) * 6, (4,) * 8, (4,) * 6 + (8,), (6,) * 7, (5,) * 7])
def test_aq7_genesis_needs_seven_equal_multiples_of_four(sizes):
    ops = devnet.make_operators(list(sizes))
    with pytest.raises(Reject, match="aq7 needs exactly 7 regions"):
        devnet.make_genesis(ops, params=P.cooperative(15, profile="v32-adaptive-q7"), start_unix=1000,
                            full_rewards=[])


def test_rule_bound_into_genesis_config_and_digest_domain():
    w = aq7_world(4)
    cfg = w.reg.config()
    assert w.reg.geometry.rule == AQ7 and cfg.wire()["quorum"] == AQ7
    q7twin = ConfigView(cfg.version, Geometry(cfg.geometry.regions, Q7), cfg.keys, cfg.eligible)
    dual = ConfigView(cfg.version, Geometry(cfg.geometry.regions), cfg.keys, cfg.eligible)
    assert len({cfg.digest, q7twin.digest, dual.digest}) == 3
    assert len({cfg.geometry.digest, q7twin.geometry.digest, dual.geometry.digest}) == 3
    g = json.loads(json.dumps(w.genesis))
    g["params"]["profile"] = "v28-q7"
    parsed = G.validate(g)
    assert parsed["chain"] != w.reg.chain and parsed["geometry"].rule == Q7


def test_aq7_genesis_fingerprint_uses_the_same_canonical_bytes(tmp_path):
    small = aq7_world().genesis
    assert G.fingerprint(small) == H([G.PROTOCOL, "genesis", small])
    stream = BytesIO()
    G.write_file(small, stream)
    assert stream.getvalue() == encode(small)
    large = aq7_world(12).genesis
    expected = json.dumps([G.PROTOCOL, "genesis", large], sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True).encode("ascii")
    assert G.fingerprint(large) == sha3_256(expected).hexdigest()
    with pytest.raises(Reject, match="message too large"):
        encode(large)
    file = tmp_path / "genesis.json"
    with file.open("wb") as stream:
        G.write_file(large, stream)
    assert file.read_bytes().startswith(G.AQ7_FILE_HEADER)
    assert load_genesis(str(file), G.fingerprint(large)) == large
    with pytest.raises(SystemExit, match="does not match the pinned"):
        load_genesis(str(file), "a" * 64)
    framed = file.read_bytes()
    with pytest.raises(Reject, match="trailing genesis data"):
        G.read_file(BytesIO(framed + b"{}\n"))
    with pytest.raises(Reject, match="missing record"):
        G.read_file(BytesIO(framed[:-1]))


def test_large_genesis_api_serves_bounded_declaration_pages():
    genesis = aq7_world(12).genesis
    router = build(NodeLogic(genesis))

    def get(path, start=None):
        query = {} if start is None else {"from": [str(start)]}
        handler, _ = router.match("GET", path)
        result = asyncio.run(handler(Request("GET", path, query, {}, b"", None)))
        assert len(result.body) <= MAX_WIRE
        return json.loads(result.body)

    descriptor = get("/v1/genesis")
    assert descriptor["operators_total"] == 84 and "operators" not in descriptor["genesis"]
    operators = []
    while len(operators) < descriptor["operators_total"]:
        page = get("/v1/genesis/operators", len(operators))
        assert page["fingerprint"] == descriptor["fingerprint"]
        assert page["from"] == len(operators)
        assert 0 < len(page["operators"]) <= G.DECLARATIONS_PER_PAGE
        operators.extend(page["operators"])
    assembled = dict(descriptor["genesis"], operators=operators)
    assert assembled == genesis and G.fingerprint(assembled) == descriptor["fingerprint"]
    with pytest.raises(HTTPError, match="invalid genesis operator offset"):
        get("/v1/genesis/operators", -1)


def test_delivery_receipt_bound_is_a_scaling_limit():
    from omunta.core.rewards import delivery_task_bound
    assert [delivery_task_bound(N) for N in (28, 56, 84, 140, 196)] == [5, 2, 1, 1, 0]
    ops = devnet.make_operators([28] * 7)
    with pytest.raises(Reject, match="delivery receipts"):
        devnet.make_genesis(ops, params=P.cooperative(15, profile="v32-adaptive-q7", tasks=1), start_unix=1000,
                            full_rewards=[])


def test_56_guardian_genesis_and_registry():
    w = aq7_world(8)
    reg = w.reg
    assert reg.geometry.n == 56 and reg.geometry.flat == 38
    a = reg.geometry.analysis()
    assert a["min_blocking"] == 18 and a["global_overlap"] == 20 and a["regional_overlap"]["seats"] == 2


@pytest.mark.parametrize("n, absent_over_budget", [(4, (3, 3, 2)), (8, (7, 7, 4))])
def test_aq7_capacity_diagnosis_explains_regional_halt(n, absent_over_budget):
    cfg = aq7_world(n).reg.config()
    missing = {f"r{r}-g{i}" for r, count in enumerate(absent_over_budget) for i in range(count)}
    reachable = cfg.eligible - missing
    halted = capacity_diagnosis(cfg, reachable | {"unregistered"})
    assert len(reachable) >= cfg.geometry.flat
    assert not halted["capacity"] and halted["ignored"] == 1
    assert halted["deficit_load"] == halted["deficit_budget"] + 1
    assert "aq7 deficit load" in halted["missing"][0]
    recovered = capacity_diagnosis(cfg, reachable | {min(missing)})
    assert recovered["capacity"] and recovered["missing"] == []


def _qc(w, cfg, seats, value="ab" * 32):
    q = dict(chain=w.chain, obj=REGISTRY, step=0, parent=w.reg.head, version=cfg.version, config=cfg.digest,
             view=0, phase="commit", value=value)
    m = qc_message(q)
    seeds = w.seat_seeds(w.reg.config())
    q["sigs"] = [[s, pq.sign(seeds[s], m)] for s in sorted(seats)]
    return q


def _check(w, q, cfg):
    return check_qc(q, cfg, chain=w.chain, obj=REGISTRY, step=0, parent=w.reg.head, phase="commit")


def _live(n, missing):
    return sorted(f"r{i}-g{j}" for i in range(7) for j in range(n) if j >= missing[i])


def test_56_seat_certificates_positive_and_negative():
    w = aq7_world(8)
    cfg = w.reg.config()
    # 17 missing seats spread adversarially (7+7+3): accepted (tolerance h = 17)
    _check(w, _qc(w, cfg, _live(8, (7, 7, 3, 0, 0, 0, 0))), cfg)
    # 18 missing as 7+7+4 -> five-group load 18 > 17: refused
    with pytest.raises(Reject, match="quorum rule"):
        _check(w, _qc(w, cfg, _live(8, (7, 7, 4, 0, 0, 0, 0))), cfg)
    # 18 missing spread 3+3+3+3+2+2+2 -> load 14, total 38 >= T: accepted
    _check(w, _qc(w, cfg, _live(8, (3, 3, 3, 3, 2, 2, 2))), cfg)
    # 19 missing evenly: total 37 < 38 refused
    with pytest.raises(Reject, match="quorum rule"):
        _check(w, _qc(w, cfg, _live(8, (3, 3, 3, 3, 3, 2, 2))), cfg)
    # the same signer set under a q7/dual twin configuration is refused by binding
    twin = ConfigView(cfg.version, Geometry(cfg.geometry.regions), cfg.keys, cfg.eligible)
    with pytest.raises(Reject, match="certificate configuration"):
        _check(w, _qc(w, twin, _live(8, (0,) * 7)), cfg)


def test_n4_aq7_and_q7_accept_same_signers_but_not_each_others_certificates():
    w = aq7_world(4)
    cfg = w.reg.config()
    q7twin = ConfigView(cfg.version, Geometry(cfg.geometry.regions, Q7), cfg.keys, cfg.eligible)
    live = _live(4, (2, 2, 2, 0, 0, 0, 0))
    _check(w, _qc(w, cfg, live), cfg)
    with pytest.raises(Reject, match="certificate configuration"):
        _check(w, _qc(w, q7twin, live), cfg)
    with pytest.raises(Reject, match="quorum rule"):
        _check(w, _qc(w, cfg, _live(4, (3, 3, 1, 1, 0, 0, 0))), cfg)


def test_duplicate_foreign_and_wrong_key_signatures_refused():
    w = aq7_world(4)
    cfg = w.reg.config()
    q = _qc(w, cfg, _live(4, (0,) * 7))
    dup = dict(q, sigs=q["sigs"] + [q["sigs"][0]])
    with pytest.raises(Reject):
        _check(w, dup, cfg)
    bad = dict(q, sigs=[[q["sigs"][0][0], q["sigs"][1][1]]] + q["sigs"][1:])
    with pytest.raises(Reject, match="invalid signature"):
        _check(w, bad, cfg)
    foreign = dict(q, sigs=sorted(q["sigs"] + [["zz-g0", q["sigs"][0][1]]]))
    with pytest.raises(Reject):
        _check(w, foreign, cfg)


def test_snapshot_config_rows_carry_the_aq7_rule():
    w = aq7_world(4)
    cfg = w.reg.config()
    back = snapshot.config_from_wire(json.loads(json.dumps(cfg.wire())))
    assert back.digest == cfg.digest and back.geometry.rule == AQ7


def test_seat_limit_only_lifted_for_aq7():
    big = {f"r{i}": [f"r{i}-g{j}" for j in range(12)] for i in range(7)}
    geometry(big, AQ7)
    with pytest.raises(Reject):
        geometry(big)
    with pytest.raises(Reject):
        geometry({f"r{i}": [f"r{i}-g{j}" for j in range(808)] for i in range(7)}, AQ7)
