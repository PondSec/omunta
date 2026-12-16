"""Property-based tests (Hypothesis) for the monetary core, codec and quorum."""
import pytest

hyp = pytest.importorskip("hypothesis")
from hypothesis import given, settings, strategies as st  # noqa: E402

from omunta.core import codec, params as P, quorum as Q  # noqa: E402
from omunta.core.codec import Reject  # noqa: E402

SLOTS = st.integers(min_value=0, max_value=P.last_rewarded_slot() + 1_000_000)


# ------------------------------------------------------------------ monetary
@given(SLOTS)
def test_reward_is_halving_schedule(slot):
    r = P.reward(slot)
    assert r == (P.INITIAL_REWARD >> (slot // P.HALVING_INTERVAL) if slot // P.HALVING_INTERVAL < 64 else 0)
    assert 0 <= r <= P.INITIAL_REWARD
    assert P.reward(slot + 1) <= r


@given(SLOTS, SLOTS)
def test_scheduled_between_additive_and_capped(a, b):
    a, b = min(a, b), max(a, b)
    mid = (a + b) // 2
    assert P.scheduled_between(a, b) == P.scheduled_between(a, mid) + P.scheduled_between(mid, b)
    assert P.scheduled_between(0, b) <= P.MAX_SUPPLY_ATOMS


def test_full_horizon_equals_cap_exactly():
    end = P.last_rewarded_slot() + 1
    assert P.scheduled_between(0, end) == P.cap() == 1_681_679_994_534_540
    assert P.reward(end) == 0 and P.reward(end - 1) == 1
    # 20 OMT = 2e9 atoms has 31 bits: emission ends after 31 epochs of 420 420 slots,
    # 13 033 020 slots, about 124 years at 300 s per round
    assert end == 31 * P.HALVING_INTERVAL == 13_033_020


@given(st.lists(st.integers(min_value=0, max_value=P.INITIAL_REWARD * 50), min_size=1, max_size=60))
def test_reserve_cumulative_rounding_exact(credits):
    earned, locked = 0, 0
    for c in credits:
        part = P.reserve_part(earned, c)
        assert 0 <= part <= c
        earned += c
        locked += part
        assert locked == earned * P.RESERVE_PERCENT // 100
    # never more than one atom away from the exact 46 %
    assert 0 <= earned * 46 - locked * 100 < 100


@given(st.integers(min_value=0, max_value=10**15), st.integers(min_value=0, max_value=10**6),
       st.integers(min_value=1, max_value=64))
def test_shares_conserve_and_are_fair(amount, rotate, seats):
    s = P.shares(amount, rotate, seats)
    assert sum(s) == amount and len(s) == seats
    assert max(s) - min(s) <= 1


@given(st.integers(min_value=1, max_value=P.MAX_SUPPLY_ATOMS))
def test_amount_format_roundtrip(atoms):
    assert P.parse_amount(P.fmt(atoms)) == atoms


@given(st.text(max_size=40))
def test_parse_amount_total(text):
    try:
        v = P.parse_amount(text)
    except Reject:
        return
    assert type(v) is int and v >= 0


# --------------------------------------------------------------------- codec
JSON = st.recursive(
    st.none() | st.booleans() | st.integers(min_value=0, max_value=codec.MAX_INT)
    | st.text(alphabet=st.characters(min_codepoint=32, max_codepoint=126), max_size=20),
    lambda kids: st.lists(kids, max_size=4) | st.dictionaries(
        st.text(alphabet="abcdefghij_", min_size=1, max_size=8), kids, max_size=4),
    max_leaves=20)


@given(JSON)
def test_codec_roundtrip_canonical(x):
    b = codec.encode(x)
    assert codec.decode(b) == x
    assert codec.encode(codec.decode(b)) == b


@given(st.binary(max_size=300))
@settings(max_examples=400)
def test_decode_is_total(b):
    try:
        codec.decode(b)
    except Reject:
        pass


@given(st.floats(allow_nan=False) | st.integers(min_value=codec.MAX_INT + 1) | st.integers(max_value=-codec.MAX_INT - 1))
def test_codec_rejects_floats_and_out_of_range(x):
    # negative integers are representable (internal state); every amount field is
    # additionally validated with integer(x) >= 0 at the protocol layer
    with pytest.raises(Reject):
        codec.encode({"v": x})


@given(st.integers(max_value=-1))
def test_amount_validators_reject_negative(x):
    assert not codec.integer(x)


# -------------------------------------------------------------------- quorum
def geometry(sizes):
    return Q.Geometry(tuple((f"r{i}", tuple(f"r{i}-g{j}" for j in range(n))) for i, n in enumerate(sizes)))


def brute_conflict(g: Q.Geometry) -> int:
    """Smallest |A ∩ B| over two signer sets (possibly equal) that both satisfy every floor:
    honest seats sign at most one value, so A ∩ B must be Byzantine."""
    seats = list(g.seats)
    valid = [m for m in range(1 << len(seats)) if g.satisfied(s for i, s in enumerate(seats) if m >> i & 1)]
    return min(bin(a & b).count("1") for a in valid for b in valid)


@given(st.lists(st.integers(min_value=1, max_value=4), min_size=1, max_size=3).filter(lambda r: 4 <= sum(r) <= 8))
@settings(max_examples=25, deadline=None)
def test_conflict_dp_matches_bruteforce(sizes):
    try:
        g = geometry(sizes)
    except Reject:
        return
    assert g.min_conflict_keys() == brute_conflict(g)
