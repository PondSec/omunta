"""Proof of Continuous Capacity in the consensus path (profile ``v32-pocc``).

The lab model ``omunta.v32.pocc`` (profile ``v32-pocc-lab``) is turned into
certified registry state. Every rule here runs inside ``Registry.apply`` on
every replica; nothing depends on local clocks or local files.

Pieces (docs/v32/aq7/SYBIL_RESISTANCE.md):

* **Ticket and plot binding** (change ``pocc_ticket``): a member binds an
  ML-DSA ticket key, its chiapos plots ``[[index, k], ...]`` and an uplink
  group. Every plot id is ``space_tickets.plot_id(ticket, index)``; a plot id
  belongs to at most one credential. Both the guardian key of the credential
  and the ticket key sign. Re-registration replaces the ticket and clears the
  unit history (probation restarts), and new plots count only from the next
  epoch on, so plots cannot be chosen after the beacon is known.
* **Epoch beacon**: every ``pocc_epoch_rounds`` certified rounds the epoch
  closes and a new one opens with ``beacon = H(domain, chain, parent, epoch)``.
  The parent is the head before the step that crosses the boundary.
* **Space proofs verified by every replica** (change ``pocc_epoch``, entries
  ``space``): for each registered plot, chiapos proofs for the
  ``pocc_challenges`` beacon challenges. A plot counts ``plot_bytes(k)`` if at
  least ``pocc_min_proofs`` distinct proofs verify, and only if the step comes
  at most ``pocc_response_rounds`` rounds after the beacon (deadline against
  plot recomputation).
* **Concurrent bandwidth probe** (entries ``probe``): one attestation per
  uplink group and epoch, signed by the guardian seat that the beacon assigns
  to the group. It must list every member of the group. All groups of an epoch
  are measured in the same global window (``pocc_probe_lead_seconds`` lead-in,
  ``pocc_probe_seconds`` window, only bytes that arrive inside the window
  count); the credited bandwidths never exceed the group total plus
  ``pocc_probe_tolerance_permille``. Since POCC-002a ``pocc_probers`` (odd,
  default 3) beacon-assigned seats measure each group, each over 1/k of the
  stream, and the registry uses the value a majority attested
  (``majority_total``). The measurement remains an attestation (ASSUMED
  honest majority of the assigned probers), not a proof.
* **Units** at epoch close: ``min(pocc_unit_cap, C(S, B))`` with
  ``C(S, B) = min(S // S0, B // B0)``. The cap is the per-credential
  household cap. Qualified units: ``v32.pocc.qualified_from_history``.
* **Guardian lottery**: ``order`` sorts a region's candidates by a weighted
  draw without replacement (weight = qualified units, integer arithmetic,
  seed = qualification snapshot root). The v0.26 cohort cap then takes the
  first admissible candidate in that order.
* **Genesis cohort** (ROT-001e): with ``pocc_genesis_cohort = 1`` genesis
  credentials form their own cohort, so applicants admitted in the first
  cohort window are not blocked by founders in transitional mandates.

What this does not do: tell one owner of many credentials from many owners
(Douceur bound). It bounds what a fixed amount of continuously provided
space and upload can claim, and makes every claimed unit cost real resources.
"""
from __future__ import annotations

from ..core import pq
from ..core.params import STRICT_POCC_PROFILES, UNIT_POCC_PROFILE
from ..v32.pocc_accounting import supported_bps
from ..core.codec import H, hexstr, integer, require
from ..research import space_tickets as T
from ..v32 import pocc as LAB

VERSION = "OMUNTA/v0.32-pocc"
D_TICKET = VERSION + "/ticket"
D_BEACON = VERSION + "/beacon"
D_PROBER = VERSION + "/prober"
D_PROBE = VERSION + "/probe"
D_DRAW = VERSION + "/draw"
D_COMMIT = VERSION + "/commit"
D_SECRET = VERSION + "/secret"
D_RAND = VERSION + "/rand"
KINDS = ("pocc_ticket", "pocc_epoch", "pocc_commit", "pocc_reveal")
KEY_BITS = 128                 # precision of the per-candidate lottery key
MAX_PLOTS = 64                 # plots per ticket (64 k32 plots, about 6 TiB)
MAX_SPACE_ENTRIES = 256        # plot entries per pocc_epoch step
MAX_PROBES = 64                # probe attestations per pocc_epoch step
MAX_GROUP = 32
GENESIS_COHORT = -1


def initial() -> dict:
    return {"epoch": 0, "beacon": None, "opened": None, "tickets": {}, "plot_owner": {}, "history": {},
            "cur": _cur(), "rand": {"value": None, "status": None, "used": [], "commits": {}, "reveals": {}, "barred": {}},
            "counters": {"epochs": 0, "plots_ok": 0, "plots_failed": 0, "probes": 0, "tickets": 0,
                         "commits": 0, "reveals": 0, "degraded": 0, "withheld": 0}}


def _cur() -> dict:
    return {"space": {}, "plots": [], "bw": {}, "groups": []}


def lab_params(p) -> LAB.PoCCParams:
    """The genesis-pinned fields as the lab parameter object (same arithmetic)."""
    return LAB.PoCCParams(s0_bytes=p.pocc_s0_bytes, b0_bps=p.pocc_b0_bps,
                          availability_permille=p.pocc_availability_permille,
                          probation_epochs=p.pocc_probation_epochs, validity_epochs=p.pocc_validity_epochs,
                          min_k=p.pocc_min_k, challenges=p.pocc_challenges, min_proofs_per_plot=p.pocc_min_proofs,
                          probe_seconds=p.pocc_probe_seconds, probe_lead_seconds=p.pocc_probe_lead_seconds,
                          probe_tolerance_permille=p.pocc_probe_tolerance_permille)


def ticket_message(chain: str, cid: str, head: str, ticket: str, plots: list, group: str) -> list:
    return [D_TICKET, chain, cid, head, ticket, plots, group]


def commit_message(chain: str, epoch: int, seat: str, commit: str) -> list:
    return [D_COMMIT, chain, epoch, seat, commit]


def commitment(chain: str, epoch: int, seat: str, secret: str) -> str:
    """Hash commitment of a guardian seat to its beacon secret for ``epoch``."""
    return H([D_SECRET, chain, epoch, seat, secret])


def rand_value(chain: str, epoch: int, reveals: dict, previous, min_reveals: int) -> tuple:
    """Commit-reveal value R_epoch (POCC-002d). Returns (value, status).

    R = H(domain, chain, epoch, secrets sorted by seat) if at least
    ``min_reveals`` committed seats revealed, else the visible fallback
    H(domain, chain, "fallback", R_previous, epoch). No block content (parent
    head, step, proposer) enters either branch, so no proposer can steer R."""
    if len(reveals) >= min_reveals:
        return H([D_RAND, chain, epoch, [reveals[s] for s in sorted(reveals)]]), "ok"
    return H([D_RAND, chain, "fallback", previous or "", epoch]), "degraded"


def probe_message(chain: str, epoch: int, beacon: str, group: str, total_bps: int, members: list) -> list:
    return [D_PROBE, chain, epoch, beacon, group, total_bps, members]


def prober_seats(chain: str, beacon: str, group: str, eligible, k: int) -> list:
    """The ``k`` distinct guardian seats that measure ``group`` in this epoch
    (beacon-assigned; all eligible seats if there are fewer). POCC-002a."""
    seats = sorted(eligible)
    require(seats, "no eligible prober")
    k = min(k, len(seats))
    out, j = [], 0
    while len(out) < k:
        s = seats[int(H([D_PROBER, chain, beacon, group, j]), 16) % len(seats)]
        if s not in out:
            out.append(s)
        j += 1
    return out


def majority_total(totals: list, k: int) -> int:
    """Value that at least a majority m = k // 2 + 1 of the assigned probers
    attested (as a lower bound): the m-th largest report. With all k reports it
    is the median. Fewer than m dishonest probers can neither raise it above
    every honest report nor push it below the lowest honest one."""
    m = k // 2 + 1
    require(len(totals) >= m, "probe needs reports from a majority of the assigned probers")
    return sorted(totals)[len(totals) - m]


def _key(chain: str, seed: str, election: int, region: str, cid: str) -> int:
    """Uniform integer U in [1, 2^KEY_BITS] for one candidate, independent of all others."""
    return (int(H([D_DRAW, chain, seed, election, region, cid]), 16) >> (256 - KEY_BITS)) + 1


def _before(a: tuple, b: tuple) -> bool:
    """Efraimidis-Spirakis order, exact in integers: u_a^(1/w_a) > u_b^(1/w_b)
    with u = U / M, M = 2^KEY_BITS + 1, i.e. U_a^w_b * M^w_a > U_b^w_a * M^w_b.
    Ties (probability ~2^-128) fall back to the credential id."""
    (ca, wa, ua), (cb, wb, ub) = a, b
    m = (1 << KEY_BITS) + 1
    left, right = ua ** wb * m ** wa, ub ** wa * m ** wb
    return left > right or (left == right and ca < cb)


def order(chain: str, seed: str, election: int, region: str, weights: dict, limit: int | None = None) -> list:
    """Weighted draw without replacement (Efraimidis-Spirakis), integers only.

    ``weights``: {credential: positive int}. Every credential gets its own key
    from H(chain, seed, election, region, credential), so adding or removing
    one credential never changes the relative order of the others (POCC-002d:
    an operator cannot re-roll the draw by choosing which of its credentials
    stand). The probability of being drawn next is exactly w / W of the
    remaining weight, up to the 2^-128 key precision. Weight 0 is left out.
    ``limit`` truncates (analysis only)."""
    import functools
    items = [(c, w, _key(chain, seed, election, region, c)) for c, w in sorted(weights.items()) if w > 0]
    items.sort(key=functools.cmp_to_key(lambda a, b: -1 if _before(a, b) else (1 if _before(b, a) else 0)))
    out = [c for c, _, _ in items]
    return out if limit is None else out[:limit]


def _verify_plot(beacon: str, epoch: int, ticket: str, index: int, k: int, proofs, p) -> int:
    """Number of distinct valid chiapos proofs for one registered plot."""
    from chiapos import Verifier
    require(type(proofs) is list and len(proofs) <= 4 * p.pocc_challenges, "proof list")
    challenges = T.epoch_challenges(beacon, ticket, index, epoch, p.pocc_challenges)
    pid = T.plot_id(ticket, index)
    v, seen = Verifier(), set()
    for item in proofs:
        require(type(item) is list and len(item) == 2 and integer(item[0], 0, p.pocc_challenges - 1)
                and hexstr(item[1], 8 * k), "proof entry")
        key = (item[0], item[1])
        if key in seen:
            continue
        quality = v.validate_proof(pid, k, challenges[item[0]], bytes.fromhex(item[1]))
        if quality is not None and len(bytes(quality)) > 0:
            seen.add(key)
    return len(seen)


class PoCC:
    """PoCC book inside ``s["ocgp"]["pocc"]`` (wired by ``ocgp.state.Cooperative``)."""

    def __init__(self, coop):
        self.coop = coop
        self.reg = coop.reg
        self.p = coop.p
        self.chain = coop.chain
        self.lab = lab_params(self.p)
        self.genesis_creds = frozenset(pq.key_id(d["guardian_key"]) for d in self.reg.genesis["operators"])
        try:
            import chiapos  # noqa: F401
        except ImportError as exc:  # pragma: no cover - depends on the installation
            raise ValueError("profile v32-pocc needs chiapos (pip install '.[v31-lab]')") from exc

    # ------------------------------------------------------------ queries
    def units_now(self, s: dict, cid: str) -> int:
        """Qualified PoCC units of a credential (0 without ticket)."""
        b = s["ocgp"]["pocc"]
        if cid not in b["tickets"]:
            return 0
        return LAB.qualified_from_history(b["history"].get(cid, []), self.p.pocc_probation_epochs,
                                          self.p.pocc_availability_permille, self.p.pocc_validity_epochs)

    def cohort_of(self, cid: str, admitted: int, cohort_rounds: int) -> int:
        if self.p.pocc_genesis_cohort and cid in self.genesis_creds:
            return GENESIS_COHORT
        return admitted // cohort_rounds

    def group_members(self, b: dict, group: str) -> list:
        e = b["epoch"]
        return sorted(c for c, t in b["tickets"].items() if t["group"] == group and t["since"] <= e)

    # ------------------------------------------------------------- rounds
    def on_round(self, s: dict, parent: str) -> list:
        b = s["ocgp"]["pocc"]
        r = s["rounds"]
        if r % self.p.pocc_epoch_rounds:
            return []
        events = []
        if b["beacon"] is not None:
            self.close(s)
            events.append("pocc-close")
        b["epoch"] += 1
        e, rd = b["epoch"], b["rand"]
        rd["value"], rd["status"] = rand_value(self.chain, e, rd["reveals"].get(str(e), {}), rd["value"],
                                               self.p.pocc_beacon_min_reveals)
        rd["used"] = sorted(rd["reveals"].get(str(e), {}))
        # a committed seat that did not reveal could have chosen between two
        # values: it is visible and may not commit again for a probation period
        for seat in sorted(set(rd["commits"].get(str(e), {})) - set(rd["used"])):
            rd["barred"][seat] = e + self.p.pocc_probation_epochs
            b["counters"]["withheld"] += 1
        for seat in [x for x, until in rd["barred"].items() if until < e]:
            del rd["barred"][seat]
        if rd["status"] != "ok":
            b["counters"]["degraded"] += 1
        for d in (rd["commits"], rd["reveals"]):
            for k in [k for k in d if int(k) <= e]:
                del d[k]
        # challenges must stay unknown until the epoch opens, so the parent head
        # is mixed in; lottery and prober assignment use R alone (POCC-002d)
        b["beacon"] = H([D_BEACON, self.chain, rd["value"], parent, e])
        b["opened"] = r
        b["cur"] = _cur()
        events.append("pocc-open")
        return events

    def close(self, s: dict) -> None:
        b = s["ocgp"]["pocc"]
        cur = b["cur"]
        keep = self.p.pocc_probation_epochs + self.p.pocc_validity_epochs
        for cid, t in sorted(b["tickets"].items()):
            if t["since"] > b["epoch"]:
                continue
            u = min(self.p.pocc_unit_cap, LAB.capacity(cur["space"].get(cid, 0), cur["bw"].get(cid, 0), self.lab))
            h = b["history"].setdefault(cid, [])
            h.append(u)
            del h[:-keep]
        b["counters"]["epochs"] += 1

    # ------------------------------------------------------------ changes
    def ticket(self, s: dict, ch: dict) -> dict:
        from .state import ACTIVE, MEMBER
        require(type(ch) is dict and set(ch) == {"kind", "cred", "ticket", "plots", "group", "sigs"}, "pocc_ticket fields")
        o, b = s["ocgp"], s["ocgp"]["pocc"]
        cid, pub, plots, group = ch["cred"], ch["ticket"], ch["plots"], ch["group"]
        require(cid in o["members"] and s["ops"][cid]["status"] in (MEMBER, ACTIVE), "ticket needs an admitted credential")
        require(pq.valid_public(pub), "ticket key")
        require(pub not in s["lineage"] and all(t["pub"] != pub for c, t in b["tickets"].items() if c != cid),
                "ticket key is used by another credential or as a guardian key")
        require(type(group) is str and 1 <= len(group) <= MAX_GROUP, "uplink group")
        require(type(plots) is list and 1 <= len(plots) <= MAX_PLOTS, "plot list")
        if self.p.profile == UNIT_POCC_PROFILE:
            require(len(plots) == 1, "one plot per unit ticket")
            plan = o["plan"]
            require(s["ops"][cid]["status"] == MEMBER and not self.coop.cooling(o["members"][cid], o["election"]),
                    "seated or cooling unit")
            require(not plan or all(c != cid for _, _, c in plan["changes"]), "unit awaiting handover")
        idx = []
        for item in plots:
            require(type(item) is list and len(item) == 2 and integer(item[0], 0, 1 << 20)
                    and integer(item[1], self.p.pocc_min_k, 50), "plot entry (index, k >= min_k)")
            idx.append(item[0])
        require(idx == sorted(set(idx)), "plots sorted by index, unique")
        ids = [T.plot_id(pub, i).hex() for i in idx]
        for pid in ids:
            require(b["plot_owner"].get(pid, cid) == cid, "plot already bound to another credential")
        guardian = s["ops"][cid]["keys"][-1][0]
        msg = ticket_message(self.chain, cid, s["head"], pub, plots, group)
        require(type(ch["sigs"]) is dict and set(ch["sigs"]) == {"guardian", "ticket"}, "ticket signatures")
        require(pq.verify(guardian, msg, ch["sigs"]["guardian"]), "guardian signature on ticket")
        require(pq.verify(pub, msg, ch["sigs"]["ticket"]), "ticket key signature")
        old = b["tickets"].get(cid)
        if old is not None:
            for i, _ in old["plots"]:
                b["plot_owner"].pop(T.plot_id(old["pub"], i).hex(), None)
        for pid in ids:
            b["plot_owner"][pid] = cid
        # counts from epoch + 2: the group (and so its probers, drawn from R) is
        # fixed before any secret for R_{epoch+2} is revealed (POCC-002d)
        b["tickets"][cid] = {"pub": pub, "plots": [list(x) for x in plots], "group": group, "since": b["epoch"] + 2,
                             "registered": s["rounds"]}
        b["history"][cid] = []                       # probation restarts on every (re-)registration
        b["counters"]["tickets"] += 1
        return {"kind": "pocc_ticket", "new_keys": False, "config": False, "op": cid, "since": b["epoch"] + 2}

    def epoch(self, s: dict, ch: dict) -> dict:
        require(type(ch) is dict and set(ch) == {"kind", "epoch", "space", "probes"}, "pocc_epoch fields")
        b = s["ocgp"]["pocc"]
        require(b["beacon"] is not None and ch["epoch"] == b["epoch"], "evidence for the open PoCC epoch only")
        space, probes = ch["space"], ch["probes"]
        require(type(space) is list and len(space) <= MAX_SPACE_ENTRIES, "space entries")
        require(type(probes) is list and len(probes) <= MAX_PROBES, "probe entries")
        require(space or probes, "empty PoCC evidence")
        cur, e, beacon = b["cur"], b["epoch"], b["beacon"]
        if space:
            require(s["rounds"] <= b["opened"] + self.p.pocc_response_rounds,
                    "space proofs after the response deadline")
        ok = failed = 0
        for ent in space:
            require(type(ent) is dict and set(ent) == {"cred", "index", "proofs"}, "space entry")
            t = b["tickets"].get(ent["cred"])
            require(t is not None and t["since"] <= e, "space entry for a credential without a counting ticket")
            k = dict((i, kk) for i, kk in t["plots"]).get(ent["index"])
            require(k is not None, "plot index not registered")
            pid = T.plot_id(t["pub"], ent["index"]).hex()
            require(pid not in cur["plots"], "plot proven twice in one epoch")
            cur["plots"].append(pid)                   # one attempt per plot and epoch, pass or fail
            if _verify_plot(beacon, e, t["pub"], ent["index"], k, ent["proofs"], self.p) >= self.p.pocc_min_proofs:
                cur["space"][ent["cred"]] = cur["space"].get(ent["cred"], 0) + LAB.plot_bytes(k)
                ok += 1
            else:
                failed += 1
        cfg = self.reg._config(s, s["version"])
        for ent in probes:
            require(type(ent) is dict and set(ent) == {"group", "members", "reports"}, "probe entry")
            g, mem, reports = ent["group"], ent["members"], ent["reports"]
            require(type(g) is str and g not in cur["groups"], "one probe per uplink group and epoch")
            require(type(mem) is list and type(reports) is list, "probe values")
            require([m[0] for m in mem if type(m) is list and len(m) == 2] == self.group_members(b, g)
                    and len(mem) > 0, "probe must list every counting member of the group, sorted")
            require(all(integer(m[1]) for m in mem), "member bandwidth")
            assigned = prober_seats(self.chain, b["rand"]["value"], g, cfg.eligible, self.p.pocc_probers)
            seen, totals = set(), []
            for rep in reports:
                require(type(rep) is list and len(rep) == 3 and integer(rep[1]), "probe report [seat, total, sig]")
                seat, t_bps, sig = rep
                require(seat in assigned, "probe by an assigned seat only")
                require(seat not in seen, "one report per prober")
                require(pq.verify(cfg.key_of[seat], probe_message(self.chain, e, beacon, g, t_bps, mem), sig),
                        "prober signature")
                seen.add(seat)
                totals.append(t_bps)
            claimed = sum(m[1] for m in mem)
            if self.p.profile in STRICT_POCC_PROFILES:
                require(len(totals) > len(assigned) // 2, "probe needs a majority")
                total = supported_bps(totals, len(assigned))
            else:
                total = LAB.tolerated_total(majority_total(totals, len(assigned)), self.lab)
            for cid, bps in mem:
                require(cid not in cur["bw"], "credential probed twice in one epoch")
                cur["bw"][cid] = bps if claimed <= total else bps * total // claimed
            cur["groups"].append(g)
            b["counters"]["probes"] += 1
        b["counters"]["plots_ok"] += ok
        b["counters"]["plots_failed"] += failed
        return {"kind": "pocc_epoch", "new_keys": False, "config": False, "plots_ok": ok, "plots_failed": failed,
                "probes": len(probes)}

    def commit(self, s: dict, ch: dict) -> dict:
        """A guardian seat commits to its secret for epoch + 2 (POCC-002d)."""
        require(type(ch) is dict and set(ch) == {"kind", "epoch", "seat", "commit", "sig"}, "pocc_commit fields")
        b, cfg = s["ocgp"]["pocc"], self.reg._config(s, s["version"])
        e, seat, c = ch["epoch"], ch["seat"], ch["commit"]
        require(integer(e) and e == b["epoch"] + 2, "commit for epoch + 2 only")
        require(seat in cfg.eligible, "commit by an eligible guardian seat only")
        require(b["rand"]["barred"].get(seat, -1) < b["epoch"], "seat withheld a reveal and is barred from committing")
        require(hexstr(c, 32), "commitment")
        slot = b["rand"]["commits"].setdefault(str(e), {})
        require(seat not in slot, "one commitment per seat and epoch")
        require(pq.verify(cfg.key_of[seat], commit_message(self.chain, e, seat, c), ch["sig"]), "seat signature on commit")
        slot[seat] = c
        b["counters"]["commits"] += 1
        return {"kind": "pocc_commit", "new_keys": False, "config": False, "epoch": e, "seat": seat}

    def reveal(self, s: dict, ch: dict) -> dict:
        """Opens a commitment for epoch + 1 in the first half of the epoch.
        Self-verifying, so any proposer can include it; no signature needed."""
        require(type(ch) is dict and set(ch) == {"kind", "epoch", "seat", "secret"}, "pocc_reveal fields")
        b = s["ocgp"]["pocc"]
        e, seat, secret = ch["epoch"], ch["seat"], ch["secret"]
        require(integer(e) and e == b["epoch"] + 1 and b["opened"] is not None, "reveal for epoch + 1 only")
        require(s["rounds"] - b["opened"] < max(1, self.p.pocc_epoch_rounds // 2), "reveal window closed")
        c = b["rand"]["commits"].get(str(e), {}).get(seat)
        require(c is not None, "reveal needs a commitment")
        slot = b["rand"]["reveals"].setdefault(str(e), {})
        require(seat not in slot, "one reveal per seat and epoch")
        require(hexstr(secret, 32) and commitment(self.chain, e, seat, secret) == c, "reveal matches commitment")
        slot[seat] = secret
        b["counters"]["reveals"] += 1
        return {"kind": "pocc_reveal", "new_keys": False, "config": False, "epoch": e, "seat": seat}

    def lottery_seed(self, s: dict) -> str:
        b = s["ocgp"]["pocc"]
        return b["rand"]["value"] or H([D_RAND, self.chain, "genesis"])

    # ------------------------------------------------------------ checks
    def check(self, s: dict) -> None:
        b = s["ocgp"]["pocc"]
        owned = {}
        for cid, t in b["tickets"].items():
            require(cid in s["ocgp"]["members"], "ticket of an unknown credential")
            for i, _ in t["plots"]:
                owned[T.plot_id(t["pub"], i).hex()] = cid
        require(owned == b["plot_owner"], "plot ownership matches the tickets")
        keep = self.p.pocc_probation_epochs + self.p.pocc_validity_epochs
        require(all(len(h) <= keep for h in b["history"].values()), "bounded PoCC history")
        rd = b["rand"]
        require(all(b["epoch"] < int(k) <= b["epoch"] + 2 for d in (rd["commits"], rd["reveals"]) for k in d),
                "commit-reveal state only for the next two epochs")
        require(all(set(v) <= set(rd["commits"].get(k, {})) for k, v in rd["reveals"].items()),
                "every reveal has a commitment")

    def summary(self, s: dict) -> dict:
        b = s["ocgp"]["pocc"]
        return {"epoch": b["epoch"], "beacon": b["beacon"], "rand": b["rand"]["value"],
                "rand_status": b["rand"]["status"], "tickets": len(b["tickets"]),
                "qualified_units": sum(self.units_now(s, c) for c in b["tickets"]), "counters": b["counters"]}
