"""Self-verifying fraud proofs ("No Mercy").

Fraud is defined **only** by signature actions that an honest v0.19 signer
can never perform, because its persistent signer state forbids them:

* ``equivocation``: two votes with different values for the same
  (chain, object, step, view, phase);
* ``conflicting-commit``: two COMMIT votes with different values for the same
  (chain, object, step), in any views.

A legitimate view change produces different PREPARE / PRECOMMIT values in
*different* views; that is never fraud. Missing votes, late votes, crashes,
timeouts and network partitions are never fraud. An accusation without such a
pair of valid signatures has no effect whatsoever.

Evidence ids are independent of the (randomised) ML-DSA signature bytes and
of the order of the two votes, so the same offence is counted once.
"""
from __future__ import annotations

from . import messages as M, pq
from .certs import MAX_VIEW
from .codec import H, fields, hexstr, integer, require

VOTE_FIELDS = "chain obj step parent version config view phase value"
KINDS = ("equivocation", "conflicting-commit")


def _vote_ok(v: object) -> dict:
    require(fields(v, "vote sig"), "evidence vote fields")
    x = v["vote"]
    require(fields(x, VOTE_FIELDS), "evidence vote body")
    require(hexstr(x["chain"], 32) and hexstr(x["obj"], 32) and hexstr(x["parent"], 32)
            and hexstr(x["config"], 32) and hexstr(x["value"], 32), "evidence hashes")
    require(integer(x["step"]) and integer(x["version"]) and integer(x["view"], 0, MAX_VIEW)
            and x["phase"] in M.PHASES, "evidence vote scalars")
    return x


def message(x: dict) -> list:
    return M.vote(x["chain"], x["obj"], x["step"], x["parent"], x["version"], x["config"],
                  x["view"], x["phase"], x["value"])


def classify(a: dict, b: dict) -> str | None:
    if a["chain"] != b["chain"] or a["obj"] != b["obj"] or a["step"] != b["step"]:
        return None
    if a["value"] == b["value"]:
        return None
    if a["phase"] == b["phase"] == "commit":
        return "conflicting-commit"
    if a["view"] == b["view"] and a["phase"] == b["phase"]:
        return "equivocation"
    return None


def preflight(proof: object, chain: str):
    """Cheap structural checks. This result never establishes an offence."""
    require(fields(proof, "key a b"), "evidence fields")
    key = proof["key"]
    require(pq.valid_public(key), "evidence key")
    a, b = _vote_ok(proof["a"]), _vote_ok(proof["b"])
    require(hexstr(proof["a"]["sig"], pq.DSA_SIG) and hexstr(proof["b"]["sig"], pq.DSA_SIG),
            "evidence signature format")
    require(a["chain"] == chain, "evidence for another chain")
    kind = classify(a, b)
    require(kind is not None, "not a forbidden vote pair (view changes and late votes are not fraud)")
    return key, a, b, kind


def verify(proof: object, chain: str) -> dict:
    """Return {key, id, kind, obj, step, versions}; raise Reject if invalid."""
    key, a, b, kind = preflight(proof, chain)
    require(pq.verify(key, message(a), proof["a"]["sig"]), "first evidence signature invalid")
    require(pq.verify(key, message(b), proof["b"]["sig"]), "second evidence signature invalid")
    eid = H([M.PROTOCOL, "evidence", kind, key, a["obj"], a["step"], *sorted((H(message(a)), H(message(b))))])
    return {"key": key, "id": eid, "kind": kind, "obj": a["obj"], "step": a["step"],
            "versions": sorted({a["version"], b["version"]})}


def make(key: str, vote_a: dict, sig_a: str, vote_b: dict, sig_b: str) -> dict:
    return {"key": key, "a": {"vote": dict(vote_a), "sig": sig_a}, "b": {"vote": dict(vote_b), "sig": sig_b}}
