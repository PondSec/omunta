"""POCC-002g. Thirteen simultaneous pairings for a single lab beacon."""
from dataclasses import dataclass
from itertools import combinations

from ..core import aq7, pq
from ..core.codec import H, hexstr, integer, require
from . import beacon_lab as lab
from .beacon_lab import GROUPS

DOMAIN = "OMUNTA/POCC-002g/lab/3"


def _pairs(r):
    # Round-robin tournament within each half. Position 13 is the pivot.
    for offset in (0, 14):
        yield (offset + 13, offset + r)
        for i in range(1, 7):
            yield (offset + (r + i) % 13, offset + (r - i) % 13)


PAIRINGS = tuple(tuple(_pairs(r)) for r in range(13))
ORDERS = tuple(tuple(s for pair in pairs for s in pair) for pairs in PAIRINGS)
FAMILIES = tuple(tuple(tuple(order[s] for s in g) for g in GROUPS) for order in ORDERS)


def instance(chain, epoch, previous, roster, r):
    """Reuse the v2 receipt format, with a separate context per pairing."""
    require(hexstr(chain, 32) and integer(r, 0, len(ORDERS) - 1), "pairing context")
    return H([DOMAIN, chain, r]), epoch, previous, [roster[s] for s in ORDERS[r]]


@dataclass(frozen=True)
class Candidate:
    parts: tuple


def propose(chain, epoch, previous, roster, batches):
    """One canonical roster. Each batch uses its pairing's local indices."""
    require(len(roster) == lab.N and len(batches) == len(ORDERS), "incomplete schedule")
    return Candidate(tuple(lab.freeze(*instance(chain, epoch, previous, roster, r), rows)
                           for r, rows in enumerate(batches)))


def cutoff_message(candidate):
    # Bind all local contexts and lists in pairing order. No independent draws.
    return [DOMAIN, "cutoff", [H(lab.cutoff_message(part)) for part in candidate.parts]]


def exposure_witness(candidate):
    """Find a seven-seat hitting set over the actually confirmed groups."""
    groups = [FAMILIES[r][i] for r, part in enumerate(candidate.parts) for i, _ in part.commitments]
    avoid = [sum(1 << i for i, g in enumerate(groups) if seat not in g) for seat in range(lab.N)]
    # Members no longer stay paired across the schedule. Check every coalition.
    for a, b, c, d, e, f, g in combinations(range(lab.N), lab.F):
        if not (avoid[a] & avoid[b] & avoid[c] & avoid[d] & avoid[e] & avoid[f] & avoid[g]):
            return a, b, c, d, e, f, g
    return None


def certified_freeze(chain, epoch, previous, roster, batches, signatures):
    """Only this gate permits honest holders to publish their openings."""
    candidate = propose(chain, epoch, previous, roster, batches)
    msg = cutoff_message(candidate)
    signers = set()
    counts = [0] * 7
    for seat, signature in signatures:
        require(integer(seat, 0, lab.N - 1) and seat not in signers, "invalid signer")
        require(pq.verify(roster[seat], msg, signature), "invalid cutoff signature")
        signers.add(seat)
        counts[seat // 4] += 1
    require(aq7.accept(counts, 4), "cutoff quorum")
    require(exposure_witness(candidate) is None, "insufficient private cover")
    return candidate


def recover(candidate, openings):
    """Compute one output, or wait. Do not select among successful pairings."""
    require(len(openings) == len(candidate.parts) == len(ORDERS), "incomplete schedule")
    values = [lab.recover(part, items) for part, items in zip(candidate.parts, openings)]
    if None in values:
        return None
    return H([DOMAIN, "output", values])


def sign_cutoff(chain, epoch, previous, roster, batches, seat, key, journal):
    """Lab voter with a local epochs.Journal and externally pinned epoch inputs.

    Lock the public key, not its position. Neither a different previous value
    nor a different roster may open a second slot for the same chain/epoch.
    """
    roster = tuple(roster)
    candidate = propose(chain, epoch, previous, roster, batches)
    require(integer(seat, 0, lab.N - 1) and pq.public_key(key) == roster[seat], "wrong voter")
    require(exposure_witness(candidate) is None, "insufficient private cover")
    message = cutoff_message(candidate)
    slot = H([DOMAIN, "vote", chain, epoch, roster[seat]])
    digest = H(message)
    db = journal.db
    db.execute("CREATE TABLE IF NOT EXISTS beacon_vote (slot TEXT PRIMARY KEY, digest TEXT NOT NULL)")
    # Journal uses autocommit and synchronous=FULL. Commit before signing,
    # even if a crash interrupts the call between insertion and publication.
    require(not db.in_transaction and db.isolation_level is None, "journal must autocommit")
    db.execute("INSERT INTO beacon_vote VALUES (?, ?) ON CONFLICT(slot) DO NOTHING", (slot, digest))
    row = db.execute("SELECT digest FROM beacon_vote WHERE slot=?", (slot,)).fetchone()
    require(row == (digest,), "conflicting cutoff")
    return seat, pq.sign(key, message)
