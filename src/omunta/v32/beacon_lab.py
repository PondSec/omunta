"""POCC-002e research only. No consensus or network activation."""
from itertools import combinations
from dataclasses import dataclass

from ..core import pq
from ..core.codec import H, hexstr, integer, require

N = 28
F = 7


def _groups():
    """Cover every possible set of 21 honest seats by an eight-seat subset."""
    triples = [tuple(range(i, i + 3)) for i in range(0, 24, 3)]
    buckets = triples + [(24, 25), (26, 27)]
    for a, b, c in combinations(buckets, 3):
        clean = a + b + c
        if len(clean) >= 8:
            yield clean[:8]
        else:
            # One triple and both pairs are clean. The seven other triples
            # then have at most seven faults. If all are hit, each has one.
            # If some are clean, another combination above already works.
            other = next(t for t in triples if t != a)
            for x in other:
                yield tuple(sorted((*clean, x)))


GROUPS = tuple(_groups())

DOMAIN = "OMUNTA/POCC-002e/lab/1"


def context(chain, epoch, previous, roster):
    """The roster is in certified seat order and remains locked through recovery."""
    require(hexstr(chain, 32) and integer(epoch, 1) and hexstr(previous, 32), "context")
    require(len(roster) == N and all(pq.valid_public(k) for k in roster)
            and len(set(roster)) == N, "distinct public keys required")
    return H([DOMAIN, "context", chain, epoch, previous, list(roster)])


def commitment(ctx, group, secret):
    require(hexstr(ctx, 32) and integer(group, 0, len(GROUPS) - 1) and hexstr(secret, 32), "opening")
    return H([DOMAIN, "commit", ctx, group, secret])


def receipt(ctx, seat, stored, key):
    """Sign once after durable private storage, never sign a supplied digest alone."""
    require(integer(seat, 0, N - 1), "seat")
    entries = []
    for i, secret in sorted(stored.items()):
        require(integer(i, 0, len(GROUPS) - 1) and seat in GROUPS[i], "custodian")
        entries.append([i, commitment(ctx, i, secret)])
    return [seat, entries, pq.sign(key, [DOMAIN, "stored", ctx, seat, entries])]


@dataclass(frozen=True)
class Frozen:
    ctx: str
    commitments: tuple


def freeze(chain, epoch, previous, roster, rows):
    """Consume ONE finalized, validated receipt set, never a caller-selected quorum."""
    ctx = context(chain, epoch, previous, roster)
    votes = {}
    for seat, entries, signature in rows:
        require(integer(seat, 0, N - 1) and seat not in votes, "duplicate or unknown seat")
        require(pq.verify(roster[seat], [DOMAIN, "stored", ctx, seat, entries], signature), "receipt signature")
        votes[seat] = {}
        for i, digest in entries:
            require(integer(i, 0, len(GROUPS) - 1) and seat in GROUPS[i] and
                    i not in votes[seat] and hexstr(digest, 32), "receipt entry")
            votes[seat][i] = digest
    locked = []
    for i, group in enumerate(GROUPS):
        values = {votes.get(seat, {}).get(i) for seat in group}
        if len(values) == 1 and None not in values:
            locked.append((i, values.pop()))
    require(locked, "no recoverable contribution")
    return Frozen(ctx, tuple(locked))


def recover(frozen, messages):
    """Invalid or repeated openings are inert. Missing contributions never cause a redraw."""
    expected = dict(frozen.commitments)
    opened = {}
    for item in messages:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            continue
        i, secret = item
        if integer(i) and i in expected and hexstr(secret, 32):
            if commitment(frozen.ctx, i, secret) == expected[i]:
                opened[i] = secret
    if not expected or opened.keys() != expected.keys():
        return None
    return H([DOMAIN, "output", frozen.ctx, [[i, opened[i]] for i in sorted(expected)]])


def exposure_witness(frozen):
    """Return seven seats seeing every included opening, or None if impossible.

    This conservative public audit detects when the frozen subset alone
    cannot establish a hidden contribution. It does not repair censorship.
    """
    included = sum(1 << i for i, _ in frozen.commitments)
    avoid = [sum(1 << i for i, group in enumerate(GROUPS) if seat not in group)
             for seat in range(N)]
    for seats in combinations(range(N), F):
        a, b, c, d, e, f, g = seats
        if not (included & avoid[a] & avoid[b] & avoid[c] & avoid[d] & avoid[e] & avoid[f] & avoid[g]):
            return seats
    return None


def cutoff_message(frozen):
    """Sign only once per context, after independently validating the cutoff."""
    return [DOMAIN, "cutoff", frozen.ctx, H(frozen.commitments)]


def certified_freeze(chain, epoch, previous, roster, rows, signatures):
    """Conservative lab release gate. Seat indices are in region-major order.

    This verifies a certificate, not the distributed protocol to obtain it.
    An incomplete cover may block even if the remaining secrets are safe.
    """
    from ..core import aq7

    frozen = freeze(chain, epoch, previous, roster, rows)
    msg = cutoff_message(frozen)
    signers = set()
    counts = [0] * 7
    for seat, signature in signatures:
        require(integer(seat, 0, N - 1) and seat not in signers, "invalid cutoff signer")
        require(pq.verify(roster[seat], msg, signature), "cutoff signature")
        signers.add(seat)
        counts[seat // 4] += 1
    require(aq7.accept(counts, 4), "cutoff quorum")
    require(exposure_witness(frozen) is None, "insufficient private cover")
    return frozen
