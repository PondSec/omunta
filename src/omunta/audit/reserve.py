"""Independent replay of v0.25 reserve obligations (profile ``v25-secure``).

Written against the rule text in docs/v25/DYNAMIC_RESERVE.md, without
importing ``core.reserve``. A Full Node (or anyone holding the certified
registry history) can recompute every obligation, every deferred release
and every confiscation and compare them with the registry state:

    auditor = ReserveAccounts(genesis)
    for record in history:              # certified steps, oldest first
        auditor.apply(record["body"], verified_effects)
        auditor.compare(registry_state)

Membership facts (who took which seat, who was convicted) come from the
certificate-validating caller exactly as in ``audit/cooperative.py``.
"""
from __future__ import annotations

from ..core.codec import H, require
from ..core.messages import PROTOCOL
from ..core.params import AQ7_BATCH_PROFILE, POCC_PROFILES
from .cooperative import CooperativeAccounts

TAG = "OMUNTA/v0.25/reserve-obligation"


class ReserveAccounts(CooperativeAccounts):
    def __init__(self, genesis):
        super().__init__(genesis)
        require(self.p["profile"] in ("v25-secure", "v26-decentralized", "v28-q7", "v32-adaptive-q7", "v32-service-rotation", AQ7_BATCH_PROFILE, *POCC_PROFILES), "requires a v25-secure, v26, v28-q7 or v32 history")
        self.chain = None
        self.L = self.p["obligation_rounds"]
        self.W = self.p["evidence_window"]
        self.mandates = {op: 1 for op in self.ids.values()}
        self.open = {}
        self.recent = []
        self.counts = dict(created=0, released=0, confiscated=0, created_atoms=0, released_atoms=0,
                           confiscated_atoms=0, matured_atoms=0, deferred_releases=0)
        self.acc = None
        self._ctx = None

    # ------------------------------------------------------------- helpers
    def credit(self, op, kind, value):
        """46 % cumulative lock with the genesis lock horizon (an accelerated
        v25 lab may shorten it); buckets of lock_rounds // 180 rounds."""
        b = self.balances[op]
        b[kind] += value
        b["earned"] += value
        delta = b["earned"] * 46 // 100 - (b["earned"] - value) * 46 // 100
        b["locked"] += delta
        b["available"] += value - delta
        if delta:
            size = max(1, self.lock_rounds // 180)
            self.locks[op][str(-(-(self.round + self.lock_rounds) // size) * size)] += delta

    def bound(self, op):
        return sum(ob["amount"] for ob in self.open.values() if ob["op"] == op)

    def _open(self, op, rounds):
        parent, version, step, chain = self._ctx
        epoch = rounds // self.L
        deadline = (epoch + 1) * self.L + self.W
        generation = self.mandates.get(op, 0)
        oid = H([PROTOCOL, TAG, "id", chain, op, epoch, generation, step])
        amount = self.balances[op]["locked"] - self.bound(op)
        require(amount >= 0 and oid not in self.open, "obligation replay")
        self.open[oid] = {"id": oid, "chain": chain, "op": op, "generation": generation,
                          "object": H([PROTOCOL, TAG, "signatures", chain, op, epoch, version, parent]),
                          "amount": amount, "epoch": epoch, "created": rounds, "step": step,
                          "earliest_release": deadline + 1, "deadline": deadline, "status": "open",
                          "version": "0.25"}
        self.counts["created"] += 1
        self.counts["created_atoms"] += amount

    def _close(self, oid, status, rounds, evidence=None):
        ob = self.open.pop(oid)
        closed = dict(ob, status=status, closed=rounds)
        if evidence is not None:
            closed["evidence"] = evidence
        kind = "released" if status == "released" else "confiscated"
        self.counts[kind] += 1
        self.counts[kind + "_atoms"] += ob["amount"]
        self.acc = H([self.acc, closed])
        self.recent = (self.recent + [closed])[-64:]

    # -------------------------------------------------------------- replay
    def apply(self, body, verified_effects):
        if self.acc is None:
            self.acc = H([PROTOCOL, TAG, "closed", body["chain"]])
        self._ctx = (body["parent"], body["version"], body["step"], body["chain"])
        convicted = {c["op"]: c["evidence"] for c in (verified_effects or {}).get("convictions", [])}
        for proof in body["evidence"]:
            op = self.evidence_operator(proof["key"])
            for oid in sorted(k for k, ob in self.open.items() if ob["op"] == op):
                self._close(oid, "confiscated", self.round, convicted.get(op))
        super().apply(body, verified_effects)
        change = body["change"]
        if change is not None and change["kind"] == "handover":
            for seat, outgoing, incoming in verified_effects["change"]["changes"]:
                self.mandates[incoming] = self.mandates.get(incoming, 0) + 1
                self._open(incoming, self.round)

    def issue(self, rnd):
        r = self.round
        for oid in sorted(k for k, ob in self.open.items() if ob["deadline"] < r):
            self._close(oid, "released", r)
        super().issue(rnd)
        if self.round % self.L == 0:
            for seat in self.seats:
                op = self.occupant.get(seat)
                if op is not None and op not in self.banned and self.status.get(op) == "active":
                    self._open(op, self.round)

    def _release(self, op, buckets, r):
        for k in sorted((k for k in buckets if int(k) <= r), key=int):
            amount = buckets[k]
            free = max(0, min(amount, self.balances[op]["locked"] - self.bound(op)))
            if free < amount:
                self.counts["deferred_releases"] += 1
            if free == amount:
                del buckets[k]
            elif free:
                buckets[k] = amount - free
            self.balances[op]["locked"] -= free
            self.balances[op]["available"] += free
            self.counts["matured_atoms"] += free

    def compare(self, state):
        super().compare(state)
        book = state["reserve"]
        require(book["open"] == self.open, "open obligations mismatch")
        require(book["counters"] == self.counts, "obligation counters mismatch")
        require(book["acc"] == self.acc, "closed obligation accumulator mismatch")
        require(book["recent"] == self.recent, "recent obligations mismatch")
        bound = {}
        for ob in self.open.values():
            if ob["amount"]:
                bound[ob["op"]] = bound.get(ob["op"], 0) + ob["amount"]
        require(book["bound"] == bound, "bound reserve mismatch")
