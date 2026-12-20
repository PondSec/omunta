"""Independent integer monetary replay of verified cooperative records.

Membership effects come from the certificate-validating caller. Monetary
fields and expected balance changes are recomputed by the reference accountant.
"""
from collections import Counter

from ..core.codec import require
from ..core.params import AQ7_BATCH_PROFILE, POCC_PROFILES
from .accounting import Accounts
from .dynamic import DynamicAccounts
from ..ocgp.messages import application_hash


class CooperativeAccounts(DynamicAccounts):
    def __init__(self, genesis):
        super().__init__(genesis)
        require(self.p["profile"] in ("v23-cooperative", "v24-open", "v24-objective", "v25-secure", "v26-decentralized", "v28-q7", "v32-adaptive-q7", "v32-service-rotation", AQ7_BATCH_PROFILE, *POCC_PROFILES),
                "requires cooperative history")
        self.previous_occupants = self.occupant.copy()
        self.application_keys = {}
        # v0.24 open service pool, replayed independently of ocgp/service.py
        self.open_service = self.p["profile"] in ("v24-open", "v24-objective", "v25-secure", "v26-decentralized", "v28-q7", "v32-adaptive-q7", "v32-service-rotation", AQ7_BATCH_PROFILE, *POCC_PROFILES)
        # Which guardians are in a transitional mandate is a membership fact
        # (certified by the caller, like seat changes); the reduced amount is
        # recomputed here from the genesis-pinned percentage.
        if self.open_service:
            self.upgrade_until = None
            self.svc_active = sorted(self.full)
            self.svc_since = dict.fromkeys(self.full, 0)
            self.svc_queue = []           # [op, expires]
            self.svc_misses = {op: 0 for op in self.full}
            self.participants = lambda r: sorted(self.svc_active)

    def issue(self, rnd):
        if not self.open_service:
            return super().issue(rnd)
        r = self.round
        full = sorted(self.svc_active)
        count = min(self.p["full_task_limit"], len(full)) if self.step else 0
        selected = sorted(full[(r * count + i) % len(full)] for i in range(count)) if count else []
        super().issue(rnd)
        delivered = self.delivered_operators(rnd)
        rounds = self.round                       # already incremented, as in the registry
        if self.upgrade_until == -1:
            self.upgrade_until = rnd["issued_at"] + (48 * 3600 - 1) // self.p["round_seconds"] + 1
        for op in selected:
            if op not in delivered and self.upgrade_until is not None and rnd["issued_at"] < self.upgrade_until:
                continue
            if op not in self.svc_misses:
                continue
            self.svc_misses[op] = 0 if op in delivered else self.svc_misses[op] + 1
            if self.svc_misses[op] >= self.p["service_inactivity"]:
                self._svc_leave(op)
        self.svc_queue = [q for q in self.svc_queue if q[1] >= rounds]
        pace = self.p["service_admit_interval"]
        if (self.p["profile"] == "v32-service-rotation" and rounds % pace == 0
                and self.svc_queue and len(self.svc_active) == self.p["service_pool_max"]):
            first = min(self.svc_active, key=lambda k: (self.svc_since[k], k))
            self.svc_active.remove(first)
            self.svc_queue.append([first, rounds + len(self.svc_queue) * pace])
        if rounds % self.p["service_admit_interval"] == 0 and self.svc_queue \
                and len(self.svc_active) < self.p["service_pool_max"]:
            op = self.svc_queue.pop(0)[0]
            self.svc_active = sorted(self.svc_active + [op])
            self.svc_since[op] = rounds
            self.svc_misses.setdefault(op, 0)

    def _svc_leave(self, op):
        if op in self.svc_active:
            self.svc_active.remove(op)
        self.svc_queue = [q for q in self.svc_queue if q[0] != op]
        self.svc_since.pop(op, None)
        self.svc_misses.pop(op, None)

    def evidence_operator(self, key):
        for operator, keys in self.lineage.items():
            if key in keys:
                return operator
        raise ValueError("unrecognized historical evidence key")

    def apply(self, body, verified_effects):
        previous = self.occupant.copy()
        rnd = body["round"]
        if rnd is not None:
            # A proof from the previous configuration earns only for the
            # same operator still occupying that seat in the current one.
            service = [entry for entry in rnd["service"]
                       if self.previous_occupants[entry[0]] == self.occupant[entry[0]]]
            rnd = dict(rnd, service=service)
        self.transitional = set(((verified_effects or {}).get("round") or {}).get("transitional", ()))
        super().apply(dict(body, change=None, round=rnd))
        for proof in body["evidence"]:
            operator = self.evidence_operator(proof["key"])
            self.status[operator] = "banned"
            for seat, occupant in self.occupant.items():
                if occupant == operator:
                    self.occupant[seat] = None
        self.previous_occupants = previous
        change = body["change"]
        if change is None:
            return

        effect = verified_effects["change"]
        kind = change["kind"]
        require(kind == effect["kind"], "incorrect membership effect")
        if kind == "service_register":
            require(self.open_service, "service registration outside a v24 profile")
            from ..core import pq
            op = pq.key_id(change["registration"]["service_key"])
            require(op == effect["op"] and op not in self.balances, "service account replay")
            self.balances[op], self.locks[op] = Counter(), Counter()
            self.exit_until[op] = 0
            self.svc_queue.append([op, change["registration"]["expires"]])
            return
        if kind == "seal" and change.get("service_upgrade") == "grace-rejoin-v1":
            self.upgrade_until = -1
        if kind == "service_rejoin":
            op = effect["op"]
            require(op in self.balances and op not in self.svc_active
                    and all(q[0] != op for q in self.svc_queue), "rejoin account mismatch")
            self.svc_queue.append([op, change["registration"]["expires"]])
            return
        if kind == "service_exit":
            self._svc_leave(change["op"])
            return
        if kind == "apply":
            app = change["application"]
            self.application_keys[application_hash(body["chain"], app)] = app["keys"]["guardian"]
        elif kind == "admit":
            operator = effect["op"]
            if operator not in self.balances:
                self.balances[operator] = Counter()
                self.locks[operator] = Counter()
                self.exit_until[operator] = 0
            self.lineage.setdefault(operator, [self.application_keys[change["app"]]])
            self.status[operator] = "member"
        elif kind == "member":
            self.status[effect["op"]] = {
                "pause": "paused", "resume": "member", "withdraw": "withdrawn",
                "rotate-key": self.status[effect["op"]],
            }[change["action"]]
            if change["action"] == "rotate-key":
                self.lineage.setdefault(effect["op"], []).append(change["body"]["new_key"])
        elif kind == "handover":
            for seat, outgoing, incoming in effect["changes"]:
                require(self.occupant[seat] == outgoing and incoming in self.balances,
                        "unexpected seat transition")
                if outgoing is not None:
                    self.status[outgoing] = "member"
                self.status[incoming] = "active"
                self.occupant[seat] = incoming
            for seat, outgoing in effect.get("vacate", []):
                require(self.occupant[seat] == outgoing, "unexpected vacated seat")
                self.status[outgoing] = "member"
                self.occupant[seat] = None
        elif kind in ("retire", "evict"):
            self._change(change, body["step"])

    def compare(self, state):
        # The accountant's status is only used for deciding whether a seat
        # can receive a payment and whether a legacy liability tail applies.
        # Full certified membership validation belongs to the registry.
        Accounts.compare(self, state)
        for seat, occupant in self.occupant.items():
            require(state["seats"][seat]["occupant"] == occupant, "seat occupant mismatch")
