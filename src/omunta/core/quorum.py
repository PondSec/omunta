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
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cached_property
from itertools import combinations

from .codec import H, fields, integer, require

MAX_SEATS = 64
MAX_REGIONS = 16
NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")


def bft_threshold(n: int) -> int:
    require(integer(n, 1, 10_000), "size")
    return n - (n - 1) // 3


@dataclass(frozen=True)
class Geometry:
    """Ordered regions -> ordered seat ids. Immutable after genesis except by
    an explicitly certified reconfiguration."""
    regions: tuple  # tuple[(name, tuple[seat_id, ...]), ...]

    def __post_init__(self):
        require(type(self.regions) is tuple and 1 <= len(self.regions) <= MAX_REGIONS, "region count")
        names, seats = [], []
        for item in self.regions:
            require(type(item) is tuple and len(item) == 2, "region shape")
            name, ss = item
            require(type(name) is str and NAME.fullmatch(name) is not None, "region name")
            require(type(ss) is tuple and 1 <= len(ss) <= MAX_SEATS, "region seats")
            for s in ss:
                require(type(s) is str and NAME.fullmatch(s) is not None, "seat id")
            names.append(name)
            seats.extend(ss)
        require(len(set(names)) == len(names), "duplicate region")
        require(len(set(seats)) == len(seats) and len(seats) <= MAX_SEATS, "duplicate seat or too many seats")
        require(len(seats) >= 4, "at least 4 guardian seats")

    # ---------------------------------------------------------------- shape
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
        return bft_threshold(self.n)

    @property
    def regional(self) -> int:
        return bft_threshold(self.m)

    @property
    def local(self) -> tuple:
        return tuple(bft_threshold(k) for k in self.sizes)

    def wire(self) -> list:
        return [{"name": n, "seats": list(ss)} for n, ss in self.regions]

    @cached_property
    def digest(self) -> str:
        return H(["OMUNTA/v0.19/geometry", self.wire()])

    # ----------------------------------------------------------- predicates
    def satisfied(self, signers) -> bool:
        signers = set(signers)
        if not signers <= set(self.seats) or len(signers) < self.flat:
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
        return self.min_conflict_keys(tuple(bad_per_region)) is not None

    def min_blocking_keys(self) -> int:
        """Exact minimum number of unavailable seats that prevents any certificate."""
        flat = self.n - self.flat + 1
        per_region = sorted(n - q + 1 for n, q in zip(self.sizes, self.local))
        regional = sum(per_region[: self.m - self.regional + 1])
        return min(flat, regional)

    def analysis(self) -> dict:
        mc = self.min_conflict_keys()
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


def geometry(regions: dict | list) -> Geometry:
    """Build from {"name": [seats]} or wire list form."""
    if type(regions) is dict:
        items = [(k, tuple(v)) for k, v in regions.items()]
    else:
        require(type(regions) is list, "regions")
        items = []
        for r in regions:
            require(fields(r, "name seats") and type(r["seats"]) is list, "region wire")
            items.append((r["name"], tuple(r["seats"])))
    return Geometry(tuple(items))
