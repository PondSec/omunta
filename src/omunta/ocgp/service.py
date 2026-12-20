"""Certified open service pool (profiles ``v24-open`` and ``v24-objective``).

v0.23 paid Full Node service only to a roster pinned in the genesis. Here a
completely new participant can join after the network started, without
capital and without any central approval:

1. generate a service key and a payout key (``omunta keygen``),
2. synchronise the chain,
3. sign a registration bound to the chain and a recent certified head,
4. any guardian includes it as a certified ``service_register`` change,
5. the registration waits in a bounded FIFO queue and becomes active at the
   pinned admission pace (``service_admit_interval`` rounds per admission,
   ``service_pool_max`` active members),
6. active members receive the existing individually bound custody tasks,
7. each delivery needs a dual-floor quorum of guardian acknowledgments and is
   paid at most once per (slot, member) from the fixed Full Node budget,
8. the certified counters ``assigned``/``service`` are the service record a
   later guardian application can reference (``ocgp/state.py``).

What this does *not* do:

* It is not Sybil resistance. One operator can register many keys. Extra
  keys never create extra emission (the Full Node budget of a round depends
  only on ``min(full_task_limit, pool size)``) and never a vote, but they do
  take a larger share of the fixed budget and of queue positions.
* A registration costs nothing, so the queue can be filled by spam. The queue
  is bounded and expires; honest registrants may wait. This is documented as
  an open problem, not solved by hidden capital or work requirements.

Membership changes only by certified steps. Missing assignments
(``service_inactivity`` consecutive) move a member out of the active pool
without any penalty; the account and its balances stay claimable.
"""
from __future__ import annotations

from ..core import pq
from ..core.codec import H, fields, hexstr, integer, require

DOMAIN = "OMUNTA/v0.24/service"
PENDING, SERVING, EXITED = "service-pending", "full-reward", "service-exited"
KINDS = ("service_register", "service_exit", "service_rejoin")
MAX_LABEL = 64


def registration_message(chain: str, body: dict) -> list:
    return [DOMAIN, "register", chain, body]


def rejoin_message(chain, body):
    return [DOMAIN, "rejoin-v1", chain, body]


def exit_message(chain: str, op: str, step: int) -> list:
    return [DOMAIN, "exit", chain, op, step]


def registration_id(chain: str, body: dict) -> str:
    return H([DOMAIN, "registration-id", chain, body])


def initial(roster: dict) -> dict:
    """Genesis roster members start active at round 0 under the same rules as
    everybody else (inactivity applies to them too; no permanent privilege)."""
    return {"active": sorted(roster), "queue": [], "misses": {op: 0 for op in roster},
            "counters": {"registered": 0, "admitted": len(roster), "expired": 0, "inactive": 0, "exited": 0}}


class ServicePool:
    def __init__(self, reg):
        self.reg = reg
        self.p = reg.params
        self.chain = reg.chain

    # ------------------------------------------------------------ queries
    def pool(self, s: dict) -> dict:
        sp = s["service_pool"]
        return {op: s["ops"][op]["keys"][-1][0] for op in sp["active"]}

    def head_at(self, s: dict, step: int):
        """Certified head at ``step``. ``vote_contexts[k]`` holds the parent
        (head before) of step ``k``; the history is immutable."""
        if step == s["step"]:
            return s["head"]
        if 0 <= step < min(s["step"], len(self.reg.vote_contexts)):
            return self.reg.vote_contexts[step][1]
        return None

    # ------------------------------------------------------------ changes
    def change(self, s: dict, ch: dict, step: int) -> dict:
        require(ch.get("kind") in KINDS, "service change kind")
        return getattr(self, "_" + ch["kind"][len("service_"):])(s, ch, step)

    def _register(self, s, ch, step):
        require(fields(ch, "kind registration sigs"), "registration fields")
        b = ch["registration"]
        require(fields(b, "service_key payout_key label step head expires"), "registration body")
        sk, pk = b["service_key"], b["payout_key"]
        require(pq.valid_public(sk) and pq.valid_public(pk) and sk != pk, "registration keys")
        require(sk not in s["lineage"] and pk not in s["lineage"], "key was used before (no reuse of identities)")
        require(type(b["label"]) is str and len(b["label"]) <= MAX_LABEL and b["label"].isprintable(), "label")
        require(integer(b["step"]) and s["step"] - self.p.service_registration_window <= b["step"] <= s["step"],
                "registration must name a recent certified step")
        require(self.head_at(s, b["step"]) == b["head"], "registration bound to another history")
        require(integer(b["expires"], s["rounds"] + 1, s["rounds"] + 10 * self.p.election_interval),
                "registration expiry")
        msg = registration_message(self.chain, b)
        require(fields(ch["sigs"], "service payout"), "proof of possession")
        require(pq.verify(sk, msg, ch["sigs"]["service"]), "proof of possession of the service key")
        require(pq.verify(pk, msg, ch["sigs"]["payout"]), "proof of possession of the payout key")
        sp = s["service_pool"]
        require(len(sp["queue"]) < self.p.service_queue_max, "service queue full (resource bound)")
        if self.p.profile == "v32-service-rotation":
            # Registration takes effect after the current round's admission.
            interval = self.p.service_admit_interval
            due = (s["rounds"] // interval + len(sp["queue"]) + 1) * interval
            require(b["expires"] >= due, "expires before guaranteed admission")
        op = pq.key_id(sk)
        require(op not in s["ops"], "service account exists")
        d = {"seat": None, "region": None, "label": b["label"] or "Full Node", "tags": (), "guardian_key": sk,
             "payout_key": pk, "p2p_key": sk, "endpoint": None}
        s["ops"][op] = self.reg._new_op(d, PENDING, s["rounds"])
        s["ops"][op]["assigned"] = 0
        s["lineage"][sk] = [op, "full-service"]
        s["lineage"][pk] = [op, "payout"]
        sp["queue"].append([op, s["rounds"], b["expires"]])
        sp["counters"]["registered"] += 1
        return {"kind": "service_register", "new_keys": False, "config": False, "op": op}

    def _rejoin(self, s, ch, step):
        sp = s["service_pool"]
        require(self.reg.fee_proofs is not None and "upgrade_until" in sp, "rejoin disabled")
        require(fields(ch, "kind registration sigs"), "rejoin fields")
        b = ch["registration"]
        require(fields(b, "service_key payout_key step head expires"), "rejoin body")
        require(integer(b["step"]) and b["step"] == step and b["head"] == s["head"],
                "rejoin requires current certified head")
        require(integer(b["expires"], s["rounds"] + 1, s["rounds"] + 10 * self.p.election_interval),
                "rejoin expiry")
        sk, pk = b["service_key"], b["payout_key"]
        require(pq.valid_public(sk) and pq.valid_public(pk), "rejoin keys")
        op = pq.key_id(sk)
        o = s["ops"].get(op)
        require(o is not None and o["status"] == EXITED and o["keys"][-1][0] == sk
                and o["payout"] == pk, "requires exited service account and original keys")
        require(len(sp["queue"]) < self.p.service_queue_max, "service queue full")
        msg = rejoin_message(self.chain, b)
        require(fields(ch["sigs"], "service payout") and pq.verify(sk, msg, ch["sigs"]["service"])
                and pq.verify(pk, msg, ch["sigs"]["payout"]), "rejoin signatures")
        o["status"] = PENDING
        sp["queue"].append([op, s["rounds"], b["expires"]])
        return {"kind": "service_rejoin", "new_keys": False, "config": False, "op": op}

    def _exit(self, s, ch, step):
        require(fields(ch, "kind op step sig"), "service exit fields")
        op = ch["op"]
        require(hexstr(op, 32) and op in s["ops"] and ch["step"] == s["step"], "service exit target")
        o = s["ops"][op]
        require(o["status"] in (PENDING, SERVING), "not a pending or serving service account")
        require(pq.verify(o["keys"][-1][0], exit_message(self.chain, op, ch["step"]), ch["sig"]),
                "exit not signed by the service key")
        self._leave(s, op, "exited")
        return {"kind": "service_exit", "new_keys": False, "config": False, "op": op}

    def _leave(self, s, op, why):
        sp = s["service_pool"]
        o = s["ops"][op]
        if op in sp["active"]:
            sp["active"].remove(op)
        sp["queue"] = [q for q in sp["queue"] if q[0] != op]
        sp["misses"].pop(op, None)
        o["status"] = EXITED
        sp["counters"][why] += 1

    # ------------------------------------------------------------- rounds
    def on_round(self, s: dict, assigned: list, delivered: set) -> dict:
        """After the round's payments: track misses, expire the queue, admit.

        ``assigned``/``delivered`` are the members of this round's custody
        assignment and those with a certified delivery."""
        sp = s["service_pool"]
        r = s["rounds"]
        events = {"inactive": [], "admitted": [], "expired": []}
        if sp.get("upgrade_until") == -1:
            # First certified round following the one-time upgrade seal.
            sp["upgrade_until"] = s["last_issued_at"] + (172800 + self.p.round_seconds - 1) // self.p.round_seconds
        protected = s["last_issued_at"] < sp.get("upgrade_until", 0)
        for op in assigned:
            if op not in sp["misses"] or (protected and op not in delivered):
                continue
            sp["misses"][op] = 0 if op in delivered else sp["misses"][op] + 1
            if sp["misses"][op] >= self.p.service_inactivity:
                self._leave(s, op, "inactive")
                events["inactive"].append(op)
        keep = []
        for op, since, expires in sp["queue"]:
            if expires < r:
                s["ops"][op]["status"] = EXITED
                sp["counters"]["expired"] += 1
                events["expired"].append(op)
            else:
                keep.append([op, since, expires])
        sp["queue"] = keep
        interval = self.p.service_admit_interval
        if r % interval == 0 and sp["queue"]:
            if len(sp["active"]) >= self.p.service_pool_max:
                if self.p.profile != "v32-service-rotation":
                    return events
                # Rotate after settlement. Preserve balances and consecutive misses.
                old = min(sp["active"], key=lambda op: (s["ops"][op]["admitted_round"], op))
                sp["active"].remove(old)
                s["ops"][old]["status"] = PENDING
                sp["queue"].append([old, r, r + interval * len(sp["queue"])])
                events["rotated"] = [old]
            op = sp["queue"].pop(0)[0]
            s["ops"][op]["status"] = SERVING
            s["ops"][op]["admitted_round"] = r
            sp["active"] = sorted(sp["active"] + [op])
            sp["misses"].setdefault(op, 0)
            sp["counters"]["admitted"] += 1
            events["admitted"].append(op)
        return events

    # --------------------------------------------------------- invariants
    def check(self, s: dict) -> None:
        sp = s["service_pool"]
        require(sp["active"] == sorted(set(sp["active"])) and len(sp["active"]) <= max(
            self.p.service_pool_max, len(self.reg.full_operators)), "active service pool bound")
        require(len(sp["queue"]) <= self.p.service_queue_max, "service queue bound")
        for op in sp["active"]:
            require(s["ops"][op]["status"] == SERVING and op in sp["misses"], "active member status")
        queued = [q[0] for q in sp["queue"]]
        require(len(queued) == len(set(queued)) and not set(queued) & set(sp["active"]), "queue disjoint")
        for op in queued:
            require(s["ops"][op]["status"] == PENDING, "queued member status")

    def summary(self, s: dict) -> dict:
        sp = s["service_pool"]
        return {"active": len(sp["active"]), "queue": len(sp["queue"]),
                "queue_head": [q[0] for q in sp["queue"][:8]], "counters": dict(sp["counters"]),
                "pool_max": self.p.service_pool_max, "queue_max": self.p.service_queue_max,
                "admit_interval": self.p.service_admit_interval,
                "inactivity": self.p.service_inactivity}


def account_view(led, op: str) -> dict | None:
    """Public view of one service account (API and operator GUI)."""
    s = led.reg.s
    o = s["ops"].get(op)
    if led.reg.service is None or o is None or "assigned" not in o:
        return None
    sp = s["service_pool"]
    queue = [q[0] for q in sp["queue"]]
    p = led.params
    from .launch_age import member_rounds
    record = led.reg.ocgp.service_record(s, op)
    linked = [cid for cid, m in s["ocgp"]["members"].items() if m.get("service_op") == op]
    return {
        "op": op, "status": o["status"], "label": o["label"],
        "rejoin_enabled": led.reg.fee_proofs is not None and "upgrade_until" in sp,
        "grace_until_exclusive": sp.get("upgrade_until"),
        "grace_active": "upgrade_until" in sp and (sp["upgrade_until"] == -1
                         or s["last_issued_at"] < sp["upgrade_until"]),
        "queue_position": queue.index(op) + 1 if op in queue else None,
        "misses": sp["misses"].get(op), "inactivity_limit": p.service_inactivity,
        "assigned": o["assigned"], "delivered": o["service"],
        "balances": {k: o[k] for k in ("available", "locked", "minted", "claimed", "earned")},
        "maturities": o["maturities"],
        "qualification": {"min_tasks": p.qualification_min_tasks, "min_percent": p.qualification_percent,
                          "min_member_rounds": member_rounds(led.reg.chain, p, s["rounds"]),
                          "delivered": record["delivered"], "assigned": record["assigned"],
                          "meets_service_record": led.reg.ocgp.service_record_ok(s, op),
                          "linked_credentials": linked},
        "note": "Service rights never give a guardian vote. A guardian seat needs a separate application."}
