"""Opt-in archive-only research profile for referencing certified fee proofs.

A reference is an encoding of a full commit proof, never a substitute for
checking one. Its dictionary is derived solely from previously applied
registry records, in certified order. No peer fetch or local Coin ordering.
"""
import os

from .codec import H, decode, encode, fields, require

MAX_ENTRIES = 128
MAX_BYTES = 24 * 1024 * 1024


def enabled(chain):
    return os.environ.get("OMUNTA_RESEARCH_SEAL_REFS") == chain


def _claim(qc):
    return encode([qc[k] for k in ("obj", "step", "parent", "version", "view", "phase", "value")])


class FeeProofs:
    def __init__(self):
        self.by_coin = {}
        self.total = 0

    def observe(self, fees, version):
        # Called after certified apply, including replay. Keep the first
        # bounded prefix only. Old versions are never used by a new freeze.
        for fee in fees:
            for qc in fee["certs"]:
                if len(self.by_coin) >= MAX_ENTRIES:
                    return
                if qc["version"] != version or qc["phase"] != "commit":
                    continue
                proof = {"qc": qc, "body": fee["tx"]}
                raw = encode(proof)
                if self.total + len(raw) > MAX_BYTES or qc["obj"] in self.by_coin:
                    continue
                self.by_coin[qc["obj"]] = (H(proof), raw, _claim(qc))
                self.total += len(raw)

    def reference(self, obj, qc):
        entry = self.by_coin.get(obj)
        if entry is None:
            return None
        digest, _, claim = entry
        if _claim(qc) == claim:
            return {"fee_proof": digest}
        return None

    def resolve(self, claim, ref):
        require(type(claim) is list and len(claim) == 7 and type(claim[0]) is str
                and claim[5] == "commit", "reference requires a commit claim")
        entry = self.by_coin.get(claim[0])
        require(entry is not None and fields(ref, "fee_proof") and ref["fee_proof"] == entry[0],
                "unknown certified fee proof")
        require(encode(claim) == entry[2], "fee proof claim mismatch")
        return entry[1]

    def expand(self, claim, ref):
        return decode(self.resolve(claim, ref))
