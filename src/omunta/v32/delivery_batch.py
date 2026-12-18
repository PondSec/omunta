"""SCALE-001f: detached AQ7 custody receipts for research profiles.

The assignment and roster must be computed locally from certified state.
Only the verified subset earns delivery credit. Missing work never earns it.
"""
from ..core import aq7, custody, pq, rewards
from ..core.certs import ConfigView, check_sigs
from ..core.codec import H, fields, hexstr, require
from ..core.quorum import AQ7

DOMAIN = "OMUNTA/v32/lab/custody-batch/1"
REGISTRY_DOMAIN = "OMUNTA/v32/registry/custody-batch/1"


def _check_receipts(config, assignment, roster, receipts):
    tasks = assignment["tasks"]
    require(assignment["config"] == config and hexstr(assignment["chain"], 32),
            "assignment context")
    require(type(receipts) is list and 0 < len(receipts) <= len(tasks) <= rewards.MAX_TASKS,
            "receipt count")
    previous = ""
    for receipt in receipts:
        require(fields(receipt, "op content signature"), "receipt fields")
        op = receipt["op"]
        require(hexstr(op, 32) and op in tasks and op in roster and op > previous,
                "assignment or order")
        previous = op
        message = custody.message(assignment, op, receipt["content"])
        require(pq.verify(roster[op], message, receipt["signature"]), "delivery signature")


def statement(cfg, assignment, roster, receipts):
    _check_receipts(cfg.view.digest, assignment, roster, receipts)
    return [DOMAIN, assignment["chain"], cfg.digest, H(assignment), len(receipts), H(receipts)]


def verified_operators(cfg, assignment, roster, receipts, acknowledgments):
    from .epochs import check_quorum

    message = statement(cfg, assignment, roster, receipts)
    check_quorum(cfg, acknowledgments, message, "delivery batch")
    return tuple(receipt["op"] for receipt in receipts)


def registry_statement(chain: str, cfg: ConfigView, assignment, roster, receipts):
    """Commit to a locally derived assignment under a pinned AQ7 genesis."""
    require(assignment["chain"] == chain and cfg.geometry.rule == AQ7, "AQ7 delivery chain or rule")
    _check_receipts(cfg.digest, assignment, roster, receipts)
    return [REGISTRY_DOMAIN, chain, cfg.digest, H(assignment), len(receipts), H(receipts)]


def registry_operators(chain: str, cfg: ConfigView, assignment, roster, receipts, acknowledgments):
    message = registry_statement(chain, cfg, assignment, roster, receipts)
    signers = check_sigs(cfg, acknowledgments, message)
    require(cfg.geometry.satisfied(signers), "delivery batch quorum")
    return tuple(receipt["op"] for receipt in receipts)


class Collector:
    """One locally verified candidate batch and one acknowledgment per seat."""

    def __init__(self, chain: str, cfg: ConfigView, assignment, roster, receipts):
        self.message = registry_statement(chain, cfg, assignment, roster, receipts)
        self.digest = H(self.message)
        self.cfg = cfg
        self.receipts = receipts
        self.acknowledgments = {}
        self.closed = False
        self.counts = [0] * len(cfg.geometry.regions)
        self.region_index = {seat: i for i, (_, seats) in enumerate(cfg.geometry.regions) for seat in seats}

    def add(self, seat, signature):
        require(type(seat) is str and seat in self.cfg.eligible, "delivery batch signer")
        if self.closed or seat in self.acknowledgments:
            return None
        require(pq.verify(self.cfg.key_of[seat], self.message, signature), "delivery batch signature")
        self.acknowledgments[seat] = signature
        self.counts[self.region_index[seat]] += 1
        if not aq7.accept(self.counts, self.cfg.geometry.per_region):
            return None
        self.closed = True
        return {"receipts": self.receipts,
                "acknowledgments": [[seat, sig] for seat, sig in sorted(self.acknowledgments.items())]}
