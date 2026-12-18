"""HEAL-001d lab only. Certify a complete ordered projection of finalized
(coin, txid) pairs. Never substitute this for a QC in the live ledger.
The caller supplies the pinned genesis, verified epoch configuration and head.
"""
from copy import deepcopy
from pathlib import Path
import os
import tempfile

from ..core import coins
from ..core.codec import H, MAX_ITEMS, fields, hexstr, integer, require
from .epochs import Node, check_quorum, proposal_digest

DOMAIN = "OMUNTA/v32/lab/heal-decisions/1"
MANIFEST_DOMAIN = "OMUNTA/v32/lab/heal-decision-manifest/1"
CHECKPOINT_DOMAIN = "OMUNTA/v32/lab/heal-checkpoint/1"
CHECKPOINT_SNAPSHOT_FIELDS = ("chain height head state epoch_config tcs measurements last_change_period "
                              "frozen last_cert last_block")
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


def verify_payments(chain, cfg, height, head, batches, signatures, transactions, certified_claims):
    """Verify an AQ7 payment projection in dependency order against trusted payouts.

    The caller supplies the claim coins independently authenticated at the
    checkpoint. Refund coins belong to the legacy per-input protocol.
    """
    decisions = verify_manifest(chain, cfg, height, head, batches, signatures)
    return _verify_payments(chain, decisions, transactions, certified_claims)


def _verify_payments(chain, decisions, transactions, certified_claims):
    remaining = {}
    for coin_id, txid in decisions:
        remaining.setdefault(txid, []).append(coin_id)
    require(type(transactions) is list and len(transactions) == len(remaining), "payment count")
    outputs = {}
    for tx in transactions:
        txid = coins.check_tx(tx, chain)
        input_ids = [coin["id"] for coin in tx["inputs"]]
        require(input_ids == remaining.pop(txid, None), "payment inputs differ from manifest")
        for coin in tx["inputs"]:
            origin = coin["origin"]
            require("refund" not in origin, "refund input in AQ7 manifest")
            source = certified_claims if "claim" in origin else outputs
            require(source.get(coin["id"]) == coin, "payment input has no matching certified origin")
        outputs.update((coin["id"], coin) for coin in coins.output_coins(tx))
    return decisions


def checkpoint_statement(snap, cfg, batches, claims):
    """Commit to the AQ7 snapshot, continuation metadata and spent payouts."""
    require(fields(snap, CHECKPOINT_SNAPSHOT_FIELDS), "checkpoint snapshot fields")
    manifest = manifest_statement(snap["chain"], cfg, snap["height"], snap["head"], batches)
    require(type(claims) is list and len(claims) <= MAX_ITEMS, "checkpoint claims")
    previous = ""
    for coin in claims:
        coins.check_coin(coin)
        require("claim" in coin["origin"] and coin["id"] > previous, "checkpoint claim order or origin")
        previous = coin["id"]
    frozen = snap["frozen"]
    pending = proposal_digest(frozen["proposal"]) if frozen is not None else None
    return [CHECKPOINT_DOMAIN, manifest, Node.snapshot_root(snap), H(snap["measurements"]),
            snap["last_change_period"], pending, H([H(coin) for coin in claims])]


def finalized_checkpoint(node):
    """Build the offer from verified blocks, with an optional certified prefix."""
    base = 0
    transactions = []
    if node._checkpoint_payments is None:
        require(len(node.blocks) == node.height, "checkpoint needs complete verified history")
    else:
        base, payments = node._checkpoint_payments
        transactions.extend(payments)
    _, batches = finalized_manifest(node)
    transactions.extend(tx for record in node.blocks if record["block"]["height"] > base
                        for tx in record["block"]["txs"])
    claims = [coin for tx in transactions for coin in tx["inputs"] if "claim" in coin["origin"]]
    checkpoint = {"snapshot": node.snapshot(), "batches": batches, "transactions": transactions,
                  "claims": sorted(claims, key=lambda coin: coin["id"])}
    return deepcopy(checkpoint)


def restore_checkpoint(chain, genesis_cfg, policy, payout_of, checkpoint, signatures, db_path=None):
    """Validate a checkpoint and optionally install it into a fresh lab database."""
    require(fields(checkpoint, "snapshot batches transactions claims"), "checkpoint fields")
    checkpoint = deepcopy(checkpoint)
    snap, batches, claims = checkpoint["snapshot"], checkpoint["batches"], checkpoint["claims"]
    require(fields(snap, CHECKPOINT_SNAPSHOT_FIELDS), "checkpoint snapshot fields")
    require(integer(snap["height"]) and (snap["last_block"] is None) == (snap["height"] == 0),
            "checkpoint head evidence")
    require(snap["chain"] == chain, "checkpoint for another chain")
    candidate = Node.restore(snap, genesis_cfg, policy, payout_of)
    message = checkpoint_statement(snap, candidate.cfg, batches, claims)
    check_quorum(candidate.cfg, signatures, message, "checkpoint")
    decisions = tuple(tuple(entry) for batch in batches for entry in batch)
    require(dict(decisions) == candidate.state["spent"], "checkpoint decisions differ from state")
    transactions = checkpoint["transactions"]
    _verify_payments(chain, decisions, transactions, {coin["id"]: coin for coin in claims})
    used_claims = {coin["id"] for tx in transactions for coin in tx["inputs"] if "claim" in coin["origin"]}
    require(used_claims == {coin["id"] for coin in claims}, "checkpoint payout coverage")
    candidate._checkpoint_payments = (candidate.height, transactions)
    if db_path is not None:
        destination = Path(db_path)
        with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
            stage = Path(tmp) / "epoch.sqlite"
            candidate.db = candidate._open_log(stage)
            try:
                candidate._log("checkpoint", {"checkpoint": checkpoint, "signatures": signatures})
            finally:
                candidate.db.close()
            os.link(stage, destination)   # atomic publication without replacing a user's database
            directory = os.open(destination.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        candidate.db = candidate._open_log(destination)
    return candidate
