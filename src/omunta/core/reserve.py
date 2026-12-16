"""Exclusive reserve obligations (profile ``v25-secure``, consensus code).

Problem closed here (found in the v0.24 analysis): the 46 % reserve of a
guardian matures bucket by bucket after ``lock_rounds``. A bucket could be
released between a fraudulent signature and the certified conviction, and
one reserve could be counted as collateral for any number of signatures at
the same time. v0.25 adds a deterministic obligation book:

* An **obligation** binds a fixed amount of an operator's locked reserve to
  "every signature this credential makes in signing epoch ``e``". Epochs are
  ``obligation_rounds`` certified rounds long. The proof deadline is the end
  of the epoch plus ``evidence_window`` rounds.
* At each epoch boundary every active guardian gets an obligation for the new
  epoch; a credential that becomes active by handover gets one for the rest
  of the current epoch. The bound amount is the operator's whole
  **unallocated** reserve at that moment (``locked - bound``). Reserve
  already bound to an earlier, still open obligation is never counted again:
  obligations are exclusive.
* A matured reserve bucket is released only as far as ``locked - bound``
  allows. The rest stays locked ("pending release") until the obligations
  that bind it reach their deadline. Release therefore needs both the
  original lock period *and* every bound proof deadline.
* A certified conviction (No Mercy, ``registry._ban``) confiscates the whole
  locked reserve as before and closes every open obligation of the operator
  as ``confiscated``. A closed obligation never changes again, so double
  release and double confiscation are impossible.
* Obligations follow the credential id (``op``), not the key: key rotation,
  mandate end, retirement and eviction leave them untouched until their
  deadline.

The book never creates, moves or destroys atoms. It only restricts when
locked atoms may become available. Reserve size gives no vote, no seat and
no selection weight; nothing in consensus reads it except this release rule.
"""
from __future__ import annotations

from .codec import H, hexstr, integer, require
from . import messages as M

DOMAIN = "OMUNTA/v0.25/reserve-obligation"
VERSION = "0.25"
OPEN, RELEASED, CONFISCATED = "open", "released", "confiscated"
MAX_RECENT = 64
OB_FIELDS = ("id", "chain", "op", "generation", "object", "amount", "epoch", "created", "step",
             "earliest_release", "deadline", "status", "version")


def initial(chain: str) -> dict:
    return {"open": {}, "bound": {}, "recent": [],
            "acc": H([M.PROTOCOL, DOMAIN, "closed", chain]),
            "counters": {"created": 0, "released": 0, "confiscated": 0, "created_atoms": 0,
                         "released_atoms": 0, "confiscated_atoms": 0, "matured_atoms": 0,
                         "deferred_releases": 0}}


def obligation_id(chain: str, op: str, epoch: int, generation: int, step: int) -> str:
    return H([M.PROTOCOL, DOMAIN, "id", chain, op, epoch, generation, step])


def signing_object(chain: str, op: str, epoch: int, version: int, parent: str) -> str:
    """The referenced object: all signatures of ``op`` in ``epoch``, anchored
    at the registry head and configuration version at creation time."""
    return H([M.PROTOCOL, DOMAIN, "signatures", chain, op, epoch, version, parent])


class ReserveBook:
    def __init__(self, reg):
        self.reg = reg
        self.chain = reg.chain
        self.L = reg.params.obligation_rounds
        self.W = reg.params.evidence_window

    # ----------------------------------------------------------- queries
    def bound(self, s: dict, op: str) -> int:
        return s["reserve"]["bound"].get(op, 0)

    def unallocated(self, s: dict, op: str) -> int:
        return s["ops"][op]["locked"] - self.bound(s, op)

    def releasable(self, s: dict, op: str, amount: int) -> int:
        """Part of a matured bucket that may leave the reserve now."""
        return max(0, min(amount, self.unallocated(s, op)))

    def generation(self, s: dict, op: str) -> int:
        o = s.get("ocgp")
        if o is not None and op in o["members"]:
            return o["members"][op]["mandates"]
        return 0

    # --------------------------------------------------------- transitions
    def create(self, s: dict, op: str, rounds: int, step: int) -> dict:
        """Bind the operator's unallocated reserve to its signatures in the
        epoch containing round ``rounds``."""
        b = s["reserve"]
        epoch = rounds // self.L
        end = (epoch + 1) * self.L
        deadline = end + self.W
        generation = self.generation(s, op)
        oid = obligation_id(self.chain, op, epoch, generation, step)
        require(oid not in b["open"], "obligation already exists")
        amount = self.unallocated(s, op)
        require(amount >= 0, "negative unallocated reserve")
        ob = {"id": oid, "chain": self.chain, "op": op, "generation": generation,
              "object": signing_object(self.chain, op, epoch, s["version"], s["head"]),
              "amount": amount, "epoch": epoch, "created": rounds, "step": step,
              "earliest_release": deadline + 1, "deadline": deadline, "status": OPEN, "version": VERSION}
        b["open"][oid] = ob
        if amount:
            b["bound"][op] = b["bound"].get(op, 0) + amount
        b["counters"]["created"] += 1
        b["counters"]["created_atoms"] += amount
        return ob

    def _close(self, s: dict, oid: str, status: str, round_: int, evidence: str | None = None) -> None:
        b = s["reserve"]
        ob = b["open"].pop(oid)
        require(ob["status"] == OPEN, "obligation closed twice")
        op, amount = ob["op"], ob["amount"]
        if amount:
            left = b["bound"][op] - amount
            require(left >= 0, "bound reserve underflow")
            if left:
                b["bound"][op] = left
            else:
                del b["bound"][op]
        closed = dict(ob, status=status, closed=round_)
        if evidence is not None:
            closed["evidence"] = evidence
        key = "released" if status == RELEASED else "confiscated"
        b["counters"][key] += 1
        b["counters"][key + "_atoms"] += amount
        b["acc"] = H([b["acc"], closed])
        b["recent"].append(closed)
        del b["recent"][:-MAX_RECENT]

    def finalize(self, s: dict, round_: int) -> list:
        """Release every open obligation whose proof deadline has passed."""
        done = [oid for oid, ob in sorted(s["reserve"]["open"].items()) if ob["deadline"] < round_]
        for oid in done:
            self._close(s, oid, RELEASED, round_)
        return done

    def confiscate(self, s: dict, op: str, evidence: str) -> int:
        """Close every open obligation of a convicted operator. Returns the
        bound atoms (part of the locked reserve the registry confiscates)."""
        total = 0
        for oid in sorted(oid for oid, ob in s["reserve"]["open"].items() if ob["op"] == op):
            total += s["reserve"]["open"][oid]["amount"]
            self._close(s, oid, CONFISCATED, s["rounds"], evidence)
        return total

    def on_round(self, s: dict, step: int) -> list:
        """After ``s["rounds"]`` was incremented: open the next epoch."""
        r = s["rounds"]
        if r % self.L:
            return []
        out = []
        for seat in self.reg.geometry.seats:
            op = s["seats"][seat]["occupant"]
            if op is not None and s["ops"][op]["status"] == "active":
                out.append(self.create(s, op, r, step)["id"])
        return out

    def on_activation(self, s: dict, op: str, step: int) -> str:
        """A credential took a seat in the middle of an epoch."""
        return self.create(s, op, s["rounds"], step)["id"]

    # ---------------------------------------------------------- invariants
    def check(self, s: dict) -> None:
        b = s["reserve"]
        bound = {}
        for oid, ob in b["open"].items():
            require(tuple(sorted(ob)) == tuple(sorted(OB_FIELDS)) and ob["id"] == oid and ob["status"] == OPEN,
                    "obligation record")
            require(hexstr(ob["op"], 32) and integer(ob["amount"]) and ob["deadline"] >= ob["created"]
                    and ob["earliest_release"] == ob["deadline"] + 1, "obligation fields")
            require(s["ops"][ob["op"]]["status"] != "banned", "open obligation of a banned operator")
            bound[ob["op"]] = bound.get(ob["op"], 0) + ob["amount"]
        require({k: v for k, v in bound.items() if v} == b["bound"], "bound reserve index")
        for op, amount in bound.items():
            require(0 <= amount <= s["ops"][op]["locked"], "bound reserve exceeds locked reserve")
        c = b["counters"]
        require(c["created_atoms"] == c["released_atoms"] + c["confiscated_atoms"] + sum(bound.values()),
                "obligation atom conservation")
        require(c["created"] == c["released"] + c["confiscated"] + len(b["open"]), "obligation count conservation")
        require(len(b["recent"]) <= MAX_RECENT, "bounded obligation history")

    # ------------------------------------------------------------- views
    def summary(self, s: dict) -> dict:
        b = s["reserve"]
        r = s["rounds"]
        epoch = r // self.L
        current = {}
        for ob in b["open"].values():
            if ob["epoch"] == epoch:
                current[ob["op"]] = current.get(ob["op"], 0) + ob["amount"]
        pending = sum(v for o in s["ops"].values() for k, v in o["maturities"].items() if int(k) <= r)
        return {"obligation_rounds": self.L, "evidence_window": self.W, "epoch": epoch,
                "epoch_end": (epoch + 1) * self.L, "deadline_current": (epoch + 1) * self.L + self.W,
                "open": len(b["open"]), "bound": sum(b["bound"].values()),
                "current_epoch_bound": current, "pending_release": pending,
                "counters": dict(b["counters"]), "acc": b["acc"]}

    def obligations(self, s: dict, *, include_recent: bool = True) -> list:
        rows = sorted(s["reserve"]["open"].values(), key=lambda ob: (ob["deadline"], ob["id"]))
        if include_recent:
            rows = rows + list(s["reserve"]["recent"])
        return rows
