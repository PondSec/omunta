"""Operational heal profile: typed signing, canonical manifests, bundles, store,
start-up gate and parallel fetch (no network; the real-process probe is
tools/heal/process_probe.py)."""
import asyncio
import copy
import json
import os
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path

import pytest

from omunta import devnet, snapshot
from omunta.consensus.signer import Signer, SignerLocked, SignerPaused, SignOnceViolation
from omunta.core import messages as M, pq
from omunta.core.codec import Reject
from omunta.core.params import cooperative
from omunta.core.registry import REGISTRY
from omunta.heal import coding as ec, manifest as HM, node as HN, resume as RS
from omunta.ledger import Ledger
from omunta.node.p2p import P2P
from omunta.node import transport

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "v20"))
from test_stabilization import Chain  # noqa: E402

sys.path.pop(0)


@pytest.fixture(scope="module")
def world():
    original = devnet.make_operators
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(devnet, "make_operators", lambda sizes: original([4] * 7))
        c = Chain()
    coins = c.fund()
    for i, coin in enumerate(coins[:6]):
        c.ledger._apply_coin(c.decision(coin, i))
    c.round()
    c.ops_sorted = sorted(c.ops, key=lambda o: o.seat)
    c.cfg = c.ledger.config()
    return c


def attested(c, snap):
    snap = dict(snap)
    snap["attestations"] = [snapshot.attest(snap, o.seat, o.guardian_seed) for o in c.ops_sorted]
    return snap


def bundle_for(c, body, data, *, regions_copies=4, signers=None):
    layout, parts = HM.make_layout(body, data)
    ops = c.ops_sorted if signers is None else signers
    sigs = [[o.seat, pq.sign(o.guardian_seed, HM.statement(body))] for o in ops]
    atts = [[o.seat, pq.sign(o.guardian_seed, snapshot.attestation_message(
        body["chain"], body["step"], body["head"], body["root"], body["coins"], body["configs"]))] for o in ops]
    nonce, expires = "ab" * 32, int(time.time()) + 600
    lid = HM.layout_id(layout)
    receipts = []
    for r, (_, group) in enumerate(c.cfg.geometry.regions):
        for seat in sorted(group)[:regions_copies]:
            o = next(x for x in c.ops if x.seat == seat)
            msg = HM.receipt_message(body["chain"], HM.pin(body), seat, r, lid, layout["code"]["full"][r], nonce, expires)
            receipts.append([seat, r, nonce, expires, pq.sign(o.guardian_seed, msg)])
    snap = json.loads(data)
    return {"body": body, "sigs": sigs, "attestations": atts, "layout": layout, "receipts": receipts,
            "anchor": snap["anchor"]}, parts


# ------------------------------------------------------------- canonical form
def test_manifest_independent_of_coin_order_and_signature_subsets(world):
    c = world
    a = snapshot.export(c.ledger)
    b = copy.deepcopy(a)
    b["coin_records"] = list(reversed(b["coin_records"]))
    rec = b["coin_records"][0]
    q = rec["qc"]
    msg = M.vote(q["chain"], q["obj"], q["step"], q["parent"], q["version"], q["config"], q["view"], "commit", q["value"])
    q["sigs"] = [[o.seat, pq.sign(o.guardian_seed, msg)] for o in c.ops_sorted[1:20]]   # other valid subset
    la = Ledger(c.genesis, snapshot=attested(c, a), trusted_configs=(c.cfg.digest,))
    lb = Ledger(c.genesis, snapshot=attested(c, b), trusted_configs=(c.cfg.digest,))
    fa, fb = HM.local_facts(la, None, 0), HM.local_facts(lb, None, 0)
    assert fa == fb and HM.pin(fa) == HM.pin(fb)
    assert fa == HM.local_facts(c.ledger, None, 0)
    # different encodings, same pin: competing layouts never split the manifest vote
    da, db = HM.snapshot_bytes(a), HM.snapshot_bytes(b)
    assert da != db
    la_, _ = HM.make_layout(fa, da)
    lb_, _ = HM.make_layout(fb, db)
    assert HM.layout_id(la_) != HM.layout_id(lb_) and la_["pin"] == lb_["pin"]
    # canonical byte order does not depend on the local coin history order
    a2 = dict(a, coin_records=list(reversed(a["coin_records"])))
    assert HM.snapshot_bytes(a2) == da


def test_compact_format_keeps_attestation_digests(world):
    c = world
    full = snapshot.export(c.ledger)
    compact = snapshot.export(c.ledger, compact=True)
    assert snapshot._digests(full) == snapshot._digests(compact)


# --------------------------------------------------------------- signer rules
def test_signer_start_policy(tmp_path, world):
    seed = world.ops_sorted[0].guardian_seed
    chain = world.ledger.chain
    p = str(tmp_path / "signer.sqlite3")
    with pytest.raises(SignerLocked):
        Signer(p, seed, chain, create=False)          # missing: never a silent new voter
    assert not os.path.exists(p)
    open(p, "wb").close()
    with pytest.raises(SignerLocked):
        Signer(p, seed, chain, create=False)          # empty file
    os.unlink(p)
    s = Signer(p, seed, chain, create=True)
    s.close()
    db = sqlite3.connect(p)
    db.execute("DELETE FROM meta WHERE k='identity'")  # reset journal
    db.commit()
    db.close()
    with pytest.raises(SignerLocked):
        Signer(p, seed, chain, create=False)
    with pytest.raises(Reject):
        Signer(str(tmp_path / "x.sqlite3"), seed, "00" * 32, create=True).close() or \
            Signer(str(tmp_path / "x.sqlite3"), seed, chain, create=False)   # other chain identity


def test_locked_floor_and_quarantine(tmp_path, world):
    c = world
    seed = c.ops_sorted[0].guardian_seed
    s = Signer(str(tmp_path / "j.sqlite3"), seed, c.ledger.chain, create=True, locked="start-up check pending")
    cfg = c.cfg
    v = {"chain": c.ledger.chain, "obj": REGISTRY, "step": 3, "parent": "00" * 32, "version": cfg.version,
         "config": cfg.digest, "view": 0, "phase": "prepare", "value": "11" * 32}
    with pytest.raises(SignerPaused):
        s.vote(v)
    with pytest.raises(SignerPaused):
        s.sign_genesis_accept()
    s.unlock(floor=5, coin_quarantine_until=time.time() + 60)
    with pytest.raises(SignOnceViolation):
        s.vote(v)                                      # at or below the resume floor
    with pytest.raises(SignOnceViolation):
        s.vote(dict(v, obj="22" * 32, step=0))         # coin votes held during the quarantine
    assert s.vote(dict(v, step=6))                     # above the floor
    s.close()


def test_sign_checkpoint_typed_and_once(tmp_path, world):
    c = world
    seed = c.ops_sorted[0].guardian_seed
    path = str(tmp_path / "j.sqlite3")
    s = Signer(path, seed, c.ledger.chain, create=True)
    facts = HM.local_facts(c.ledger, None, 0)
    m, a = s.sign_checkpoint(facts, facts)
    assert pq.verify(pq.public_key(seed), HM.statement(facts), m)
    assert s.sign_checkpoint(facts, facts)                         # same pin again is fine
    other = dict(facts, previous="33" * 32)
    with pytest.raises(Reject):
        s.sign_checkpoint(other, facts)                            # differs from local state
    with pytest.raises(SignOnceViolation):
        s.sign_checkpoint(other, other)                            # second pin for the same step
    with pytest.raises(Reject):
        s.sign_checkpoint(dict(facts, domain="OTHER"), dict(facts, domain="OTHER"))
    s.close()
    s = Signer(path, seed, c.ledger.chain, create=False)
    with pytest.raises(SignOnceViolation):
        s.sign_checkpoint(other, other)                            # persisted across restarts
    s.close()


# ------------------------------------------------------------------ bundles
def test_bundle_rules(world):
    c = world
    facts = HM.local_facts(c.ledger, None, 0)
    data = HM.snapshot_bytes(snapshot.export(c.ledger))
    now = int(time.time())
    good, _ = bundle_for(c, facts, data)
    assert HM.check_bundle(good, c.cfg, c.ledger.chain, now)["pass_check"]
    thin, _ = bundle_for(c, facts, data, regions_copies=1)
    with pytest.raises(Reject):
        HM.check_bundle(thin, c.cfg, c.ledger.chain, now)              # c_i < 2 + b: withheld
    two, _ = bundle_for(c, facts, data, regions_copies=2)
    assert HM.check_bundle(two, c.cfg, c.ledger.chain, now)["counts"] == [2] * 7
    strict = dict(facts, budget=1)
    s1, _ = bundle_for(c, strict, data, regions_copies=2)
    with pytest.raises(Reject):
        HM.check_bundle(s1, c.cfg, c.ledger.chain, now)                # b=1 needs three holders
    few, _ = bundle_for(c, facts, data, signers=c.ops_sorted[:18])
    with pytest.raises(Reject):
        HM.check_bundle(few, c.cfg, c.ledger.chain, now)               # 18 votes
    bad = copy.deepcopy(good)
    bad["layout"]["chunks"][3][0] = "00" * 48
    with pytest.raises(Reject):
        HM.check_bundle(bad, c.cfg, c.ledger.chain, now)               # receipts bind the layout
    with pytest.raises(Reject):
        HM.check_bundle(good, c.cfg, c.ledger.chain, now + 10_000, fresh_receipts=True)   # expired receipts
    stale_cfg = dict(facts, config="44" * 32)
    with pytest.raises(Reject):
        HM.check_bundle(dict(good, body=stale_cfg), c.cfg, c.ledger.chain, now)        # other configuration
    assert HM.lineage_ok({HM.pin(facts): good}, HM.pin(facts))


def test_chunks_and_fragments(world):
    c = world
    facts = HM.local_facts(c.ledger, None, 0)
    data = HM.snapshot_bytes(snapshot.export(c.ledger))
    layout, parts = HM.make_layout(facts, data)
    for r in range(7):
        HM.check_chunk(layout, r, 0, parts[r][:HM.CHUNK])
    with pytest.raises(Reject):
        HM.check_chunk(layout, 0, 0, b"x" + parts[0][1:HM.CHUNK])
    with pytest.raises(Reject):
        HM.check_chunk(layout, 0, 0, parts[0][:10])
    # fewer than five verified fragment types: no restore from this set
    with pytest.raises(ValueError):
        ec.restore(layout["code"], {r: parts[r] for r in range(4)})
    assert ec.restore(layout["code"], {r: parts[r] for r in (0, 2, 3, 5, 6)}) == data


def test_file_layout_matches_released_format_and_stores_fragment(world, tmp_path):
    facts = HM.local_facts(world.ledger, None, 0)
    snap = snapshot.export(world.ledger)
    data = HM.snapshot_bytes(snap)
    old_layout, old_parts = HM.make_layout(facts, data)
    layout, parts = HM.make_layout_files(facts, snap, tmp_path)
    assert (tmp_path / "snapshot.json").read_bytes() == data
    assert layout == old_layout
    assert {r: path.read_bytes() for r, path in parts.items()} == old_parts
    store = HN.Store(str(tmp_path / "heal"))
    assert store.store_fragment_file(layout, 3, parts[3]) == layout["code"]["full"][3]
    assert store.verify_fragment_file(layout, 3) == layout["code"]["full"][3]
    with parts[3].open("r+b") as output:
        first = output.read(1)
        output.seek(0)
        output.write(bytes([first[0] ^ 1]))
    with pytest.raises(ValueError, match="bad fragment"):
        store.store_fragment_file(layout, 3, parts[3])
    assert store.read_fragment(layout, 3) == old_parts[3]
    installed = store.frag_path(layout["pin"], HM.layout_id(layout), 3)
    with installed.open("r+b") as output:
        output.write(bytes([old_parts[3][0] ^ 1]))
    with pytest.raises(ValueError, match="bad fragment"):
        store.verify_fragment_file(layout, 3)


# --------------------------------------------------------------------- store
def test_staged_fragment_preserves_installed_copy_on_verification_failure(tmp_path, world, monkeypatch):
    monkeypatch.setattr(HM, "CHUNK", 71)
    facts = HM.local_facts(world.ledger, None, 0)
    layout, parts = HM.make_layout(facts, bytes(range(256)) * 51)
    store = HN.Store(str(tmp_path / "heal"))
    pin, lid, region = layout["pin"], HM.layout_id(layout), 2
    expected = parts[region]
    store.store_fragment(layout, region, expected)
    store.write_chunk(pin, lid, region, 0, len(expected), b"wrong")
    with pytest.raises(ValueError, match="bad fragment"):
        store.finish_fragment(layout, region)
    assert store.read_fragment(layout, region) == expected

    for i, start in enumerate(range(0, len(expected), HM.CHUNK)):
        store.write_chunk(pin, lid, region, i, len(expected), expected[start:start + HM.CHUNK])
    synced = []

    def sync(path):
        assert store.read_fragment(layout, region) == expected
        synced.append(path)

    monkeypatch.setattr(HN, "_sync_directory", sync)
    assert store.finish_fragment(layout, region) == layout["code"]["full"][region]
    fragment_dir = store.frag_path(pin, lid, region).parent
    assert synced == [fragment_dir, fragment_dir.parent]
    assert store.read_fragment(layout, region) == expected
    for target in (0, 3, 6):
        half = ec.half(expected, target, layout["code"]["w"])
        for i, start in enumerate(range(0, len(half), HM.CHUNK)):
            assert store.read_half_chunk(pin, lid, region, target, i) == half[start:start + HM.CHUNK]


def test_store_index_is_a_cache_and_gc_keeps_recovery_path(tmp_path, world):
    c = world
    store = HN.Store(str(tmp_path / "heal"))
    pins = []
    for i in range(4):
        c.round()
        facts = HM.local_facts(c.ledger, pins[-1] if pins else None, 0)
        data = HM.snapshot_bytes(snapshot.export(c.ledger))
        b, parts = bundle_for(c, facts, data)
        store.save_bundle(b)
        store.store_fragment(b["layout"], 0, parts[0])
        pins.append(HM.pin(facts))
    check = lambda b: HM.check_bundle(b, c.cfg, c.ledger.chain, int(time.time()))
    assert HM.pin(store.latest(check)["body"]) == pins[-1]
    (tmp_path / "heal" / "index.db").unlink()                 # missing index
    again = HN.Store(str(tmp_path / "heal"))
    assert HM.pin(again.latest(check)["body"]) == pins[-1]
    (tmp_path / "heal" / "index.db").write_bytes(b"garbage")  # damaged index
    again = HN.Store(str(tmp_path / "heal"))
    assert len(again.pins()) == 4
    removed = again.gc(1)                                     # never fewer than two kept
    assert set(removed) == set(pins[:2]) and [p for _, p in again.pins()] == pins[:1:-1]
    assert not (tmp_path / "heal" / "fragments" / pins[0]).exists()
    assert (tmp_path / "heal" / "fragments" / pins[-2]).exists()


def test_apply_staged_is_idempotent(tmp_path):
    store = HN.Store(str(tmp_path / "heal"))
    live = tmp_path / "ledger.sqlite3"
    live.write_bytes(b"fresh-genesis-ledger")
    staged = tmp_path / "heal" / "staging" / "p" / "ledger-x.sqlite3"
    staged.parent.mkdir(parents=True)
    staged.write_bytes(b"verified-staging")
    store.set_job({"state": "staged", "path": str(staged)})
    job = store.apply_staged(str(live))
    assert job["state"] == "swapped" and live.read_bytes() == b"verified-staging"
    assert any(p.name == "ledger.sqlite3" for p in (tmp_path / "heal" / "quarantine").rglob("*"))
    assert store.apply_staged(str(live))["state"] == "swapped"     # repeat: no change
    # crash after the rename but before the job update: still converges
    staged.parent.mkdir(parents=True, exist_ok=True)
    store.set_job({"state": "staged", "path": str(staged)})
    assert store.apply_staged(str(live))["state"] == "swapped" and live.read_bytes() == b"verified-staging"


def test_stage_restore_isolated_reopen_compare(tmp_path, world, monkeypatch):
    import gc
    import weakref

    c = world
    facts = HM.local_facts(c.ledger, None, 0)
    data = HM.snapshot_bytes(snapshot.export(c.ledger))
    b, _ = bundle_for(c, facts, data)
    path = tmp_path / "staging" / "ledger.sqlite3"
    instances = []
    init = Ledger.__init__

    def track_ledger(ledger, *args, **kwargs):
        if instances:
            gc.collect()
            assert instances[-1]() is None
        init(ledger, *args, **kwargs)
        instances.append(weakref.ref(ledger))

    with monkeypatch.context() as patch:
        patch.setattr(Ledger, "__init__", track_ledger)
        out = HN.stage_restore(c.genesis, c.cfg, facts, data, path, b["attestations"])
    assert len(instances) == 2
    assert out["step"] == c.ledger.reg.step and out["conserved"] and out["coins"] == len(c.ledger.spent)
    restored = Ledger(c.genesis, str(path))
    assert HN.ledger_view(restored) == HN.ledger_view(c.ledger) | {"open": HN.ledger_view(restored)["open"]}
    restored.close()
    with pytest.raises(Reject):
        HN.stage_restore(c.genesis, c.cfg, facts, data, path, b["attestations"])   # never into a used path
    wrong = dict(facts, root="55" * 32)
    with pytest.raises(Reject):
        HN.stage_restore(c.genesis, c.cfg, wrong, data, tmp_path / "s2" / "l.sqlite3", b["attestations"])


# ---------------------------------------------------------------------- gate
class FakeNode:
    def __init__(self, ledger, signer):
        self.ledger, self.signer = ledger, signer


def test_full_partial_store_rejects_new_layout_and_allows_existing_transfer(tmp_path, world, monkeypatch):
    monkeypatch.setattr(HM, "CHUNK", 16 * 1024)
    body = HM.local_facts(world.ledger, None, 0)
    bundle, parts = bundle_for(world, body, HM.snapshot_bytes(snapshot.export(world.ledger)))
    layout = bundle["layout"]
    key = (HM.pin(body), HM.layout_id(layout), 0)
    svc = HN.HealService.__new__(HN.HealService)
    svc.d = type("Daemon", (), {"node": FakeNode(world.ledger, None)})()
    svc.store = HN.Store(str(tmp_path / "heal"))
    svc.own_seat = lambda: "r0-g0"
    svc.can_sign = lambda: True
    sent = []
    svc.send = lambda conn, message: sent.append(message)
    svc.partial = {(str(i), "", 0): HN.PartialFragment() for i in range(HN.MAX_PARTIAL_FRAGMENTS)}
    svc.verified_manifests = set()
    msg = {"body": body, "sigs": bundle["sigs"], "layout": layout, "r": 0, "i": 0,
           "nonce": "ab" * 32, "expires": int(time.time()) + 600, "data": parts[0][:HM.CHUNK].hex()}
    assert len(layout["chunks"][0]) > 1
    with pytest.raises(Reject, match="too many partial fragments"):
        asyncio.run(svc._m_store(msg, None))
    assert len(svc.partial) == HN.MAX_PARTIAL_FRAGMENTS and key not in svc.partial
    assert not list((svc.store.root / "partial").iterdir())
    del svc.partial[("0", "", 0)]
    svc.partial[key] = HN.PartialFragment()
    asyncio.run(svc._m_store(msg, None))
    assert svc.partial[key].have == {0}
    assert sent[-1]["t"] == "heal_ack"


def test_fragment_cleanup_removes_only_idle_staging(tmp_path):
    svc = HN.HealService.__new__(HN.HealService)
    svc.store = HN.Store(str(tmp_path / "heal"))
    now = time.monotonic()
    old = now - HN.PARTIAL_IDLE_SECONDS
    stale, writing, recent = [("12" * 32, f"{i:064x}", 0) for i in range(3)]
    svc.partial = {stale: HN.PartialFragment(touched=old), writing: HN.PartialFragment(touched=old),
                   recent: HN.PartialFragment(touched=now)}
    for key in svc.partial:
        svc.store.partial_path(*key).write_bytes(b"partial")

    async def expire():
        async with svc.partial[writing].lock:
            await svc._expire_partial(now)

    asyncio.run(expire())
    assert set(svc.partial) == {writing, recent}
    assert not svc.store.partial_path(*stale).exists()
    for key in (writing, recent):
        assert svc.store.partial_path(*key).read_bytes() == b"partial"


def test_store_startup_cleans_interrupted_upload_and_keeps_recovery_chunks(tmp_path):
    root = tmp_path / "heal"
    store = HN.Store(str(root))
    partial_upload = store.partial_path("12" * 32, "34" * 32, 0)
    partial_upload.write_bytes(b"unfinished upload")
    unrelated = root / "partial" / "notes.tmp"
    unrelated.write_bytes(b"notes")
    recovery = root / "staging" / "recovery"
    recovery.mkdir()
    cached_chunk = recovery / "0.part"
    cached_chunk.write_bytes(b"downloaded chunk")

    HN.Store(str(root))
    assert not partial_upload.exists()
    assert unrelated.read_bytes() == b"notes"
    assert cached_chunk.read_bytes() == b"downloaded chunk"


def test_journal_vs_certified_history(tmp_path, world):
    c = world
    me = c.ops_sorted[0]
    s = Signer(str(tmp_path / "j.sqlite3"), me.guardian_seed, c.ledger.chain, create=True)
    key = pq.public_key(me.guardian_seed)
    part = RS.participation(c.ledger, key)
    assert part["registry"] and part["coins"]           # the Chain helper signed with the first 19 seats
    probs = RS.journal_problems(c.ledger, key, s.journal_summary())
    assert any("stale or reset" in p for p in probs)
    for step, value in part["registry"].items():
        s.db.execute("INSERT INTO commits VALUES(?,?,?)", (REGISTRY, step, value))
    for cid, txid in part["coins"].items():
        s.db.execute("INSERT INTO commits VALUES(?,?,?)", (cid, 0, txid))
    assert RS.journal_problems(c.ledger, key, s.journal_summary()) == []
    s.db.execute("UPDATE commits SET value=? WHERE obj=? AND step=?", ("66" * 32, REGISTRY, min(part["registry"])))
    assert any("contradicts" in p or "stale" in p for p in RS.journal_problems(c.ledger, key, s.journal_summary()))
    s.close()


def test_gate_needs_fresh_quorum_fence_and_catch_up(tmp_path, world):
    c = world
    me = c.ops_sorted[0]
    key = pq.public_key(me.guardian_seed)
    s = Signer(str(tmp_path / "j.sqlite3"), me.guardian_seed, c.ledger.chain, create=True, locked="pending")
    part = RS.participation(c.ledger, key)
    for step, value in part["registry"].items():
        s.db.execute("INSERT INTO commits VALUES(?,?,?)", (REGISTRY, step, value))
    for cid, txid in part["coins"].items():
        s.db.execute("INSERT INTO commits VALUES(?,?,?)", (cid, 0, txid))
    node = FakeNode(c.ledger, s)
    unfenced = RS.Gate(node, seat_key=key, lost_ledger=True, fenced=False)
    assert unfenced.poll(time.time()) == "observer"            # lost ledger without fence declaration
    s.lock("pending")
    g = RS.Gate(node, seat_key=key, lost_ledger=True, fenced=True, quarantine=30)
    now = time.time()
    assert g.poll(now) == "waiting-for-fresh-quorum"
    step = c.ledger.reg.step
    others = [o.seat for o in c.ops_sorted[1:]]
    for seat in others[:18]:
        g.observe(seat, {"step": step}, now)
    assert g.poll(now) == "waiting-for-fresh-quorum"            # 18 others are not a quorum
    g.observe(me.seat, {"step": step}, now)                     # own report never counts
    assert g.poll(now) == "waiting-for-fresh-quorum"
    for seat in others[18:]:
        g.observe(seat, {"step": step + 5}, now)                # nine reports ahead
    assert g.poll(now) == "open" and g.target == step          # 10th-highest: liars alone cannot stall it
    assert s.locked is None and s.floor == step and s.coin_quarantine_until > now
    g2 = RS.Gate(node, seat_key=key, lost_ledger=False, fenced=False)
    s.lock("pending")
    for seat in others:
        g2.observe(seat, {"step": step + 3}, now)
    assert g2.poll(now) == "catching-up" and s.locked == "pending"
    for seat in others:
        g2.observe(seat, {"step": step + 3}, now - 120)        # stale reports expire
    assert g2.poll(now) == "waiting-for-fresh-quorum"
    s.close()


@pytest.mark.parametrize("profile", ["v28-q7", "v32-adaptive-q7"])
def test_gate_restarts_pivotal_seat_only_with_intact_ledger(profile, tmp_path):
    seats = devnet.make_operators([4] * 7)
    me = next(op for op in seats if op.seat == "r2-g1")
    key = pq.public_key(me.guardian_seed)
    unavailable = {f"r{r}-g{i}" for r in (0, 1) for i in range(3)} | {"r2-g0"}
    genesis = devnet.make_genesis(seats, params=cooperative(profile=profile))
    with closing(Ledger(genesis)) as ledger, closing(Signer(
        str(tmp_path / "journal.sqlite3"), me.guardian_seed, ledger.chain, create=True, locked="pending"
    )) as signer:
        remote = sorted(ledger.config().eligible - unavailable - {me.seat})
        geometry = ledger.config().geometry
        assert len(remote) == 20 and not geometry.satisfied(set(remote))
        assert geometry.satisfied(set(remote) | {me.seat})
        node = FakeNode(ledger, signer)
        intact = RS.Gate(node, seat_key=key, lost_ledger=False, fenced=False)
        restored = RS.Gate(node, seat_key=key, lost_ledger=True, fenced=True)
        now = time.time()
        for gate in (intact, restored):
            for seat in remote[:-1]:
                gate.observe(seat, {"step": ledger.reg.step}, now)
            assert gate.poll(now) == "waiting-for-fresh-quorum"
            gate.observe(remote[-1], {"step": ledger.reg.step}, now)
        assert restored.poll(now) == "waiting-for-fresh-quorum"
        ahead = RS.Gate(node, seat_key=key, lost_ledger=False, fenced=False)
        for seat in remote:
            ahead.observe(seat, {"step": ledger.reg.step + 1}, now)
        assert ahead.poll(now) == "catching-up" and signer.locked == "pending"
        assert intact.poll(now) == "open" and signer.locked is None


def test_init_marker_written_with_guardian_key(tmp_path):
    from omunta import keys as K
    seed = pq.new_seed()
    K.write_key(str(tmp_path / "keys" / "guardian.key"), "guardian", seed)
    marker = json.loads((tmp_path / "keys" / RS.INIT_MARKER).read_text())
    assert marker["key_id"] == pq.key_id(pq.public_key(seed))
    K.write_key(str(tmp_path / "keys" / "p2p.key"), "p2p", pq.new_seed())   # other kinds: no marker change
    assert json.loads((tmp_path / "keys" / RS.INIT_MARKER).read_text()) == marker


def test_fence_file(tmp_path):
    kid = "ab" * 32
    assert RS.read_fence(str(tmp_path), kid) is None
    (tmp_path / RS.FENCE_FILE).write_text(json.dumps({"key_id": kid, "old_instance": "permanently-stopped"}))
    assert RS.read_fence(str(tmp_path), kid)
    assert RS.read_fence(str(tmp_path), "cd" * 32) is None


# --------------------------------------------------------------- P2P fetching
class FakeConn:
    def __init__(self, key, mode="ok", delay=0.0):
        self.peer_key, self.mode, self.delay, self.closed = key, mode, delay, False


class FetchOnly(HN.HealService):
    def __init__(self, parts, timeout=0.5):
        self.rtt, self.timeout, self.parts, self.calls = {}, timeout, parts, []

    async def fetch_fragment(self, conn, layout, r):
        self.calls.append((conn.peer_key, r))
        if conn.mode == "slow":
            await asyncio.wait_for(asyncio.sleep(conn.delay), self.timeout)
        if conn.mode == "fail":
            raise Reject("holder has no data")
        if conn.mode == "drop":
            raise OSError("connection reset")
        return self.parts[r]


def test_parallel_fetch_failover_and_floor(world):
    c = world
    facts = HM.local_facts(c.ledger, None, 0)
    data = HM.snapshot_bytes(snapshot.export(c.ledger))
    layout, parts = HM.make_layout(facts, data)
    svc = FetchOnly(parts)
    holders = {0: [FakeConn("a0", "fail"), FakeConn("a1")], 1: [FakeConn("b0", "slow", 5.0), FakeConn("b1")],
               2: [FakeConn("c0", "drop"), FakeConn("c1")], 3: [FakeConn("d0")], 4: [FakeConn("e0")],
               5: [], 6: []}
    t = time.monotonic()
    good = asyncio.run(svc.fetch_five(layout, holders))
    assert len(good) == 5 and set(good) == {0, 1, 2, 3, 4}
    assert time.monotonic() - t < 3                                 # slow source bounded by its timeout
    assert ec.restore(layout["code"], good) == data
    only4 = {r: [FakeConn(f"x{r}")] for r in range(4)}
    with pytest.raises(Reject):
        asyncio.run(svc.fetch_five(layout, only4))                  # < 5 fragment types: no release


def test_file_fetch_resumes_and_stages_verified_ledger(world, tmp_path, monkeypatch):
    monkeypatch.setattr(HM, "CHUNK", 16 * 1024)
    facts = HM.local_facts(world.ledger, None, 0)
    data = HM.snapshot_bytes(snapshot.export(world.ledger))
    bundle, parts = bundle_for(world, facts, data)
    layout = bundle["layout"]

    class FileFetcher(HN.HealService):
        def __init__(self):
            self.rtt, self.waiters, self.timeout = {}, {}, 1
            self.stats = {"fetched_bytes": 0}
            self.requests = []

        def send(self, conn, msg):
            r, i = msg["r"], msg["i"]
            self.requests.append((r, i))
            key = ("part", conn.peer_key, msg["pin"], msg["lid"], r, i, None)
            if conn.mode == "drop" and i == 1:
                self.waiters[key].set_exception(OSError("connection reset"))
            else:
                self.waiters[key].set_result(parts[r][i * HM.CHUNK:(i + 1) * HM.CHUNK].hex())
            return True

    assert len(layout["chunks"][0]) > 1
    directory = tmp_path / "recovery"
    directory.mkdir()
    fragment = directory / "0.part"
    first = FileFetcher()
    with pytest.raises(OSError, match="connection reset"):
        asyncio.run(first.fetch_fragment_file(FakeConn("first", "drop"), layout, 0, fragment))
    assert first.requests == [(0, 0), (0, 1)]

    # A new service instance has no in-memory state from the interrupted run.
    resumed = FileFetcher()
    holders = {r: [FakeConn(f"peer-{r}")] for r in range(5)}
    files = asyncio.run(resumed.fetch_five(layout, holders, directory=directory))
    assert (0, 0) not in resumed.requests
    assert (0, 1) in resumed.requests
    with fragment.open("r+b") as output:
        byte = output.read(1)
        output.seek(0)
        output.write(bytes([byte[0] ^ 1]))
    retry = FileFetcher()
    asyncio.run(retry.fetch_fragment_file(FakeConn("later"), layout, 0, fragment))
    assert retry.requests == [(0, 0)]

    snapshot_file = directory / "snapshot.json"
    HN.stream.restore_file(layout["code"], files, snapshot_file)
    path = directory / "candidate.sqlite3"
    for suffix in ("", "-wal", "-shm", "-journal"):
        path.with_name(path.name + suffix).write_bytes(b"interrupted import")
    HN.stage_recovery_candidate(world.genesis, world.cfg, facts, snapshot_file, path, bundle["attestations"])
    assert sorted(directory.glob("candidate.sqlite3*")) == [path]
    with closing(Ledger(world.genesis, str(path))) as recovered:
        assert HN.ledger_view(recovered) == HN.ledger_view(world.ledger)


def test_same_region_repair_reuses_staged_file_after_source_loss(world, tmp_path):
    facts = HM.local_facts(world.ledger, None, 0)
    layout, parts = HM.make_layout(facts, HM.snapshot_bytes(snapshot.export(world.ledger)))
    svc = HN.HealService.__new__(HN.HealService)
    svc.store = HN.Store(str(tmp_path / "heal"))
    svc.rtt = {"first": 0.1, "second": 0.5}
    sources = [FakeConn("first"), FakeConn("second")]
    calls = []

    async def fetch(conn, requested_layout, region, path):
        assert requested_layout == layout and region == 0
        calls.append((conn.peer_key, path))
        if conn.peer_key == "first":
            path.write_bytes(parts[0][:10])
            raise OSError("source disconnected")
        assert path.read_bytes() == parts[0][:10]
        path.write_bytes(parts[0])

    svc.fetch_fragment_file = fetch
    assert asyncio.run(svc._copy_region_fragment(layout, 0, list(reversed(sources))))
    assert [name for name, _ in calls] == ["first", "second"]
    assert calls[0][1] == calls[1][1] and not calls[0][1].exists()
    assert svc.store.verify_fragment_file(layout, 0) == layout["code"]["full"][0]


def test_freshness_rule_rejects_isolated_old_pin(world):
    c = world
    svc = HN.HealService.__new__(HN.HealService)
    svc.d = type("D", (), {"node": FakeNode(c.ledger, None)})()
    svc.own_seat = lambda: c.ops_sorted[0].seat
    seats = [o.seat for o in c.ops_sorted[1:]]
    replies = {s: {"bundle_step": 40, "pin": "77" * 32} for s in seats[:20]}
    replies[seats[20]] = {"bundle_step": 8, "pin": "88" * 32}
    floor, pins = svc.freshness_floor(replies)
    assert floor == 40 and pins[0] == (40, "77" * 32)
    with pytest.raises(Reject):
        svc.freshness_floor({s: replies[s] for s in seats[:18]})   # no double quorum of others
    with pytest.raises(Reject):
        svc.choose(replies, {})                                     # no valid bundle at or above the floor


# ---------------------------------------------------------- negotiation, wire
def test_capabilities_are_optional_and_bounded():
    class C:
        pass
    conn = C()
    conn.peer_info = {"role": "guardian", "advertise": None}
    assert P2P.peer_caps(conn) == frozenset()                     # legacy peer: no heal traffic
    conn.peer_info = {"caps": ["heal/2", "snapshot-keytable-v1"]}
    assert P2P.peer_caps(conn) == {"heal/2", "snapshot-keytable-v1"}
    conn.peer_info = {"caps": ["x" * 40, 3, "heal/2"]}
    assert P2P.peer_caps(conn) == {"heal/2"}
    conn.peer_info = {"caps": ["a"] * 17}
    assert P2P.peer_caps(conn) == frozenset()


def test_heal_frames_have_their_own_budget():
    class W:
        def write(self, d):
            pass
    conn = transport.Conn(None, W(), outbound=True, addr=("127.0.0.1", 1))
    big = {"t": "heal_part", "data": "aa" * 200_000}
    sent = 0
    while conn.enqueue(big):
        sent += 1
    assert 1 <= sent <= 3
    assert conn.enqueue({"t": "tx", "tx": {"x": 1}})               # payments still queue
    assert conn.enqueue({"t": "vote", "vote": {"x": 1}})           # consensus still queues


def test_replacement_follows_the_profile():
    from omunta.core import params as P
    assert "lab-driver" in HM.replacement_path(P.accelerated(), lab_driver=True)
    for prof in ("v24-open", "v24-objective"):
        p = P.cooperative(15, profile=prof, qualification_min_tasks=3)
        assert "election" in HM.replacement_path(p)
        with pytest.raises(Reject):
            HM.replacement_path(p, lab_driver=True)


def test_snapshot_carries_no_private_material(world):
    c = world
    blob = HM.snapshot_bytes(snapshot.export(c.ledger)).decode()
    for o in c.ops:
        for seed in (o.guardian_seed, o.payout_seed, o.p2p_seed):
            assert seed.hex() not in blob
    assert "signer" not in json.loads(blob)


class HalfOnly(FetchOnly):
    def __init__(self, parts, w, missing=()):
        super().__init__(parts)
        self.w, self.missing = w, set(missing)

    async def fetch_half(self, conn, layout, r, target):
        if r in self.missing:
            raise Reject("holder has no data")
        return ec.half(self.parts[r], target, self.w)


def test_msr_repair_from_six_helper_halves(world, tmp_path):
    c = world
    facts = HM.local_facts(c.ledger, None, 0)
    data = HM.snapshot_bytes(snapshot.export(c.ledger))
    layout, parts = HM.make_layout(facts, data)
    w = layout["code"]["w"]
    holders = {r: [FakeConn(f"h{r}")] for r in range(7)}
    for target in (0, 3, 6):
        svc = HalfOnly(parts, w)
        assert asyncio.run(svc.repair_msr(layout, holders, target)) == parts[target]
    with pytest.raises(Reject):
        asyncio.run(HalfOnly(parts, w, missing={2}).repair_msr(layout, holders, 0))   # needs all six
    store = HN.Store(str(tmp_path / "heal"))
    store.store_fragment(layout, 4, parts[4])
    lid = HM.layout_id(layout)
    assert store.read_half_chunk(layout["pin"], lid, 4, 1, 0) == ec.half(parts[4], 1, w)[:HM.CHUNK]
    assert 6 * 64 * w == round(0.6 * 5 * 128 * w)          # 40 % less helper data than five fragments


def test_configs_digest_unchanged_below_limit_and_rowwise_above():
    from omunta import snapshot as SN
    from omunta.core import messages as M
    from omunta.core.codec import H, MAX_WIRE
    small = [{"version": 1, "keys": [["a", "k"]]}]
    assert SN.configs_digest(small) == H([M.PROTOCOL, "snapshot-configs", small])
    big = [{"version": i, "keys": [["s", "x" * 4096]] * 64} for i in range(MAX_WIRE // (4096 * 64) + 2)]
    d = SN.configs_digest(big)
    assert d == SN.configs_digest([dict(r) for r in big])
    assert d != SN.configs_digest(big[:-1])


def test_predecessor_comes_from_released_bundles_and_restart_does_not_split(tmp_path, world):
    """Regression from the 21-pair run: a restarted guardian has no in-memory
    facts. Its predecessor must come from released bundles only, and it must
    co-sign a body whose only difference is a predecessor it holds."""
    c = world
    store = HN.Store(str(tmp_path / "heal"))
    c.round()
    f1 = HM.local_facts(c.ledger, None, 0)
    b1, _ = bundle_for(c, f1, HM.snapshot_bytes(snapshot.export(c.ledger)))
    store.save_bundle(b1)
    svc = HN.HealService.__new__(HN.HealService)
    svc.store, svc.facts, svc.interval = store, {}, 4
    svc.check = lambda b: HM.check_bundle(b, c.cfg, c.ledger.chain, int(time.time()))
    c.round()
    step = c.ledger.reg.step
    assert svc._previous(step) == HM.pin(f1)                    # released, not local memory
    assert svc._previous(f1["step"]) is None                    # strictly older only
    mine = HM.local_facts(c.ledger, None, 0)                    # restarted node, wrong lineage
    theirs = dict(mine, previous=HM.pin(f1))
    assert svc._agreed(theirs, mine) == theirs                  # held release: signs
    assert svc._agreed(dict(mine, previous="ab" * 32), mine) is None   # unknown predecessor
    assert svc._agreed(dict(theirs, root="00" * 32), mine) is None      # state must match exactly
    assert svc._agreed(dict(mine, previous=None), theirs) is None       # cannot strip lineage


def test_gc_keeps_fresh_unreferenced_fragments(tmp_path):
    """Regression from the 21-pair run: releases can arrive out of order, so a
    fragment stored for a checkpoint whose bundle is not here yet must survive
    gc; only old leftovers of aborted attempts go."""
    store = HN.Store(str(tmp_path / "heal"))
    fresh = tmp_path / "heal" / "fragments" / ("aa" * 32)
    old = tmp_path / "heal" / "fragments" / ("bb" * 32)
    for d in (fresh, old):
        d.mkdir(parents=True)
        (d / "x.0.part").write_bytes(b"1")
    t = time.time() - HN.LEFTOVER_GRACE - 5
    os.utime(old, (t, t))
    store.gc(2)
    assert fresh.exists() and not old.exists()
