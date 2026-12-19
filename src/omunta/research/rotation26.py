"""Guardian rotation research simulator (v0.26, RESEARCH MODEL, not consensus).

Compares successor-selection rules on the same synthetic populations:

* ``A`` – FIFO, the v0.23-v0.25 rule (longest waiting first).
* ``B`` – deterministic stride interleaving of the admissible FIFO list
  (step ``s`` coprime to the list length, close to ``L / golden ratio``).
* ``C`` – uniform sortition among admissible candidates from an ideal public
  beacon; optional last-revealer bias ``bias_bits`` (the adversary picks the
  best of ``2**bias_bits`` draws).
* ``D`` – adaptive cohort cap ``ceil(n / K_e)`` with ``K_e`` = cohorts present
  among active seats and waiting candidates, FIFO inside the cap.
* ``F`` – the v26 rule: FIFO under a fixed global cohort cap (identical
  semantics to ``omunta.ocgp.selection.select``; equivalence is tested).
* ``weighted`` – sortition without replacement, proportional to assumed
  capacity units at each draw.
* ``capped-sortition`` and ``capped-weighted`` – the same global cap as F,
  with uniform or capacity-weighted random candidate order.

Model E (bounded trust capacity) is analysed separately in ``trustcap26``.

Election mechanics follow ``ocgp.state.Cooperative.plan``: per region the
``k`` longest-serving guardians are due, vacant seats are filled first, a
mandate that ended in election ``e`` cannot be renewed in ``e + 1``, a slot
without successor keeps its incumbent (transitional mandate). Admissions are
limited to ``admissions`` per region and election, as in v0.24.

Everything is integer and deterministic for a given ``seed``. Credentials are
labelled with an *operator* id that the protocol never sees; metrics by
operator are hypothetical scenarios, never protocol facts.
"""
from __future__ import annotations

import heapq
import math
import random
from collections import deque
from dataclasses import dataclass, field

from ..ocgp import selection as SEL

PHI = (1 + 5 ** 0.5) / 2
ROUNDS_PER_YEAR_300S = 105_192          # 365.25 days * 288 rounds
ELECTIONS_PER_YEAR = ROUNDS_PER_YEAR_300S / 20


@dataclass(slots=True)
class Member:
    cid: int
    region: int
    admitted: int            # round of first admission
    qualified_at: int        # round from which the member is qualified
    operator: int
    adversary: int           # 0 honest, 1 random-share label, 2 coordinated campaign
    queue_since: int
    mandate_since: int | None = None
    mandates: int = 0
    seat_elections: int = 0
    first_mandate_election: int | None = None
    admitted_election: int = 0
    cooldown_until: int = -1
    gone: bool = False       # withdrew (no longer a candidate)
    depart: int = 1 << 62    # election from which the member is no longer a candidate
    capacity_units: int = 1  # synthetic input for the weighted research rules


@dataclass
class Population:
    """Arrival schedule: a list of ``(round, region, adversary, operator)``.

    Helpers below build the scenarios of the study; arrivals beyond the
    admission capacity are queued (FIFO) outside the pool and admitted later.
    """
    arrivals: list = field(default_factory=list)


def stride(L: int) -> int:
    if L <= 2:
        return 1
    s = max(1, round(L / PHI))
    while math.gcd(s, L) != 1:
        s += 1
    return s % L or 1


class Simulator:
    def __init__(self, sizes, *, model="A", k=1, cohort_rounds=2016, cap=1, interval=20, admissions=1,
                 qualification_rounds=0, seed=0, bias_bits=0, founders_operator=-1, leave_hazard=0.0, fast=True,
                 compact_every=64, genesis_cohort=False):
        self.sizes = tuple(sizes)
        self.n = sum(self.sizes)
        self.model = model
        self.k = k
        self.W = cohort_rounds
        self.cap = cap
        self.interval = interval
        self.admissions = admissions
        self.q = qualification_rounds
        self.rng = random.Random(seed)
        self.bias_bits = bias_bits
        self.leave_hazard = leave_hazard
        self.fast = fast
        self.compact_every = compact_every
        # ROT-001e / v32-pocc: founders form their own cohort (-1) instead of sharing
        # cohort 0 with members admitted in the first cohort window
        self.genesis_cohort = genesis_cohort
        self.founders = set()
        self.members: list[Member] = []
        self.queues = [deque() for _ in self.sizes]
        self.cq = [dict() for _ in self.sizes]          # region -> cohort -> deque[(seq, cid, qs)]
        self.seq = 0
        self.waiting = [deque() for _ in self.sizes]   # arrivals not yet admitted (capacity)
        self.seats = []                                 # (region, cid or None)
        self.adv_region = [0] * len(self.sizes)          # label-1 seats per region
        self.camp_region = [0] * len(self.sizes)         # label-2 seats per region
        self.e = 0
        self.cohort_count = {}                          # cohort -> seats (active)
        self.cand_cohorts = {}                          # cohort -> admissible-candidate count (model D)
        # genesis: founders, cohort 0, one operator id per founder unless told otherwise
        for r, size in enumerate(self.sizes):
            for _ in range(size):
                op = founders_operator if founders_operator >= 0 else -(len(self.members) + 1)
                m = self._new(r, 0, op, False, qualified=True)
                self.founders.add(m.cid)
                m.mandate_since, m.mandates, m.first_mandate_election = 0, 1, 0
                self.seats.append([r, m.cid])
                self._cc(m.cid, +1)
        self.founders = {m.cid for m in self.members}
        self.region_seats = [[i for i, (rr, _) in enumerate(self.seats) if rr == r] for r in range(len(self.sizes))]

    # ----------------------------------------------------------- helpers
    def _new(self, region, rnd, operator, adversary, qualified=False, capacity_units=1):
        m = Member(cid=len(self.members), region=region, admitted=rnd, qualified_at=rnd if qualified else rnd + self.q,
                   operator=operator, adversary=adversary, queue_since=rnd, admitted_election=self.e,
                   capacity_units=capacity_units)
        self.members.append(m)
        return m

    def cohort(self, cid) -> int:
        if self.genesis_cohort and cid in self.founders:
            return -1
        return SEL.cohort(self.members[cid].admitted, self.W)

    def _cc(self, cid, d):
        c = self.cohort(cid)
        v = self.cohort_count.get(c, 0) + d
        if v:
            self.cohort_count[c] = v
        else:
            self.cohort_count.pop(c, None)

    def arrive(self, region, adversary=0, operator=None, stay=None, *, capacity_units=1):
        if type(capacity_units) is not int or capacity_units < 1:
            raise ValueError("capacity_units must be a positive integer")
        self.waiting[region].append((int(adversary), operator, stay, capacity_units))

    # ----------------------------------------------------------- election
    def admissible(self, m: Member, rnd: int) -> bool:
        return (not m.gone and m.mandate_since is None and m.qualified_at <= rnd
                and m.cooldown_until < self.e and m.depart > self.e)

    def candidates_iter(self, region, rnd):
        """FIFO order (queue_since, admission order). Queue entries carry the
        ``queue_since`` they were appended with; stale entries are skipped."""
        for cid, qs in self.queues[region]:
            m = self.members[cid]
            if m.queue_since == qs and self.admissible(m, rnd):
                yield cid

    def step(self):
        """One election: admissions during the past interval, then the plan."""
        self.e += 1
        rnd = self.e * self.interval
        # admissions (capacity per region and election), at the start of the interval
        adm_round = rnd - self.interval
        for r in range(len(self.sizes)):
            for _ in range(min(self.admissions, len(self.waiting[r]))):
                adv, op, stay, capacity_units = self.waiting[r].popleft()
                m = self._new(r, adm_round, op if op is not None else len(self.members) + 10**9, adv,
                              capacity_units=capacity_units)
                if stay is not None:
                    m.depart = self.e + stay
                self._enqueue(r, m)
        if self.leave_hazard:
            for r in range(len(self.sizes)):
                for cid, _ in self.queues[r]:
                    if self.rng.random() < self.leave_hazard:
                        self.members[cid].gone = True
        changes = []
        outgoing_all = []
        self._work = dict(self.cohort_count)   # one global count, updated region by region
        self._cap_e = self.adaptive_cap(rnd) if self.model == "D" else self.cap
        for r, size in enumerate(self.sizes):
            seat_idx = self.region_seats[r]
            vacant = [i for i in seat_idx if self.seats[i][1] is None]
            active = [i for i in seat_idx if self.seats[i][1] is not None]
            key = lambda i: (self.members[self.seats[i][1]].mandate_since, self.seats[i][1])
            due = [min(active, key=key)] if self.k == 1 and active else sorted(active, key=key)[: min(self.k, size)]
            slots = [(i, None) for i in vacant] + [(i, self.seats[i][1]) for i in due]
            picks = self.select(r, slots, rnd)
            for (i, out), inc in zip(slots, picks):
                if inc is None:
                    continue
                changes.append((i, out, inc))
        # apply atomically (one handover)
        for i, out, inc in changes:
            if out is not None:
                mo = self.members[out]
                mo.seat_elections += self.e - mo.mandate_since
                self.adv_region[mo.region] -= mo.adversary == 1
                self.camp_region[mo.region] -= mo.adversary == 2
                mo.mandate_since = None
                mo.cooldown_until = self.e + 1
                mo.queue_since = rnd
                self._cc(out, -1)
                outgoing_all.append(out)
            mi = self.members[inc]
            mi.mandate_since = self.e
            self.adv_region[mi.region] += mi.adversary == 1
            self.camp_region[mi.region] += mi.adversary == 2
            mi.mandates += 1
            if mi.first_mandate_election is None:
                mi.first_mandate_election = self.e
            self.seats[i][1] = inc
            self._cc(inc, +1)
        for r in range(len(self.sizes)):
            q = self.queues[r]
            for out in sorted(o for o in outgoing_all if self.members[o].region == r):
                self._enqueue(r, self.members[out])
            # drop stale / departed / seated entries from the queue head lazily
            while q:
                cid, qs = q[0]
                m = self.members[cid]
                if m.gone or m.queue_since != qs or m.mandate_since is not None or m.depart <= self.e:
                    q.popleft()
                else:
                    break

        if self.compact_every and self.e % self.compact_every == 0:
            self.compact()
        return changes

    def compact(self):
        """Drop queue entries that can never become valid again (departed,
        withdrawn, seated or superseded by a later ``queue_since``). Order of
        the remaining entries is unchanged, so decisions are unchanged
        (tested); without it the scans grow with all members ever admitted."""
        for r in range(len(self.sizes)):
            self.queues[r] = deque(x for x in self.queues[r] if self._valid(*x))
            for c in list(self.cq[r]):
                dq = deque(x for x in self.cq[r][c] if self._valid(x[1], x[2]))
                if dq:
                    self.cq[r][c] = dq
                else:
                    del self.cq[r][c]

    def tenure(self, cid) -> int:
        """Seat-elections served so far (closed mandates + the open one)."""
        m = self.members[cid]
        return m.seat_elections + (self.e - m.mandate_since if m.mandate_since is not None else 0)

    def _enqueue(self, r, m):
        self.seq += 1
        self.queues[r].append((m.cid, m.queue_since))
        if self.model in ("F", "D"):
            self.cq[r].setdefault(self.cohort(m.cid), deque()).append((self.seq, m.cid, m.queue_since))

    def _valid(self, cid, qs):
        m = self.members[cid]
        return not m.gone and m.queue_since == qs and m.mandate_since is None and m.depart > self.e

    def _cohort_head(self, r, c, rnd, taken):
        """First admissible entry of cohort c (drops invalid entries)."""
        dq = self.cq[r].get(c)
        while dq:
            seq, cid, qs = dq[0]
            if not self._valid(cid, qs):
                dq.popleft()
                continue
            break
        if not dq:
            self.cq[r].pop(c, None)
            return None
        for seq, cid, qs in dq:
            if cid in taken or not self._valid(cid, qs):
                continue
            if self.admissible(self.members[cid], rnd):
                return (seq, cid)
        return None

    def select_capped_fast(self, region, slots, rnd, cap):
        """Per-cohort FIFO index; identical choices to ``select_capped``
        (tested). Cost per slot ~ number of saturated cohorts."""
        counts = self._work
        taken, out = set(), []
        # lazy heap: an entry with cid -1 carries a lower bound (the raw deque
        # head) and is validated only when it reaches the top
        heads = [(dq[0][0], -1, c) for c, dq in self.cq[region].items() if dq]
        heapq.heapify(heads)
        for seat, o in slots:
            out_c = None if o is None else self.cohort(o)
            aside, pick = [], None
            while heads:
                seq, cid, c = heapq.heappop(heads)
                if cid == -1:
                    h = self._cohort_head(region, c, rnd, taken)
                    if h is not None:
                        heapq.heappush(heads, (h[0], h[1], c))
                    continue
                if counts.get(c, 0) - (1 if c == out_c else 0) < cap:
                    pick = (cid, c)
                    break
                aside.append((seq, cid, c))
            for x in aside:
                heapq.heappush(heads, x)
            if pick is None:
                out.append(None)
                continue
            cid, c = pick
            taken.add(cid)
            if o is not None:
                counts[out_c] -= 1
                if counts[out_c] == 0:
                    del counts[out_c]
            counts[c] = counts.get(c, 0) + 1
            out.append(cid)
            h = self._cohort_head(region, c, rnd, taken)
            if h is not None:
                heapq.heappush(heads, (h[0], h[1], c))
        return out

    # ------------------------------------------------------------ models
    def select(self, region, slots, rnd):
        model = self.model
        want = len(slots)
        if want == 0:
            return []
        if model == "A":
            out = []
            for cid in self.candidates_iter(region, rnd):
                out.append(cid)
                if len(out) == want:
                    break
            return out + [None] * (want - len(out))
        if model in ("F", "D"):
            if self.fast:
                return self.select_capped_fast(region, slots, rnd, self._cap_e)
            return self.select_capped(region, slots, rnd, self._cap_e)
        cands = list(self.candidates_iter(region, rnd))
        if model == "B":
            L = len(cands)
            if L == 0:
                return [None] * want
            s = stride(L)
            start = (self.e * s) % L
            out = [cands[(start + j * s) % L] for j in range(min(want, L))]
            return out + [None] * (want - len(out))
        if model == "C":
            if not cands:
                return [None] * want
            best = None
            for _ in range(1 << self.bias_bits):
                draw = self.rng.sample(cands, min(want, len(cands)))
                score = sum(self.members[c].adversary > 0 for c in draw)
                if best is None or score > best[0]:
                    best = (score, draw)
            out = best[1]
            return out + [None] * (want - len(out))
        if model in ("weighted", "capped-sortition", "capped-weighted"):
            if model == "capped-sortition":
                self.rng.shuffle(cands)
            else:
                # Independent exponential clocks give a weighted ordering
                # without replacement, including candidates behind a blocked cohort.
                cands.sort(key=lambda c: self.rng.expovariate(self.members[c].capacity_units))
            if model == "weighted":
                return cands[:want] + [None] * max(0, want - len(cands))
            changes, _ = SEL.select(slots, cands, self.cohort, self._work, self.cap)
            by_seat = {seat: cid for seat, _, cid in changes}
            return [by_seat.get(seat) for seat, _ in slots]
        raise ValueError(model)

    def select_capped(self, region, slots, rnd, cap):
        """Same semantics as ``selection.select`` over a lazily materialised
        FIFO candidate list (the pool can hold a million credentials)."""
        it = self.candidates_iter(region, rnd)
        cache, done = [], False
        counts = self._work              # mutated like the consensus code (global over regions)
        taken, out = set(), []
        for seat, o in slots:
            out_c = None if o is None else self.cohort(o)
            pick, j = None, 0
            while True:
                if j == len(cache):
                    if done:
                        break
                    nxt = next(it, None)
                    if nxt is None:
                        done = True
                        break
                    cache.append(nxt)
                cid = cache[j]
                j += 1
                if cid in taken:
                    continue
                c = self.cohort(cid)
                if counts.get(c, 0) - (1 if c == out_c else 0) < cap:
                    pick = cid
                    break
            if pick is None:
                out.append(None)
                continue
            taken.add(pick)
            if o is not None:
                counts[out_c] -= 1
                if counts[out_c] == 0:
                    del counts[out_c]
            c = self.cohort(pick)
            counts[c] = counts.get(c, 0) + 1
            out.append(pick)
        return out

    def adaptive_cap(self, rnd):
        """``ceil(n / K_e)``; K_e = cohorts among active seats and among
        waiting candidates (per-cohort index, compacted). Cooling or not yet
        qualified waiting members count as present."""
        cohorts = set(self.cohort_count)
        for r in range(len(self.sizes)):
            cohorts.update(c for c, dq in self.cq[r].items() if dq)
        return max(1, -(-self.n // max(1, len(cohorts))))

    # ----------------------------------------------------------- metrics
    def active(self):
        return [cid for _, cid in self.seats if cid is not None]

    def adversary_seats(self):
        return sum(self.adv_region)

    def max_cohort_seats(self, exclude_founders=True):
        best = 0
        founder_cohort = -1 if self.genesis_cohort else 0
        for c, v in self.cohort_count.items():
            if exclude_founders and c == founder_cohort:
                continue
            best = max(best, v)
        return best

    def founder_seats(self):
        return sum(c in self.founders for c in self.active())


# ---------------------------------------------------------------- statistics
def gini(values) -> float:
    v = sorted(values)
    n = len(v)
    s = sum(v)
    if n == 0 or s == 0:
        return 0.0
    cum = sum((i + 1) * x for i, x in enumerate(v))
    return (2 * cum) / (n * s) - (n + 1) / n


def hhi(counts) -> float:
    total = sum(counts)
    return sum((c / total) ** 2 for c in counts) if total else 0.0


def nakamoto(per_holder: dict, threshold: int) -> int | None:
    """Smallest number of holders whose seats reach ``threshold``."""
    acc = 0
    for i, v in enumerate(sorted(per_holder.values(), reverse=True)):
        acc += v
        if acc >= threshold:
            return i + 1
    return None
