"""Independent integer monetary replay of verified cooperative records.

Membership effects come from the certificate-validating caller. Monetary
fields and expected balance changes are recomputed by the reference accountant.
"""
from collections import Counter

from ..core.codec import require
from .accounting import Accounts
from .dynamic import DynamicAccounts
from ..ocgp.messages import application_hash


class CooperativeAccounts(DynamicAccounts):
    def __init__(self, genesis):
        super().__init__(genesis)
        require(self.p["profile"] == "v23-cooperative", "requires cooperative history")
        self.previous_occupants = self.occupant.copy()
        self.application_keys = {}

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
        elif kind in ("retire", "evict"):
            self._change(change, body["step"])

    def compare(self, state):
        # The accountant's status is only used for deciding whether a seat
        # can receive a payment and whether a legacy liability tail applies.
        # Full certified membership validation belongs to the registry.
        Accounts.compare(self, state)
        for seat, occupant in self.occupant.items():
            require(state["seats"][seat]["occupant"] == occupant, "seat occupant mismatch")
