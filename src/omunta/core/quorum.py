"""Dual-floor quorum geometry (v0.16 hybrid model, integrated).

A certificate is valid only if its signers satisfy BOTH floors:

* flat floor:   at least ``F = n - floor((n-1)/3)`` signing seats, and
* regional floor: at least ``R = m - floor((m-1)/3)`` regions in which at
  least ``q_r = n_r - floor((n_r-1)/3)`` seats signed.

Thresholds are computed from the *fixed seat geometry*. Vacant, retired or
banned seats still count in ``n`` and ``n_r``; they simply cannot sign. A
timeout never lowers a threshold and there is no weaker fallback mode.

The safety threshold of the combined model is computed exactly with a dynamic
programme (``min_conflict_keys``). It is never taken from the flat-only
(``2F - n``) or regional-only model.

v0.28 adds a second, separately selectable rule ``q7`` (profile ``v28-q7``,
docs/v028/Q7.md). It exists only for exactly seven regions of four fixed
seats. With ``s`` the per-region counts of distinct eligible signing seats::

    sum(s) >= 19 and sum(max(0, x - 1) for x in sorted(s)[:5]) >= 8

The rule is part of the geometry: it changes the geometry digest and the
configuration digest that every vote, new-view, READY and attestation signs,
so a signature set can never be re-read under the other rule. ``dual`` stays
the default and keeps its historical bytes, digests and checks. There is no
"dual OR q7", no lowering after a timeout and no extra vote.

v0.32 adds the research rule ``aq7`` (profile ``v32-adaptive-q7``,
docs/v32/ADAPTIVE_Q7.md, ``omunta.core.aq7``): seven regions of ``n`` seats
each, ``n`` a positive multiple of four. For ``n = 4`` it accepts exactly the
same count vectors as ``q7`` but has its own digest domain, so a q7 signature
set can never be re-read as aq7 or vice versa. Only aq7 geometries may exceed
``MAX_SEATS`` (up to ``aq7.MAX_N`` seats per region).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cached_property
from functools import lru_cache
from itertools import combinations, product

from . import aq7 as _aq7
from .codec import H, Reject, fields, integer, require

MAX_SEATS = 64
MAX_REGIONS = 16
NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")

DUAL = "dual"
Q7 = "q7"
AQ7 = _aq7.AQ7
RULES = (DUAL, Q7, AQ7)
Q7_SHAPE = (4,) * 7
Q7_MIN_SIGNERS = 19
Q7_MIN_SCORE = 8
Q7_WEAK_REGIONS = 5


def q7_score(counts) -> int:
    """D(s): drop the two strongest regions, count every vote after the first
    in each of the five others."""
    return sum(max(0, x - 1) for x in sorted(counts)[:Q7_WEAK_REGIONS])


def q7_accept(counts) -> bool:
    """The only Q7 predicate. ``counts`` are distinct valid signing seats per
    region (seven entries, each 0..4)."""
    counts = tuple(counts)
    require(len(counts) == len(Q7_SHAPE) and all(type(x) is int and 0 <= x <= 4 for x in counts),
            "q7 counts need seven regions with 0..4 seats")
    return sum(counts) >= Q7_MIN_SIGNERS and q7_score(counts) >= Q7_MIN_SCORE


def _dual_accept_7x4(counts) -> bool:
    return sum(counts) >= 19 and sum(x >= 3 for x in counts) >= 5


@lru_cache(maxsize=None)
def q7_census() -> dict:
    """Exact facts of the q7 rule over all 5^7 ordered count vectors (cached).

    Used only for analysis and diagnostics; certificate checks call
    ``q7_accept`` directly."""
    vectors = list(product(range(5), repeat=7))
    accepted = {v for v in vectors if q7_accept(v)}
    minimal = []
    for v in accepted:
        if all(not (v[i] and v[:i] + (v[i] - 1,) + v[i + 1:] in accepted) for i in range(7)):
            minimal.append(v)
    minimal.sort()
    failing = [v for v in vectors if v not in accepted]
    return {
        "accepted": frozenset(accepted),
        "minimal": tuple(minimal),
        "min_quorum_size": min(sum(v) for v in accepted),
        "max_non_quorum": max(sum(v) for v in failing),
        "min_blocking_keys": min(28 - sum(v) for v in failing),
    }


@lru_cache(maxsize=4096)
def q7_min_conflict(bad_limit: tuple | None) -> int | None:
    """Exact minimum overlap of two q7 quorums of one configuration (the
    number of seats that would have to sign both). Monotone rule, so minimal
    quorums suffice. ``bad_limit`` caps the overlap per region."""
    lim = (4,) * 7 if bad_limit is None else bad_limit
    best = None
    mins = q7_census()["minimal"]
    for a in mins:
        room = tuple(4 + lim[i] - a[i] for i in range(7))
        for b in mins:
            if any(b[i] > room[i] for i in range(7)):
                continue
            x = sum(max(0, a[i] + b[i] - 4) for i in range(7))
            if best is None or x < best:
                best = x
    return best


def aq7_min_conflict(n: int, bad_limit: tuple | None) -> int | None:
    """Minimum overlap of two aq7 quorums of one configuration.

    Without a per-region limit this is exactly ``2T - N`` (Satz 3: lower bound
    for any two vote sets with >= T seats, attained by balanced disjoint
    deficits; witness re-checked here). With a per-region limit ``bad_limit``
    (overlap per region at most ``bad_limit[i]``) the exact value is computed by
    a search over deficit vectors for small ``n`` (n <= 8) and refused above,
    because the state space grows as n^14; callers then use the conservative
    sufficient conditions of ``aq7_conflict_excluded``."""
    p = _aq7.params(n)
    if bad_limit is None:
        k = p.N - p.T
        a = [k // 7 + (1 if i < k % 7 else 0) for i in range(7)]
        b = [k // 7 + (1 if i >= 7 - k % 7 else 0) for i in range(7)]
        assert _aq7.accept(tuple(n - x for x in a), n) and _aq7.accept(tuple(n - x for x in b), n)
        assert all(x + y <= n for x, y in zip(a, b))
        return 2 * p.T - p.N
    require(len(bad_limit) == 7 and all(type(x) is int and 0 <= x <= n for x in bad_limit), "per-region limits")
    if aq7_conflict_excluded(n, bad_limit):
        return None
    if n == 4:
        return q7_min_conflict(tuple(bad_limit))      # identical acceptance set (Satz 10)
    require(n <= 8, "exact aq7 conflict search only for n <= 8 (see aq7_conflict_excluded)")
    return _aq7_conflict_search(n, tuple(bad_limit))


def aq7_conflict_excluded(n: int, bad: tuple) -> bool:
    """Sufficient (proven) conditions under which no two aq7 quorums can have all
    common seats inside a seat set with ``bad[i]`` seats per region:
    total < 2T - N, or fewer than 3 regions with bad[i] >= r (Satz 3, Satz 4)."""
    p = _aq7.params(n)
    return sum(bad) < 2 * p.T - p.N or sum(x >= p.r for x in bad) < 3


@lru_cache(maxsize=4096)
def _aq7_conflict_search(n: int, lim: tuple):
    """Exact: minimal total overlap of two accepted vote sets whose overlap in
    region i is at most lim[i]; None if impossible. Brute force over deficit
    profiles (n <= 8 only)."""
    p = _aq7.params(n)
    acc = [m for m in product(range(n + 1), repeat=7) if _aq7.accept(tuple(n - x for x in m), n)]
    # keep maximal deficit vectors only (monotone rule)
    accset = set(acc)
    maximal = [m for m in acc if all(m[i] == n or (m[:i] + (m[i] + 1,) + m[i + 1:]) not in accset for i in range(7))]
    best = None
    for a in maximal:
        for b in maximal:
            ov = [max(0, n - x - y) for x, y in zip(a, b)]
            if all(o <= l for o, l in zip(ov, lim)):
                t = sum(ov)
                if best is None or t < best:
                    best = t
    return best


def bft_threshold(n: int) -> int:
    require(integer(n, 1, 10_000), "size")
    return n - (n - 1) // 3


@dataclass(frozen=True)
class Geometry:
    """Ordered regions -> ordered seat ids. Immutable after genesis except by
    an explicitly certified reconfiguration."""
    regions: tuple  # tuple[(name, tuple[seat_id, ...]), ...]
    rule: str = DUAL  # quorum rule, bound into digest and config digest (v0.28)

    def __post_init__(self):
        require(type(self.regions) is tuple and 1 <= len(self.regions) <= MAX_REGIONS, "region count")
        names, seats = [], []
        for item in self.regions:
            require(type(item) is tuple and len(item) == 2, "region shape")
            name, ss = item
            require(type(name) is str and NAME.fullmatch(name) is not None, "region name")
            require(type(ss) is tuple and 1 <= len(ss) <= (_aq7.MAX_N if self.rule == AQ7 else MAX_SEATS),
                    "region seats")
            for s in ss:
                require(type(s) is str and NAME.fullmatch(s) is not None, "seat id")
            names.append(name)
            seats.extend(ss)
        require(len(set(names)) == len(names), "duplicate region")
        limit = _aq7.REGIONS * _aq7.MAX_N if self.rule == AQ7 else MAX_SEATS
        require(len(set(seats)) == len(seats) and len(seats) <= limit, "duplicate seat or too many seats")
        require(len(seats) >= 4, "at least 4 guardian seats")
        require(type(self.rule) is str and self.rule in RULES, "unknown quorum rule")
        if self.rule == Q7:
            require(tuple(len(ss) for _, ss in self.regions) == Q7_SHAPE,
                    "quorum rule q7 needs exactly 7 regions with 4 seats each")
        if self.rule == AQ7:
            sizes = tuple(len(ss) for _, ss in self.regions)
            require(len(sizes) == _aq7.REGIONS and len(set(sizes)) == 1 and _aq7.valid_n(sizes[0]),
                    "quorum rule aq7 needs exactly 7 regions with n seats each, n = 4, 8, 12, ... <= 804")

    def unsupported(self, what: str):
        raise Reject(f"{what}: nicht unterstützt for quorum rule {self.rule} (not supported)")

    # ---------------------------------------------------------------- shape
    @property
    def per_region(self) -> int:
        """Seats per region for the uniform 7 x n rules (q7, aq7)."""
        return len(self.regions[0][1])

    @cached_property
    def seats(self) -> tuple:
        return tuple(s for _, ss in self.regions for s in ss)

    @cached_property
    def region_of(self) -> dict:
        return {s: name for name, ss in self.regions for s in ss}

    @property
    def n(self) -> int:
        return len(self.seats)

    @property
    def m(self) -> int:
        return len(self.regions)

    @property
    def sizes(self) -> tuple:
        return tuple(len(ss) for _, ss in self.regions)

    @property
    def flat(self) -> int:
        if self.rule == AQ7:
            return _aq7.params(self.per_region).T
        return bft_threshold(self.n)

    @property
    def regional(self) -> int:
        if self.rule != DUAL:
            self.unsupported("regional threshold")
        return bft_threshold(self.m)

    @property
    def local(self) -> tuple:
        if self.rule != DUAL:
            self.unsupported("local thresholds")
        return tuple(bft_threshold(k) for k in self.sizes)

    def wire(self) -> list:
        """Region/seat layout only. The rule travels separately (genesis
        profile, ``ConfigView.wire()['quorum']``) so dual bytes never change."""
        return [{"name": n, "seats": list(ss)} for n, ss in self.regions]

    @cached_property
    def digest(self) -> str:
        if self.rule == DUAL:
            return H(["OMUNTA/v0.19/geometry", self.wire()])
        if self.rule == AQ7:
            return H(["OMUNTA/v0.32/geometry", self.rule, self.per_region, self.wire()])
        return H(["OMUNTA/v0.28/geometry", self.rule, self.wire()])

    def accepts_counts(self, counts) -> bool:
        """Rule decision on per-region counts of distinct eligible signers (in
        region order). For analysis code that enumerates count vectors (e.g.
        recovery placement checks) instead of reading dual-only thresholds."""
        counts = tuple(counts)
        require(len(counts) == self.m and all(type(c) is int and 0 <= c <= k for c, k in zip(counts, self.sizes)),
                "per-region counts")
        if self.rule == Q7:
            return q7_accept(counts)
        if self.rule == AQ7:
            return _aq7.accept(counts, self.per_region)
        return sum(counts) >= self.flat and sum(c >= q for c, q in zip(counts, self.local)) >= self.regional

    def counts(self, signers) -> tuple:
        signers = set(signers)
        return tuple(sum(s in signers for s in ss) for _, ss in self.regions)

    # ----------------------------------------------------------- predicates
    def satisfied(self, signers) -> bool:
        signers = set(signers)
        if not signers <= set(self.seats):
            return False
        if self.rule == Q7:
            return q7_accept(self.counts(signers))
        if self.rule == AQ7:
            return _aq7.accept(self.counts(signers), self.per_region)
        if len(signers) < self.flat:
            return False
        live = sum(sum(s in signers for s in ss) >= q for (_, ss), q in zip(self.regions, self.local))
        return live >= self.regional

    def capacity(self, eligible) -> bool:
        """Can the eligible seats alone still form a certificate?"""
        return self.satisfied(set(eligible) & set(self.seats))

    # ------------------------------------------------------------- analysis
    def min_conflict_keys(self, bad_limit=None) -> int | None:
        """Exact minimum number of Byzantine seats that allows two conflicting
        valid certificates (honest seats sign at most one of them).

        ``bad_limit`` optionally restricts how many Byzantine seats each
        region may contain (tuple per region); returns None if impossible.
        """
        if self.rule == Q7:
            return q7_min_conflict(None if bad_limit is None else tuple(bad_limit))
        if self.rule == AQ7:
            return aq7_min_conflict(self.per_region, None if bad_limit is None else tuple(bad_limit))
        F, R = self.flat, self.regional
        states = {(0, 0, 0, 0): 0}  # (regions ok A, regions ok B, sum A, sum B) -> min overlap
        for idx, (n, q) in enumerate(zip(self.sizes, self.local)):
            lim = n if bad_limit is None else bad_limit[idx]
            # options for this region: (okA, okB, a, b) -> overlap; keep dominant
            opts = {}
            for a in range(n + 1):
                for b in range(n + 1):
                    x = max(0, a + b - n)
                    if x > lim:
                        continue
                    key = (int(a >= q), int(b >= q), a, b)
                    if opts.get(key, 1 << 30) > x:
                        opts[key] = x
            nxt = {}
            for (ca, cb, sa, sb), cost in states.items():
                for (oa, ob, a, b), x in opts.items():
                    k = (min(R, ca + oa), min(R, cb + ob), min(F, sa + a), min(F, sb + b))
                    c = cost + x
                    if nxt.get(k, 1 << 30) > c:
                        nxt[k] = c
            states = nxt
        best = states.get((R, R, F, F))
        return best

    def conflict_possible(self, bad_per_region) -> bool:
        require(len(bad_per_region) == self.m, "per-region counts")
        if self.rule == AQ7 and self.per_region > 8:
            # conservative: "possible" unless a proven exclusion condition holds
            return not aq7_conflict_excluded(self.per_region, tuple(bad_per_region))
        return self.min_conflict_keys(tuple(bad_per_region)) is not None

    def min_blocking_keys(self) -> int:
        """Exact minimum number of unavailable seats that prevents any certificate."""
        if self.rule == Q7:
            return q7_census()["min_blocking_keys"]
        if self.rule == AQ7:
            return _aq7.min_blocking(self.per_region)
        flat = self.n - self.flat + 1
        per_region = sorted(n - q + 1 for n, q in zip(self.sizes, self.local))
        regional = sum(per_region[: self.m - self.regional + 1])
        return min(flat, regional)

    def min_quorum_size(self) -> int:
        """Smallest signer set that satisfies the rule (exact)."""
        if self.rule == Q7:
            return q7_census()["min_quorum_size"]
        if self.rule == AQ7:
            return _aq7.min_quorum_size(self.per_region)
        return max(self.flat, sum(sorted(self.local)[: self.regional]))

    def max_non_quorum(self) -> int:
        """Largest seat set that does not satisfy the rule (exact)."""
        if self.rule == Q7:
            return q7_census()["max_non_quorum"]
        if self.rule == AQ7:
            return _aq7.max_non_quorum(self.per_region)
        by_size = sorted(zip(self.sizes, self.local), reverse=True)
        full = by_size[: self.regional - 1]
        rest = by_size[self.regional - 1:]
        return max(self.flat - 1, sum(n for n, _ in full) + sum(q - 1 for _, q in rest))

    def analysis(self) -> dict:
        if self.rule == AQ7:
            a = _aq7.analysis(self.per_region)
            mc = self.min_conflict_keys()
            a.update({"seats": self.n, "region_sizes": list(self.sizes), "flat_threshold": a["T"],
                      "regional_threshold": None, "local_thresholds": None,
                      "unsupported": ["regional_threshold", "local_thresholds"],
                      "flat_only_overlap": 2 * a["T"] - a["N"], "combined_min_conflict_keys": mc,
                      "tolerated_byzantine_seats_for_safety": None if mc is None else mc - 1,
                      "min_blocking_keys": a["min_blocking"],
                      "max_unavailable_for_liveness": a["min_blocking"] - 1})
            return a
        mc = self.min_conflict_keys()
        if self.rule == Q7:
            mb = self.min_blocking_keys()
            return {
                "seats": self.n, "regions": self.m, "region_sizes": list(self.sizes),
                "quorum_rule": Q7,
                "rule": "sum(s) >= 19 and sum(max(0, x - 1) for x in sorted(s)[:5]) >= 8",
                "flat_threshold": Q7_MIN_SIGNERS, "min_score": Q7_MIN_SCORE,
                "regional_threshold": None, "local_thresholds": None,
                "unsupported": ["regional_threshold", "local_thresholds"],
                "flat_only_overlap": 2 * self.flat - self.n,
                "combined_min_conflict_keys": mc,
                "tolerated_byzantine_seats_for_safety": None if mc is None else mc - 1,
                "min_blocking_keys": mb,
                "max_unavailable_for_liveness": mb - 1,
                "interpretation": "Seat counts, not proven independent operators. Static quorum availability "
                                  "only, not a liveness proof. Two q7 quorums share >= 10 seats and >= 2 seats "
                                  "in >= 3 regions (docs/v028/Q7.md).",
            }
        return {
            "seats": self.n, "regions": self.m, "region_sizes": list(self.sizes),
            "flat_threshold": self.flat, "regional_threshold": self.regional,
            "local_thresholds": list(self.local),
            "flat_only_overlap": 2 * self.flat - self.n,
            "combined_min_conflict_keys": mc,
            "tolerated_byzantine_seats_for_safety": None if mc is None else mc - 1,
            "min_blocking_keys": self.min_blocking_keys(),
            "max_unavailable_for_liveness": self.min_blocking_keys() - 1,
            "interpretation": "Seat counts, not proven independent operators. Hypothetical bounds, "
                              "not measured network security.",
        }

    # ------------------------------------------------- dependency analysis
    def dependency_exposure(self, tags: dict, max_set: int = 3) -> dict:
        """Smallest sets of declared dependency tags whose joint compromise
        would (a) enable conflicting certificates or (b) block certificates.

        Tags are operator *declarations*; they are not verified facts.
        """
        require(type(tags) is dict and len(tags) <= 64, "tags")
        names = sorted(tags)
        result = {"safety_break": None, "liveness_break": None, "declared_only": True}
        mc = self.min_conflict_keys()
        for size in range(1, min(max_set, len(names)) + 1):
            for combo in combinations(names, size):
                seats = set().union(*(set(tags[t]) for t in combo)) & set(self.seats)
                bad = tuple(sum(s in seats for s in ss) for _, ss in self.regions)
                if result["safety_break"] is None and mc is not None and len(seats) >= mc \
                        and self.conflict_possible(bad):
                    result["safety_break"] = list(combo)
                if result["liveness_break"] is None and not self.capacity(set(self.seats) - seats):
                    result["liveness_break"] = list(combo)
            if result["safety_break"] and result["liveness_break"]:
                break
        return result


def geometry(regions: dict | list, rule: str = DUAL) -> Geometry:
    """Build from {"name": [seats]} or wire list form. ``rule`` must come from
    a verified context (genesis profile or a trusted configuration), never
    from a peer's claim alone."""
    if type(regions) is dict:
        items = [(k, tuple(v)) for k, v in regions.items()]
    else:
        require(type(regions) is list, "regions")
        items = []
        for r in regions:
            require(fields(r, "name seats") and type(r["seats"]) is list, "region wire")
            items.append((r["name"], tuple(r["seats"])))
    return Geometry(tuple(items), rule)
