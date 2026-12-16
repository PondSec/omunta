"""v0.22 bootstrap: announcements, address book, packages, invites, state machine."""
import json
import os
import random

import pytest

from omunta import devnet
from omunta.core import pq
from omunta.core.codec import Reject
from omunta.core.registry import Registry
from omunta.node import bootstrap as B

NOW = 1_800_000_000


@pytest.fixture(scope="module")
def net():
    ops = devnet.make_operators([4])
    g = devnet.make_genesis(ops, start_unix=1000)
    return ops, g, Registry(g)


def test_n05_newer_signed_address_wins_old_wrong_chain_and_expired_are_dropped(net):
    ops, g, reg = net
    chain = reg.chain
    book = B.AddressBook(None)
    seed = ops[0].p2p_seed
    a1 = B.announce(chain, seed, "93.184.216.5", 9645, 1, NOW)
    a2 = B.announce(chain, seed, "45.33.32.7", 9645, 2, NOW)
    assert book.accept_announcement(B.check_announcement(chain, a2, NOW, allow_private=False), NOW)
    assert not book.accept_announcement(B.check_announcement(chain, a1, NOW, allow_private=False), NOW)
    assert list(book.entries) == [("45.33.32.7", 9645)]
    with pytest.raises(Reject):
        B.check_announcement("0" * 64, a2, NOW, allow_private=False)        # other network
    with pytest.raises(Reject):
        B.check_announcement(chain, a2, NOW + B.ANN_DEFAULT_LIFETIME + 1, allow_private=False)
    forged = json.loads(json.dumps(a2))
    forged["body"]["host"] = "45.79.1.66"
    with pytest.raises(Reject):
        B.check_announcement(chain, forged, NOW, allow_private=False)
    too_long = B.announce(chain, seed, "45.33.32.7", 9645, 3, NOW, lifetime=B.ANN_MAX_LIFETIME + 60)
    with pytest.raises(Reject):
        B.check_announcement(chain, too_long, NOW, allow_private=False)
    loop = B.announce(chain, seed, "127.0.0.1", 9645, 4, NOW)
    with pytest.raises(Reject):
        B.check_announcement(chain, loop, NOW, allow_private=True)
    book.expire(NOW + B.ANN_DEFAULT_LIFETIME + 1, set())
    assert not book.entries


def test_n06_roles_come_from_the_registry_and_retired_keys_are_invalidated(net):
    ops, g, reg = net
    s = json.loads(json.dumps(reg.s))
    keys = B.guardian_p2p_keys(s)
    assert set(keys) == {pq.key_id(o.p2p_key) for o in ops}
    gone = next(op for op, o in s["ops"].items() if o["p2p"] == ops[1].p2p_key)
    s["ops"][gone]["status"] = "retired"
    retired = B.retired_p2p_keys(s)
    assert retired == {pq.key_id(ops[1].p2p_key)}
    book = B.AddressBook(None)
    b = B.check_announcement(reg.chain, B.announce(reg.chain, ops[1].p2p_seed, "93.184.216.9", 1, 1, NOW), NOW,
                             allow_private=False)
    book.accept_announcement(b, NOW)
    book.add("93.184.216.10", 2, pq.key_id(ops[1].p2p_key), "manual")
    assert book.expire(NOW, retired) == 2 and not book.entries


def test_n06_stale_package_is_unconfirmed_and_foreign_package_refused(net):
    ops, g, reg = net
    chain = reg.chain
    cfg0 = reg.config(0)
    anns = [B.announce(chain, o.p2p_seed, f"93.184.216.{i + 1}", 9645, 1, NOW) for i, o in enumerate(ops)]
    pkg = B.make_package(chain, config_version=3, config_digest="ab" * 32, reference={"body": {"step": 9}},
                         announcements=anns, now=NOW)
    res = B.verify_package(pkg, chain=chain, known_configs={cfg0.digest: cfg0}, check_reference=lambda r, c: None,
                           now=NOW, allow_private=False)
    assert res["status"] == "unconfirmed" and len(res["endpoints"]) == 4      # usable, never shown as current
    ok = B.make_package(chain, config_version=0, config_digest=cfg0.digest, reference={"body": {"step": 9}},
                        announcements=anns, now=NOW)

    def bad(record, cfg):
        raise Reject("certificate")
    assert B.verify_package(ok, chain=chain, known_configs={cfg0.digest: cfg0}, check_reference=bad, now=NOW,
                            allow_private=False)["status"] == "invalid-reference"
    assert B.verify_package(ok, chain=chain, known_configs={cfg0.digest: cfg0}, check_reference=lambda r, c: None,
                            now=NOW, allow_private=False)["status"] == "verified"
    with pytest.raises(Reject, match="fingerprint"):
        B.verify_package(dict(ok, chain="0" * 64), chain=chain, known_configs={}, check_reference=None, now=NOW,
                         allow_private=False)


def test_invite_is_compact_ip_only_and_network_bound(net):
    ops, g, reg = net
    ends = [("93.184.216.1", 9645, pq.key_id(ops[0].p2p_key)), ("2001:db8::5", 9645, pq.key_id(ops[1].p2p_key))]
    link = B.invite(reg.chain, ends)
    assert len(link) < 400                      # fits a QR code
    assert B.parse_invite(link, reg.chain) == ends
    with pytest.raises(Reject):
        B.parse_invite(link, "0" * 64)
    with pytest.raises(Reject):
        B.parse_invite(B.invite(reg.chain, [("seed.example.org", 1, "00" * 32)]), reg.chain)


def test_book_atomic_save_keeps_last_good(tmp_path):
    book = B.AddressBook(str(tmp_path))
    book.add("93.184.216.1", 1, "aa" * 32, "manual")
    book.save(success=True)
    book.entries.clear()
    book.add("93.184.216.2", 2, "bb" * 32, "package")
    book.save(success=False)
    (tmp_path / B.BOOK_FILE).write_text("{broken")
    again = B.AddressBook(str(tmp_path))
    assert list(again.entries) == [("93.184.216.1", 1)]     # fell back to the last working set
    assert not list(tmp_path.glob("*.tmp"))


def test_choose_spreads_groups_sources_and_caps_guardians():
    book = B.AddressBook(None)
    guardians = {}
    for i in range(4):
        kid = f"{i:064x}"
        guardians[kid] = f"op{i}"
        book.add(f"10.{i}.0.1", 9645, kid, "package")
        book.entries[(f"10.{i}.0.1", 9645)]["ok"] = NOW
    for i in range(20):
        book.add(f"172.{16 + i % 16}.{i}.1", 9645, f"{100 + i:064x}", "announcement")
    picks = B.choose(book, NOW, want=8, connected=set(), guardian_keys=guardians, rng=random.Random(1))
    groups = {h.rsplit(".", 2)[0] for h, _ in picks}
    assert len(picks) == 8 and len(groups) == 8
    assert sum(book.entries[p]["kid"] in guardians for p in picks) <= 4


def test_backoff_and_state_machine():
    assert all(1 <= B.backoff(1, lambda: r) <= 4 for r in (0, 0.5, 1))
    assert B.backoff(30, lambda: 1) == B.BACKOFF_MAX
    p = B.PeerState(0)
    for s in ("connecting", "handshake", "exchange", "ready"):
        p.go(s, 1)
    assert p.check(5) is None and p.check(12) == "ping" and p.check(41) == "dead"
    with pytest.raises(Reject):
        p.go("handshake", 42)
    p.go("stale", 42)
    p.go("backoff", 42)
    assert p.fails == 1


def test_announcements_survive_restart_until_they_expire(tmp_path, net):
    ops, g, reg = net
    book = B.AddressBook(str(tmp_path))
    b = B.check_announcement(reg.chain, B.announce(reg.chain, ops[2].p2p_seed, "93.184.216.20", 9645, 5, NOW), NOW,
                             allow_private=False)
    book.accept_announcement(b, NOW)
    book.save(success=True)
    again = B.AddressBook(str(tmp_path))
    assert again.expire(NOW + 60, set()) == 0 and ("93.184.216.20", 9645) in again.entries
    assert again.ann[b["key"]]["seq"] == 5
    assert again.expire(NOW + B.ANN_DEFAULT_LIFETIME + 1, set()) == 1
