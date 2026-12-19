"""v0.22: records too large for one page travel in authenticated fragments."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "v20"))
from test_stabilization import Chain, wire_roundtrip  # noqa: E402

from omunta.core.codec import MAX_WIRE, Reject, encode  # noqa: E402
from omunta.node import chunks as CH, logic  # noqa: E402
from omunta.node.logic import NodeLogic  # noqa: E402
from omunta.node.sync import page  # noqa: E402


def drive(target, sources, request, limit=400, tamper=None):
    """Alternate between sources (peer change) until no reply is requested."""
    n = 0
    while request and n < limit:
        src = sources[n % len(sources)]
        replies = [m for d, m in src.handle(request) if d == "reply"]
        n += 1
        if not replies:
            return n
        msg = replies[0]
        if tamper:
            msg = tamper(msg)
        out = target.handle(wire_roundtrip(msg))
        request = next((m for d, m in out if d == "reply"), None)
    return n


@pytest.fixture
def small_budget(monkeypatch):
    """Force fragmentation of real certified records by lowering the page budget."""
    chain = Chain(16)
    for _ in range(3):
        chain.round()
    size = len(encode(chain.ledger.records[1]))
    monkeypatch.setattr(logic, "SYNC_BUDGET", size // 2)
    monkeypatch.setattr(CH, "FRAGMENT", max(1024, size // 5))
    return chain


def test_blocked_page_resumes_through_fragments(small_budget):
    chain = small_budget
    late = NodeLogic(chain.genesis)
    drive(late, [chain.node], {"t": "get_registry", "from": 0})
    assert late.ledger.reg.head == chain.ledger.reg.head
    assert late.chunks.stats["completed"] == chain.ledger.reg.step and late.chunks.stats["fragments"] >= 15


def test_peer_change_duplicates_and_reordering(small_budget):
    chain = small_budget
    other = NodeLogic(chain.genesis)
    drive(other, [chain.node], {"t": "get_registry", "from": 0})
    late = NodeLogic(chain.genesis)
    raw = encode(chain.ledger.records[0])
    m = CH.manifest("registry", 0, raw)
    order = list(reversed(range(len(m["hashes"]))))
    for i in order:
        frag = CH.fragment(raw, m, i)
        late.handle(frag)
        late.handle(frag)          # duplicate
    assert late.ledger.reg.step == 1 and late.chunks.stats["duplicates"] == len(order) - 1
    drive(late, [chain.node, other], {"t": "get_registry", "from": 1})
    assert late.ledger.reg.head == chain.ledger.reg.head


def test_invalid_fragment_and_bad_manifest_do_not_block_the_cursor(small_budget):
    chain = small_budget
    late = NodeLogic(chain.genesis)
    raw = encode(chain.ledger.records[0])
    good = CH.manifest("registry", 0, raw)
    frag = CH.fragment(raw, good, 0)
    bad_data = dict(frag, data=("00" if frag["data"][:2] != "00" else "01") + frag["data"][2:])
    with pytest.raises(Reject):
        late.chunks.add(bad_data, lambda k, i: True)
    # A peer serves a self-consistent manifest of a forged record (valid shape, invalid certificate).
    forged = bytearray(raw)
    pos = forged.find(b'"slot":')
    forged[pos + 7:pos + 8] = b"9" if forged[pos + 7:pos + 8] != b"9" else b"8"
    fm = CH.manifest("registry", 0, bytes(forged))
    for i in range(len(fm["hashes"])):
        late.handle(CH.fragment(bytes(forged), fm, i))
    assert late.ledger.reg.step == 0 and fm["digest"] in late.chunks.bad
    with pytest.raises(Reject):
        late.chunks.add(CH.fragment(bytes(forged), fm, 0), lambda k, i: True)
    drive(late, [chain.node], {"t": "get_registry", "from": 0})
    assert late.ledger.reg.head == chain.ledger.reg.head


def test_restart_resumes_partial_spool(small_budget, tmp_path):
    chain = small_budget
    path = str(tmp_path / "ledger.sqlite3")
    late = NodeLogic(chain.genesis, db_path=path)
    raw = encode(chain.ledger.records[0])
    m = CH.manifest("registry", 0, raw)
    for i in range(len(m["hashes"]) - 1):
        late.handle(CH.fragment(raw, m, i))
    late.ledger.close()          # process abort before the last fragment
    again = NodeLogic(chain.genesis, db_path=path)
    assert again.chunks.stats["resumed"] == 1
    assert [i for _, i in again.chunks.wanted("registry", 0)] == [len(m["hashes"]) - 1]
    again.handle(CH.fragment(raw, m, len(m["hashes"]) - 1))
    assert again.ledger.reg.step == 1
    assert not os.listdir(tmp_path / "partial")
    again.ledger.close()


def test_spool_writes_only_the_new_fragment_and_rechecks_prior_data(small_budget, tmp_path):
    raw = encode(small_budget.ledger.records[0])
    m = CH.manifest("registry", 0, raw)
    assert len(m["hashes"]) > 2
    spool = CH.Assembler(str(tmp_path))

    def needed(kind, index):
        return (kind, index) == ("registry", 0)

    assert spool.add(CH.fragment(raw, m, 0), needed) is None
    partial = tmp_path / (m["digest"] + ".part")
    damaged = bytes([raw[0] ^ 1])
    with partial.open("r+b") as f:
        f.write(damaged)
    assert spool.add(CH.fragment(raw, m, 1), needed) is None
    with partial.open("rb") as f:
        assert f.read(1) == damaged
        f.seek(CH.FRAGMENT)
        assert f.read(CH.FRAGMENT) == raw[CH.FRAGMENT:2 * CH.FRAGMENT]

    resumed = CH.Assembler(str(tmp_path))
    missing = [i for _, i in resumed.wanted("registry", 0)]
    assert missing == [0, *range(2, len(m["hashes"]))]
    for i in missing:
        result = resumed.add(CH.fragment(raw, m, i), needed)
    assert result == raw


def test_fragment_layout_stays_fixed_across_peer_changes(small_budget):
    raw = encode(small_budget.ledger.records[0])
    m = CH.manifest("registry", 0, raw)
    spool = CH.Assembler(None)

    def needed(kind, index):
        return (kind, index) == ("registry", 0)

    spool.add(CH.fragment(raw, m, 0), needed)
    hashes = list(m["hashes"])
    hashes[-1] = ("0" if hashes[-1][0] != "0" else "1") + hashes[-1][1:]
    inconsistent = dict(m, hashes=hashes)
    with pytest.raises(Reject, match="manifest changed"):
        spool.add(CH.fragment(raw, inconsistent, 1), needed)
    missing = [i for _, i in spool.wanted("registry", 0)]
    assert missing == list(range(1, len(m["hashes"])))
    for i in missing:
        result = spool.add(CH.fragment(raw, m, i), needed)
    assert result == raw


@pytest.mark.parametrize("receive_page", [True, False])
def test_stale_spool_is_removed_after_registry_advances(small_budget, tmp_path, receive_page):
    chain = small_budget
    database = str(tmp_path / "ledger.sqlite3")
    late = NodeLogic(chain.genesis, db_path=database)
    record = chain.ledger.records[0]
    raw = encode(record)
    m = CH.manifest("registry", 0, raw)
    late.handle(CH.fragment(raw, m, 0))
    assert late.chunks.wanted("registry", 0) and os.listdir(tmp_path / "partial")
    if receive_page:
        late.handle({"t": "registry_records", "from": 0, "records": [record]})
        assert not late.chunks.parts and not os.listdir(tmp_path / "partial")
    else:
        # A previous process may have advanced without pruning its spool.
        late.ledger._apply_registry(record)
    assert late.ledger.reg.step == 1
    late.ledger.close()
    reopened = NodeLogic(chain.genesis, db_path=database)
    assert reopened.ledger.reg.step == 1 and not reopened.chunks.parts
    assert not os.listdir(tmp_path / "partial")
    reopened.ledger.close()


@pytest.mark.parametrize("damage", ["bitmap", "metadata-size", "fragment-size"])
def test_restart_rejects_invalid_spool_files(small_budget, tmp_path, damage):
    raw = encode(small_budget.ledger.records[0])
    m = CH.manifest("registry", 0, raw)
    spool = CH.Assembler(str(tmp_path))
    spool.add(CH.fragment(raw, m, 0), lambda kind, index: (kind, index) == ("registry", 0))
    meta = tmp_path / (m["digest"] + ".json")
    data = tmp_path / (m["digest"] + ".part")
    if damage == "bitmap":
        meta.write_text(json.dumps({"m": m, "have": [len(m["hashes"])]}))
    elif damage == "metadata-size":
        with meta.open("ab") as f:
            f.truncate(MAX_WIRE)
    else:
        with data.open("ab") as f:
            f.truncate(m["size"] + 1)

    reopened = CH.Assembler(str(tmp_path))
    assert not reopened.parts and not meta.exists() and not data.exists()


@pytest.mark.parametrize("delta,verdict", [(-1, "ok"), (0, "ok"), (1, "protocol-invalid")])
def test_manifest_size_limits(delta, verdict):
    size = MAX_WIRE + delta
    n = -(-size // CH.FRAGMENT)
    m = {"kind": "registry", "index": 0, "size": size, "fragment": CH.FRAGMENT,
         "hashes": ["00" * 32] * n, "digest": "00" * 32}
    assert CH.classify(m) == verdict
    if verdict != "ok":
        a = CH.Assembler(None)
        with pytest.raises(Reject, match="protocol size limit"):
            a.add({"t": "chunk", "manifest": m, "i": 0, "data": ""}, lambda k, i: True)
        assert not a.parts


def test_page_budget_boundaries():
    env = lambda i, more, blocked: {"t": "x", "next": i, "more": more, "blocked": blocked, "records": []}
    overhead = len(encode(env(1, False, False)))
    for size, blocked in ((MAX_WIRE - overhead - 20, False), (MAX_WIRE - overhead + 5, True), (MAX_WIRE, True)):
        rec = "a" * (size - 2)          # canonical string of exactly `size` bytes
        assert len(encode(rec)) == size
        assert page(lambda i: rec, env, 0, 1)["blocked"] is blocked
