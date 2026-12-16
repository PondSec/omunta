"""1500 Sybil identities: no voting power, no seat, no eclipse of the address book."""
import os
import time

import pytest

from omunta import devnet
from omunta.core import messages as M, pq
from omunta.core.codec import Reject
from omunta.node import netaddr
from omunta.node.p2p import BOOK_PER_GROUP, P2P
from helpers import Driver
from test_membership import retire

N = 1500


@pytest.fixture(scope="module")
def sybils():
    # one ML-DSA key per identity is enough for the voting-power check; full
    # declarations (3 keys + PoPs) are built for a sample below
    return [os.urandom(32) for _ in range(N)]


def test_sybil_identities_gain_no_voting_power(sybils):
    d = Driver((4,))
    d.run_rounds(2)
    cfg = d.reg.config()
    before = (sorted(cfg.eligible), cfg.geometry.flat, cfg.geometry.regional, cfg.geometry.min_conflict_keys(), cfg.digest)
    rejected = 0
    for i in range(N):
        seat = f"r0-g{i % 4}"
        c = devnet.Operator(seat, "r0", f"sybil-{i}", sybils[i], os.urandom(32), os.urandom(32), [])
        try:
            d.apply(d.body(round_=False, change={"kind": "nominate", "seat": seat,
                                                 "application": c.declaration(d.g["network"])}))
        except Reject:
            rejected += 1
        if i == 60:          # declarations are expensive; the rest only need the cheap signature path
            break
    assert rejected == 61
    cfg2 = d.reg.config()
    after = (sorted(cfg2.eligible), cfg2.geometry.flat, cfg2.geometry.regional, cfg2.geometry.min_conflict_keys(), cfg2.digest)
    assert before == after
    # votes from non-seat keys are ignored by certificate checking
    from omunta.core.certs import check_sigs
    msg = ["x"]
    sigs = [[f"r0-g{i % 4}", 0, pq.sign(sybils[i], msg)] for i in range(N)]
    with pytest.raises(Reject):
        check_sigs(cfg2, sigs, msg)


def test_vacancy_admits_at_most_one_identity_per_cooldown(sybils):
    d = Driver((4,))
    d.run_rounds(2)
    d.apply(d.body(change=retire(d, d.ops[3])))
    d.run_rounds(d.reg.params.rotation_cooldown)
    ok = 0
    for i in range(20):
        c = devnet.Operator("r0-g3", "r0", f"sybil-{i}", sybils[i], os.urandom(32), os.urandom(32), [])
        try:
            d.apply(d.body(round_=False, change={"kind": "nominate", "seat": "r0-g3",
                                                 "application": c.declaration(d.g["network"])}))
            ok += 1
        except Reject:
            pass
    assert ok == 1
    # a candidate has no seat in the eligible set until certified activation after probation
    assert "r0-g3" not in d.reg.config().eligible


def test_address_book_resists_single_group_flood(sybils, tmp_path):
    p = P2P(chain="00" * 32, p2p_seed=os.urandom(32), data_dir=str(tmp_path), listen_host="127.0.0.1",
            listen_port=0, bootstrap=[], allow_private=True, advertise=None, on_message=None, role="full-node")
    now = int(time.time())
    for i, seed in enumerate(sybils):
        r = {"key": pq.public_key(seed), "host": f"10.66.{i // 250}.{i % 250 + 1}", "port": 9645, "ts": now,
             "role": "guardian"}
        p._peer_record({"t": "peer", "rec": r, "sig": pq.sign(seed, M.peer_record(p.chain, r))})
    assert len(p.book) == BOOK_PER_GROUP                 # 1500 records from one /16 -> 16 entries
    honest = []
    for j in range(8):
        seed = os.urandom(32)
        r = {"key": pq.public_key(seed), "host": f"10.{j + 1}.0.1", "port": 9645, "ts": now, "role": "guardian"}
        p._peer_record({"t": "peer", "rec": r, "sig": pq.sign(seed, M.peer_record(p.chain, r))})
        honest.append((r["host"], 9645))
    assert all(h in p.book for h in honest)
    picks = p.pick_candidates(time.time())
    groups = [netaddr.group(h) for h, _ in picks]
    assert len(groups) == len(set(groups))               # at most one outbound dial per group
    assert sum(g == "10.66.0.0/16" for g in groups) <= 1


def test_forged_and_stale_records_ignored(tmp_path):
    p = P2P(chain="00" * 32, p2p_seed=os.urandom(32), data_dir=str(tmp_path), listen_host="127.0.0.1",
            listen_port=0, bootstrap=[], allow_private=False, advertise=None, on_message=None, role="full-node")
    seed, other = os.urandom(32), os.urandom(32)
    now = int(time.time())
    good = {"key": pq.public_key(seed), "host": "93.184.216.34", "port": 9645, "ts": now, "role": "guardian"}
    cases = [
        (dict(good), pq.sign(other, M.peer_record(p.chain, good))),            # wrong signer
        (dict(good, ts=now - 3 * 86400), None),                                # stale
        (dict(good, host="127.0.0.1"), None),                                  # SSRF / loopback
        (dict(good, host="169.254.169.254"), None),                            # cloud metadata
        (dict(good, host="10.0.0.1"), None),                                   # private without allow_private
    ]
    for rec, sig in cases:
        p._peer_record({"t": "peer", "rec": rec, "sig": sig or pq.sign(seed, M.peer_record(p.chain, rec))})
    assert p.book == {}


def test_valid_public_record_accepted(tmp_path):
    p = P2P(chain="00" * 32, p2p_seed=os.urandom(32), data_dir=str(tmp_path), listen_host="127.0.0.1",
            listen_port=0, bootstrap=[], allow_private=False, advertise=None, on_message=None, role="full-node")
    seed = os.urandom(32)
    rec = {"key": pq.public_key(seed), "host": "93.184.216.34", "port": 9645, "ts": int(time.time()), "role": "guardian"}
    p._peer_record({"t": "peer", "rec": rec, "sig": pq.sign(seed, M.peer_record(p.chain, rec))})
    assert ("93.184.216.34", 9645) in p.book
