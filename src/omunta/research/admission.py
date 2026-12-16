"""Comparison of guardian admission concepts under uniform criteria (v0.24 research).

Concepts
--------
A  endorsement quorum (v23 / v24-open): an application needs a dual-floor
   quorum of current guardians. Incumbents judge independence.
B  objective FIFO (v24-objective): a certified service record qualifies; the
   oldest qualifying application per region is admitted; no veto.
C  objective sortition: like B, but the admitted applicant is drawn uniformly
   from all qualifying applications of the snapshot (beacon = certified head;
   a leader can bias by withholding, bounded in research/beacon.py).
D  objective + limited veto: like B, but a supermajority of incumbents may
   veto one applicant once (public reason code); a second veto is impossible.

Uniform criteria (all integer seat counts from the real geometry):

1. ``veto_seats``: smallest incumbent set that can keep a qualified honest
   applicant out *indefinitely*.
2. ``honest_wait``: elections an honest qualified applicant waits, given a
   queue of ``queue`` qualified applicants ahead and ``capacity`` admissions
   per election (A: unbounded once a blocking set refuses).
3. ``capture``: Monte Carlo of seat composition when an adversary controls a
   share ``x`` of the *qualified applicant flow* (identities that did the
   required certified work). Reported: elections until P[adversary seats >=
   threshold] >= 1/2 for the blocking and the conflict threshold.
4. ``timing``: whether an adversary can align a burst of identities with a
   chosen election (FIFO yes, sortition no).

What none of the concepts can do: tell apart one operator with many
work-proven identities from many operators. The service record makes extra
identities *cost work and time*; it does not make them impossible. Concept A
trades this for discretionary incumbent power. These are modelled
assumptions, not field measurements.
"""
from __future__ import annotations

import random

from ..core.quorum import geometry


def thresholds(sizes) -> dict:
    g = geometry({f"r{i}": [f"r{i}-g{j}" for j in range(n)] for i, n in enumerate(sizes)})
    return {"n": g.n, "blocking": g.min_blocking_keys(), "conflict": g.min_conflict_keys(), "geometry": g}


def veto_seats(concept: str, t: dict, *, veto_supermajority: int | None = None) -> int | None:
    if concept == "A":
        return t["blocking"]
    if concept in ("B", "C"):
        return None                      # no incumbent set can block indefinitely
    if concept == "D":
        return None                      # a veto is single-use: delay of one cycle only
    raise ValueError(concept)


def honest_wait(concept: str, *, queue: int, capacity: int, refusing_block: bool = False,
                vetoes: int = 0) -> float | None:
    if concept == "A":
        return None if refusing_block else queue / capacity + 1
    if concept == "B":
        return queue / capacity + 1
    if concept == "C":
        return (queue + 1) / capacity            # expected, uniform draw among queue+1
    if concept == "D":
        return queue / capacity + 1 + min(vetoes, 1)
    raise ValueError(concept)


def capture(concept: str, sizes, x: float, *, elections: int = 120, runs: int = 400, k: int = 1,
            detection: float = 0.0, burst: bool = False, seed: int = 1) -> dict:
    """Seat composition under rotation (k replacements per region and election).

    ``x``          adversary share of the qualified applicant flow
    ``detection``  A/D only: probability incumbents recognise and reject an
                   adversarial identity (honest incumbents; no field value)
    ``burst``      B only: the adversary times a burst so that its identities
                   head the FIFO queue in every election after it starts
    """
    t = thresholds(sizes)
    rng = random.Random(seed)
    n, blocking, conflict = t["n"], t["blocking"], t["conflict"]
    regions = list(sizes)
    hit_block, hit_conflict = [], []
    for _ in range(runs):
        seats = [[False] * s for s in regions]          # True = adversarial occupant
        age = [list(range(s)) for s in regions]
        first_b = first_c = None
        for e in range(1, elections + 1):
            for r, size in enumerate(regions):
                for _ in range(min(k, size)):
                    i = max(range(size), key=lambda j: age[r][j])
                    if concept in ("A", "D"):
                        adv = rng.random() < x
                        if adv and rng.random() < detection:
                            adv = rng.random() < x          # replaced by the next applicant
                    elif concept == "B" and burst:
                        adv = rng.random() < min(1.0, 2 * x)  # aligned burst doubles its share
                    else:
                        adv = rng.random() < x
                    seats[r][i] = adv
                    age[r][i] = -e
                for j in range(size):
                    age[r][j] += 1
            bad = sum(sum(row) for row in seats)
            if first_b is None and bad >= blocking:
                first_b = e
            if first_c is None and conflict is not None and bad >= conflict:
                first_c = e
        hit_block.append(first_b)
        hit_conflict.append(first_c)

    def median(xs):
        vals = sorted(v if v is not None else 10**9 for v in xs)
        m = vals[len(vals) // 2]
        return None if m >= 10**9 else m
    return {"concept": concept, "sizes": list(sizes), "x": x, "k": k, "detection": detection, "burst": burst,
            "elections": elections, "runs": runs, "n": n, "blocking": blocking, "conflict": conflict,
            "median_elections_to_blocking": median(hit_block),
            "median_elections_to_conflict": median(hit_conflict),
            "p_blocking_within_horizon": round(sum(v is not None for v in hit_block) / runs, 3),
            "p_conflict_within_horizon": round(sum(v is not None for v in hit_conflict) / runs, 3),
            "kind": "simulated"}


def compare(sizes=(4, 4, 4, 4), xs=(0.05, 0.1, 0.2, 0.33, 0.5), detection=0.5, runs=300, elections=120):
    t = thresholds(sizes)
    rows = []
    for concept in ("A", "B", "C", "D"):
        for x in xs:
            row = capture(concept, sizes, x, detection=detection if concept in ("A", "D") else 0.0,
                          burst=concept == "B", runs=runs, elections=elections)
            row["veto_seats"] = veto_seats(concept, t)
            row["honest_wait_q8_c1"] = honest_wait(concept, queue=8, capacity=1, refusing_block=True, vetoes=1)
            row["timing_attack"] = concept == "B"
            rows.append(row)
    return {"geometry": {"n": t["n"], "blocking": t["blocking"], "conflict": t["conflict"], "sizes": list(sizes)},
            "assumptions": {"detection_A_D": detection, "burst_factor_B": 2, "rotation_k": 1,
                            "note": "model values, not field measurements"},
            "rows": rows}
