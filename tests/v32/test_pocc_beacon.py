"""POCC-002d: commit-reveal beacon for the v32-pocc lottery and prober
assignment on the real registry, and the per-candidate lottery keys.

* R_e depends only on revealed secrets (or on R_{e-1} in the visible
  fallback); no parent head, step or proposer choice enters it.
* Challenges still mix in the parent head so that they stay unknown until
  the epoch opens.
* Seats that commit and do not reveal are counted and barred from committing.
* Adding or removing one credential never changes the relative order of the
  others (no subset grinding).
"""
import math
import random
import secrets

import pytest

from pocc_world import PoccWorld
from omunta.core import pq
from omunta.core.codec import Reject
from omunta.ocgp import pocc as PO


def _seats(w):
    cfg = w.reg.config()
    return sorted(cfg.eligible), w.seat_seeds(cfg)


def commit(w, seat, secret, *, epoch=None, signer=None):
    _, seeds = _seats(w)
    e = w.book["epoch"] + 2 if epoch is None else epoch
    c = PO.commitment(w.chain, e, seat, secret)
    sig = pq.sign(seeds[signer or seat], PO.commit_message(w.chain, e, seat, c))
    return w.step({"kind": "pocc_commit", "epoch": e, "seat": seat, "commit": c, "sig": sig}, with_round=False)


def reveal(w, seat, secret, *, epoch=None):
    e = w.book["epoch"] + 1 if epoch is None else epoch
    return w.step({"kind": "pocc_reveal", "epoch": e, "seat": seat, "secret": secret}, with_round=False)


def test_reveal_value_is_independent_of_the_parent_head():
    w = PoccWorld()
    w.to_epoch_open()
    assert w.book["rand"]["status"] == "degraded"            # bootstrap: nothing committed yet
    seats, _ = _seats(w)
    chosen = seats[:3]
    sec = {s: secrets.token_hex(32) for s in chosen}
    for s in chosen:
        commit(w, s, sec[s])
    w.to_epoch_open()
    prev = w.book["rand"]["value"]
    for s in chosen:
        reveal(w, s, sec[s])
    w.to_epoch_open()
    rd = w.book["rand"]
    e = w.book["epoch"]
    assert rd["status"] == "ok" and rd["used"] == chosen
    expected, _ = PO.rand_value(w.chain, e, sec, prev, 1)
    assert rd["value"] == expected                           # recomputed from the secrets alone
    assert w.reg.ocgp.pocc.lottery_seed(w.reg.s) == expected
    assert w.book["beacon"] != expected                      # challenges mix in the parent head


def test_bad_commits_and_reveals_are_rejected():
    w = PoccWorld()
    w.to_epoch_open()
    seats, _ = _seats(w)
    a, b = seats[0], seats[1]
    sa = secrets.token_hex(32)
    e = w.book["epoch"]
    for bad in (e + 1, e + 3):
        with pytest.raises(Reject, match="epoch \\+ 2"):
            commit(w, a, sa, epoch=bad)
    with pytest.raises(Reject, match="eligible"):
        w.step({"kind": "pocc_commit", "epoch": e + 2, "seat": "nobody", "commit": "00" * 32, "sig": "00"},
               with_round=False)
    with pytest.raises(Reject, match="seat signature"):
        commit(w, a, sa, signer=b)
    commit(w, a, sa)
    with pytest.raises(Reject, match="one commitment"):
        commit(w, a, sa)
    with pytest.raises(Reject, match="epoch \\+ 1"):
        reveal(w, a, sa, epoch=e + 2)                        # too early
    w.to_epoch_open()
    with pytest.raises(Reject, match="needs a commitment"):
        reveal(w, b, secrets.token_hex(32))
    with pytest.raises(Reject, match="matches commitment"):
        reveal(w, a, secrets.token_hex(32))
    w.step()
    w.step()                                                 # past half of the 5-round lab epoch
    with pytest.raises(Reject, match="window closed"):
        reveal(w, a, sa)


def test_withheld_reveal_is_counted_and_bars_the_seat():
    w = PoccWorld()
    w.to_epoch_open()
    seats, _ = _seats(w)
    a, b = seats[0], seats[1]
    sa, sb = secrets.token_hex(32), secrets.token_hex(32)
    commit(w, a, sa)
    commit(w, b, sb)
    w.to_epoch_open()
    reveal(w, a, sa)
    with pytest.raises(Reject, match="one reveal"):
        reveal(w, a, sa)
    w.to_epoch_open()                                        # b withheld
    rd = w.book["rand"]
    assert rd["status"] == "ok" and rd["used"] == [a] and b in rd["barred"]
    assert w.book["counters"]["withheld"] == 1
    with pytest.raises(Reject, match="barred"):
        commit(w, b, secrets.token_hex(32))
    commit(w, a, secrets.token_hex(32))                      # the honest seat continues
    prev = rd["value"]
    w.to_epoch_open()                                        # nobody revealed for this epoch
    w.to_epoch_open()
    assert w.book["rand"]["status"] == "degraded"
    w2 = w.book["rand"]
    assert w.book["counters"]["degraded"] >= 2 and w2["value"] != prev


def test_lottery_keys_are_per_candidate():
    """Removing any credential leaves the relative order of the others intact,
    and the integer comparison equals the real-valued Efraimidis-Spirakis key."""
    rng = random.Random(4)
    for t in range(40):
        w = {f"c{i}": rng.randint(1, 10) for i in range(rng.randint(2, 30))}
        full = PO.order("chain", f"seed{t}", 3, "r1", w)
        drop = rng.choice(sorted(w))
        part = PO.order("chain", f"seed{t}", 3, "r1", {c: v for c, v in w.items() if c != drop})
        assert part == [c for c in full if c != drop]
        m = (1 << PO.KEY_BITS) + 1
        keys = {c: math.log(PO._key("chain", f"seed{t}", 3, "r1", c) / m) / v for c, v in w.items()}
        assert full == sorted(w, key=lambda c: -keys[c])


def test_first_draw_follows_the_weights():
    weights = {"a": 1, "b": 2, "c": 7}
    n = 6000
    first = {c: 0 for c in weights}
    for i in range(n):
        first[PO.order("chain", f"s{i}", 1, "r0", weights)[0]] += 1
    for c, wgt in weights.items():
        p = wgt / 10
        assert abs(first[c] / n - p) < 4 * math.sqrt(p * (1 - p) / n)


@pytest.mark.parametrize("minimum", [1, 2])
def test_withholding_still_selects_a_second_seed(minimum):
    """POCC-002e: raising the threshold can move the choice to fallback."""
    previous = "ab" * 32
    honest = {"h": "01" * 32}
    both = {**honest, "w": "02" * 32}
    published, status = PO.rand_value("chain", 7, both, previous, minimum)
    withheld, alternative = PO.rand_value("chain", 7, honest, previous, minimum)
    assert status == "ok"
    assert alternative == ("ok" if minimum == 1 else "degraded")
    assert published != withheld
