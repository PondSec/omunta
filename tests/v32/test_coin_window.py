"""Reproduce the 111 concurrent inputs and bound local pacemaker work."""
from types import SimpleNamespace

from omunta.consensus.engine import Ctx, Engine, Inst
from omunta.core.codec import H
from omunta.core.registry import REGISTRY


def test_window_order_and_rotation():
    engine = Engine(SimpleNamespace(chain="local"), None)
    wanted = [(REGISTRY, 804)] + [(H([i]), 0) for i in range(111)]
    assert engine._schedule(wanted, 0) == wanted
    engine.coin_window = 3
    work = engine._schedule(wanted, 0)
    assert len(work) == 4 and (REGISTRY, 804) in work
    assert set(engine._schedule(list(reversed(wanted)), 1)) == set(work)
    assert set(engine._schedule(wanted, 2 * engine.timeout(4))) != set(work)


def test_prune_reports_without_losing_higher_views_or_backup():
    context = Ctx(REGISTRY, 804, "parent", None, "registry")
    host = SimpleNamespace(chain="local", context=lambda *a: context, wanted=lambda now: [])
    engine = Engine(host, None)
    key = REGISTRY, 804
    inst = engine.inst[key] = Inst(context, view=180)
    inst.newviews = {v: {"r0-g0": v} for v in range(1, 182)}
    inst.high = {"view": 4}
    inst.locked = {"view": 3}
    engine.tick(0)
    assert set(inst.newviews) == {180, 181}
    assert inst.high["view"] == 4 and inst.locked["view"] == 3
    inst.decided, inst.backup_due = True, 10
    inst.backup_msg = {"t": "qc", "obj": REGISTRY, "step": 804}
    assert engine.tick(9) == [] and key in engine.inst
    assert engine.tick(10)[0][1]["step"] == 804 and key not in engine.inst


def test_sync_retires_timers_and_resends():
    context = Ctx(H(["coin"]), 0, "parent", None, "coin")
    engine = Engine(SimpleNamespace(chain="local", context=lambda *a: None, wanted=lambda now: []), None)
    engine.inst[context.obj, 0] = Inst(context, started=True, sent=[("guardians", {})], resend_at=0)
    assert engine.tick(1) == [] and not engine.inst


def test_real_signed_burst_restart_and_revalidation(tmp_path, monkeypatch):
    from contextlib import closing
    from ocgp_world import World
    from omunta.core import coins, pq
    from omunta.core.codec import Reject
    from omunta.node.logic import NodeLogic
    import pytest
    import omunta.ledger as ledger

    genesis = World((4,) * 7, full=0, profile="v32-adaptive-q7", cohort_rounds=40).genesis
    path = str(tmp_path / "ledger.db")
    monkeypatch.delenv("OMUNTA_COIN_WINDOW", raising=False)
    node = NodeLogic(genesis, db_path=path)
    seed = pq.new_seed()
    owner = pq.key_id(pq.public_key(seed))
    txs = {}
    with closing(node.ledger) as led:
        for index in range(27):
            count = 5 if index < 3 else 4
            inputs = [coins.claim_coin(1, owner, index, k, owner, 42) for k in range(count)]
            led.coins.update((c["id"], c) for c in inputs)
            tx = coins.make_tx(node.chain, inputs, [dict(owner=owner, amount=42*count, memo=None)],
                               0, f"{index:032x}")
            signed = coins.sign_tx(tx, {owner: seed})
            txs[coins.tx_id(signed)] = signed
            assert node._app_tx({"t": "tx", "tx": signed}, 0)
        assert len(led.mem_tx) == 27 and not node.engine.inst
        assert len([obj for obj, _ in led.wanted(0) if obj != REGISTRY]) == 111
        node.engine.tick(0)
        assert len(node.engine.scheduled_coins) == 3
        assert len([key for key in node.engine.inst if key[0] != REGISTRY]) == 3
        # Simulate the coin state after certificate replay in a fresh process.
        available = led.coins.copy()
        ids = list(txs)
        led.db.execute("UPDATE pending_tx SET body=? WHERE id=?", (b"{}", ids[0]))
        led.db.execute("UPDATE pending_tx SET id=? WHERE id=?", ("wrong", ids[1]))
        available.pop(txs[ids[2]]["inputs"][0]["id"])

    restore = ledger.Ledger._restore_pending

    def replay(led):
        led.coins.update(available)
        led.spent[txs[ids[3]]["inputs"][0]["id"]] = dict(txid=ids[3])
        led.spent[txs[ids[4]]["inputs"][0]["id"]] = dict(txid="other")
        led.completed[ids[5]] = 0
        restore(led)

    monkeypatch.setattr(ledger.Ledger, "_restore_pending", replay)
    with closing(NodeLogic(genesis, db_path=path).ledger) as led:
        expected = set(ids[6:] + [ids[3]])
        assert set(led.mem_tx) == expected
        assert {k for k, in led.db.execute("SELECT id FROM pending_tx")} == expected
        assert led.submit_tx(txs[ids[3]]) == ids[3]
        with pytest.raises(Reject, match="already final"):
            led.submit_tx(txs[ids[5]])
        monkeypatch.setattr(ledger, "MAX_MEMPOOL_BYTES", 1)
        with pytest.raises(Reject, match="byte limit"):
            led.submit_tx(txs[ids[0]])
        for c in txs[ids[3]]["inputs"]:
            led.spent[c["id"]] = dict(txid=ids[3])
        led.txs[ids[3]] = txs[ids[3]]
        led._settle(ids[3])
        assert ids[3] not in led.mem_tx and ids[3] not in led.pending_sizes
        assert not led.db.execute("SELECT 1 FROM pending_tx WHERE id=?", (ids[3],)).fetchone()


def test_registry_at_deadline_during_coin_burst(tmp_path):
    """Five of 22 seats would time out between prepare and precommit."""
    from collections import deque
    from dataclasses import replace
    from epoch_lab import CHAIN, Lab, seed_of
    from omunta.consensus.signer import Signer

    genesis = Lab(max_candidates_per_region=4, workdir=str(tmp_path)).genesis
    seats = dict(zip(genesis.view.geometry.seats, genesis.holders, strict=True))
    active = [s for n, s in enumerate(seats) if n in (0, 4) or n % 4 and n != 1]
    cfg = replace(genesis.view, eligible=frozenset(active))
    assert len(active) == 22 and cfg.geometry.satisfied(active)
    key = REGISTRY, 804
    context = Ctx(*key, H(["parent"]), cfg, "registry")
    backlog = [key] + [(H(["input", n]), 0) for n in range(111)]
    results, engines, queue = [], {}, deque()

    def lookup(obj, step):
        return context if obj == REGISTRY else Ctx(obj, step, H([obj]), cfg, "coin")

    host = SimpleNamespace(chain=CHAIN, context=lookup, is_future=lambda *a: False, config=lambda version: cfg,
                           params=SimpleNamespace(cooperative=False), wanted=lambda now: backlog,
                           proposal=lambda obj, *a: ({"time": 0}, None) if obj == REGISTRY else None,
                           prior_vote=lambda *a: None, record_service_vote=lambda vote: None,
                           validate=lambda *a, **kw: H(a[2]), decided=lambda *a: results.append(a))
    try:
        for seat in active:
            signer = Signer(":memory:", seed_of(seats[seat]), CHAIN)
            signer.enter_view(*key, 164)
            engine = engines[seat] = Engine(host, signer, base_timeout=8)
            engine.coin_window = 3
            queue.extend((seat, d, m) for d, m in engine.tick(0))
            if seat in active[:5]:
                engine.inst[key].deadline = 1.1
            assert len(engine.inst) == 4
        while queue:
            source, dst, msg = queue.popleft()
            for seat in active if dst == "guardians" else [dst]:
                if seat == source or seat not in engines:
                    continue
                engine = engines[seat]
                out = engine.handle(msg, 1)
                if msg["t"] == "proposal" and seat in active[:5]:
                    deadline = engine.inst[key].deadline
                    assert deadline == 9
                    engine.handle(msg, 2)
                    assert engine.inst[key].deadline == deadline
                    engine.tick(2)
                    assert engine.inst[key].view == 164
                queue.extend((seat, d, m) for d, m in out)
        assert len(results) == 22 and len({H(d[2]) for d in results}) == 1
        assert all(cfg.geometry.satisfied(s for s, _ in d[-1]["sigs"]) for d in results)
    finally:
        for engine in engines.values():
            engine.signer.close()


def test_split_coin_views_only_adjust_local_timer(tmp_path):
    from dataclasses import replace
    from epoch_lab import CHAIN, Lab, seed_of
    from omunta.consensus.signer import Signer
    from omunta.core import messages as M, pq

    genesis = Lab(max_candidates_per_region=4, workdir=str(tmp_path)).genesis
    seats = dict(zip(genesis.view.geometry.seats, genesis.holders, strict=True))
    cfg = replace(genesis.view, eligible=frozenset(seats))
    key = H(["split"]), 0
    ctx = Ctx(*key, H(["parent"]), cfg, "coin")
    host = SimpleNamespace(chain=CHAIN, context=lambda *a: ctx, is_future=lambda *a: False,
                           wanted=lambda now: [key], proposal=lambda *a: None)
    threshold = cfg.geometry.n - cfg.geometry.flat + 1
    me, *others = list(seats)
    signer = Signer(str(tmp_path / "split.db"), seed_of(seats[me]), CHAIN)
    try:
        signer.enter_view(*key, 173)
        engine = Engine(host, signer, base_timeout=8)
        engine.coin_window = 3
        engine.tick(0)

        def report(seat, view):
            msg = M.new_view(CHAIN, *key, ctx.parent, cfg.version, cfg.digest, view, None)
            return dict(t="newview", obj=key[0], step=0, view=view, seat=seat, version=cfg.version,
                        high=None, body=None, ref=None, sig=pq.sign(seed_of(seats[seat]), msg))

        for n, seat in enumerate(others[:threshold-1]):
            engine.handle(report(seat, 176+n%3), 1)
        engine.handle(report(others[0], 190), 1)  # same seat, not another vote
        final = report(others[threshold-1], 175)
        engine.handle(dict(final, sig="00"), 1)
        engine.tick(2)
        assert engine.inst[key].view == 173
        engine.handle(final, 3)
        out = engine.tick(4)
        assert engine.inst[key].view == signer.load_state(*key)["view"] == 175
        assert out and all(msg["t"] == "newview" for _, msg in out)
        assert not engine.inst[key].proposed
    finally:
        signer.close()
