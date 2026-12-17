"""HEAL-001d lab only. Certify a complete ordered projection of finalized
(coin, txid) pairs. Never substitute this for a QC in the live ledger.
The caller supplies the pinned genesis, verified epoch configuration and head.
"""
from ..core.codec import H, hexstr, integer, require
from .epochs import check_quorum

DOMAIN = "OMUNTA/v32/lab/heal-decisions/1"
MAX_DECISIONS = 4096


def statement(chain, cfg, height, head, decisions):
    require(hexstr(chain, 32) and hexstr(head, 32) and integer(height), "checkpoint context")
    require(type(decisions) is list and 1 <= len(decisions) <= MAX_DECISIONS, "batch size")
    previous = ""
    for entry in decisions:
        require(type(entry) is list and len(entry) == 2, "decision")
        coin, txid = entry
        require(hexstr(coin, 32) and hexstr(txid, 32), "decision ids")
        require(coin > previous, "duplicate or unordered coin")
        previous = coin
    return [DOMAIN, chain, cfg.digest, cfg.epoch, height, head, len(decisions), H(decisions)]


def verify(chain, cfg, height, head, decisions, signatures):
    """Return an immutable projection only after full AQ7 verification."""
    message = statement(chain, cfg, height, head, decisions)
    check_quorum(cfg, signatures, message, "decision batch")
    return tuple(map(tuple, decisions))
