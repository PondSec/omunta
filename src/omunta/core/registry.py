"""The serialized registry: the single monetary and membership state machine.

One registry step is one consensus decision. A step may contain, in this
order of application:

1. ``evidence``  – fraud proofs -> certified discipline (No Mercy)
2. ``round``     – one emission round: reserve releases, recycling vesting,
                   emission credits (PoEA 54/46), fee and recycling payouts
3. ``fees``      – absorption of fees from completed coin transactions
4. ``claims``    – atomic conversion of available credit into coin objects
5. ``change``    – at most one membership change

This is the **only** place where new money appears (emission credits), and
the only place where credits become coins (claims). There is no second
issuance system. Supply invariant (registry side)::

    issued + absorbed_fees == claimed + pool + sum(available + locked)
                              + sum(seat fee backlog)

Global invariant (checked by ``ledger.Ledger``)::

    issued == unspent coins + in-flight inputs + unabsorbed completed fees
              + available + locked + pool + fee backlog
"""
from __future__ import annotations

import copy

from . import seal_refs

from . import custody, coins, evidence as ev, genesis as G, messages as M, pq, rewards
from .certs import ConfigView, check_ready, check_sigs
from .codec import H, encode, fields, hexstr, integer, require
from .params import (AQ7_BATCH_PROFILE, MATURITY_PERCENT, SERVICE_PERCENT, Params, reserve_part, reward, shares)
from .quorum import DUAL, Geometry
from ..v32.delivery_batch import registry_operators

OCGP_KINDS = ("apply", "admit", "decline", "member", "revoke", "freeze", "seal", "handover", "pocc_ticket", "pocc_epoch", "pocc_commit", "pocc_reveal")
SERVICE_KINDS = ("service_register", "service_exit", "service_rejoin")

REGISTRY = H([M.PROTOCOL, "object", "registry"])  # object id of the serialized registry
MAX_EVIDENCE = 8
MAX_FEES = 128
MAX_CLAIMS = 32
MAX_CLAIM_OUTPUTS = 16
STEP_FIELDS = "chain step parent version round evidence fees claims change"
ROUND_FIELDS = "slot issued_at service probation"
ACTIVE, CANDIDATE, RETIRED, EVICTED, BANNED = "active", "candidate", "retired", "evicted", "banned"


def genesis_head(chain: str) -> str:
    return H([M.PROTOCOL, "registry-genesis", chain])


def next_head(chain: str, step: int, parent: str, value: str) -> str:
    return H([M.PROTOCOL, "registry-head", chain, step, parent, value])


def step_value(body: dict) -> str:
    return H([M.PROTOCOL, "registry-step", body])


class Registry:
    """Deterministic registry state. ``apply`` is atomic: on any error the
    state is unchanged."""

    def __init__(self, g: dict):
        parsed = G.validate(g)
        self.genesis = g
        self.chain: str = parsed["chain"]
        self.params: Params = parsed["params"]
        self.geometry: Geometry = parsed["geometry"]
        ops, seats, lineage = {}, {}, {}
        for d in g["operators"]:
            op = pq.key_id(d["guardian_key"])
            ops[op] = self._new_op(d, ACTIVE, 0)
            seats[d["seat"]] = {"occupant": op, "candidate": None, "fee_ready": 0, "recycle_ready": 0}
            lineage[d["guardian_key"]] = [op, "guardian"]
            lineage[d["payout_key"]] = [op, "payout"]
        self.full_operators = {}
        for member in g.get("full_rewards", []):
            key, payout = member["service_key"], member["payout_key"]
            op = pq.key_id(key)
            declaration = {"seat": None, "region": None, "label": "Full Node", "tags": (),
                           "guardian_key": key, "payout_key": payout, "p2p_key": key, "endpoint": None}
            ops[op] = self._new_op(declaration, "full-reward", 0)
            self.full_operators[op] = key
            lineage[key] = [op, "full-service"]
            lineage[payout] = [op, "payout"]
        self.s = {
            "step": 0, "head": genesis_head(self.chain), "version": 0,
            "rounds": 0, "last_slot": -1, "last_issued_at": -1, "per_issued_at": 0, "skipped_slots": 0,
            "issued": 0, "scheduled": 0, "unissued": 0, "claimed": 0,
            "absorbed_fees": 0, "absorbed_count": 0, "absorbed_acc": H([M.PROTOCOL, "absorbed", self.chain]),
            "pool": 0, "tranches": [], "seats": seats, "ops": ops, "lineage": lineage,
            "last_change_round": -self.params.rotation_cooldown, "last": None, "convictions": {},
        }
        self.absorbed: set[str] = set()
        self.fee_proofs = seal_refs.FeeProofs() if seal_refs.enabled(self.chain) else None
        if self.params.weighted_rewards:
            self.s["last_reward_budget"] = None
        if self.params.custody:
            self.s["fragments"] = []
            for op in self.full_operators:
                ops[op]["assigned"] = 0
        self.ocgp = None
        if self.params.cooperative:
            from ..ocgp.state import Cooperative, initial
            self.ocgp = Cooperative(self)
            self.s["ocgp"] = initial(self)
            if self.params.cohort_cap:
                # v0.26: one admission cohort must never be able to stop
                # certificates on its own (docs/v26/ROTATION_DECISION.md)
                require(self.params.cohort_seat_cap < self.geometry.min_blocking_keys(),
                        "cohort_seat_cap must be below the minimum blocking seat count")
        self.service = None
        if self.params.open_service:
            from ..ocgp.service import ServicePool, initial as service_initial
            self.service = ServicePool(self)
            self.s["service_pool"] = service_initial(self.full_operators)
        self.reserve = None
        if self.params.reserve_obligations:
            from .reserve import ReserveBook, initial as reserve_initial
            self.reserve = ReserveBook(self)
            self.s["reserve"] = reserve_initial(self.chain)
        self.configs: list[ConfigView] = [self._config(self.s, 0)]
        self.vote_contexts: list[tuple[int, str]] = []
        self.check_invariants()

    # ------------------------------------------------------------ helpers
    def pool(self, state: dict) -> dict:
        """Paid Full Node service members: the genesis roster, or (v0.24 open
        service) the certified dynamic pool of ``state``."""
        if self.service is not None:
            return self.service.pool(state)
        return self.full_operators

    @staticmethod
    def _new_op(d: dict, status: str, admitted: int) -> dict:
        return {"seat": d["seat"], "status": status, "label": d["label"], "tags": list(d["tags"]),
                "region": d["region"], "keys": [[d["guardian_key"], None, None]], "payout": d["payout_key"],
                "p2p": d["p2p_key"], "endpoint": d["endpoint"],
                "admitted_round": admitted, "service": 0, "last_service_round": admitted,
                "earned": 0, "available": 0, "locked": 0, "maturities": {}, "exit_until": 0,
                "minted": 0, "fees": 0, "recycled": 0, "penalty": 0, "claimed": 0, "claim_nonce": 0,
                "conviction": None}

    def _config(self, s: dict, version: int, geometry=None) -> ConfigView:
        geometry = geometry or self.geometry
        keys, eligible = [], set()
        for seat in geometry.seats:
            op = s["seats"][seat]["occupant"]
            if op is None:
                keys.append((seat, None))
                continue
            o = s["ops"][op]
            keys.append((seat, o["keys"][-1][0]))
            if o["status"] == ACTIVE:
                eligible.add(seat)
        return ConfigView(version, geometry, tuple(keys), frozenset(eligible))

    def config(self, version: int | None = None) -> ConfigView:
        v = self.s["version"] if version is None else version
        require(integer(v, 0, len(self.configs) - 1), "unknown configuration version")
        return self.configs[v]

    @property
    def step(self) -> int:
        return self.s["step"]

    @property
    def head(self) -> str:
        return self.s["head"]

    def bucket(self, r: int) -> int:
        b = max(1, self.params.lock_rounds // 180)
        return -(-r // b) * b

    def earner(self, s: dict, seat: str):
        st = s["seats"][seat]
        if st["occupant"] and s["ops"][st["occupant"]]["status"] == ACTIVE:
            return st["occupant"]
        return st["candidate"]

    def current_key(self, s: dict, op: str) -> str:
        return s["ops"][op]["keys"][-1][0]

    def target(self, s: dict) -> int:
        """Reserve a candidate must have earned before activation (v0.18 rule)."""
        window = min(self.params.lock_rounds, self.params.probation_rounds, s["rounds"])
        nominal = reward(max(0, s["last_slot"])) * window
        return max(self.params.min_reserve,
                   nominal * self.params.reserve_percent * MATURITY_PERCENT // (100 * 100 * self.geometry.n))

    # ------------------------------------------------------------ credits
    def _credit(self, s: dict, op: str, amount: int, kind: str) -> None:
        if amount <= 0:
            return
        o = s["ops"][op]
        held = reserve_part(o["earned"], amount)
        o["earned"] += amount
        o["available"] += amount - held
        o["locked"] += held
        o[kind] += amount
        if held:
            k = str(self.bucket(s["rounds"] + self.params.lock_rounds))
            o["maturities"][k] = o["maturities"].get(k, 0) + held

    def _ban(self, s: dict, op: str, eid: str) -> int:
        o = s["ops"][op]
        require(o["status"] != BANNED, "operator already convicted; no double punishment")
        if self.reserve is not None:
            # v0.25: close the bound obligations; the whole locked reserve
            # (bound and unallocated) is confiscated below as before.
            self.reserve.confiscate(s, op, eid)
        n = o["locked"]
        o["locked"] = 0
        o["maturities"] = {}
        o["penalty"] += n
        o["status"] = BANNED
        o["conviction"] = eid
        seat = s["seats"].get(o["seat"]) if o["seat"] is not None else None
        if seat is not None and seat["occupant"] == op:
            seat["occupant"] = None
        if seat is not None and seat["candidate"] == op:
            seat["candidate"] = None
        if self.ocgp is not None and op in s["ocgp"]["pool"]:
            s["ocgp"]["pool"].remove(op)
        s["pool"] += n
        if n:
            s["tranches"].append([s["rounds"], n, 0])
        s["convictions"][eid] = op
        return n

    # ----------------------------------------------------------- evidence
    def evidence_context(self, proof: dict):
        key, a, b, _ = ev.preflight(proof, self.chain)
        for vote in (a, b):
            cfg = self.config(vote["version"])
            require(vote["config"] == cfg.digest and cfg.seat_of_key.get(key) in cfg.eligible,
                    "evidence vote lacks an eligible historical configuration")
            if self.params.v20 and vote["obj"] == REGISTRY:
                step = vote["step"]
                require(step <= self.step, "registry evidence context unavailable")
                context = self.vote_contexts[step] if step < self.step else (self.s["version"], self.head)
                require((vote["version"], vote["parent"]) == context, "registry evidence context mismatch")
            elif self.params.v20:
                require(vote["step"] == coins.COIN_STEP, "coin evidence step")

    def check_evidence(self, s: dict, proof: dict) -> tuple[str, str]:
        if self.params.v20:
            self.evidence_context(proof)
        info = ev.verify(proof, self.chain)
        owner = s["lineage"].get(info["key"])
        require(owner is not None and owner[1] == "guardian", "evidence key is not a guardian key of this chain")
        op = owner[0]
        o = s["ops"][op]
        if not self.params.v20:
            active_versions = [v for v in info["versions"] if v < len(self.configs)
                               and self.configs[v].seat_of_key.get(info["key"]) in self.configs[v].eligible]
            require(active_versions, "key was not an eligible guardian key in the voted configuration")
        require(info["id"] not in s["convictions"], "evidence already applied (replay)")
        require(o["status"] != BANNED, "operator already convicted")
        return op, info["id"]

    # ------------------------------------------------------------- round
    def _service(self, s: dict, rnd: dict) -> set:
        """Seats/operators that proved service for this round."""
        last = s["last"]
        participants = set()
        svc = rnd["service"]
        # Delivery proves the preceding commit, which may have used a larger roster.
        cfg = self.configs[s["version"] if last is None else last["version"]]
        require(type(svc) is list and len(svc) <= cfg.geometry.n, "service list")
        seats = []
        for item in svc:
            require(type(item) is list and len(item) == 3 and integer(item[1]), "service entry")
            seat, view, sig = item
            seats.append(seat)
            if last is None:
                msg = M.genesis_accept(self.chain)
            else:
                msg = M.vote(self.chain, REGISTRY, last["step"], last["parent"], last["version"],
                             last["config"], view, "commit", last["value"])
            require(seat in cfg.eligible, "service seat not eligible")
            require(pq.verify(cfg.key_of[seat], msg, sig), "invalid service proof")
            owner = s["lineage"].get(cfg.key_of[seat])
            op = owner[0] if owner else None
            if op and cfg.geometry != self.geometry:
                # A continuing mandate can move to a lower-numbered seat.
                seat = s["ops"][op]["seat"]
            if op and seat in s["seats"] and self.earner(s, seat) == op:
                participants.add(op)
        require(seats == sorted(set(seats)), "service entries unique and sorted")
        prob = rnd["probation"]
        require(type(prob) is list and len(prob) <= self.geometry.n, "probation list")
        ops = []
        for item in prob:
            require(type(item) is list and len(item) == 2, "probation entry")
            op, sig = item
            ops.append(op)
            require(last is not None and op in s["ops"] and s["ops"][op]["status"] == CANDIDATE, "probation op")
            require(pq.verify(self.current_key(s, op), M.probation(self.chain, last["step"], last["value"]), sig),
                    "invalid probation receipt")
            participants.add(op)
            s["ops"][op]["service"] += 1
        require(ops == sorted(set(ops)), "probation entries unique and sorted")
        return participants

    def full_assignment(self, state, slot):
        require(self.params.weighted_rewards and integer(slot) and slot > state["last_slot"],
                "weighted experimental slot")
        # Genesis service is a separate ceremony. No Full Node delivery is assigned there.
        if self.params.custody:
            if self.service is not None:
                # The certified service pool maintains sorted active IDs.
                tasks = custody.snapshot(state, state["service_pool"]["active"], self.params.full_task_limit,
                                         ordered=True)
            else:
                tasks = custody.snapshot(state, self.full_operators, self.params.full_task_limit)
            return {"chain": self.chain, "parent": state["head"], "step": state["step"], "slot": slot,
                    "tasks": tasks, "operators": sorted(tasks), "config": self.config(state["version"]).digest}
        roster = self.pool(state)
        eligible = rewards.assignment_ids(roster, slot, self.params.full_task_limit) if state["last"] else []
        return {"chain": self.chain, "parent": state["head"], "step": state["step"], "slot": slot,
                "content": state["last"]["value"] if state["last"] else None,
                "operators": eligible, "config": self.config(state["version"]).digest}

    def verify_delivery(self, state, slot, receipt):
        assignment = self.full_assignment(state, slot)
        return self._verify_assigned_deliveries(state, assignment, (receipt,))[0]

    def _verify_assigned_deliveries(self, state, assignment, receipts):
        roster = self.pool(state)
        eligible = {op: roster[op] for op in assignment["operators"]}
        config = self.config(state["version"])
        return [rewards.delivery(assignment, config, eligible, receipt) for receipt in receipts]

    def verify_delivery_batch(self, state, assignment, batch):
        require(self.params.profile == AQ7_BATCH_PROFILE and fields(batch, "receipts acknowledgments"),
                "full delivery batch fields or profile")
        return registry_operators(self.chain, self.config(state["version"]), assignment, self.pool(state),
                                  batch["receipts"], batch["acknowledgments"])

    def _round(self, s: dict, rnd: dict) -> dict:
        p = self.params
        expected = ROUND_FIELDS + (" full_service" if p.weighted_rewards else "")
        require(fields(rnd, expected) and integer(rnd["slot"]) and integer(rnd["issued_at"]), "round fields")
        slot, issued_at = rnd["slot"], rnd["issued_at"]
        if p.v20:
            require(slot == issued_at and issued_at > s["last_issued_at"], "v20 skips missed slots")
        require(slot > s["last_slot"], "slot already issued or older (no duplicate rounds)")
        require(issued_at >= s["last_issued_at"] and issued_at >= slot, "issued_at monotonic and not before slot")
        require(issued_at - slot <= p.catchup_window, "slot outside the bounded catch-up window")
        full_payers, full_recipients = [], set()
        if p.weighted_rewards:
            assignment = self.full_assignment(s, slot)
            full_payers = assignment["operators"]
            receipts = rnd["full_service"]
            if p.profile == AQ7_BATCH_PROFILE and type(receipts) is dict:
                earned = self.verify_delivery_batch(s, assignment, receipts)
            else:
                require(type(receipts) is list and len(receipts) <= len(full_payers), "full delivery list bounds")
                earned = self._verify_assigned_deliveries(s, assignment, receipts) if receipts else []
                require(earned == sorted(set(earned)), "unique sorted full delivery recipients")
            full_recipients = set(earned)
        if issued_at == s["last_issued_at"]:
            require(s["per_issued_at"] < p.max_rounds_per_slot, "too many rounds in one slot (catch-up bound)")
            s["per_issued_at"] += 1
        else:
            s["per_issued_at"] = 1
        s["skipped_slots"] += slot - s["last_slot"] - 1
        s["last_slot"], s["last_issued_at"] = slot, issued_at
        r = s["rounds"]
        n = self.geometry.n
        seat_index = {seat: i for i, seat in enumerate(self.geometry.seats)}

        # (a0) v0.25: obligations whose proof deadline passed release their binding
        if self.reserve is not None:
            self.reserve.finalize(s, r)
        # (a) reserve releases (retired/evicted operators keep a liability tail)
        for op, o in s["ops"].items():
            if o["status"] == BANNED or not o["maturities"]:
                continue
            if o["status"] in (RETIRED, EVICTED) and r < o["exit_until"]:
                continue
            if self.reserve is not None:
                # v0.25: release needs the lock period *and* every bound proof
                # deadline; bound atoms stay locked (pending release).
                for k in sorted((k for k in o["maturities"] if int(k) <= r), key=int):
                    amt = o["maturities"][k]
                    free = self.reserve.releasable(s, op, amt)
                    if free < amt:
                        s["reserve"]["counters"]["deferred_releases"] += 1
                    if free == amt:
                        del o["maturities"][k]
                    elif free:
                        o["maturities"][k] = amt - free
                    o["locked"] -= free
                    o["available"] += free
                    s["reserve"]["counters"]["matured_atoms"] += free
                continue
            for k in [k for k in o["maturities"] if int(k) <= r]:
                amt = o["maturities"].pop(k)
                o["locked"] -= amt
                o["available"] += amt
        # (b) recycling vesting: fixed per-seat quotas, linear over recycle_rounds
        R = p.recycle_rounds
        keep = []
        for t in s["tranches"]:
            start, total, old = t
            new = max(0, min(R, r - start + 1))
            for seat, q in zip(self.geometry.seats, shares(total, start, n)):
                s["seats"][seat]["recycle_ready"] += q * new // R - q * old // R
            t[2] = new
            if new < R:
                keep.append(t)
        s["tranches"] = keep
        # (c) service
        participants = self._service(s, rnd)
        # (d) emission credits: unearned seat shares stay unissued
        amount = reward(slot)
        s["scheduled"] += amount
        guardian_budget, full_budget = amount, 0
        if p.weighted_rewards:
            guardian_budget, full_budget = rewards.budgets(amount, n, len(full_payers), p.reward_model,
                                                         p.guardian_weight, p.guardian_floor_percent)
        paid = {}
        transitional = []
        for seat, share in zip(self.geometry.seats, shares(guardian_budget, slot, n)):
            op = self.earner(s, seat)
            if op is not None and op in participants:
                if self.service is not None and s["ocgp"]["members"].get(op, {}).get("overdue", 0) > 0:
                    # v0.24 transitional mandate (term over, no successor yet):
                    # pinned share of the seat reward; the rest stays unissued.
                    part = share * p.transitional_reward_percent // 100
                    s["unissued"] += share - part
                    share = part
                    transitional.append(op)
                self._credit(s, op, share, "minted")
                s["issued"] += share
                paid[seat] = share
            else:
                s["unissued"] += share
        if p.weighted_rewards:
            paid_full = {}
            if p.custody:
                for op in full_payers:
                    s["ops"][op]["assigned"] += 1
                    s["ops"][op]["service"] += int(op in full_recipients)
            offset = slot
            if full_payers and p.reward_model in rewards.CURSOR_MODELS:
                offset = rewards.remainder_offset(r, len(self.pool(s)), len(full_payers), full_budget)
            payouts = shares(full_budget, offset, len(full_payers)) if full_payers else []
            for op, share in zip(full_payers, payouts):
                if op in full_recipients:
                    self._credit(s, op, share, "minted")
                    s["issued"] += share
                    paid_full[op] = share
                else:
                    s["unissued"] += share
            if not full_payers:
                s["unissued"] += full_budget
            s["last_reward_budget"] = {"slot": slot, "guardian_budget": guardian_budget, "full_budget": full_budget,
                                       "guardian_paid": sum(paid.values()), "full_paid": sum(paid_full.values()),
                                       "full_assigned": len(full_payers), "full_delivered": len(paid_full)}
        # (e) fee backlog and recycling, only to serving *active* occupants
        limits = shares(p.recycle_cap, r, n)
        recycled = 0
        for seat in self.geometry.seats:
            op = s["seats"][seat]["occupant"]
            if op is None or s["ops"][op]["status"] != ACTIVE or op not in participants:
                continue
            st = s["seats"][seat]
            fee = st["fee_ready"]
            st["fee_ready"] = 0
            self._credit(s, op, fee, "fees")
            rc = min(st["recycle_ready"], limits[seat_index[seat]])
            st["recycle_ready"] -= rc
            recycled += rc
            self._credit(s, op, rc, "recycled")
        s["pool"] -= recycled
        for op in participants | full_recipients:
            s["ops"][op]["last_service_round"] = r
        s["rounds"] += 1
        service_events = None
        if self.service is not None:
            service_events = self.service.on_round(s, full_payers, full_recipients)
        ocgp = self.ocgp.on_round(s, s["head"]) if self.ocgp is not None else None
        obligations = self.reserve.on_round(s, s["step"]) if self.reserve is not None else None
        return {"ocgp": ocgp, "service": service_events, "obligations": obligations, "slot": slot, "reward": amount, "paid": paid,
                "recycled": recycled,
                "participants": sorted(participants), "transitional": sorted(transitional),
                # local diagnostics only (effects are not hashed or signed)
                "full_assigned": sorted(full_payers), "full_delivered": sorted(full_recipients)}

    # ------------------------------------------------------------- claims
    def _claim(self, s: dict, c: dict, step: int) -> list:
        require(fields(c, "op nonce outputs sig") and c["op"] in s["ops"], "claim fields")
        o = s["ops"][c["op"]]
        require(c["nonce"] == o["claim_nonce"], "claim nonce (replay protection)")
        outs = c["outputs"]
        require(type(outs) is list and 1 <= len(outs) <= MAX_CLAIM_OUTPUTS, "claim outputs")
        for x in outs:
            require(fields(x, "owner amount") and hexstr(x["owner"], 32) and integer(x["amount"], 1),
                    "claim output")
        total = sum(x["amount"] for x in outs)
        require(total <= o["available"], "claim exceeds available credit")
        require(pq.verify(o["payout"], M.claim(self.chain, c["op"], c["nonce"], outs), c["sig"]),
                "claim not authorized by payout key")
        o["available"] -= total
        o["claimed"] += total
        o["claim_nonce"] += 1
        s["claimed"] += total
        return [coins.claim_coin(step, c["op"], c["nonce"], i, x["owner"], x["amount"]) for i, x in enumerate(outs)]

    # ---------------------------------------------------------- membership
    def _tag_limit(self) -> int:
        # v0.28: admission conditions must not change with the certificate
        # rule. A q7 network uses the bound of the same seat layout under the
        # dual floor (q7 would allow 7 instead of 5 seats per declared tag).
        geo = self.geometry if self.geometry.rule == DUAL else Geometry(self.geometry.regions)
        mc = geo.min_conflict_keys() or 1
        return max(1, min(mc - 1, geo.min_blocking_keys() - 1))

    def _change(self, s: dict, ch: dict) -> dict:
        p = self.params
        if self.ocgp is not None and type(ch) is dict and ch.get("kind") in OCGP_KINDS:
            return self.ocgp.change(s, ch, s["step"])
        if self.service is not None and type(ch) is dict and ch.get("kind") in SERVICE_KINDS:
            return self.service.change(s, ch, s["step"])
        require(type(ch) is dict and ch.get("kind") in ("nominate", "activate", "rotate", "retire", "evict"),
                "membership kind")
        kind = ch["kind"]
        require(not self.params.v20 or kind in ("retire", "evict"),
                "new guardian keys require a verified transition model")
        effect = {"kind": kind, "new_keys": False}
        if kind == "nominate":
            require(fields(ch, "kind seat application"), "nomination fields")
            d = G.check_declaration(ch["application"])
            seat = ch["seat"]
            require(d["network"] == self.genesis["network"] and d["seat"] == seat, "application network/seat")
            require(seat in s["seats"] and self.geometry.region_of[seat] == d["region"], "application region")
            st = s["seats"][seat]
            require(st["occupant"] is None and st["candidate"] is None, "seat is not vacant")
            for k in (d["guardian_key"], d["payout_key"], d["p2p_key"]):
                require(k not in s["lineage"], "key was used before (no identity reuse)")
            require(s["rounds"] - s["last_change_round"] >= p.rotation_cooldown,
                    "admission pacing: cooldown not elapsed")
            limit = self._tag_limit()
            for t in d["tags"]:
                holders = sum(1 for o in s["ops"].values() if o["status"] in (ACTIVE, CANDIDATE) and t in o["tags"])
                require(holders + 1 <= limit, f"declared dependency '{t}' would exceed {limit} seats")
            op = pq.key_id(d["guardian_key"])
            require(op not in s["ops"], "operator id collision")
            s["ops"][op] = self._new_op(d, CANDIDATE, s["rounds"])
            s["lineage"][d["guardian_key"]] = [op, "guardian"]
            s["lineage"][d["payout_key"]] = [op, "payout"]
            st["candidate"] = op
            s["last_change_round"] = s["rounds"]
            effect["op"] = op
        elif kind == "activate":
            require(fields(ch, "kind op") and ch["op"] in s["ops"], "activation fields")
            op = ch["op"]
            o = s["ops"][op]
            st = s["seats"][o["seat"]]
            require(o["status"] == CANDIDATE and st["candidate"] == op and st["occupant"] is None, "not a candidate")
            served = s["rounds"] - o["admitted_round"]
            require(served >= p.probation_rounds, "probation not completed")
            require(o["service"] * 100 >= p.probation_rounds * SERVICE_PERCENT, "insufficient probation service")
            require(o["locked"] >= self.target(s), "earned reserve below maturity target")
            require(s["rounds"] - s["last_change_round"] >= p.rotation_cooldown, "admission pacing")
            st["occupant"], st["candidate"] = op, None
            o["status"] = ACTIVE
            o["last_service_round"] = s["rounds"]
            s["last_change_round"] = s["rounds"]
            effect.update(op=op, new_keys=True)
        elif kind == "rotate":
            require(fields(ch, "kind op new_key consent pop") and ch["op"] in s["ops"], "rotation fields")
            op = ch["op"]
            o = s["ops"][op]
            require(o["status"] in (ACTIVE, CANDIDATE), "operator cannot rotate")
            nk = ch["new_key"]
            require(pq.valid_public(nk) and nk not in s["lineage"], "new key invalid or previously used")
            body = {"new_key": nk, "version": s["version"], "step": s["step"]}
            m = M.membership(self.chain, "rotate", op, body)
            require(pq.verify(self.current_key(s, op), m, ch["consent"]), "rotation consent of current key")
            require(pq.verify(nk, m, ch["pop"]), "new key proof of possession")
            o["keys"][-1][2] = s["version"]
            o["keys"].append([nk, s["version"] + 1, None])
            s["lineage"][nk] = [op, "guardian"]
            effect.update(op=op, new_keys=o["status"] == ACTIVE)
        elif kind == "retire":
            require(fields(ch, "kind op consent") and ch["op"] in s["ops"], "retirement fields")
            op = ch["op"]
            o = s["ops"][op]
            require(o["status"] in (ACTIVE, CANDIDATE), "operator cannot retire")
            m = M.membership(self.chain, "retire", op, {"version": s["version"], "step": s["step"]})
            require(pq.verify(self.current_key(s, op), m, ch["consent"]), "retirement consent")
            self._vacate(s, op, RETIRED)
            effect["op"] = op
        else:  # evict: non-punitive replacement of a failed guardian
            require(fields(ch, "kind op") and ch["op"] in s["ops"], "eviction fields")
            op = ch["op"]
            o = s["ops"][op]
            require(o["status"] == ACTIVE, "only active guardians can be evicted")
            require(s["rounds"] - o["last_service_round"] >= p.inactivity_rounds, "guardian is not inactive long enough")
            self._vacate(s, op, EVICTED)
            effect["op"] = op
        return effect

    def _vacate(self, s: dict, op: str, status: str) -> None:
        o = s["ops"][op]
        st = s["seats"][o["seat"]]
        if st["occupant"] == op:
            st["occupant"] = None
        if st["candidate"] == op:
            st["candidate"] = None
        o["status"] = status
        o["exit_until"] = s["rounds"] + self.params.lock_rounds
        s["last_change_round"] = s["rounds"]

    # --------------------------------------------------------------- apply
    def check_header(self, body: object) -> None:
        require(fields(body, STEP_FIELDS), "step fields")
        require(body["chain"] == self.chain and body["step"] == self.s["step"], "step chain/index")
        require(body["parent"] == self.s["head"] and body["version"] == self.s["version"], "step parent/version")

    def resize_phase(self):
        """Only the live profile can schedule a certified geometry change."""
        o = self.s.get("ocgp")
        if not o or "live" not in o or "target_n" not in (o["plan"] or {}):
            return None
        if not o["freeze"]:
            return "freeze"
        return "handover" if o["freeze"]["sealed"] else "seal"

    def successor(self, body: dict):
        """Configuration that a valid ``body`` would create (or None), without
        checking readiness. Used by guardians to produce READY signatures."""
        return self.preview(body, None, skip_ready=True)[2]

    def preview(self, body: dict, ready: list | None = None, *, value: str | None = None,
                skip_ready: bool = False):
        """Validate ``body`` against the current state and compute the effects
        without changing anything. Returns (new_state, effects, new_config)."""
        self.check_header(body)
        encode(body)
        s = copy.deepcopy(self.s)
        effects = {"coins": [], "absorbed": [], "convictions": [], "round": None, "change": None}
        ev_list, fee_list, claim_list = body["evidence"], body["fees"], body["claims"]
        require(type(ev_list) is list and len(ev_list) <= MAX_EVIDENCE, "evidence bound")
        require(type(fee_list) is list and len(fee_list) <= MAX_FEES, "fee bound")
        require(type(claim_list) is list and len(claim_list) <= MAX_CLAIMS, "claim bound")
        require(ev_list or body["round"] is not None or fee_list or claim_list or body["change"] is not None,
                "empty step")
        phase = self.resize_phase()
        if phase:
            change = body["change"]
            require(type(change) is dict and change.get("kind") == phase and body["round"] is None
                    and not (ev_list or fee_list or claim_list), "expected standalone AQ7 " + phase)
        eligibility_changed = False
        for proof in ev_list:
            op, eid = self.check_evidence(s, proof)
            was_active = s["ops"][op]["status"] == ACTIVE
            amount = self._ban(s, op, eid)
            eligibility_changed |= was_active
            effects["convictions"].append({"op": op, "evidence": eid, "confiscated": amount})
        if body["round"] is not None:
            effects["round"] = self._round(s, body["round"])
        seen = set()
        for proof in fee_list:
            tid, fee = coins.verify_completion(proof, self.config, self.chain)
            require(tid not in self.absorbed and tid not in seen, "fee already absorbed (replay)")
            seen.add(tid)
            for seat, q in zip(self.geometry.seats, shares(fee, int(tid[:8], 16), self.geometry.n)):
                s["seats"][seat]["fee_ready"] += q
            s["absorbed_fees"] += fee
            s["absorbed_count"] += 1
            s["absorbed_acc"] = H([s["absorbed_acc"], tid])
            effects["absorbed"].append({"txid": tid, "fee": fee})
        for c in claim_list:
            effects["coins"].extend(self._claim(s, c, s["step"]))
        new_cfg = None
        if body["change"] is not None:
            effects["change"] = self._change(s, body["change"])
            # OCGP bookkeeping (applications, admission, freeze, seal) never
            # changes who may sign; only a handover creates a new configuration.
            eligibility_changed |= effects["change"].get("config", True)
        if eligibility_changed:
            geometry = self.geometry
            if "target_n" in (effects["change"] or {}):
                from ..v32.live import layout
                geometry = layout(effects["change"]["target_n"])
            new_cfg = self._config(s, s["version"] + 1, geometry)
            require(new_cfg.capacity() or (effects["change"] or {}).get("kind") == "evict"
                    or effects["convictions"], "change would leave no quorum capacity (thresholds never shrink)")
            s["version"] += 1
        needs_ready = bool(effects["change"] and effects["change"]["new_keys"])
        effects["needs_ready"] = needs_ready
        if skip_ready:
            pass
        elif needs_ready:
            require(ready is not None, "reconfiguration requires readiness of the new configuration")
            check_ready(ready, new_cfg, chain=self.chain, step=body["step"], parent=body["parent"],
                        value=value or step_value(body))
        else:
            require(not ready, "unexpected readiness certificate")
        self._check(s)
        return s, effects, new_cfg

    def apply(self, body: dict, value: str, ready: list | None = None, *, persist=None) -> dict:
        """Apply a *certified* step (the caller verified the COMMIT QC)."""
        require(value == step_value(body), "step value")
        old_cfg = self.configs[self.s["version"]]
        s, effects, new_cfg = self.preview(body, ready, value=value)
        if self.params.custody:
            width = min(len(self.pool(s)), self.params.full_task_limit)
            s["fragments"] = [H([custody.DOMAIN, b.hex()]) for b in custody.split(body, width)]
        s["last"] = {"step": body["step"], "parent": body["parent"], "version": old_cfg.version,
                     "config": old_cfg.digest, "value": value}
        s["head"] = next_head(self.chain, body["step"], body["parent"], value)
        s["step"] += 1
        if persist is not None:
            persist()
        self.s = s
        self.vote_contexts.append((body["version"], body["parent"]))
        for a in effects["absorbed"]:
            self.absorbed.add(a["txid"])
        if new_cfg is not None:
            self.configs.append(new_cfg)
            self.geometry = new_cfg.geometry
            if self.ocgp is not None:
                self.ocgp.geometry = new_cfg.geometry
        if self.fee_proofs is not None:
            if old_cfg.version != s["version"]:
                self.fee_proofs = seal_refs.FeeProofs()
            self.fee_proofs.observe(body["fees"], s["version"])
        return effects

    # ---------------------------------------------------------- invariants
    def _check(self, s: dict) -> None:
        ops = s["ops"].values()
        require(0 <= s["issued"] <= s["scheduled"] and s["issued"] + s["unissued"] == s["scheduled"], "issuance")
        require(s["issued"] <= self.params.max_supply, "maximum supply")
        require(s["issued"] == sum(o["minted"] for o in ops), "issued equals minted credits")
        require(s["pool"] == sum(o["penalty"] - o["recycled"] for o in ops), "pool conservation")
        unvested = sum(q - q * t[2] // self.params.recycle_rounds
                       for t in s["tranches"] for q in shares(t[1], t[0], self.geometry.n))
        ready = sum(st["recycle_ready"] for st in s["seats"].values())
        require(s["pool"] == ready + unvested and min(s["pool"], ready) >= 0, "recycling vesting")
        fee_backlog = sum(st["fee_ready"] for st in s["seats"].values())
        require(s["absorbed_fees"] == sum(o["fees"] for o in ops) + fee_backlog, "fee conservation")
        held = sum(o["available"] + o["locked"] for o in ops)
        require(s["issued"] + s["absorbed_fees"] == s["claimed"] + s["pool"] + held + fee_backlog,
                "registry money conservation")
        for o in ops:
            require(min(o["available"], o["locked"], o["penalty"], o["claimed"]) >= 0, "negative balance")
            require(o["available"] + o["locked"] + o["penalty"] + o["claimed"] == o["minted"] + o["fees"] + o["recycled"],
                    "operator accounting")
            require(o["locked"] == sum(o["maturities"].values()), "reserve maturities")
            require(o["status"] != BANNED or o["locked"] == 0, "banned operator holds no reserve")
        if self.ocgp is not None:
            self.ocgp.check(s)
        if self.service is not None:
            self.service.check(s)
        if self.reserve is not None:
            self.reserve.check(s)

    def check_invariants(self) -> None:
        self._check(self.s)

    # ------------------------------------------------------------ queries
    def summary(self) -> dict:
        s = self.s
        ops = s["ops"].values()
        summary = {
            "chain": self.chain, "step": s["step"], "head": s["head"], "version": s["version"],
            "rounds": s["rounds"], "last_slot": s["last_slot"], "skipped_slots": s["skipped_slots"],
            "issued": s["issued"], "unissued": s["unissued"], "scheduled": s["scheduled"],
            "max_supply": self.params.max_supply,
            "available": sum(o["available"] for o in ops), "locked": sum(o["locked"] for o in ops),
            "claimed": s["claimed"], "pool": s["pool"],
            "fee_backlog": sum(st["fee_ready"] for st in s["seats"].values()),
            "absorbed_fees": s["absorbed_fees"], "burned": 0,
            "confiscated": sum(o["penalty"] for o in ops), "recycled": sum(o["recycled"] for o in ops),
            "current_reward": reward(max(0, s["last_slot"] + 1)),
            "banned": sorted(op for op, o in s["ops"].items() if o["status"] == BANNED),
            "active": sum(o["status"] == ACTIVE for o in ops),
            "candidates": sum(o["status"] == CANDIDATE for o in ops),
            "maturity_target": self.target(s),
        }
        if self.ocgp is not None:
            summary["ocgp"] = self.ocgp.summary(s)
        if self.service is not None:
            summary["service_pool"] = self.service.summary(s)
        if self.reserve is not None:
            summary["reserve"] = self.reserve.summary(s)
        if self.params.weighted_rewards:
            p = self.params
            summary["reward_policy"] = {"model": p.reward_model, "guardian_weight": p.guardian_weight,
                                        "full_node_weight": 1, "guardian_floor_percent": p.guardian_floor_percent,
                                        "full_task_limit": p.full_task_limit,
                                        "registered_full_operators": len(self.pool(s)),
                                        "last": s["last_reward_budget"]}
        return summary

    def state_root(self) -> str:
        parts = {}
        for field in ("ops", "lineage", "convictions"):
            acc = H([M.PROTOCOL, "registry-state-index", field])
            for key, entry in sorted(self.s[field].items()):
                acc = H([acc, key, entry])
            parts[field] = acc
        header = {k: v for k, v in self.s.items() if k not in parts}
        return H([M.PROTOCOL, "registry-state-v2", header, parts])

    def check_coin_body(self, obj: str, body, value: str) -> None:
        """A carried coin value must be a valid transaction spending ``obj``."""
        require(coins.check_tx(body, self.chain) == value, "carried transaction value")
        require(any(type(c) is dict and c.get("id") == obj for c in body["inputs"]),
                "carried transaction does not spend this coin")

    def op_of_key(self, key: str):
        x = self.s["lineage"].get(key)
        return None if x is None else x[0]
