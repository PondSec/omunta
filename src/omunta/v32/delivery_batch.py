"""SCALE-001f: detached AQ7 custody receipts, isolated research only.

The assignment and roster must be computed locally from certified state.
Only the verified subset earns delivery credit. Missing work never earns it.
"""
from ..core import custody, pq, rewards
from ..core.codec import H, fields, hexstr, require
from .epochs import check_quorum

DOMAIN = "OMUNTA/v32/lab/custody-batch/1"


def statement(cfg, assignment, roster, receipts):
    tasks = assignment["tasks"]
    require(assignment["config"] == cfg.view.digest and hexstr(assignment["chain"], 32),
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
    return [DOMAIN, assignment["chain"], cfg.digest, H(assignment), len(receipts), H(receipts)]


def verified_operators(cfg, assignment, roster, receipts, acknowledgments):
    message = statement(cfg, assignment, roster, receipts)
    check_quorum(cfg, acknowledgments, message, "delivery batch")
    return tuple(receipt["op"] for receipt in receipts)
