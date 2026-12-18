"""HEAL-001d lab only. Certify a complete ordered projection of finalized
(coin, txid) pairs. Never substitute this for a QC in the live ledger.
The caller supplies the pinned genesis, verified epoch configuration and head.
"""
from ..core.codec import H, MAX_ITEMS, hexstr, integer, require
from .epochs import check_quorum

DOMAIN = "OMUNTA/v32/lab/heal-decisions/1"
MANIFEST_DOMAIN = "OMUNTA/v32/lab/heal-decision-manifest/1"
MAX_DECISIONS = 4096


def _batch_digest(decisions):
    require(type(decisions) is list and 1 <= len(decisions) <= MAX_DECISIONS, "batch size")
    previous = ""
    for entry in decisions:
        require(type(entry) is list and len(entry) == 2, "decision")
        coin, txid = entry
        require(hexstr(coin, 32) and hexstr(txid, 32), "decision ids")
        require(coin > previous, "duplicate or unordered coin")
        previous = coin
    return H(decisions)


def statement(chain, cfg, height, head, decisions):
    require(hexstr(chain, 32) and hexstr(head, 32) and integer(height), "checkpoint context")
    digest = _batch_digest(decisions)
    return [DOMAIN, chain, cfg.digest, cfg.epoch, height, head, len(decisions), digest]


def verify(chain, cfg, height, head, decisions, signatures):
    """Return an immutable projection only after full AQ7 verification."""
    message = statement(chain, cfg, height, head, decisions)
    check_quorum(cfg, signatures, message, "decision batch")
    return tuple(map(tuple, decisions))


def manifest_statement(chain, cfg, height, head, batches):
    """Commit to every batch in coin order at one certified AQ7 head."""
    require(hexstr(chain, 32) and hexstr(head, 32) and integer(height), "checkpoint context")
    require(type(batches) is list and len(batches) <= MAX_ITEMS, "manifest batches")
    digests = []
    previous = ""
    for batch in batches:
        digest = _batch_digest(batch)
        require(batch[0][0] > previous, "duplicate or unordered coin across batches")
        previous = batch[-1][0]
        digests.append(digest)
    return [MANIFEST_DOMAIN, chain, cfg.digest, cfg.epoch, height, head, len(digests), H(digests)]


def finalized_manifest(node):
    """Derive the statement from an AQ7 lab node's verified finalized state."""
    decisions = [[coin, txid] for coin, txid in sorted(node.state["spent"].items())]
    batches = [decisions[i:i + MAX_DECISIONS] for i in range(0, len(decisions), MAX_DECISIONS)]
    return manifest_statement(node.chain, node.cfg, node.height, node.head, batches), batches


def verify_manifest(chain, cfg, height, head, batches, signatures):
    """Release the full projection only after the manifest quorum verifies."""
    message = manifest_statement(chain, cfg, height, head, batches)
    check_quorum(cfg, signatures, message, "decision manifest")
    return tuple(tuple(entry) for batch in batches for entry in batch)
