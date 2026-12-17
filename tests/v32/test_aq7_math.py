"""AQ7 mathematics (v0.32): production rule vs independent reference, exact
metrics vs exhaustive enumeration, intersection theorems, Q7 compatibility,
maximality. Heavier enumerations (n = 16, 20) run in tools/v32/aq7_math.py."""
import itertools as it
import random

import pytest

import aq7_reference as R
from omunta.core import aq7
from omunta.core.codec import Reject


def test_parameters_of_the_task_text():
    p = aq7.params(4)
    assert (p.N, p.T, p.F, p.d, p.h, p.r) == (28, 19, 8, 3, 7, 2)        # d = 3 exception
    p = aq7.params(8)
    assert (p.N, p.T, p.F, p.d, p.h, p.r) == (56, 38, 16, 7, 17, 2)
    p = aq7.params(44)
    assert (p.N, p.T, p.F, p.d, p.h, p.r) == (308, 206, 92, 37, 92, 8)
    for n in range(4, 805, 4):
        rp = R.ref_params(n)
        p = aq7.params(n)
        assert (p.N, p.T, p.F, p.d, p.h, p.r) == (rp["N"], rp["T"], rp["F"], rp["d"], rp["h"], rp["r"])


@pytest.mark.parametrize("n", [0, 1, 2, 3, 5, 6, 10, 808, -4, 4.0, "8"])
def test_invalid_n_refused(n):
    with pytest.raises(Reject):
        aq7.params(n)


def test_n4_is_exactly_q7_on_all_78125_vectors():
    assert all(aq7.accept(s, 4) == R.q7_v28(s) for s in it.product(range(5), repeat=7))


def test_production_equals_reference_on_all_sorted_profiles():
    for n in (4, 8, 12):
        for m in R.sorted_profiles(n):
            s = tuple(n - x for x in m)
            assert aq7.accept(s, n) == R.ref_accept(s, n)


def test_production_equals_reference_random_large_n():
    rng = random.Random(3203)
    for n in (20, 44, 120, 400, 804):
        p = aq7.params(n)
        for _ in range(3000):
            # concentrate around the decision boundary
            k = rng.randint(max(0, p.h - 2 * p.d), min(p.N, p.N - p.T + 3))
            m = [0] * 7
            for _ in range(k):
                m[rng.randrange(7)] += 1
            m = [min(x, n) for x in m]
            s = tuple(n - x for x in m)
            assert aq7.accept(s, n) == R.ref_accept(s, n)
            sh = list(s); rng.shuffle(sh)
            assert aq7.accept(tuple(sh), n) == aq7.accept(s, n)      # region symmetry


def test_monotonicity():
    for n in (4, 8):
        for m in R.sorted_profiles(n):
            s = tuple(n - x for x in m)
            if aq7.accept(s, n):
                for i in range(7):
                    if s[i] < n:
                        t = list(s); t[i] += 1
                        assert aq7.accept(tuple(t), n)


@pytest.mark.parametrize("n", [4, 8, 12])
def test_exact_metrics_match_enumeration(n):
    p = aq7.params(n)
    blocked = [sum(m) for m in R.sorted_profiles(n) if not R.ref_accept(tuple(n - x for x in m), n)]
    accepted = [p.N - sum(m) for m in R.sorted_profiles(n) if R.ref_accept(tuple(n - x for x in m), n)]
    assert min(blocked) == aq7.min_blocking(n)
    assert p.N - min(blocked) == aq7.max_non_quorum(n)
    assert min(accepted) == aq7.min_quorum_size(n)
    assert aq7.guaranteed_tolerance(n) == aq7.min_blocking(n) - 1


def test_guaranteed_tolerance_vs_target_F():
    # n = 4: the d = 3 exception keeps Q7, whose guaranteed tolerance is 7 < F = 8
    assert aq7.guaranteed_tolerance(4) == 7 and aq7.params(4).F == 8
    for n in range(8, 805, 4):
        p = aq7.params(n)
        assert p.d <= n and aq7.guaranteed_tolerance(n) == p.h >= p.F
        assert p.h <= p.N - p.T                    # five-group budget binds (equality only at n = 12)
        assert (p.h == p.N - p.T) == (n == 12)


@pytest.mark.parametrize("n", [4, 8, 12])
def test_regional_overlap_theorem_exhaustive(n):
    """For accepted A and any five regions S, the cheapest B forcing overlap < r on
    all of S is rejected; hence two quorums overlap by >= r in >= 3 regions."""
    p = R.ref_params(n)
    for a in R.sorted_profiles(n):
        if not R.ref_accept(tuple(n - x for x in a), n):
            continue
        for S in R.GROUPS:
            b = [max(0, p["d"] - a[i]) if i in S else 0 for i in range(7)]
            assert not R.ref_accept(tuple(n - x for x in b), n)


@pytest.mark.parametrize("n", [4, 8, 12, 20, 44, 120, 804])
def test_overlap_bounds_are_tight(n):
    p = aq7.params(n)
    k = p.N - p.T
    a = [k // 7 + (1 if i < k % 7 else 0) for i in range(7)]
    b = [k // 7 + (1 if i >= 7 - k % 7 else 0) for i in range(7)]
    assert aq7.accept(tuple(n - x for x in a), n) and aq7.accept(tuple(n - x for x in b), n)
    assert sum(max(0, n - x - y) for x, y in zip(a, b)) == 2 * p.T - p.N
    # exactly three regions with overlap >= r is attainable
    found = False
    for a0, a1 in it.product(range(p.d + 1), repeat=2):
        A = [a0, a1, a0, a1, 0, 0, 0]
        Bv = [max(0, p.d - A[i]) if i < 4 else 0 for i in range(7)]
        if aq7.accept(tuple(n - x for x in A), n) and aq7.accept(tuple(n - x for x in Bv), n):
            assert sum(n - x - y >= p.r for x, y in zip(A, Bv)) == 3
            found = True
            break
    assert found


def test_q7_unique_maximum_bruteforce():
    """T = 19, every 21-set accepted, >= 2 common seats in >= 3 regions: a 19/20-vector
    is compatible with all 21-sets iff Q7 accepts it, and Q7 is pairwise admissible."""
    b21 = [b for b in it.product(range(5), repeat=7) if sum(b) == 21]
    for s in it.product(range(5), repeat=7):
        if sum(s) in (19, 20):
            compat = all(sum(max(0, x + y - 4) >= 2 for x, y in zip(s, b)) >= 3 for b in b21)
            assert compat == R.q7_v28(s)


@pytest.mark.parametrize("n", [4, 8, 12, 16])
def test_generalised_maximality(n):
    """Family compatible with all (N - h)-sets == AQ7 iff d is odd (Satz 9)."""
    p = aq7.params(n)
    tol = aq7.guaranteed_tolerance(n)
    diff = 0
    for m in R.sorted_profiles(n):
        s = tuple(n - x for x in m)
        if sum(s) < p.T:
            continue
        ss = sorted(s)
        compat = 2 * n + sum(min(n, n - x + p.r - 1) for x in ss[:5]) < p.N - tol
        diff += compat != aq7.accept(s, n)
    assert (diff == 0) == (p.d % 2 == 1)
