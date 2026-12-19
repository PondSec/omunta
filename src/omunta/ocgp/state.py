"""OCGP registry state machine (profile ``v23-cooperative``).

Lives inside the serialized registry state ``s["ocgp"]`` and is changed only
by certified registry steps. Roles:

* full node   - not represented here at all (open P2P, no rights);
* applicant   - an on-chain application with expiry (``apps``);
* member      - admitted credential (``op`` id of its first guardian key),
                stable across key rotation, waits in the rotation queue;
* guardian    - member holding exactly one seat (registry status ``active``);
* paused / withdrawn / revoked / banned - explicit non-voting states.

Equal weight: every admitted credential is one queue entry and every seat is
one vote. Coins, reserves, keys, uptime and founder status give no weight.

Elections happen every ``election_interval`` (20) certified emission rounds.
The qualification snapshot for election ``e`` is taken when the round counter
reaches ``S_e = 20 e - d``; the plan for ``e`` is derived only from that
snapshot and the seat state at ``E_e = 20 e``. A plan becomes effective via
three certified steps: ``freeze`` and ``seal`` (old configuration) and
``handover`` (READY of the new configuration). See docs/v23/OCGP_PROTOCOL.md.
"""
from __future__ import annotations

from ..core import coins, pq
from ..research.space_tickets import plot_id
from ..core.params import STRICT_POCC_PROFILE, UNIT_POCC_PROFILE
from ..core.certs import check_qc
from ..core.params import AQ7_LIVE_PROFILE
from ..core.codec import H, fields, hexstr, integer, require
from . import messages as OM
from . import launch_age
from . import pocc as PO
from . import selection as SEL

MEMBER, PAUSED, WITHDRAWN, REVOKED = "member", "paused", "withdrawn", "revoked"
ACTIVE, RETIRED, EVICTED, BANNED = "active", "retired", "evicted", "banned"
QUEUE_STATES = (MEMBER,)
MAX_APPS = 64
MAX_DECISIONS = 64
MAX_REPORT_CLAIMS = 4096
MAX_CARRY = 4096
PHASE_RANK = {"prepare": 0, "precommit": 1, "commit": 2}
KINDS = ("apply", "admit", "decline", "member", "revoke", "freeze", "seal", "handover", "pocc_ticket", "pocc_epoch",
         "pocc_commit", "pocc_reveal")


def initial(reg) -> dict:
    """Genesis guardians are ordinary credentials: admitted at round 0, in
    mandate since round 0. No founder flag exists anywhere."""
    members, pool = {}, []
    for d in reg.genesis["operators"]:
        op = pq.key_id(d["guardian_key"])
        members[op] = _member(d["region"], 0, mandate=0)
        pool.append(op)
    extra = {}
    if reg.params.profile == AQ7_LIVE_PROFILE:
        from ..v32.live import initial as live_initial
        extra["live"] = live_initial()
    if reg.params.pocc:
        from .pocc import initial as pocc_initial
        extra["pocc"] = pocc_initial()
    return {**extra, "apps": {}, "members": members, "pool": pool, "admitted": {}, "election": 0,
            "snapshot": None, "plan": None, "freeze": None, "carry": {}, "decisions": [],
            "counters": {"admitted": 0, "declined": 0, "expired": 0, "revoked": 0, "handovers": 0,
                         "halted_elections": 0},
            "halt": None}


def _member(region: str, admitted: int, mandate=None, service_op=None) -> dict:
    m = {"region": region, "admitted": admitted, "queue_since": admitted, "mandate_since": mandate,
         "mandates": 0 if mandate is None else 1, "overdue": 0, "revoke_pending": False}
    if service_op is not None:
        m["service_op"] = service_op   # v0.24: certified service record of the applicant
    return m


def _decision(o: dict, entry: dict) -> None:
    o["decisions"].append(entry)
    del o["decisions"][:-MAX_DECISIONS]


class Cooperative:
    def __init__(self, reg):
        self.reg = reg
        self.p = reg.params
        self.chain = reg.chain
        self.geometry = reg.geometry
        self.pocc = None
        if self.p.pocc:
            from .pocc import PoCC
            self.pocc = PoCC(self)

    # ------------------------------------------------------------ timing
    def election_of_round(self, rounds: int):
        """Election index whose E_e equals ``rounds`` (or None)."""
        iv = self.p.election_interval
        return rounds // iv if rounds > 0 and rounds % iv == 0 else None

    def snapshot_election(self, rounds: int):
        """Election index whose cutoff S_e = 20e - d equals ``rounds``."""
        iv, d = self.p.election_interval, self.p.snapshot_lead
        return (rounds + d) // iv if (rounds + d) % iv == 0 and rounds + d >= iv else None

    def cutoff(self, e: int) -> int:
        return e * self.p.election_interval - self.p.snapshot_lead

    # ----------------------------------------------------------- queries
    def qualified(self, s: dict, cid: str) -> bool:
        m = s["ocgp"]["members"][cid]
        o = s["ops"][cid]
        base = (o["status"] == MEMBER and not m["revoke_pending"]
                and s["rounds"] - m["admitted"] >= launch_age.member_rounds(self.chain, self.p, s["rounds"]))
        if not self.p.open_service:
            return base and o["service"] >= self.p.qualification_min_tasks
        if self.pocc is not None and base and self.pocc.units_now(s, cid) < 1:
            return False                     # v32-pocc: sustained PoCC capacity is required
        return base and self.service_record_ok(s, m.get("service_op"))

    def service_record(self, s: dict, svc) -> dict:
        """Certified custody counters of a linked service account (v0.24)."""
        if svc is None or svc not in s["ops"] or "assigned" not in s["ops"][svc]:
            return {"assigned": 0, "delivered": 0, "linked": False}
        a = s["ops"][svc]
        return {"assigned": a["assigned"], "delivered": a["service"], "linked": True}

    def service_record_ok(self, s: dict, svc) -> bool:
        """Qualification from certified useful work only: at least
        ``qualification_min_tasks`` delivered custody tasks and a delivery rate
        of at least ``qualification_percent`` of all assigned tasks. Coins,
        reserve size, key count and uptime claims play no role."""
        r = self.service_record(s, svc)
        if self.p.qualification_min_tasks == 0 and not r["linked"]:
            return True
        return (r["linked"] and r["delivered"] >= self.p.qualification_min_tasks
                and r["delivered"] * 100 >= r["assigned"] * self.p.qualification_percent)

    def region_seats(self, region: str) -> tuple:
        return dict(self.geometry.regions)[region]

    # ------------------------------------------------------------ rounds
    def on_round(self, s: dict, parent: str) -> dict:
        """Called by the registry after ``s["rounds"]`` was incremented."""
        o = s["ocgp"]
        r = s["rounds"]
        events = []
        if self.pocc is not None:
            events.extend(self.pocc.on_round(s, parent))
        for h, a in sorted(o["apps"].items()):
            if a["expires"] < r:
                del o["apps"][h]
                o["counters"]["expired"] += 1
                _decision(o, {"app": h, "cred": a["cred"], "outcome": "expired", "round": r,
                              "reason": "no quorum decision before expiry"})
                events.append("expired")
        e = self.snapshot_election(r)
        if e is not None:
            pool = [[cid, o["members"][cid]["region"], o["members"][cid]["queue_since"],
                     o["members"][cid]["mandate_since"]]
                    for cid in o["pool"] if cid in o["members"] and self.qualified_or_active(s, cid)]
            if self.pocc is not None:
                # v32-pocc: the lottery weight (qualified units) is fixed at the cutoff
                for row in pool:
                    row.append(self.pocc.units_now(s, row[0]))
                    if self.p.profile == UNIT_POCC_PROFILE:
                        ticket = o["pocc"]["tickets"].get(row[0])
                        row.append(H(ticket) if ticket else None)
            o["snapshot"] = {"election": e, "cutoff": r, "parent": parent, "step": s["step"],
                             "version": s["version"], "pool": pool,
                             "root": OM.snapshot_root(self.chain, e, r, parent, pool)}
            events.append("snapshot")
        e = self.election_of_round(r)
        if e is not None:
            o["election"] = e
            o["admitted"] = {}
            if o["plan"] is not None and o["freeze"] is None:
                # previous plan never got frozen: visible halt, then replanned
                o["counters"]["halted_elections"] += 1
                o["halt"] = {"election": o["plan"]["election"], "reason": "plan not executed before next election"}
            if o["freeze"] is None:
                plan = None
                if self.p.profile == AQ7_LIVE_PROFILE:
                    from ..v32.live import resize
                    plan = resize(self, s, e)
                o["plan"] = plan or self.plan(s, e)
            events.append("election")
        return {"events": events}

    def qualified_or_active(self, s, cid) -> bool:
        st = s["ops"][cid]["status"]
        return st == ACTIVE or (st == MEMBER and self.qualified(s, cid))

    # -------------------------------------------------------------- plan
    def _unit_draw(self, s, snapshot, election):
        """One global draw. Only the same qualified ticket can survive cutoff."""
        o = s["ocgp"]
        by_unit = {}
        for cid, _, _, _, units, binding in snapshot["pool"]:
            ticket = o["pocc"]["tickets"].get(cid)
            if (units != 1 or not ticket or H(ticket) != binding or not self.qualified(s, cid)
                    or self.cooling(o["members"][cid], election)):
                continue
            unit = plot_id(ticket["pub"], ticket["plots"][0][0]).hex()
            require(unit not in by_unit, "duplicate election unit")
            by_unit[unit] = cid
        ranking = PO.order(self.chain, self.pocc.lottery_seed(s), election, "global-units",
                           dict.fromkeys(by_unit, 1))
        return [by_unit[unit] for unit in ranking]

    def plan(self, s: dict, e: int):
        """Deterministic plan for election e from the snapshot taken at S_e.

        Per region: fill vacant seats first, then replace revoked-pending
        guardians, then the ``rotation_k`` longest-serving guardians, each by
        the longest-waiting qualified member of the snapshot pool. Ties are
        broken by admission order (pool index), never by key value.
        """
        o = s["ocgp"]
        snap = o["snapshot"]
        if snap is None or snap["election"] != e:
            o["halt"] = {"election": e, "reason": "no snapshot for this election"}
            return None
        pos = {cid: i for i, cid in enumerate(o["pool"])}
        in_snapshot = {row[0] for row in snap["pool"]}
        changes, overdue = [], []
        term = {}
        global_units = self.p.profile == UNIT_POCC_PROFILE
        unit_slots = []
        capped = self.p.cohort_cap
        if capped:
            # v0.26: one global cohort count over every active seat of the
            # current configuration, updated region by region (selection.py)
            cohort_of = self.cohort_of_fn(s)
            counts = SEL.cohort_counts(
                (st["occupant"] for st in s["seats"].values()
                 if st["occupant"] is not None and s["ops"][st["occupant"]]["status"] == ACTIVE), cohort_of)
            blocked = 0
        for region, seats in self.geometry.regions:
            k = min(self.p.rotation_k, len(seats))
            term[region] = max(1, len(seats) // k)
            occupants = [(seat, s["seats"][seat]["occupant"]) for seat in seats]
            vacant = [seat for seat, op in occupants if op is None]
            active = [(seat, op) for seat, op in occupants
                      if op is not None and s["ops"][op]["status"] == ACTIVE]
            forced = [(seat, op) for seat, op in active if o["members"][op]["revoke_pending"]]
            due = sorted((x for x in active if x not in forced),
                         key=lambda x: (o["members"][x[1]]["mandate_since"], pos.get(x[1], 1 << 30)))
            if global_units:
                # A single transition per region, including vacancies and revocations.
                # Prioritize vacancies, then pending removals, then longest service.
                if vacant:
                    unit_slots.append((0, 0, vacant[0], None))
                elif forced or due:
                    seat, op = (forced or due)[0]
                    unit_slots.append((1 if forced else 2, o["members"][op]["mandate_since"], seat, op))
                continue
            candidates = sorted((cid for cid in in_snapshot
                                 if o["members"].get(cid, {}).get("region") == region
                                 and s["ops"][cid]["status"] == MEMBER and self.qualified(s, cid)
                                 and not self.cooling(o["members"][cid], e)),
                                key=lambda c: (o["members"][c]["queue_since"], pos[c]))
            if self.pocc is not None:
                # v32-pocc guardian lottery: weighted by the snapshot units, seeded
                # by the commit-reveal value of the open epoch (POCC-002d: no
                # proposer can steer it); the cohort cap below picks in this order
                weight = {row[0]: row[4] for row in snap["pool"]}
                if self.p.profile == STRICT_POCC_PROFILE:
                    # No gain after cutoff, no reuse of capacity lost before the election.
                    weight = {c: min(weight[c], self.pocc.units_now(s, c)) for c in candidates}
                candidates = PO.order(self.chain, self.pocc.lottery_seed(s), e, region,
                                      {c: weight.get(c, 0) for c in candidates})
            slots = [(seat, None) for seat in vacant] + forced + due[:k]
            if capped:
                picked, unfilled = SEL.select(slots, candidates, cohort_of, counts, self.p.cohort_seat_cap)
                changes.extend(picked)
                blocked += len(unfilled) if len(candidates) > len(picked) else 0
                for seat, op in unfilled:
                    if op is not None:
                        overdue.append([seat, op])
                continue
            for (seat, out), incoming in zip(slots, candidates):
                changes.append([seat, out, incoming])
            for seat, op in slots[len(candidates):]:
                if op is not None:
                    overdue.append([seat, op])
        if global_units:
            winners = self._unit_draw(s, snap, e)
            for i, (_, _, seat, op) in enumerate(sorted(unit_slots)):
                if i < len(winners):
                    changes.append([seat, op, winners[i]])
                elif op is not None:
                    overdue.append([seat, op])
        vacate = self.expired_mandates(s, changes, overdue) if self.p.open_service else []
        if vacate:
            gone = {seat for seat, _ in vacate}
            overdue = [x for x in overdue if x[0] not in gone]
        if not changes and not overdue and not vacate:
            return None
        plan = {"election": e, "snapshot": snap["root"], "version": s["version"], "changes": changes,
                "overdue": overdue, "terms": [[r, term[r]] for r, _ in self.geometry.regions]}
        if self.p.open_service:
            plan["vacate"] = vacate
        if capped:
            plan["cohort_blocked"] = blocked
        if not changes and not vacate:
            o["halt"] = {"election": e,
                         "reason": "cohort cap: no admissible successor" if capped and blocked
                         else "no qualified successor", "overdue": overdue}
            for _, op in overdue:
                o["members"][op]["overdue"] += 1
            return None
        plan["hash"] = OM.plan_hash(self.chain, {k: v for k, v in plan.items() if k != "hash"})
        return plan

    # ------------------------------------------------- cohort cap (v0.26)
    def cohort_of_fn(self, s: dict):
        """Admission cohort of a credential: certified first admission round
        // ``cohort_rounds``. Bound to the credential id, not to any key."""
        members, w = s["ocgp"]["members"], self.p.cohort_rounds
        if launch_age.active(self.chain, self.p, s["rounds"]):
            return lambda cid: launch_age.cohort(members[cid]["admitted"])
        if self.pocc is not None:
            # v32-pocc, ROT-001e: genesis credentials form their own cohort
            return lambda cid: self.pocc.cohort_of(cid, members[cid]["admitted"], w)
        return lambda cid: SEL.cohort(members[cid]["admitted"], w)

    # --------------------------------------------------- binding terms (v0.24)
    def cooling(self, m: dict, e: int) -> bool:
        """v0.24: a mandate that just ended (term or vacancy) cannot be renewed
        in the next election. Without it a vacated guardian would refill its own
        vacancy at once, which is an unbounded self-extension in disguise."""
        return self.p.open_service and m.get("cooldown_until", -1) >= e

    def live_margin(self, seats: set) -> int:
        """-1 if ``seats`` cannot satisfy the unchanged dual-floor quorum, 0 if
        it can but one further arbitrary seat loss would break it, 1 if it
        tolerates any single further loss (quorum predicates are monotone)."""
        geo = self.geometry
        if not geo.satisfied(set(seats)):
            return -1
        return 1 if all(geo.satisfied(set(seats) - {x}) for x in seats) else 0

    def expired_mandates(self, s: dict, changes: list, overdue: list) -> list:
        """Mandates past their binding term plus ``max_overdue_elections``
        without a qualified successor are vacated, but only while the
        remaining active seats keep a liveness margin of at least one seat.

        Safety never depends on this rule: thresholds stay fixed over all n
        seats, so a vacated seat counts like a crashed one. When vacating would
        leave no margin, the guardian stays in a visible transitional mandate.
        Liveness then rests on the remaining seats; see GUARDIAN_ROTATION.md."""
        o = s["ocgp"]
        active = {seat for seat, st in s["seats"].items()
                  if st["occupant"] is not None and s["ops"][st["occupant"]]["status"] == ACTIVE}
        out = []
        ranked = sorted(overdue, key=lambda x: (-o["members"][x[1]]["overdue"],
                                                o["members"][x[1]]["mandate_since"] or 0, x[0]))
        for seat, op in ranked:
            if o["members"][op]["overdue"] < self.p.max_overdue_elections:
                continue
            remaining = active - {seat} - {v for v, _ in out}
            if self.live_margin(remaining) >= 1:
                out.append([seat, op])
        return sorted(out)

    # ----------------------------------------------------------- changes
    def change(self, s: dict, ch: dict, step: int) -> dict:
        kind = ch["kind"]
        require(kind in KINDS, "OCGP change kind")
        if kind in PO.KINDS:
            require(self.pocc is not None, "PoCC changes require the v32-pocc profile")
            return getattr(self.pocc, kind[len("pocc_"):])(s, ch)
        return getattr(self, "_" + kind)(s, ch, step)

    def _apply(self, s, ch, step):
        require(fields(ch, "kind application sigs"), "application fields")
        o = s["ocgp"]
        a = ch["application"]
        require(fields(a, "credential region keys endpoint label registry_head epoch expires service disclosure"),
                "application body")
        require(len(o["apps"]) < MAX_APPS, "application queue full (resource bound)")
        keys = a["keys"]
        require(fields(keys, "guardian payout p2p") and all(pq.valid_public(keys[k]) for k in keys), "keys")
        require(len({keys["guardian"], keys["payout"], keys["p2p"]}) == 3, "keys must differ")
        require(a["region"] in dict(self.geometry.regions), "unknown region")
        require(a["registry_head"] == s["head"] and a["epoch"] == o["election"], "application bound to head/epoch")
        require(integer(a["expires"], s["rounds"] + 1, s["rounds"] + self.p.application_ttl), "application expiry")
        require(a["service"] is None or hexstr(a["service"], 32), "service reference")
        require(a["disclosure"] is None or hexstr(a["disclosure"], 32), "disclosure digest")
        require(a["endpoint"] is None or (type(a["endpoint"]) is dict), "endpoint")
        require(type(a["label"]) is str and len(a["label"]) <= 64, "label")
        cred = a["credential"]
        if cred is None:
            for k in keys.values():
                require(k not in s["lineage"], "key was used before (no fresh identity from old keys)")
            cid = pq.key_id(keys["guardian"])
            require(cid not in s["ops"], "credential exists")
        else:
            require(cred in o["members"] and s["ops"][cred]["status"] in (WITHDRAWN, REVOKED), "re-application")
            require(keys["guardian"] == s["ops"][cred]["keys"][-1][0], "re-application uses the current key")
            cid = cred
        require(not any(x["cred"] == cid for x in o["apps"].values()), "one open application per credential")
        h = OM.application_hash(self.chain, a)
        require(h not in o["apps"], "duplicate application")
        msg = OM.application(self.chain, a)
        signers = ("guardian", "payout", "p2p")
        if self.p.open_service and a["service"] is not None:
            # v0.24: the applicant proves control of the referenced service
            # account; one service record backs at most one credential.
            svc = a["service"]
            require(svc in s["ops"] and "assigned" in s["ops"][svc] and s["ops"][svc]["seat"] is None,
                    "service reference is not a service account")
            require(s["ops"][svc]["status"] in ("full-reward", "service-exited"), "service account not admitted")
            require(not any(m.get("service_op") == svc for m in o["members"].values())
                    and not any(x.get("service") == svc for x in o["apps"].values()), "service record already linked")
            signers += ("service",)
        require(fields(ch["sigs"], " ".join(signers)), "proof of possession")
        for k in signers:
            key = s["ops"][a["service"]]["keys"][-1][0] if k == "service" else keys[k]
            require(pq.verify(key, msg, ch["sigs"][k]), "proof of possession of " + k)
        o["apps"][h] = {"cred": cid, "region": a["region"], "keys": keys, "endpoint": a["endpoint"],
                        "label": a["label"], "expires": a["expires"], "registered": s["rounds"], "new": cred is None}
        if self.p.open_service and a["service"] is not None:
            o["apps"][h]["service"] = a["service"]
        _decision(o, {"app": h, "cred": cid, "outcome": "registered", "round": s["rounds"]})
        return {"kind": "apply", "new_keys": False, "config": False, "app": h}

    def _quorum(self, s, ch, app_hash, cid, decision):
        """Verify endorsements from the *current* configuration only."""
        cfg = self.reg._config(s, s["version"])
        seats, reasons = [], {}
        for item in ch["endorsements"]:
            require(type(item) is list and len(item) == 4, "endorsement entry")
            seat, reason, expires, sig = item
            require(seat in cfg.eligible, "endorser is not a current guardian seat")
            require(reason in OM.REASONS and integer(expires, s["rounds"]), "endorsement reason/expiry")
            require(expires <= s["rounds"] + self.p.endorsement_ttl, "endorsement expiry too far")
            m = OM.endorsement(self.chain, cfg.version, cfg.digest, app_hash, cid, decision, reason, expires)
            require(pq.verify(cfg.key_of[seat], m, sig), "endorsement signature")
            seats.append(seat)
            reasons[reason] = reasons.get(reason, 0) + 1
        require(seats == sorted(set(seats)), "one endorsement per seat (sorted, deduplicated)")
        require(cfg.geometry.satisfied(seats), "endorsements do not satisfy the quorum rule (dual floor or q7) of the current configuration")
        return seats, reasons

    def objective_next(self, s: dict, region: str):
        """v24-objective: the oldest open application of ``region`` whose
        linked service record meets the pinned qualification (FIFO by
        certified registration round, ties by application hash)."""
        o = s["ocgp"]
        ready = sorted((a["registered"], h) for h, a in o["apps"].items()
                       if a["region"] == region and a.get("service") is not None
                       and self.service_record_ok(s, a["service"]))
        return ready[0][1] if ready else None

    def _admit(self, s, ch, step):
        require(fields(ch, "kind app endorsements"), "admission fields")
        o = s["ocgp"]
        a = o["apps"].get(ch["app"])
        require(a is not None, "unknown or expired application")
        if self.p.objective_admission:
            # Experimental objective admission: no endorsement, no veto. The
            # certified service record decides, in FIFO order, within the
            # pinned per-election capacity. A leader can only delay (censor)
            # an admission until an honest leader proposes it.
            require(ch["endorsements"] == [], "objective admission takes no endorsements")
            require(self.objective_next(s, a["region"]) == ch["app"],
                    "not the oldest objectively qualified application of its region")
            seats, reasons = [], {"objective": 1}
        else:
            seats, reasons = self._quorum(s, ch, ch["app"], a["cred"], "accept")
        region = a["region"]
        require(o["admitted"].get(region, 0) < self.p.admissions_per_election,
                "admission capacity of this election reached")
        cid = a["cred"]
        if a["new"]:
            for k in a["keys"].values():
                require(k not in s["lineage"], "key was used before")
            d = {"seat": None, "region": region, "label": a["label"], "tags": (), "guardian_key": a["keys"]["guardian"],
                 "payout_key": a["keys"]["payout"], "p2p_key": a["keys"]["p2p"], "endpoint": a["endpoint"]}
            s["ops"][cid] = self.reg._new_op(d, MEMBER, s["rounds"])
            s["lineage"][a["keys"]["guardian"]] = [cid, "guardian"]
            s["lineage"][a["keys"]["payout"]] = [cid, "payout"]
            s["lineage"][a["keys"]["p2p"]] = [cid, "p2p"]
            o["members"][cid] = _member(region, s["rounds"], service_op=a.get("service"))
            o["pool"].append(cid)
        else:
            s["ops"][cid]["status"] = MEMBER
            m = o["members"][cid]
            m.update(region=region, queue_since=s["rounds"], revoke_pending=False)
            if cid not in o["pool"]:
                o["pool"].append(cid)
        o["admitted"][region] = o["admitted"].get(region, 0) + 1
        o["counters"]["admitted"] += 1
        del o["apps"][ch["app"]]
        _decision(o, {"app": ch["app"], "cred": cid, "outcome": "admitted", "round": s["rounds"],
                      "endorsers": seats, "reasons": reasons})
        return {"kind": "admit", "new_keys": False, "config": False, "op": cid}

    def _decline(self, s, ch, step):
        require(not self.p.objective_admission, "objective profile has no discretionary decline")
        require(fields(ch, "kind app endorsements"), "decline fields")
        o = s["ocgp"]
        a = o["apps"].get(ch["app"])
        require(a is not None, "unknown or expired application")
        seats, reasons = self._quorum(s, ch, ch["app"], a["cred"], "reject")
        del o["apps"][ch["app"]]
        o["counters"]["declined"] += 1
        _decision(o, {"app": ch["app"], "cred": a["cred"], "outcome": "declined", "round": s["rounds"],
                      "endorsers": seats, "reasons": reasons})
        return {"kind": "decline", "new_keys": False, "config": False}

    def _revoke(self, s, ch, step):
        """Quorum withdraws an admission (non-punitive, no confiscation)."""
        require(not self.p.objective_admission,
                "objective profile: only certified fraud proofs remove credentials")
        require(fields(ch, "kind cred epoch endorsements"), "revocation fields")
        o = s["ocgp"]
        cid = ch["cred"]
        require(cid in o["members"] and ch["epoch"] == o["election"], "revocation target/epoch")
        st = s["ops"][cid]["status"]
        require(st in (MEMBER, PAUSED, ACTIVE), "credential cannot be revoked")
        target = H([OM.D_ENDORSEMENT, "revoke", cid, ch["epoch"]])
        seats, reasons = self._quorum(s, ch, target, cid, "revoke")
        if st == ACTIVE:
            o["members"][cid]["revoke_pending"] = True  # leaves at the next handover
        else:
            s["ops"][cid]["status"] = REVOKED
            if cid in o["pool"]:
                o["pool"].remove(cid)
        o["counters"]["revoked"] += 1
        _decision(o, {"cred": cid, "outcome": "revoked" if st != ACTIVE else "revocation-pending",
                      "round": s["rounds"], "endorsers": seats, "reasons": reasons})
        return {"kind": "revoke", "new_keys": False, "config": False}

    def _member(self, s, ch, step):
        require(fields(ch, "kind cred action body sig"), "member request fields")
        o = s["ocgp"]
        cid, action, body = ch["cred"], ch["action"], ch["body"]
        require(cid in o["members"] and action in OM.MEMBER_ACTIONS, "member request")
        op = s["ops"][cid]
        require(fields(body, "version step new_key pop") and body["version"] == s["version"]
                and body["step"] == s["step"], "request bound to the current step")
        m = OM.member_request(self.chain, cid, action, body)
        require(pq.verify(op["keys"][-1][0], m, ch["sig"]), "request not signed by the current credential key")
        st = op["status"]
        mem = o["members"][cid]
        if action == "pause":
            require(st == MEMBER and body["new_key"] is None, "only waiting members can pause")
            op["status"] = PAUSED
        elif action == "resume":
            require(st == PAUSED and body["new_key"] is None, "not paused")
            op["status"] = MEMBER
            mem["queue_since"] = s["rounds"]  # back of the queue: pausing never gains position
        elif action == "withdraw":
            require(st in (MEMBER, PAUSED) and body["new_key"] is None, "active guardians retire instead")
            op["status"] = WITHDRAWN
            op["exit_until"] = max(op["exit_until"], s["rounds"] + self.p.lock_rounds)
            if cid in o["pool"]:
                o["pool"].remove(cid)
        else:  # rotate-key: same credential, same history, no new position
            require(st in (MEMBER, PAUSED), "active guardian keys change only through a handover")
            nk = body["new_key"]
            require(pq.valid_public(nk) and nk not in s["lineage"], "new key invalid or used before")
            require(type(body["pop"]) is str and pq.verify(
                nk, OM.member_request(self.chain, cid, "pop", {"new_key": nk, "step": s["step"]}), body["pop"]),
                "new key proof of possession")
            op["keys"][-1][2] = s["version"]
            op["keys"].append([nk, s["version"] + 1, None])
            s["lineage"][nk] = [cid, "guardian"]
        _decision(o, {"cred": cid, "outcome": action, "round": s["rounds"]})
        return {"kind": "member", "new_keys": False, "config": False, "op": cid}

    # ---------------------------------------------------------- handover
    def _freeze(self, s, ch, step):
        require(fields(ch, "kind plan"), "freeze fields")
        o = s["ocgp"]
        require(o["plan"] is not None and o["plan"]["hash"] == ch["plan"], "freeze must name the due plan")
        require(o["plan"]["version"] == s["version"], "plan was made for another configuration")
        require(o["freeze"] is None, "already frozen")
        o["freeze"] = {"plan": ch["plan"], "version": s["version"], "step": step, "sealed": False}
        return {"kind": "freeze", "new_keys": False, "config": False, "freeze_version": s["version"]}

    def verify_coin_proof(self, claim, proof):
        require(type(claim) is list and len(claim) == 7, "claim shape")
        obj, step, parent, version, view, phase, value = claim
        require(step == coins.COIN_STEP and integer(version, 0, self.reg.s["version"])
                and integer(view) and phase in PHASE_RANK and hexstr(obj, 32)
                and hexstr(parent, 32) and hexstr(value, 32), "coin claim")
        if fields(proof, "fee_proof"):
            require(self.reg.fee_proofs is not None, "fee references disabled")
            proof = self.reg.fee_proofs.expand(claim, proof)
        require(fields(proof, "qc body"), "proof fields")
        qc, body = proof["qc"], proof["body"]
        check_qc(qc, self.reg.config(version), chain=self.chain, obj=obj, step=step,
                 parent=parent, phase=phase, value=value)
        require(qc["view"] == view, "proof view")
        self.reg.check_coin_body(obj, body, value)
        coin = next(c for c in body["inputs"] if c["id"] == obj)
        require(coins.coin_digest(coin) == parent, "proof input does not match certified parent")
        return proof

    def _seal(self, s, ch, step):
        """Certified collection of freeze reports from a dual-floor quorum of
        the frozen configuration plus, per open coin instance, the single
        highest certificate any reporter claimed."""
        upgrade = "service_upgrade" in ch
        if upgrade:
            require(fields(ch, "kind plan reports proofs service_upgrade")
                    and ch["service_upgrade"] == "grace-rejoin-v1" and self.reg.service is not None
                    and self.reg.fee_proofs is not None and "upgrade_until" not in s["service_pool"],
                    "invalid service upgrade")
        else:
            require(fields(ch, "kind plan reports proofs"), "seal fields")
        o = s["ocgp"]
        fz = o["freeze"]
        require(fz is not None and not fz["sealed"] and fz["plan"] == ch["plan"], "seal needs the freeze")
        require(fz["version"] == s["version"], "frozen configuration changed")
        cfg = self.reg._config(s, s["version"])
        seats, best = [], {}
        require(type(ch["reports"]) is list, "reports")
        for item in ch["reports"]:
            require(type(item) is list and len(item) == 3, "report entry")
            seat, claims, sig = item
            require(seat in cfg.eligible, "reporter not in the frozen configuration")
            require(type(claims) is list and len(claims) <= MAX_REPORT_CLAIMS, "claims bound")
            m = OM.freeze_report(self.chain, cfg.version, cfg.digest, fz["step"], fz["plan"], claims)
            require(pq.verify(cfg.key_of[seat], m, sig), "freeze report signature")
            for c in claims:
                require(type(c) is list and len(c) == 7, "claim shape")
                obj, cstep, parent, version, view, phase, value = c
                require(hexstr(obj, 32) and hexstr(parent, 32) and hexstr(value, 32) and integer(cstep)
                        and integer(version, 0, s["version"]) and integer(view) and phase in PHASE_RANK, "claim")
                rank = (version, view, PHASE_RANK[phase])
                key = (obj, cstep, parent)
                if key not in best or rank > best[key][0]:
                    best[key] = (rank, value, c)
            seats.append(seat)
        require(seats == sorted(set(seats)), "one report per seat")
        require(cfg.geometry.satisfied(seats), "freeze reports do not satisfy the quorum rule (dual floor or q7) of the frozen configuration")
        require(type(ch["proofs"]) is list and len(ch["proofs"]) == len(best), "one proof per claimed instance")
        carry = dict(o["carry"])
        decided = []
        for proof, (key, (rank, value, claim)) in zip(ch["proofs"], sorted(best.items())):
            proof = self.verify_coin_proof(claim, proof)
            q = proof["qc"]
            obj, cstep, parent, version, view, phase, _ = claim
            prev = carry.get(obj)
            if phase == "commit":
                # final: delivered to every ledger through this certified step, no longer a constraint
                require(prev is None or prev["value"] == value,
                        "commit certificate contradicts a carried constraint (safety assumption violated)")
                carry.pop(obj, None)
                decided.append({"coin": obj, "tx": proof["body"], "qc": q})
            elif prev is None or (version, view, PHASE_RANK[phase]) > tuple(prev["rank"]):
                # a new configuration only votes for the carried value: a different
                # value is legitimate only inside the version the constraint came from
                require(prev is None or prev["value"] == value or version == prev["rank"][0],
                        "carried constraint conflict (safety assumption violated)")
                carry[obj] = {"step": cstep, "parent": parent, "value": value, "body": proof["body"],
                              "rank": [version, view, PHASE_RANK[phase]]}
        require(len(carry) <= MAX_CARRY, "carried coin constraints exceed the bound (handover halts visibly)")
        o["carry"] = carry
        if upgrade:
            require(any(fields(p, "fee_proof") for p in ch["proofs"]), "upgrade needs compact proof")
            s["service_pool"]["upgrade_until"] = -1
        fz["sealed"] = True
        fz["reporters"] = seats
        return {"kind": "seal", "new_keys": False, "config": False, "carried": len(carry), "decided": decided}

    def _handover(self, s, ch, step):
        require(fields(ch, "kind plan"), "handover fields")
        o = s["ocgp"]
        fz, plan = o["freeze"], o["plan"]
        require(fz is not None and fz["sealed"] and plan is not None and plan["hash"] == ch["plan"] == fz["plan"],
                "handover needs a sealed freeze of this plan")
        r = s["rounds"]
        resize = "target_n" in plan
        if resize:
            from ..v32 import live
            require(self.p.profile == AQ7_LIVE_PROFILE, "live AQ7 profile required")
            new = live.begin(self, s, plan)
        for seat, out, incoming in plan["changes"]:
            st = s["seats"][seat]
            require(st["occupant"] == out, "seat changed since the plan")
            require(s["ops"][incoming]["status"] == MEMBER, "successor no longer eligible")
            if out is not None:
                oo = s["ops"][out]
                m = o["members"][out]
                if m["revoke_pending"]:
                    oo["status"] = REVOKED
                    m["revoke_pending"] = False
                    if out in o["pool"]:
                        o["pool"].remove(out)
                else:
                    oo["status"] = MEMBER
                m["mandate_since"] = None
                m["queue_since"] = r
                oo["seat"] = None
                m["overdue"] = 0
                if self.p.open_service:
                    m["cooldown_until"] = o["election"] + 1
                # mandate end is no sanction: the reserve stays liable for the lock horizon
                oo["exit_until"] = max(oo["exit_until"], r + self.p.lock_rounds)
            ni = s["ops"][incoming]
            ni["status"] = ACTIVE
            ni["seat"] = seat
            ni["last_service_round"] = r
            mi = o["members"][incoming]
            mi["mandate_since"] = r
            mi["mandates"] += 1
            st["occupant"] = incoming
            if self.reg.reserve is not None:
                # v0.25: the new mandate's signatures are backed from now on
                self.reg.reserve.on_activation(s, incoming, step)
        for seat, op in plan.get("vacate", []):
            st = s["seats"][seat]
            require(st["occupant"] == op and s["ops"][op]["status"] == ACTIVE, "seat changed since the plan")
            oo, m = s["ops"][op], o["members"][op]
            oo["status"] = MEMBER if not m["revoke_pending"] else REVOKED
            if m["revoke_pending"] and op in o["pool"]:
                o["pool"].remove(op)
            m["revoke_pending"] = False
            m["mandate_since"] = None
            m["queue_since"] = r
            m["overdue"] = 0
            m["cooldown_until"] = o["election"] + 1
            oo["seat"] = None
            oo["exit_until"] = max(oo["exit_until"], r + self.p.lock_rounds)
            st["occupant"] = None
            o["counters"]["vacated"] = o["counters"].get("vacated", 0) + 1
        if resize:
            live.finish(s, plan, new)
        for seat, op in plan["overdue"]:
            o["members"][op]["overdue"] += 1
        o["plan"] = None
        o["freeze"] = None
        o["halt"] = None
        o["counters"]["handovers"] += 1
        s["last_change_round"] = r
        return {"kind": "handover", "new_keys": True, **({"target_n": new.per_region} if resize else {}), "changes": plan["changes"], "vacate": plan.get("vacate", [])}


    # -------------------------------------------------------- invariants
    def check(self, s: dict) -> None:
        o = s["ocgp"]
        seated = {}
        for seat, st in s["seats"].items():
            op = st["occupant"]
            if op is None:
                continue
            require(op not in seated, "one credential holds at most one seat")
            seated[op] = seat
            require(s["ops"][op]["seat"] == seat, "seat back-reference")
        for cid, m in o["members"].items():
            st = s["ops"][cid]["status"]
            if st == ACTIVE:
                require(cid in seated and m["mandate_since"] is not None, "active credential holds a seat")
            else:
                require(cid not in seated or st in (RETIRED, EVICTED, BANNED), "non-active credential holds a seat")
        require(len(set(o["pool"])) == len(o["pool"]), "pool entries unique")
        for cid in o["pool"]:
            require(s["ops"][cid]["status"] in (MEMBER, ACTIVE, PAUSED), "pool holds only admitted credentials")
        require(len(o["apps"]) <= MAX_APPS and len(o["carry"]) <= MAX_CARRY, "bounded OCGP state")
        if self.pocc is not None:
            self.pocc.check(s)

    def summary(self, s: dict) -> dict:
        o = s["ocgp"]
        statuses = {}
        for cid in o["members"]:
            st = s["ops"][cid]["status"]
            statuses[st] = statuses.get(st, 0) + 1
        return {"election": o["election"], "pool": len(o["pool"]), "applications": len(o["apps"]),
                "statuses": statuses, "plan": None if o["plan"] is None else
                {"election": o["plan"]["election"], "hash": o["plan"]["hash"], "changes": len(o["plan"]["changes"])},
                "frozen": o["freeze"] is not None, "sealed": bool(o["freeze"] and o["freeze"]["sealed"]),
                "carried": len(o["carry"]), "halt": o["halt"], "counters": o["counters"],
                "next_cutoff": self.cutoff(o["election"] + 1),
                "next_election_round": (o["election"] + 1) * self.p.election_interval,
                **({"pocc": self.pocc.summary(s)} if self.pocc is not None else {})}
