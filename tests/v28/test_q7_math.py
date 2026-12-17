"""v0.28 Q7: exact geometry checks of the real implementation (no signatures).

Compared against the independent reference in ``q7_reference`` and the
supplied test vectors (Q7-Pruefvektoren.json, SHA-256 7c38ca73...fb11e5).
Geometry only; signature handling is tested in test_q7_certs.py.
"""
import itertools as it
import json
import math
import os

import pytest

from q7_reference import (FIVE, all_vectors, arrangements, old_ref, profiles, q6_ref, q7_ref, score_21, ways)
from omunta.core.codec import Reject
from omunta.core.quorum import Q7, geometry, q7_accept, q7_census, q7_score

HERE = os.path.dirname(__file__)
REGIONS = {f"r{i}": [f"r{i}-g{j}" for j in range(4)] for i in range(7)}
DUAL_GEO = geometry(REGIONS)
Q7_GEO = geometry(REGIONS, Q7)


def signers(v):
    return {f"r{i}-g{j}" for i, x in enumerate(v) for j in range(x)}


def test_constants():
    assert len(FIVE) == 21
    assert len(profiles()) == 330
    assert sum(ways(v) for v in all_vectors()) == 2 ** 28 == 268_435_456


def test_supplied_vectors_330_profiles_against_real_implementation():
    with open(os.path.join(HERE, "fixtures", "Q7-Pruefvektoren.json")) as f:
        data = json.load(f)
    assert len(data) == 330
    assert sum(r["weight"] for r in data) == 268_435_456
    assert sorted(tuple(sorted(r["signers"])) for r in data) == profiles()
    for r in data:
        v = tuple(r["signers"])
        assert [4 - x for x in v] == r["missing"]
        assert r["weight"] == arrangements(tuple(sorted(v))) * ways(v)
        assert q7_score(v) == score_21(v) == r["score"]
        assert Q7_GEO.satisfied(signers(v)) is r["accept_q7"] is q7_ref(v)
        assert DUAL_GEO.satisfied(signers(v)) is r["accept_old"] is old_ref(v)


def test_all_78125_ordered_vectors_real_geometry_vs_21_group_reference():
    seen = 0
    for v in all_vectors():
        s = signers(v)
        assert Q7_GEO.satisfied(s) == q7_ref(v) == q7_accept(v)
        assert DUAL_GEO.satisfied(s) == old_ref(v)
        seen += 1
    assert seen == 78_125 == 5 ** 7


def test_monotone_and_region_symmetric():
    acc = {v for v in all_vectors() if Q7_GEO.satisfied(signers(v))}
    for v in acc:
        for i in range(7):
            if v[i] < 4:
                assert v[:i] + (v[i] + 1,) + v[i + 1:] in acc          # adding a signer never hurts
    perms = [p for k, p in enumerate(it.permutations(range(7))) if k % 97 == 0] + [tuple(range(6, -1, -1))]
    for v in all_vectors():
        a = v in acc
        for p in perms:
            assert (tuple(v[i] for i in p) in acc) == a
    # which seats of a region sign does not matter
    for v in [(4, 4, 3, 2, 2, 2, 2), (3, 3, 3, 3, 3, 2, 2), (4, 4, 4, 1, 2, 2, 2)]:
        for shift in range(4):
            alt = {f"{x.split('-')[0]}-g{(int(x[-1]) + shift) % 4}" for x in signers(v)}
            assert len(alt) == sum(v) and Q7_GEO.satisfied(alt) == q7_ref(v)


def blocking(rule, k):
    """Weighted number of k-seat sets whose absence prevents any certificate."""
    return sum(ways(m) for m in all_vectors() if sum(m) == k and not rule(tuple(4 - x for x in m)))


@pytest.mark.parametrize("k,q7,old,q6", [
    (6, 0, 7_560, 0),
    (7, 0, 136_080, 136_080),
    (8, 1_722_000, 1_026_900, 1_026_900),
    (9, 5_974_640, 4_281_200, 4_496_240),
])
def test_blocking_sets(k, q7, old, q6):
    real = lambda v: Q7_GEO.satisfied(signers(v))  # noqa: E731
    assert blocking(real, k) == q7
    assert blocking(q7_ref, k) == q7
    assert blocking(old_ref, k) == blocking(lambda v: DUAL_GEO.satisfied(signers(v)), k) == old
    assert blocking(q6_ref, k) == q6        # comparison model only, not implemented


def test_no_quorum_with_ten_or_more_missing_and_none_blocking_below_eight():
    for m in all_vectors():
        v = tuple(4 - x for x in m)
        if sum(m) >= 10:
            assert not Q7_GEO.satisfied(signers(v))
        if sum(m) <= 7:
            assert Q7_GEO.satisfied(signers(v))
    for k in range(6):
        assert blocking(q7_ref, k) == 0 and blocking(old_ref, k) == 0
    assert Q7_GEO.min_blocking_keys() == 8 and DUAL_GEO.min_blocking_keys() == 6


@pytest.mark.parametrize("missing,old,q7,score", [
    ((2, 2, 2, 0, 0, 0, 0), False, True, 9),
    ((2, 2, 2, 1, 0, 0, 0), False, True, 8),
    ((4, 4, 0, 0, 0, 0, 0), True, True, 9),
    ((4, 4, 1, 0, 0, 0, 0), True, True, 8),
    ((3, 3, 1, 1, 0, 0, 0), True, False, 7),
    ((2, 2, 2, 2, 0, 0, 0), False, False, 7),
])
def test_table_cases(missing, old, q7, score):
    v = tuple(4 - x for x in missing)
    assert q7_score(v) == score
    assert DUAL_GEO.satisfied(signers(v)) is old
    assert Q7_GEO.satisfied(signers(v)) is q7


def minimal(rule):
    acc = {v for v in all_vectors() if rule(v)}
    return [v for v in acc if all(not (v[i] and v[:i] + (v[i] - 1,) + v[i + 1:] in acc) for i in range(7))]


def test_two_q7_quorums_intersect_in_ten_seats_and_two_seats_in_three_regions():
    """Exhaustive over all pairs of minimal quorums (enough by monotonicity):
    the forced per-region overlap of A and B is max(0, a_i + b_i - 4)."""
    mins = minimal(q7_ref)
    assert sorted(mins) == list(q7_census()["minimal"])
    worst_total, worst_regions = 99, 99
    for a in mins:
        for b in mins:
            ov = [max(0, x + y - 4) for x, y in zip(a, b)]
            worst_total = min(worst_total, sum(ov))
            worst_regions = min(worst_regions, sum(o >= 2 for o in ov))
    assert worst_total == 10 and worst_regions == 3
    assert Q7_GEO.min_conflict_keys() == 10 == DUAL_GEO.min_conflict_keys()


def cover_count(rule, size):
    """Weighted number of controlled seat sets x of the given size that can
    contain the whole intersection of two valid quorums (Labor section 4.2):
    x_i <= a_i <= 4, b_i = 4 + x_i - a_i."""
    total = 0
    for prof in profiles():
        if sum(prof) != size:
            continue
        hit = any(rule(a) and rule(tuple(4 + x - y for x, y in zip(prof, a)))
                  for a in it.product(*(range(x, 5) for x in prof)))
        if hit:
            total += arrangements(prof) * ways(prof)
    return total


@pytest.mark.parametrize("size,old,q7", [(9, 0, 0), (10, 11_198_726, 4_278_246), (11, 20_643_588, 16_248_708)])
def test_intersection_cover_counts(size, old, q7):
    assert cover_count(old_ref, size) == old
    assert cover_count(lambda v: Q7_GEO.satisfied(signers(v)), size) == q7


def test_q7_covers_are_subset_of_old_covers_up_to_eleven():
    for prof in profiles():
        if sum(prof) > 11:
            continue
        cand = list(it.product(*(range(x, 5) for x in prof)))
        q7 = any(q7_ref(a) and q7_ref(tuple(4 + x - y for x, y in zip(prof, a))) for a in cand)
        old = any(old_ref(a) and old_ref(tuple(4 + x - y for x, y in zip(prof, a))) for a in cand)
        assert not q7 or old, prof


def test_seven_missing_always_tolerated_proof_bound():
    """Section 3.2: >= 21 signers implies D >= 8; eight arbitrary losses cannot
    be tolerated by any rule with the regional intersection (section 3.5)."""
    for v in all_vectors():
        if sum(v) >= 21:
            assert q7_score(v) >= 8 and q7_accept(v)
    a = (4, 4, 1, 1, 1, 1, 0)   # twelve seats, plus two disjoint groups of eight
    rest = [4 - x for x in a]
    first, second = [0] * 7, [0] * 7
    pool = [i for i in range(7) for _ in range(rest[i])]
    for k, i in enumerate(pool):
        (first if k % 2 == 0 else second)[i] += 1
    A = tuple(x + y for x, y in zip(a, first))
    B = tuple(x + y for x, y in zip(a, second))
    assert sum(A) == sum(B) == 20 and sum(first) == sum(second) == 8
    overlap = a
    assert sum(o >= 2 for o in overlap) == 2           # violates "2 seats in 3 regions"
    assert not (q7_ref(A) and q7_ref(B))               # so Q7 must reject at least one


def test_census_facts():
    c = q7_census()
    assert len(c["accepted"]) == sum(1 for v in all_vectors() if q7_ref(v)) == 4370
    assert c["min_quorum_size"] == 19 and c["max_non_quorum"] == 20 and c["min_blocking_keys"] == 8
    assert Q7_GEO.max_non_quorum() == 20 and DUAL_GEO.max_non_quorum() == 22
    assert Q7_GEO.min_quorum_size() == 19 == DUAL_GEO.min_quorum_size()


def test_min_conflict_with_region_limits_matches_brute_force():
    mins = minimal(q7_ref)
    for lim in [(1,) * 7, (2, 2, 2, 0, 0, 0, 0), (4, 4, 0, 0, 0, 0, 0), (2,) * 7, (1, 1, 1, 2, 2, 2, 2)]:
        best = None
        for a in mins:
            for b in mins:
                ov = [max(0, x + y - 4) for x, y in zip(a, b)]
                if all(o <= m for o, m in zip(ov, lim)):
                    best = sum(ov) if best is None else min(best, sum(ov))
        assert Q7_GEO.min_conflict_keys(lim) == best, lim


def test_q7_shape_and_unknown_rule_rejected():
    with pytest.raises(Reject, match="exactly 7 regions with 4 seats"):
        geometry({f"r{i}": [f"r{i}-g{j}" for j in range(4)] for i in range(6)}, Q7)
    with pytest.raises(Reject, match="exactly 7 regions with 4 seats"):
        geometry({**{f"r{i}": [f"r{i}-g{j}" for j in range(4)] for i in range(6)}, "r6": ["r6-g0", "r6-g1", "r6-g2"]}, Q7)
    with pytest.raises(Reject, match="unknown quorum rule"):
        geometry(REGIONS, "q8")
    with pytest.raises(Reject, match="unknown quorum rule"):
        geometry(REGIONS, "dual OR q7")
    with pytest.raises(Reject, match="nicht unterstützt"):
        Q7_GEO.regional  # noqa: B018
    with pytest.raises(Reject, match="nicht unterstützt"):
        Q7_GEO.local  # noqa: B018
    # foreign seats never count, duplicates collapse to one seat
    full = signers((4,) * 7)
    assert not Q7_GEO.satisfied(full | {"x-g0"})
    assert not Q7_GEO.satisfied(list(signers((4, 4, 3, 2, 2, 2, 1))) * 2)


def test_accepts_counts_equals_satisfied_for_both_rules():
    for v in all_vectors():
        assert Q7_GEO.accepts_counts(v) == Q7_GEO.satisfied(signers(v))
        assert DUAL_GEO.accepts_counts(v) == DUAL_GEO.satisfied(signers(v))
    with pytest.raises(Reject):
        Q7_GEO.accepts_counts((5, 4, 4, 4, 4, 4, 4))
    with pytest.raises(Reject):
        Q7_GEO.accepts_counts((4,) * 6)
