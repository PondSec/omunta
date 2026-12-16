"""v0.24 dissemination: collectors, body references, relay deduplication, flow control.

All tests run real NodeLogic, ML-DSA signers and ledgers in the deterministic
simulator. Thresholds are never changed; only who receives which message."""
import asyncio
import os
import re

import pytest

from simkit import Net
from omunta.consensus import engine as E
from omunta.core import pq
from omunta.core.codec import hexstr
from omunta.node import p2p as P, transport as T


def kinds(net):
    seen = []

    def spy(src, dst, msg):
        t = msg.get("t")
        if t == "qc":
            seen.append(("qc", msg["qc"]["phase"], src, msg.get("body") is None))
        elif t == "vote":
            seen.append(("vote", msg["vote"]["phase"], src, dst))
        return msg
    net.net.filters.append(spy)
    return seen


def set_routing(n, routing):
    for node in n.net.nodes.values():
        node.engine.routing = routing


def test_v24_progress_agreement_and_one_commit_certificate_per_step():
    n = Net((4, 3), seed=11)
    seen = kinds(n)
    n.run(40)
    steps = [s for s, _ in n.heads().values()]
    assert min(steps) >= 8 and n.agree()
    for node in n.net.nodes.values():
        assert node.ledger.supply()["conserved"]
    commit_qcs = [x for x in seen if x[:2] == ("qc", "commit")]
    decided = min(steps)
    # One collector broadcast per step (7 receivers each); backups stay silent.
    senders_per_step = len(commit_qcs) / max(1, decided) / (len(n.net.nodes) - 1)
    assert senders_per_step <= 1.5
    # Prepare/precommit certificates refer to the proposal instead of copying it.
    assert all(x[3] for x in seen if x[0] == "qc" and x[1] in ("prepare", "precommit"))
    assert not any(x[3] for x in seen if x[:2] == ("qc", "commit"))


def test_v23_routing_still_available_and_heavier():
    counts = {}
    for routing in ("v23", "v24"):
        n = Net((4,), seed=5)
        set_routing(n, routing)
        seen = kinds(n)
        n.run(30)
        assert n.agree() and min(s for s, _ in n.heads().values()) >= 6
        counts[routing] = sum(1 for x in seen if x[:2] == ("qc", "commit")) / min(s for s, _ in n.heads().values())
    assert counts["v24"] * 3 < counts["v23"]


def test_leader_withholding_commit_certificate_is_covered_by_backup_collector():
    n = Net((4, 3), seed=2)
    n.run(10)
    withheld = []

    def leader_withholds(src, dst, msg):
        if msg.get("t") == "qc" and msg["qc"]["phase"] == "commit":
            ctx = n.node(src).ledger
            cfg = ctx.config(msg["qc"]["version"])
            if E.leader(cfg, msg["obj"], msg["step"], msg["qc"]["view"]) == src:
                withheld.append(msg["step"])
                return None
        return msg
    n.net.filters.append(leader_withholds)
    before = min(s for s, _ in n.heads().values())
    n.run(40)
    after = min(s for s, _ in n.heads().values())
    backups = sum(node.engine.stats.get("backup_certificates", 0) for node in n.net.nodes.values())
    assert withheld and backups >= 1
    assert after >= before + 4 and n.agree()


def test_all_commit_certificates_lost_recovers_by_view_change_without_conflict():
    n = Net((4,), seed=9)
    n.run(8)
    state = {"drop": True}

    def drop_commit(src, dst, msg):
        if state["drop"] and msg.get("t") == "qc" and msg["qc"]["phase"] == "commit":
            return None
        return msg
    n.net.filters.append(drop_commit)
    n.run(12)
    state["drop"] = False
    before = min(s for s, _ in n.heads().values())
    n.run(40)
    assert min(s for s, _ in n.heads().values()) >= before + 3 and n.agree()
    assert sum(node.engine.stats["views"] for node in n.net.nodes.values()) > 0


def test_lossy_network_v24_safety_and_progress():
    # 3 % random message loss (the simulator has no retransmission). Measured
    # v23/v24 comparison over seeds 4-6 and 3-10 % loss: research/v24/loss-compare.json
    n = Net((4, 3), seed=4, loss=0.03)
    n.run(80)
    assert n.agree() and min(s for s, _ in n.heads().values()) >= 20


def test_mixed_v23_and_v24_nodes_interoperate():
    n = Net((4, 3), seed=6)
    for i, (name, node) in enumerate(sorted(n.net.nodes.items())):
        node.engine.routing = "v23" if i % 2 else "v24"
    n.run(40)
    assert n.agree() and min(s for s, _ in n.heads().values()) >= 6


def test_collectors_are_deterministic_distinct_and_include_leader():
    n = Net((4, 3), seed=1)
    cfg = n.node("r0-g0").ledger.config()
    obj = "00" * 32
    for step in range(20):
        c = E.collectors(cfg, obj, step, 0, 2, E.leader(cfg, obj, step + 1, 0))
        assert c[0] == E.leader(cfg, obj, step, 0) and len(c) == len(set(c)) and 3 <= len(c) <= 4
        assert c == E.collectors(cfg, obj, step, 0, 2, E.leader(cfg, obj, step + 1, 0))


def test_semantic_relay_dedup_keeps_two_copies_for_equivocation():
    p = P.P2P.__new__(P.P2P)
    p.routing, p.semantic_count, p.types = "v24", {}, {}
    vote = {"t": "vote", "vote": {"obj": "a", "step": 1, "view": 0, "phase": "prepare", "seat": "r0-g0", "value": "x"}}
    other = {"t": "vote", "vote": dict(vote["vote"], value="y")}
    third = {"t": "vote", "vote": dict(vote["vote"], value="z")}
    assert p._relay_allowed(vote) and p._relay_allowed(other) and not p._relay_allowed(third)
    qc1 = {"t": "qc", "obj": "a", "step": 1, "qc": {"phase": "commit", "view": 0}}
    qc2 = {"t": "qc", "obj": "a", "step": 1, "qc": {"phase": "commit", "view": 3}}
    assert P.semantic_key(qc1) == P.semantic_key(qc2)
    assert P.semantic_key({"t": "tx"}) is None and p._relay_allowed({"t": "tx"})


def test_flow_control_throttles_instead_of_rejecting():
    bucket = T.TokenBucket(1000, 2000)
    assert bucket.take(2000) and bucket.delay(500) > 0.3
    assert bucket.delay(0) == 0.0

    async def run():
        data = b'{"t":"ping"}'
        reader = asyncio.StreamReader()
        for _ in range(3):
            reader.feed_data(len(data).to_bytes(4, "big") + data)
        conn = T.Conn(reader, None, outbound=False, addr=("127.0.0.1", 1))
        conn.msgs = T.TokenBucket(20, 1)
        out = [await conn.recv(timeout=2) for _ in range(3)]
        return out, conn.throttled
    out, throttled = asyncio.run(run())
    assert [m["t"] for m in out] == ["ping"] * 3 and throttled > 0.05


def test_hexstr_language_is_unchanged():
    ref = re.compile(r"[0-9a-f]*")
    samples = ["", "00", "0", "ab", "AB", "aB", "0g", "a b", " ab", "ab\n", "é1", "0x00", os.urandom(40).hex(),
               os.urandom(3309).hex(), os.urandom(3309).hex().upper()]
    for x in samples:
        assert hexstr(x) == (len(x) % 2 == 0 and ref.fullmatch(x) is not None), x
    assert not hexstr(b"00") and not hexstr(None) and hexstr("00" * 32, 32) and not hexstr("00" * 31, 32)


def test_verify_cache_binds_key_message_and_signature():
    s1, s2 = pq.new_seed(), pq.new_seed()
    k1, k2 = pq.public_key(s1), pq.public_key(s2)
    m = {"m": "x"}
    sig = pq.sign(s1, m)
    assert pq.verify(k1, m, sig) and pq.verify(k1, m, sig)
    assert not pq.verify(k2, m, sig) and not pq.verify(k1, {"m": "y"}, sig)
    forged = sig[:-2] + ("00" if sig[-2:] != "00" else "01")
    assert not pq.verify(k1, m, forged)


def test_registry_guardians_in_one_network_group_fill_the_book():
    """32 guardians in one /16 (one hoster) must all be reachable; gossip
    addresses from that group stay capped (eclipse protection)."""
    from omunta.node import bootstrap as B
    book = B.AddressBook(None)
    for i in range(64):
        assert book.add(f"10.1.{i}.1", 9000, "%064x" % i, "registry")
    added = sum(book.add(f"10.1.{i}.2", 9000, "%064x" % (1000 + i), "announcement") for i in range(40))
    assert added == 16 and len(book.entries) == 80


class _Conn:
    def __init__(self):
        self.sent = []

    def enqueue(self, frame, data=None):
        self.sent.append(frame)
        return True


def _gossip_node(links, total):
    p = P.P2P.__new__(P.P2P)
    p.routing, p.semantic_count, p.types, p.stats, p.fanout = "v24", {}, {}, {"dropped": 0}, 4
    keys = [pq.public_key(pq.new_seed()) for _ in range(total)]
    p.key = keys[0]
    p.guardian_keys = lambda: {pq.key_id(k) for k in keys}
    p.conns = {k: _Conn() for k in keys[1:1 + links]}
    return p


def test_gossip_widens_fanout_by_missing_guardian_links():
    msg = {"t": "vote", "vote": {"obj": "a", "step": 1, "view": 0, "phase": "commit", "seat": "r0-g1", "value": "x"}}
    full = _gossip_node(9, 10)                 # direct session to all 9 other guardians
    full._gossip(msg, 3, "aa" * 32)
    assert sum(bool(c.sent) for c in full.conns.values()) == 4
    partial = _gossip_node(6, 10)              # three guardians unreachable directly
    partial._gossip(msg, 3, "aa" * 32)
    assert all(c.sent for c in partial.conns.values())
    one_down = _gossip_node(8, 10)             # one crashed guardian: fanout 4 + 2, not all 8
    one_down._gossip(msg, 3, "aa" * 32)
    assert sum(bool(c.sent) for c in one_down.conns.values()) == 6
