"""v0.31 storage market model: encryption, 5+2 recovery, anchor, checks, self-dealing attack."""
import itertools
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

from omunta.core import pq                                  # noqa: E402
from omunta.core.codec import Reject, encode                # noqa: E402
from omunta.research import porep_toy as T                  # noqa: E402
from omunta.research import storage_market as S             # noqa: E402


@pytest.fixture(scope="module")
def owner():
    return pq.kem_keypair()


@pytest.fixture(scope="module")
def stored(owner):
    pt = os.urandom(300_000)
    blob = S.encrypt(pt, owner[0])
    prep = S.prepare(blob)
    tx = S.anchor(prep, owner="o", duration_epochs=12, fee=84_000)
    return pt, blob, prep, tx


def test_roundtrip_and_wrong_key(owner, stored):
    pt, blob, _, _ = stored
    assert S.decrypt(blob, owner[1]) == pt
    with pytest.raises(Exception):
        S.decrypt(blob, pq.kem_keypair()[1])


def test_tamper_detected(owner, stored):
    _, blob, _, _ = stored
    bad = bytearray(blob)
    bad[S.HEADER + 10] ^= 1
    with pytest.raises(Exception):
        S.decrypt(bytes(bad), owner[1])


def test_plaintext_not_in_fragments(stored):
    pt, _, prep, _ = stored
    probe = pt[1000:1064]
    assert all(probe not in f for f in prep["fragments"])


def test_any_five_of_seven_rebuild(stored):
    _, blob, prep, _ = stored
    for keep in itertools.combinations(range(S.N), S.K):
        assert S.rs_decode({i: prep["fragments"][i] for i in keep})[:len(blob)] == blob


def test_four_fragments_are_not_enough(stored):
    _, _, prep, _ = stored
    with pytest.raises(Reject):
        S.rs_decode({i: prep["fragments"][i] for i in range(4)})


def test_anchor_holds_only_roots_and_terms(stored):
    _, _, _, tx = stored
    assert len(tx["roots"]) == 7 and all(len(r) == 64 for r in tx["roots"])
    assert len(encode(tx)) < 1024
    assert "fragments" not in tx and "key" not in str(sorted(tx))


def test_checks_pass_and_forged_leaf_fails(stored):
    _, _, prep, tx = stored
    n = prep["frag_len"] // S.LEAF
    for f in range(S.N):
        idx = S.challenge("b", tx["id"], 3, f, n, 6)
        good = S.respond(prep["fragments"][f], prep["levels"][f], idx)
        assert S.verify_response(tx, f, idx, good)
        other = S.respond(prep["fragments"][(f + 1) % S.N], prep["levels"][(f + 1) % S.N], idx)
        assert not S.verify_response(tx, f, idx, other)
        bad = list(good)
        leaf, path = bad[-1]
        bad[-1] = (bytes([leaf[0] ^ 1]) + leaf[1:], path)
        assert not S.verify_response(tx, f, idx, bad)


def test_zero_padding_is_a_valid_leaf_until_modified():
    prep = S.prepare(b"short blob")
    tx = S.anchor(prep, owner="o", duration_epochs=1, fee=84)
    padding = S.K - 1
    response = S.respond(prep["fragments"][padding], prep["levels"][padding], [0])
    leaf, path = response[0]
    assert leaf == bytes(S.LEAF)
    assert S.verify_response(tx, padding, [0], response)
    assert not S.verify_response(tx, padding, [0], [(b"\x01" + leaf[1:], path)])


def test_payout_conserves_fee(stored):
    _, _, _, tx = stored
    pay, rest = S.epoch_payout(tx)
    assert pay * S.N + rest == tx["fee"] // tx["duration"] and 0 <= rest < S.N
    assert "burn_permille" not in tx


def test_assignment_needs_distinct_regions_and_ignores_client():
    cands = {f"n{i}": f"r{i % 9}" for i in range(40)}
    a = S.assign("beacon", "anchor", cands)
    assert len(a) == 7 and len({cands[x] for x in a}) == 7
    assert a == S.assign("beacon", "anchor", dict(reversed(list(cands.items()))))
    with pytest.raises(ValueError):
        S.assign("beacon", "anchor", {f"n{i}": f"r{i % 6}" for i in range(40)})


def test_self_dealer_passes_checks_without_storing(owner):
    A = S.GenerationAttacker(owner[0], 2_000_000, keep_height=4)
    prep = S.prepare(A.blob())
    tx = S.anchor(prep, owner="self", duration_epochs=4, fee=400)
    kept = A.precompute_upper()
    assert kept * 200 < S.N * prep["frag_len"]
    n = prep["frag_len"] // S.LEAF
    for f in range(S.N):
        idx = S.challenge("x", tx["id"], 1, f, n, 8)
        assert S.verify_response(tx, f, idx, A.respond(f, idx))


def test_toy_seal_roundtrip_and_checkpoint_cheat():
    leaves = [os.urandom(T.LEAF) for _ in range(40)]
    rid = os.urandom(32)
    sealed = T.seal(leaves, rid, 5)
    assert T.unseal(sealed, rid, 5) == leaves
    assert T.seal(leaves, os.urandom(32), 5) != sealed
    cheat = T.CheckpointCheater(leaves, rid, 5, every=8)
    assert all(cheat.leaf(j) == sealed[j] for j in range(40))
    assert cheat.stored_extra_bytes() == 32 * 5
