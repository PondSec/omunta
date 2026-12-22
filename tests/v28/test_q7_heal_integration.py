"""v0.28 Q7 x distributed checkpoint recovery (dev-quorum), integration tests R1, R2, R3, R6.

See docs/v028/RECOVERY-INTEGRATION.md section 5. Dual results must stay unchanged;
Q7 decisions go through Geometry.satisfied / accepts_counts only.
"""
import itertools
from types import SimpleNamespace

import pytest

from q7_lab import SignedLab, down_seats
from omunta import snapshot
from omunta.core import pq
from omunta.core.certs import ConfigView
from omunta.core.codec import Reject
from omunta.core.quorum import DUAL, Q7, geometry, q7_accept
from omunta.heal.geometry import plan, plan_counts
from omunta.heal.rejoin import ReturnQueue
from omunta.heal.service import CheckpointStore, prepare, statement

REGIONS = {f"r{i}": [f"r{i}-g{j}" for j in range(4)] for i in range(7)}


def q7_geo():
    return geometry(REGIONS, Q7)


def dual_geo():
    return geometry(REGIONS, DUAL)


# ----------------------------------------------------------------- R1 compact snapshot rows
def test_r1_compact_rows_keep_the_q7_rule():
    keys = [[s, pq.keypair()[0]] for s in sorted(x for v in REGIONS.values() for x in v)]
    rows = [ConfigView(0, q7_geo(), tuple(map(tuple, keys)), frozenset(k[0] for k in keys)).wire(),
            ConfigView(1, q7_geo(), tuple(map(tuple, keys)), frozenset(k[0] for k in keys[:-1])).wire()]
    assert all(r["quorum"] == Q7 for r in rows)
    compact = snapshot.compact_configs(rows)
    back = snapshot.expand_configs(compact)
    assert back == rows
    assert [snapshot.config_from_wire(r).digest for r in back] == [snapshot.config_from_wire(r).digest for r in rows]
    bad = snapshot.compact_configs([dict(rows[0], quorum=DUAL)])
    with pytest.raises(Reject):
        snapshot.expand_configs(bad)
    dual_rows = [{k: v for k, v in r.items() if k != "quorum"} for r in rows]
    assert snapshot.expand_configs(snapshot.compact_configs(dual_rows)) == dual_rows


# ----------------------------------------------------------------- R2 placement check
@pytest.mark.parametrize("copies,withheld", [([2] * 7, [0] * 7), ([3] * 7, [1] * 7), ([4, 4, 4, 1, 4, 4, 4], [0] * 7),
                                             ([4, 3, 2, 4, 1, 4, 2], [1, 0, 1, 0, 0, 1, 0]), ([4] * 7, [2] * 7)])
def test_r2_dual_plan_unchanged(copies, withheld):
    g = dual_geo()
    assert plan(g, copies, 5, withheld) == plan_counts(g, copies, 5, withheld)


@pytest.mark.parametrize("copies,withheld", [([2] * 7, [0] * 7), ([3] * 7, [1] * 7), ([4, 4, 4, 1, 4, 4, 4], [0] * 7),
                                             ([4] * 7, [2] * 7)])
def test_r2_q7_plan_matches_brute_force(copies, withheld):
    g = q7_geo()
    got = plan(g, copies, 5, withheld)
    worst = min(sum(int(max(0, o + c - 4) > b) for o, c, b in zip(on, copies, withheld))
                for on in itertools.product(range(5), repeat=7) if q7_accept(on))
    assert got["min_available"] == worst and q7_accept(got["witness_online"])
    with pytest.raises(Reject):
        g.local                                         # never read on the Q7 path


def test_r2_q7_needs_more_copies_than_dual_in_the_worst_case():
    # Q7 accepts 2+2+2 missing seats (more spread-out quorums), so two copies per region
    # no longer guarantee five readable fragment types.
    assert plan(dual_geo(), [2] * 7, 5, [0] * 7)["pass_check"]
    assert not plan(q7_geo(), [2] * 7, 5, [0] * 7)["pass_check"]
    assert plan(q7_geo(), [3] * 7, 5, [0] * 7)["pass_check"]


# ----------------------------------------------------------------- R6 returner priority
def test_r6_return_queue_prefers_q7_score():
    g = q7_geo()
    cfg = SimpleNamespace(geometry=g, eligible=frozenset(g.seats))
    q = ReturnQueue(cfg, confirmations=1)
    # active: regions 0..2 have 2 seats each, others 4 -> 22 seats, score (1+1+1+3+3) = 9
    missing = down_seats("2220000")
    active = set(g.seats) - missing
    assert g.satisfied(active)
    for s in sorted(missing):
        q.request(s, "e" * 96)
    order = []

    def resume(seat, _):
        order.append(seat)
        active.add(seat)

    for r in range(len(missing)):
        q.poll(r, set(missing), active, resume)
    assert sorted(order) == sorted(missing)
    # each returner lands in a region still at the minimum count, so the score rises each time
    first_regions = [s.split("-")[0] for s in order[:3]]
    assert len(set(first_regions)) == 3


def test_r6_dual_priority_unchanged():
    g = dual_geo()
    cfg = SimpleNamespace(geometry=g, eligible=frozenset(g.seats))
    q = ReturnQueue(cfg, confirmations=1)
    missing = down_seats("2000000") | {"r1-g0"}
    active = set(g.seats) - missing
    for s in sorted(missing):
        q.request(s, "f" * 96)
    got = q.poll(0, set(missing), active, lambda *a: None)
    # region r0 is below its local threshold of 3; r1 is not: r0 first, as before
    assert got.startswith("r0-")


# ----------------------------------------------------------------- R3 manifest quorum on a Q7 configuration
@pytest.fixture(scope="module")
def q7_lab(tmp_path_factory):
    lab = SignedLab("v28-q7", str(tmp_path_factory.mktemp("q7heal") / "db"))
    lab.prepare()
    lab.step()
    yield lab
    lab.led.close()


def test_r3_vault_checks_q7_manifest_quorum(q7_lab, tmp_path):
    w = q7_lab.w
    cfg = w.reg.config()
    assert cfg.geometry.rule == Q7
    snap = snapshot.export(q7_lab.led)
    body = prepare(snap, cfg)
    seeds = w.seat_seeds(cfg)

    def sigs(missing):
        return [[s, pq.sign(seeds[s], statement(body))] for s in sorted(cfg.eligible - down_seats(missing))]

    v = CheckpointStore(tmp_path / "v", w.genesis, cfg, {})
    v.check(body, sigs("2220000"))                         # 22 signers, score 9: accepted
    v.check(body, sigs("2221000"))                         # 21 signers, score 8: accepted
    with pytest.raises(Reject, match="manifest quorum"):
        v.check(body, sigs("2222000"))                     # score 7
    with pytest.raises(Reject, match="manifest quorum"):
        v.check(body, sigs("3320000"))                     # 3+3+2: score 7
    twin = ConfigView(cfg.version, geometry(dict(cfg.geometry.regions), DUAL), cfg.keys, cfg.eligible)
    with pytest.raises(Reject, match="context"):
        CheckpointStore(tmp_path / "w", w.genesis, twin, {}).check(body, sigs("2220000"))   # dual twin has another digest
