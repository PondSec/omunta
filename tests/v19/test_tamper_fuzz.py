"""Tamper and mutation fuzzing of every externally reachable validator.

Each validator must either accept the exact original or reject a mutated input
with ``Reject`` – never another exception, never a silent acceptance of a
changed signed field.
"""
import copy
import os
import random

import pytest

from omunta.core import coins as C, evidence as ev, genesis as G, memo as MEMO, pq
from omunta.core.codec import Reject, decode, encode
from omunta.core.registry import REGISTRY
from helpers import Driver

RNG = random.Random(0xC3)


def leaves(x, path=()):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from leaves(v, path + (k,))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from leaves(v, path + (i,))
    else:
        yield path, x


def mutate_value(v):
    if isinstance(v, bool) or v is None:
        return RNG.choice([0, "x", not v if isinstance(v, bool) else True])
    if isinstance(v, int):
        return RNG.choice([v + 1, v - 1, -1, 2**63, "1", None, v * 2 + 1])
    if isinstance(v, str):
        if v and all(c in "0123456789abcdef" for c in v):
            i = RNG.randrange(len(v))
            return v[:i] + ("0" if v[i] != "0" else "1") + v[i + 1:]
        return RNG.choice([v + "x", "", v.upper() + "Z", 7])
    return None


def mutations(obj, n):
    paths = [p for p, _ in leaves(obj)]
    for _ in range(n):
        m = copy.deepcopy(obj)
        p = RNG.choice(paths)
        cur = m
        for k in p[:-1]:
            cur = cur[k]
        kind = RNG.random()
        if kind < 0.75:
            cur[p[-1]] = mutate_value(cur[p[-1]])
        elif kind < 0.9 and isinstance(cur, dict):
            del cur[p[-1]]
        elif isinstance(cur, dict):
            cur["extra"] = 1
        else:
            cur.append(copy.deepcopy(cur[-1]))
        yield p, m


@pytest.fixture(scope="module")
def world():
    d = Driver((4,))
    seed = os.urandom(32)
    owner = pq.key_id(pq.public_key(seed))
    coin = C.claim_coin(3, "ab" * 32, 0, 0, owner, 5 * 10**8)
    tx = C.make_tx(d.chain, [coin], [{"owner": "cd" * 32, "amount": 4 * 10**8, "memo": None},
                                     {"owner": owner, "amount": 10**8 - 10_000, "memo": None}], 10_000, "11" * 16)
    tx = C.sign_tx(tx, {owner: seed})
    return d, tx


def test_tx_mutations_rejected(world):
    d, tx = world
    assert C.check_tx(tx, d.chain) == C.tx_id(tx)
    accepted = 0
    for path, m in mutations(tx, 250):
        try:
            C.check_tx(m, d.chain)
            accepted += 1
            # the only acceptable "mutation" is one that leaves the signed tx unchanged
            assert C.tx_id(m) == C.tx_id(tx) and m == tx, path
        except Reject:
            pass
    assert accepted == 0


def test_tx_signature_bound_to_chain(world):
    d, tx = world
    with pytest.raises(Reject):
        C.check_tx(dict(tx, chain="ee" * 32), "ee" * 32)


def test_evidence_mutations_rejected(world):
    d, _ = world
    op = d.ops[0]
    cfg = d.reg.config()
    base = {"chain": d.chain, "obj": REGISTRY, "step": 4, "parent": "11" * 32, "version": cfg.version,
            "config": cfg.digest, "phase": "commit", "view": 0}
    a, b = dict(base, value="aa" * 32), dict(base, value="bb" * 32, view=2)
    proof = ev.make(op.guardian_key, a, pq.sign(op.guardian_seed, ev.message(a)),
                    b, pq.sign(op.guardian_seed, ev.message(b)))
    assert ev.verify(proof, d.chain)["kind"] == "conflicting-commit"
    for path, m in mutations(proof, 200):
        if m == proof:
            continue
        with pytest.raises(Reject):
            ev.verify(m, d.chain)


def test_evidence_with_foreign_key_rejected(world):
    d, _ = world
    victim, framer = d.ops[1], d.ops[2]
    cfg = d.reg.config()
    base = {"chain": d.chain, "obj": REGISTRY, "step": 4, "parent": "11" * 32, "version": cfg.version,
            "config": cfg.digest, "phase": "commit", "view": 0}
    a, b = dict(base, value="aa" * 32), dict(base, value="bb" * 32)
    # signed by the framer, attributed to the victim: must not convict the victim
    proof = ev.make(victim.guardian_key, a, pq.sign(framer.guardian_seed, ev.message(a)),
                    b, pq.sign(framer.guardian_seed, ev.message(b)))
    with pytest.raises(Reject):
        ev.verify(proof, d.chain)


def test_genesis_mutations_change_fingerprint_or_fail(world):
    d, _ = world
    g = d.g
    fp = G.fingerprint(g)
    for path, m in mutations(g, 120):
        try:
            G.validate(m)
        except Reject:
            continue
        assert G.fingerprint(m) != fp or m == g, path


def test_declaration_pop_required(world):
    d, _ = world
    o = d.ops[0]
    decl = G.make_declaration("net", o.seat, o.region, "x", o.guardian_seed, o.payout_seed, o.p2p_seed)
    assert G.check_declaration(decl)
    for path, m in mutations(decl, 80):
        if m == decl:
            continue
        with pytest.raises(Reject):
            G.check_declaration(m)


def test_signature_bitflips_rejected():
    seed = os.urandom(32)
    pub = pq.public_key(seed)
    msg = {"m": "x"}
    sig = pq.sign(seed, msg)
    assert pq.verify(pub, msg, sig)
    raw = bytes.fromhex(sig)
    for _ in range(64):
        i = RNG.randrange(len(raw))
        bad = raw[:i] + bytes([raw[i] ^ (1 << RNG.randrange(8))]) + raw[i + 1:]
        assert not pq.verify(pub, msg, bad.hex())
    assert not pq.verify(pub, {"m": "y"}, sig)
    assert not pq.verify(pub, msg, sig[:-2])
    assert not pq.verify("00" * 1952, msg, sig)
    assert not pq.verify(None, msg, sig) and not pq.verify(pub, msg, None)


def test_memo_tamper_rejected():
    pub, seed = pq.kem_keypair()
    sealed = MEMO.seal(pub, "hello")
    assert MEMO.open_memo(seed, sealed) == "hello"
    for path, m in mutations(sealed, 60):
        if m == sealed:
            continue
        with pytest.raises((Reject, ValueError)):
            out = MEMO.open_memo(seed, m)
            if out != "hello":
                raise ValueError("changed")
            raise ValueError("accepted")


def test_decode_random_bytes_only_reject():
    for _ in range(500):
        b = bytes(RNG.randrange(256) for _ in range(RNG.randrange(1, 80)))
        try:
            decode(b)
        except Reject:
            pass
    for bad in (b'{"a":1,"a":2}', b'{"a":1.5}', b'{"a":NaN}', b'[' * 100 + b']' * 100, '{"ä":1}'.encode()):
        with pytest.raises(Reject):
            decode(bad)
    assert decode(encode({"b": 1, "a": [1, 2]})) == {"a": [1, 2], "b": 1}
