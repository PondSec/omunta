"""Quorum geometry analysis without the MAX_SEATS limit (v0.26 research model).

The consensus geometry (``omunta.core.quorum.Geometry``) refuses more than 64
seats. For the analytic study of 100, 151, 202 and 256 guardians this module
recomputes exactly the same dual-floor quantities for any size:

* flat floor ``F = n - floor((n-1)/3)``, regional floor ``R = m - floor((m-1)/3)``,
  local floors ``q_r = n_r - floor((n_r-1)/3)``;
* ``min_conflict``: exact minimum number of Byzantine seats that allows two
  conflicting valid certificates (honest seats sign at most one), by dynamic
  programming over regions (numpy, min-plus over the two certificate sums);
* ``min_blocking``: exact minimum number of unavailable seats preventing any
  certificate;
* ``max_non_quorum``: largest seat set that cannot certify on its own.

``tests/v26/test_geometry_research.py`` checks every value against the
consensus implementation for all equal-region geometries up to 64 seats.
This module is research code and is never imported by consensus.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from functools import cached_property


def bft(n: int) -> int:
    return n - (n - 1) // 3


def split(n: int, m: int) -> tuple:
    """n seats in m regions, as equal as possible, larger regions first."""
    q, r = divmod(n, m)
    return tuple([q + 1] * r + [q] * (m - r))


@dataclass(frozen=True)
class Geo:
    sizes: tuple

    @property
    def n(self) -> int:
        return sum(self.sizes)

    @property
    def m(self) -> int:
        return len(self.sizes)

    @property
    def flat(self) -> int:
        return bft(self.n)

    @property
    def regional(self) -> int:
        return bft(self.m)

    @property
    def local(self) -> tuple:
        return tuple(bft(k) for k in self.sizes)

    # ------------------------------------------------------------ predicates
    def satisfied_counts(self, per_region) -> bool:
        """Can a signer set with ``per_region`` seats in each region certify?"""
        if sum(per_region) < self.flat:
            return False
        return sum(c >= q for c, q in zip(per_region, self.local)) >= self.regional

    # -------------------------------------------------------------- analysis
    @cached_property
    def min_blocking(self) -> int:
        flat = self.n - self.flat + 1
        per_region = sorted(n - q + 1 for n, q in zip(self.sizes, self.local))
        return min(flat, sum(per_region[: self.m - self.regional + 1]))

    @cached_property
    def max_non_quorum(self) -> int:
        """Largest seat set that cannot certify alone (same formula as
        ``econ.concentration.max_non_quorum``, brute-force checked in v0.25)."""
        flat = self.flat - 1
        by_size = sorted(zip(self.sizes, self.local), reverse=True)
        k = self.regional - 1
        regional = sum(n for n, _ in by_size[:k]) + sum(q - 1 for _, q in by_size[k:])
        # the regional construction must also stay below F to be a non-quorum
        # *only* because of the regional floor; either way it cannot certify.
        return max(flat, regional)

    @cached_property
    def min_conflict(self) -> int:
        import numpy as np

        F, R = self.flat, self.regional
        INF = 1 << 30
        # D[ca][cb] : (F+1) x (F+1) array of minimal overlap
        D = {(ca, cb): np.full((F + 1, F + 1), INF, dtype=np.int64) for ca in range(R + 1) for cb in range(R + 1)}
        D[(0, 0)][0, 0] = 0
        for n_r, q in zip(self.sizes, self.local):
            # Pareto options: a + b = n_r + x, overlap x >= 0 (a+b < n_r is dominated)
            opts = {}
            for a in range(n_r + 1):
                for b in range(n_r + 1):
                    x = max(0, a + b - n_r)
                    if a + b < n_r:
                        continue
                    key = (int(a >= q), int(b >= q), min(a, F), min(b, F))
                    if opts.get(key, INF) > x:
                        opts[key] = x
            N = {(ca, cb): np.full((F + 1, F + 1), INF, dtype=np.int64) for ca in range(R + 1) for cb in range(R + 1)}
            for (ca, cb), arr in D.items():
                if arr.min() >= INF:
                    continue
                for (oa, ob, a, b), x in opts.items():
                    tgt = N[(min(R, ca + oa), min(R, cb + ob))]
                    # shift arr by (a, b) with saturation at F
                    src = arr + x
                    shifted = np.full((F + 1, F + 1), INF, dtype=np.int64)
                    # rows i -> min(F, i + a), cols j -> min(F, j + b)
                    lo_a, lo_b = F + 1 - a, F + 1 - b   # rows/cols that do not saturate
                    shifted[a:, b:] = src[:lo_a, :lo_b]
                    if a:
                        sat_rows = src[lo_a:, :lo_b].min(axis=0)  # rows saturating to F
                        shifted[F, b:] = np.minimum(shifted[F, b:], sat_rows)
                    if b:
                        sat_cols = src[:lo_a, lo_b:].min(axis=1)
                        shifted[a:, F] = np.minimum(shifted[a:, F], sat_cols)
                    if a and b:
                        corner = src[lo_a:, lo_b:].min()
                        shifted[F, F] = min(shifted[F, F], corner)
                    np.minimum(tgt, shifted, out=tgt)
            D = N
        best = int(D[(R, R)][F, F])
        return best if best < INF else None

    def v_static(self):
        """v0.25 bound V >= 1 - (max_non_quorum - min_conflict)/n: assumes the
        attacker keeps exactly its non-convicted seats for the whole recycling
        horizon and gains no further seat."""
        mc = self.min_conflict
        return Fraction(1) - Fraction(self.max_non_quorum - mc, self.n)

    def v_dynamic(self):
        """v0.26 bound under A1 only: in every later round the attacker holds at
        most max_non_quorum seats (other credentials may rotate in), so it can
        recapture at most max_non_quorum/n of each recycling payout."""
        return Fraction(1) - Fraction(self.max_non_quorum, self.n)

    def summary(self) -> dict:
        mc = self.min_conflict
        return {"sizes": list(self.sizes), "n": self.n, "m": self.m, "flat": self.flat,
                "regional": self.regional, "local": list(self.local), "min_conflict": mc,
                "tolerated_byzantine": None if mc is None else mc - 1,
                "flat_overlap_bound": 2 * self.flat - self.n, "min_blocking": self.min_blocking,
                "max_non_quorum": self.max_non_quorum,
                "required_available": self.n - self.min_blocking + 1,
                "v_static": str(self.v_static()), "v_dynamic": str(self.v_dynamic())}


# Geometries used by the v0.26 study (4 regions from 16 seats on, as in v0.22-v0.25 labs)
STUDY_SIZES = (4, 7, 10, 16, 25, 28, 32, 52, 64, 100, 151, 202, 256)


def study_geometry(n: int) -> Geo:
    return Geo((n,)) if n < 16 else Geo(split(n, 4))
