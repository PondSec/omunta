"""Cohort-capped selection (ocgp/selection.py): unit, property-based and
exhaustive tests of the consensus function and of Satz K1."""
import itertools
import random

import pytest
from hypothesis import given, settings, strategies as st

from omunta.core.codec import Reject
from omunta.ocgp import selection as SEL


def brute(slots, candidates, cohort_of, counts, cap):
    """Reference: the same rule written as a direct definition."""
    counts = dict(counts)
    used, res, unfilled = set(), [], []
    for seat, out in slots:
        ok = [c for c in candidates if c not in used
              and counts.get(cohort_of(c), 0) - (1 if out is not None and cohort_of(out) == cohort_of(c) else 0) < cap]
        if not ok:
            unfilled.append((seat, out))
            continue
        c = ok[0]
        used.add(c)
        if out is not None:
            counts[cohort_of(out)] -= 1
        counts[cohort_of(c)] = counts.get(cohort_of(c), 0) + 1
        res.append([seat, out, c])
    return res, unfilled, {k: v for k, v in counts.items() if v}


def test_cohort_is_admission_round_floor():
    assert SEL.cohort(0, 2016) == 0
    assert SEL.cohort(2015, 2016) == 0 and SEL.cohort(2016, 2016) == 1
    with pytest.raises(Reject):
        SEL.cohort(-1, 10)
    with pytest.raises(Reject):
        SEL.cohort(5, 0)


def test_cap_one_takes_one_per_cohort_in_fifo_order():
    coh = {"a": 1, "b": 1, "c": 2, "d": 1, "e": 3}.get
    changes, unfilled = SEL.select([("s0", None), ("s1", None), ("s2", None)], ["a", "b", "c", "d", "e"], coh, {}, 1)
    assert [c for _, _, c in changes] == ["a", "c", "e"] and unfilled == []


def test_outgoing_of_same_cohort_frees_its_place():
    coh = {"old": 1, "x": 1, "y": 2}.get
    counts = {1: 1}
    changes, _ = SEL.select([("s0", "old")], ["x", "y"], coh, counts, 1)
    assert changes == [["s0", "old", "x"]] and counts == {1: 1}


def test_saturated_cohort_keeps_incumbent_visibly():
    coh = {"inc": 0, "a": 1, "b": 1}.get
    counts = {0: 3, 1: 1}
    changes, unfilled = SEL.select([("s0", "inc")], ["a", "b"], coh, counts, 1)
    assert changes == [] and unfilled == [("s0", "inc")]
    assert counts == {0: 3, 1: 1}


def test_over_cap_cohort_only_shrinks():
    """The genesis cohort may hold more than the cap; it can never grow."""
    coh = lambda c: 0 if c.startswith("g") else 1  # noqa: E731
    counts = {0: 4}
    changes, _ = SEL.select([("s0", "g1"), ("s1", "g2")], ["g9", "m1", "m2"], coh, counts, 1)
    assert [c for _, _, c in changes] == ["m1"] and counts == {0: 3, 1: 1}


@settings(max_examples=300, deadline=None)
@given(st.data())
def test_property_matches_reference_and_never_exceeds_cap(data):
    cap = data.draw(st.integers(1, 3))
    ncoh = data.draw(st.integers(1, 5))
    cands = [f"c{i}" for i in range(data.draw(st.integers(0, 10)))]
    incumbents = [f"i{i}" for i in range(data.draw(st.integers(0, 6)))]
    cmap = {c: data.draw(st.integers(0, ncoh - 1)) for c in cands + incumbents}
    coh = cmap.get
    counts = {}
    for i in incumbents:
        counts[cmap[i]] = counts.get(cmap[i], 0) + 1
    before = dict(counts)
    outs = data.draw(st.lists(st.sampled_from(incumbents), unique=True)) if incumbents else []
    slots = [(f"v{i}", None) for i in range(data.draw(st.integers(0, 2)))] + [(f"s{o}", o) for o in outs]
    ref = brute(slots, cands, coh, counts, cap)
    got_counts = dict(counts)
    changes, unfilled = SEL.select(slots, cands, coh, got_counts, cap)
    assert (changes, unfilled, got_counts) == ref
    picked = [c for _, _, c in changes]
    assert len(set(picked)) == len(picked)                      # no credential twice
    for c, v in got_counts.items():                              # cap or shrinking
        assert v <= max(cap, before.get(c, 0))
    assert sum(got_counts.values()) == sum(before.values()) + sum(1 for s, o in slots if o is None and
                                                                   any(ch[0] == s for ch in changes))


def test_exhaustive_small_universe():
    """Every cohort assignment of 5 candidates over 3 cohorts, 2 incumbents,
    caps 1-2, both slot orders: consensus function == reference."""
    cands = ["a", "b", "c", "d", "e"]
    n = 0
    for assign in itertools.product(range(3), repeat=7):
        cmap = dict(zip(cands + ["x", "y"], assign))
        for cap in (1, 2):
            counts = {}
            for i in ("x", "y"):
                counts[cmap[i]] = counts.get(cmap[i], 0) + 1
            for slots in ([("s0", "x"), ("s1", "y")], [("s1", "y"), ("v", None)]):
                ref = brute(slots, cands, cmap.get, counts, cap)
                c2 = dict(counts)
                assert (*SEL.select(slots, cands, cmap.get, c2, cap), c2) == ref
                n += 1
    assert n == 3 ** 7 * 4


@settings(max_examples=200, deadline=None)
@given(span=st.integers(0, 50_000), W=st.integers(1, 5000), cap=st.integers(1, 8))
def test_k1_bound_counts_cohorts_of_any_interval(span, W, cap):
    a = random.Random(span * 31 + W).randrange(0, 3 * W)
    cohorts = len({SEL.cohort(r, W) for r in (a, a + span)} | {SEL.cohort(r, W) for r in range(a, a + span + 1, W)})
    assert cap * cohorts <= SEL.max_seats_for_span(span, W, cap)
    # tight for an interval starting at the last round of a cohort
    worst = len({SEL.cohort(r, W) for r in range(W - 1, W - 1 + span + 1)})
    assert cap * worst == SEL.max_seats_for_span(span, W, cap) or span % W == 0


@settings(max_examples=200, deadline=None)
@given(seats=st.integers(1, 200), W=st.integers(1, 3000), cap=st.integers(1, 12))
def test_min_span_is_inverse_of_k1(seats, W, cap):
    d = SEL.min_span_for_seats(seats, W, cap)
    assert SEL.max_seats_for_span(d, W, cap) >= seats
    if d > 0:
        assert SEL.max_seats_for_span(d - 1, W, cap) < seats


def test_recommended_cap_needs_four_cohorts_to_block():
    for mb in range(2, 200):
        cap = SEL.recommended_cap(mb)
        assert cap >= 1
        if mb >= 4:
            assert -(-mb // cap) >= 4
            assert -(-mb // (cap + 1)) < 4 or (mb - 1) // 3 < cap + 1
