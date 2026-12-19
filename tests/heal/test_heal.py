from itertools import combinations, permutations
from pathlib import Path
import random, sys, threading
import pytest
from omunta import devnet, snapshot
from omunta.core import pq
from omunta.core.codec import Reject
from omunta.heal import coding as ec
from omunta.heal.geometry import plan
from omunta.heal.service import CheckpointStore, Holder, prepare, statement

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "v20"))
from test_stabilization import Chain

sys.path.pop(0)
R = range(7)


@pytest.mark.parametrize("size", [1, 639, 640, 641, 1280, 27013])
@pytest.mark.parametrize("lost", list(combinations(R, 2)))
def test_pair(size, lost):
    data = random.Random(size).randbytes(size)
    for mode in ("MSR", "RS"):
        p = ec.encode(data, mode)
        m = ec.manifest(p, data, mode)
        good = {j: p[j] for j in R if j not in lost}
        assert ec.restore(m, good) == data
        good.pop(next(iter(good)))
        with pytest.raises(ValueError):
            ec.restore(m, good)


@pytest.mark.parametrize("i,j", list(permutations(R, 2)))
def test_halves(i, j):
    data = random.Random(i * 7 + j).randbytes(1301)
    p = ec.encode(data, "MSR")
    m = ec.manifest(p, data, "MSR")
    a = {r: ec.half(p[r], i, m["w"]) for r in R if r != i}
    assert ec.fast(m, i, a) == p[i]
    a[j] = bytes([a[j][0] ^ 1]) + a[j][1:]
    with pytest.raises(ValueError):
        ec.fast(m, i, a)


@pytest.fixture(scope="module")
def sample():
    original = devnet.make_operators
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(devnet, "make_operators", lambda sizes: original([4] * 7))
        c = Chain()
    ops = sorted(c.ops, key=lambda o: o.seat)
    cfg = c.ledger.config()
    snaps = []
    c.fund()
    for _ in range(2):
        s = snapshot.export(c.ledger)
        s["attestations"] = [snapshot.attest(s, o.seat, o.guardian_seed) for o in ops]
        snaps.append(s)
        c.round()
    return c, cfg, ops, snaps


@pytest.mark.parametrize("b", range(3))
@pytest.mark.parametrize("idx", R)
def test_sharp_bound(sample, b, idx):
    g = sample[1].geometry
    copies = [2 + b] * 7
    assert plan(g, copies, 5, [b] * 7)["min_available"] == 5
    copies = [4] * 7
    copies[idx] = 1 + b
    x = plan(g, copies, 5, [b] * 7)
    assert x["min_available"] == 4 and not x["pass_check"]
    assert (
        sum(x["witness_online"]) >= 19 and sum(t >= 3 for t in x["witness_online"]) >= 5
    )


@pytest.fixture
def lab(tmp_path, sample):
    c, cfg, ops, snaps = sample
    h = {
        o.seat: Holder(
            tmp_path / o.seat, o.seat, lambda m, o=o: pq.sign(o.guardian_seed, m)
        )
        for o in ops
    }
    v = CheckpointStore(tmp_path / "meta", c.genesis, cfg, h)

    def candidate(index=0, parent=None, b=0):
        s = snaps[index]
        body = prepare(s, cfg, parent, b)
        return (
            s,
            body,
            [[o.seat, pq.sign(o.guardian_seed, statement(body))] for o in ops[:19]],
        )

    return v, h, candidate


def test_publish(lab, tmp_path, sample):
    v, h, make = lab
    s, b, sigs = make()
    with pytest.raises(Reject):
        v.publish(s, b, sigs[:-1], h)
    with pytest.raises(Reject):
        v.publish(s, dict(b, budget=1), sigs, h)
    with pytest.raises(Reject):
        v.publish(sample[3][1], b, sigs, h)
    p = v.publish(s, b, sigs, h)
    with pytest.raises(Reject):
        v.publish(*make(0, p), h)
    with pytest.raises(Reject):
        v.publish(*make(1, p), list(h)[:19])
    assert v.current(p) == b
    q = v.publish(*make(1, p), h)
    with pytest.raises(Reject):
        v.current(p)
    with pytest.raises(Reject):
        v.publish(*make(), h)
    f = tmp_path / "exists"
    f.write_bytes(b"old")
    with pytest.raises(Reject):
        v.recover(q, h, f)
    assert f.read_bytes() == b"old"


def test_receipts(lab):
    v, h, make = lab
    s, b, sigs = make()
    p = v.publish(s, b, sigs, h)
    _, r = v.collect(b, h)
    for x in [dict(r, nonce="00" * 32), dict(r, receipts=r["receipts"] * 2)]:
        with pytest.raises(Reject):
            v.audit(b, x)
    assert v.tick(p, h)["writes"] == 0


@pytest.mark.parametrize("b", range(3))
def test_deletion(lab, b, tmp_path):
    v, h, make = lab
    s, m, sigs = make(b=b)
    p = v.publish(s, m, sigs, h)
    if b:
        with pytest.raises(Reject):
            v.publish(*make(1, p, b - 1), h)
    for group in v.regions:
        for seat in group[:b]:
            h[seat].path(m).unlink()
    v.recover(p, h, tmp_path / "recovered").close()
    assert v.tick(p, h)["writes"] == 7 * b
    for group in v.regions[:3]:
        for seat in group:
            h[seat].path(m).unlink(missing_ok=True)
    assert v.tick(p, h)["status"] == "unavailable"
    with pytest.raises(Reject):
        v.recover(p, h, tmp_path / "insufficient")
    assert not (tmp_path / "insufficient").exists()


def test_watch(lab):
    v, h, make = lab
    s, b, sigs = make()
    p = v.publish(s, b, sigs, h)
    for seat in v.regions[0]:
        if h[seat].path(b).exists():
            h[seat].path(b).write_bytes(b"bad")
    e = threading.Event()
    results = []

    def emit(stats):
        results.append(stats)
        if len(results) == 2:
            e.set()

    v.watch(lambda: p, lambda: h, e, emit, interval=0.001)
    assert [r["method"] for r in results] == ["MSR", "audit"]
    assert results[0]["read_bytes"] == 384 * b["code"]["w"]


def test_bad_helper(lab, monkeypatch):
    v, h, make = lab
    s, b, sigs = make()
    p = v.publish(s, b, sigs, h)
    for seat in v.regions[0]:
        h[seat].path(b).unlink(missing_ok=True)
    for seat in v.regions[1]:
        monkeypatch.setattr(h[seat], "fetch", lambda *args: b"bad")
    r = v.tick(p, h)
    assert r["method"] == "MDS" and r["pass_check"] and r["writes"] == 4


def test_io_error(lab, monkeypatch):
    v, h, make = lab
    p = v.publish(*make(), h)

    def fail(*a):
        raise OSError("offline")

    for seat in v.regions[0]:
        monkeypatch.setattr(h[seat], "store", fail)
    with pytest.raises(Reject):
        v.publish(*make(1, p), h)
    assert v.tick(p, h)["pass_check"]


@pytest.mark.parametrize("budget", range(3))
def test_all_420_boundaries(sample, budget):
    geo = sample[1].geometry
    groups = [list(seats) for _, seats in geo.regions]
    data = random.Random(72).randbytes(833)
    parts = ec.encode(data, "MSR")
    m = ec.manifest(parts, data, "MSR")
    cases = 0
    for i, j in combinations(R, 2):
        for r in set(R) - {i, j}:
            for single in groups[r]:
                alive = {
                    seat
                    for k in R
                    if k not in (i, j)
                    for seat in groups[k]
                    if seat != single
                }
                assert len(alive) == 19 and geo.satisfied(alive)
                good = {}
                for k, group in enumerate(groups):
                    remaining = [s for s in group[: 2 + budget] if s in alive][budget:]
                    if remaining:
                        good[k] = parts[k]
                assert ec.restore(m, good) == data
                cases += 1
    assert cases == 420


def test_journal(tmp_path, lab, sample):
    v, h, make = lab
    p = v.publish(*make(), h)
    peer = sample[0].ledger
    with peer.mu:
        new = v.recover_to_peer(p, h, tmp_path / "head", peer)
        assert new.reg.head == peer.reg.head
        new.close()


from omunta.heal.routes import Map, advertisement, shortest
from omunta.heal.rejoin import seal, restore_guardian
from omunta.consensus.signer import Signer
from omunta.ledger import Ledger
from copy import deepcopy


@pytest.mark.parametrize(
    "bad",
    ["duplicate", "unused", "boolean", "negative", "overflow", "badpair", "empty"],
)
def test_table(sample, bad):
    reg = sample[0].ledger.reg
    rows = [cfg.wire() for cfg in reg.configs]
    data = snapshot.compact_configs(rows)
    assert snapshot.expand_configs(data) == rows
    if bad == "duplicate":
        data["table"].append(data["table"][-1])
    elif bad == "unused":
        data["table"].append("z")
    elif bad == "badpair":
        data["rows"][0]["keys"][0] = []
    elif bad == "empty":
        data["rows"] = []
    else:
        data["rows"][0]["keys"][0][1] = {
            "negative": -1,
            "overflow": 500,
            "boolean": True,
        }[bad]
    with pytest.raises(Reject):
        snapshot.expand_configs(data)


def test_compact_disk(sample, tmp_path):
    c, cfg, ops, _ = sample
    s = snapshot.export(c.ledger, compact=True)
    s["attestations"] = [snapshot.attest(s, o.seat, o.guardian_seed) for o in ops]
    path = str(tmp_path / "disk")
    Ledger(c.genesis, path, snapshot=s).close()
    l = Ledger(c.genesis, path)
    assert l.reg.head == c.ledger.reg.head and l.unspent() == c.ledger.unspent()
    l.close()
    s["format"] = snapshot.FORMAT
    with pytest.raises(Reject):
        Ledger(c.genesis, snapshot=s)


def test_routes(sample):
    c, cfg, ops, _ = sample
    chain = c.ledger.chain
    routes = Map(chain, cfg)
    x, y, z = ops[:3]

    def send(op, links, seq=1, t=13, now=13, signer=None):
        msg = advertisement(chain, cfg, op.seat, seq, t, links)
        routes.receive(
            op.seat, seq, t, links, pq.sign((signer or op).guardian_seed, msg), now
        )

    links = {y.seat: 4, z.seat: 100}
    send(x, links)
    assert routes.costs(x.seat, 13) == {x.seat: 0}
    send(y, {x.seat: 20, z.seat: 7})
    send(z, {x.seat: 5, y.seat: 7})
    assert routes.costs(x.seat, 13)[z.seat] == 11
    with pytest.raises(Reject):
        send(x, links)
    with pytest.raises(Reject):
        send(x, links, 2, signer=y)
    with pytest.raises(Reject):
        send(x, links, 2, now=20)
    with pytest.raises(Reject):
        send(x, {z.seat: 0}, 2)
    assert routes.costs(x.seat, 19) == {x.seat: 0}
    send(x, links, 2, 19, 19)
    assert routes.costs(x.seat, 19) == {x.seat: 0}


@pytest.mark.parametrize("lost", list(combinations(R, 2)))
def test_parallel(lab, tmp_path, lost):
    v, h, make = lab
    s, b, sigs = make()
    p = v.publish(s, b, sigs, h)
    online = {k for r in R if r not in lost for k in v.regions[r]}
    for r in R:
        if r not in lost:
            h[v.regions[r][0]].path(b).write_bytes(b"wrong")
    l = v.recover(
        p, online, tmp_path / "parallel", costs={k: i for i, k in enumerate(sorted(h))}
    )
    assert l.reg.head == b["head"]
    l.close()
    with pytest.raises(Reject):
        v.recover(p, sorted(online)[:16], tmp_path / "invalid", costs={})


@pytest.mark.parametrize(
    "case", ["absent", "empty", "wal", "identity", "active", "key", "stale"]
)
def test_fence(lab, sample, tmp_path, case):
    v, h, make = lab
    op = sample[2][0]
    p = tmp_path / "journal"
    key = op.guardian_key
    seed = op.guardian_seed
    live = set(h) - {op.seat}
    if case != "absent":
        signer = Signer(str(p), seed, v.chain)
        if case != "empty":
            signer.db.execute("insert into commits values('fixture',0,'example')")
        signer.close()
    if case == "wal":
        Path(str(p) + "-wal").touch()
    if case == "identity":
        with pytest.raises(Reject):
            seal(p, v.chain, sample[2][1].guardian_key)
        return
    if case == "active":
        live.add(op.seat)
    if case == "key":
        seed = sample[2][1].guardian_seed
    with pytest.raises(Reject):
        restore_guardian(
            v,
            "unused",
            live,
            None,
            op.seat,
            seed,
            p,
            "stale",
            tmp_path / "output",
            lambda: 0,
        )
    assert not (tmp_path / "output").exists()


from omunta.heal.rejoin import ReturnQueue


def test_observation(sample):
    q = ReturnQueue(sample[1])
    s = "r0-g0"
    with pytest.raises(Reject):
        q.request(s, None)
    q.request(s, "a" * 96)
    live = sample[1].eligible - {s}
    seen = []

    def activate(seat, h):
        seen.append((seat, h))

    for i, yes in enumerate([1, 1, 0, 1, 1]):
        assert q.poll(i, {s} if yes else set(), live, activate) is None
    with pytest.raises(Reject):
        q.poll(4, {s}, live, activate)
    assert q.poll(5, {s}, set(), activate) is None

    def transient(*a):
        raise OSError()

    with pytest.raises(OSError):
        q.poll(6, {s}, live, transient)
    assert q.poll(7, {s}, live, activate) == s
    assert q.poll(8, {s}, live, activate) is None
    assert seen == [(s, "a" * 96)]


@pytest.mark.parametrize("lost", list(combinations(R, 2)))
def test_auto_queue(sample, lost):
    cfg = sample[1]
    q = ReturnQueue(cfg)
    missing = {f"r{i}-g{j}" for i in lost for j in range(4)}
    for seat in sorted(missing):
        q.request(seat, "d" * 96)
    live = set(cfg.eligible) - missing
    seen = []

    def resume(s, h):
        seen.append(s)
        live.add(s)

    for i in range(10):
        q.poll(i, missing, live, resume)
    assert len(seen) == 8 and live == cfg.eligible and not q.waiting
    assert len({s[:2] for s in seen[:3]}) == 1
