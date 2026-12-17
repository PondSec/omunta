"""Cohort-capped successor selection (profile ``v26-decentralized``, consensus code).

Problem closed here (v0.25 GUARDIAN_CONCENTRATION §4): under the plain FIFO
rule a group of credentials admitted directly after each other moves through
the queue as a block and can hold every seat of one configuration at the
same time, although it owns only a small share of the pool.

v0.26 rule (deterministic, no randomness, no weights):

* The **admission cohort** of a credential is ``admitted // cohort_rounds``.
  ``admitted`` is the certified round of its first admission. It is bound to
  the credential id (``op``), never to a key: key rotation, pause, withdrawal
  and re-admission do not change it.
* In every configuration produced by a v26 plan, **no cohort holds more than
  ``cohort_seat_cap`` seats** – unless it already held more before the plan
  (only the genesis cohort, at most for its first term); such a cohort can
  only shrink.
* Successors are still taken in FIFO order (longest waiting first, ties by
  admission order) – the first candidate whose cohort is below the cap wins.
  A slot without an admissible candidate keeps its incumbent in the visible
  transitional mandate of v0.24 (``overdue``); thresholds are never lowered.

Consequence (docs/v26/FAIRNESS_PROOFS.md, Satz K1): a set of credentials whose
admission rounds lie within ``D`` rounds holds at most
``cohort_seat_cap * (ceil(D / cohort_rounds) + 1)`` seats of any v26
configuration. Nothing here says that different credentials belong to
different people.

Pure arithmetic over the snapshot; used by ``state.Cooperative.plan`` and by
the research simulator (``research/rotation26.py``) so both run the same code.
"""
from __future__ import annotations

from ..core.codec import require


def cohort(admitted: int, cohort_rounds: int) -> int:
    require(type(admitted) is int and admitted >= 0 and type(cohort_rounds) is int and cohort_rounds >= 1,
            "cohort inputs")
    return admitted // cohort_rounds


def cohort_counts(occupants, cohort_of) -> dict:
    """Seats per cohort among the given occupants (None = vacant seat)."""
    counts = {}
    for op in occupants:
        if op is not None:
            c = cohort_of(op)
            counts[c] = counts.get(c, 0) + 1
    return counts


def select(slots, candidates, cohort_of, counts: dict, cap: int):
    """Fill ``slots`` (ordered ``[(seat, outgoing_or_None), ...]``) from the
    FIFO-ordered ``candidates`` under the cohort cap.

    ``counts`` is the seat count per cohort of the *current* configuration
    (all regions) and is updated in place, so several regions can be planned
    one after another against one global cap. Returns ``(changes, unfilled)``:
    ``changes`` = ``[[seat, out, incoming], ...]``, ``unfilled`` = slots for
    which no admissible candidate exists (their incumbent stays).
    """
    require(type(cap) is int and cap >= 1, "cohort seat cap")
    taken = set()
    changes, unfilled = [], []
    for seat, out in slots:
        out_c = None if out is None else cohort_of(out)
        pick = None
        for cid in candidates:
            if cid in taken:
                continue
            c = cohort_of(cid)
            if counts.get(c, 0) - (1 if c == out_c else 0) < cap:
                pick = cid
                break
        if pick is None:
            unfilled.append((seat, out))
            continue
        taken.add(pick)
        if out is not None:
            counts[out_c] -= 1
            if counts[out_c] == 0:
                del counts[out_c]
        c = cohort_of(pick)
        counts[c] = counts.get(c, 0) + 1
        changes.append([seat, out, pick])
    return changes, unfilled


def recommended_cap(min_blocking: int) -> int:
    """Research recommendation (ROTATION_DECISION.md): the largest cap for
    which a coherent group needs at least four distinct cohorts to block
    liveness (``ceil(min_blocking / cap) >= 4``), at least 1. Not applied
    automatically; the genesis pins ``cohort_seat_cap`` explicitly."""
    require(type(min_blocking) is int and min_blocking >= 2, "min_blocking")
    return max(1, (min_blocking - 1) // 3)


def max_seats_for_span(span_rounds: int, cohort_rounds: int, cap: int) -> int:
    """Upper bound (Satz K1) on the seats of credentials admitted within
    ``span_rounds`` rounds of each other (span 0 = same round)."""
    require(type(span_rounds) is int and span_rounds >= 0, "span")
    return cap * (-(-span_rounds // cohort_rounds) + 1)


def min_span_for_seats(seats: int, cohort_rounds: int, cap: int) -> int:
    """Smallest admission span (rounds) a group needs to be able to hold
    ``seats`` seats of one v26 configuration (inverse of Satz K1)."""
    require(type(seats) is int and seats >= 1, "seats")
    k = -(-seats // cap)                 # distinct cohorts needed
    return 0 if k <= 1 else (k - 2) * cohort_rounds + 1
