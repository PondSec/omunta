"""Independent coin histories (UTXO objects) and transactions.

Coins are owned by an *address*: the SHA3-256 key id of an ML-DSA-65 public
key. The full public key is revealed only when the coin is spent.

Every coin is a one-shot consensus object: it is decided exactly once, namely
which transaction consumes it. Unrelated payments are never ordered relative to
each other.

Multi-input transactions (D3 in the integration report)
-------------------------------------------------------
Each input's instance decides on its own. The transaction's outputs exist iff
**every** input has a COMMIT certificate for that transaction id. If any input
has a COMMIT certificate for a *different* transaction, the transaction can
never complete, and every input that committed to it becomes a deterministic
refund coin (same owner, same amount). By per-instance safety an input has at
most one committed value, so "outputs exist" and "refunds exist" are mutually
exclusive and no value is ever duplicated or lost. Only an owner who signs two
conflicting transactions over the same coins can delay their own funds.
"""
from __future__ import annotations

from . import messages as M, pq
from .certs import ConfigView, check_qc
from .codec import H, encode, fields, hexstr, integer, require
from .params import MAX_SUPPLY_ATOMS

MAX_INPUTS = 8
MAX_OUTPUTS = 16
MAX_MEMO_CT = 512
COIN_STEP = 0


def coin_digest(c: dict) -> str:
    return H([M.PROTOCOL, "coin-state", c])


def check_coin(c: object) -> dict:
    require(fields(c, "id owner amount origin"), "coin fields")
    require(hexstr(c["id"], 32) and hexstr(c["owner"], 32) and integer(c["amount"], 1, MAX_SUPPLY_ATOMS),
            "coin values")
    o = c["origin"]
    require(type(o) is dict and len(o) == 1, "coin origin")
    kind = next(iter(o))
    v = o[kind]
    if kind == "claim":
        require(fields(v, "step op nonce index") and integer(v["step"]) and hexstr(v["op"], 32)
                and integer(v["nonce"]) and integer(v["index"], 0, MAX_OUTPUTS - 1), "claim origin")
        require(c["id"] == claim_coin_id(v["op"], v["nonce"], v["index"]), "claim coin id")
    elif kind == "tx":
        require(fields(v, "txid index") and hexstr(v["txid"], 32) and integer(v["index"], 0, MAX_OUTPUTS - 1),
                "tx origin")
        require(c["id"] == output_coin_id(v["txid"], v["index"]), "output coin id")
    elif kind == "refund":
        require(fields(v, "txid coin") and hexstr(v["txid"], 32) and hexstr(v["coin"], 32), "refund origin")
        require(c["id"] == refund_coin_id(v["txid"], v["coin"]), "refund coin id")
    else:
        require(False, "unknown coin origin")
    return c


def claim_coin_id(op: str, nonce: int, index: int) -> str:
    return H([M.PROTOCOL, "coin-id", "claim", op, nonce, index])


def output_coin_id(txid: str, index: int) -> str:
    return H([M.PROTOCOL, "coin-id", "tx", txid, index])


def refund_coin_id(txid: str, coin: str) -> str:
    return H([M.PROTOCOL, "coin-id", "refund", txid, coin])


def claim_coin(step: int, op: str, nonce: int, index: int, owner: str, amount: int) -> dict:
    return {"id": claim_coin_id(op, nonce, index), "owner": owner, "amount": amount,
            "origin": {"claim": {"step": step, "op": op, "nonce": nonce, "index": index}}}


# ---------------------------------------------------------------- memos

def check_memo(m: object) -> bool:
    if m is None:
        return True
    return (fields(m, "kem nonce ct") and hexstr(m["kem"], 1088) and hexstr(m["nonce"], 12)
            and hexstr(m["ct"]) and 16 <= len(m["ct"]) // 2 <= MAX_MEMO_CT)


# ---------------------------------------------------------- transactions

def unsigned(tx: dict) -> dict:
    return {k: tx[k] for k in ("chain", "inputs", "outputs", "fee", "nonce")}


def tx_id(tx: dict) -> str:
    return H([M.PROTOCOL, "tx", unsigned(tx)])


def make_tx(chain: str, inputs: list, outputs: list, fee: int, nonce: str) -> dict:
    tx = {"chain": chain, "inputs": sorted(inputs, key=lambda c: c["id"]), "outputs": outputs,
          "fee": fee, "nonce": nonce, "sigs": []}
    return tx


def sign_tx(tx: dict, seeds_by_owner: dict) -> dict:
    """``seeds_by_owner`` maps owner address (key id) -> ML-DSA seed."""
    tid = tx_id(tx)
    sigs = []
    for c in tx["inputs"]:
        seed = seeds_by_owner[c["owner"]]
        sigs.append({"pub": pq.public_key(seed), "sig": pq.sign(seed, M.tx_owner(tx["chain"], tid))})
    out = dict(tx)
    out["sigs"] = sigs
    return out


def check_tx(tx: object, chain: str) -> str:
    """Structural and owner-signature validity. Returns txid."""
    require(fields(tx, "chain inputs outputs fee nonce sigs"), "tx fields")
    require(tx["chain"] == chain, "tx for another chain")
    require(hexstr(tx["nonce"], 16), "tx nonce")
    ins, outs = tx["inputs"], tx["outputs"]
    require(type(ins) is list and 1 <= len(ins) <= MAX_INPUTS, "input count")
    require(type(outs) is list and 1 <= len(outs) <= MAX_OUTPUTS, "output count")
    for c in ins:
        check_coin(c)
    ids = [c["id"] for c in ins]
    require(ids == sorted(set(ids)), "inputs unique and sorted")
    for o in outs:
        require(fields(o, "owner amount memo") and hexstr(o["owner"], 32)
                and integer(o["amount"], 1, MAX_SUPPLY_ATOMS) and check_memo(o["memo"]), "invalid output")
    require(integer(tx["fee"], 0, MAX_SUPPLY_ATOMS), "fee")
    total_in = sum(c["amount"] for c in ins)
    require(total_in == sum(o["amount"] for o in outs) + tx["fee"], "value conservation")
    require(total_in <= MAX_SUPPLY_ATOMS, "overflow")
    sigs = tx["sigs"]
    require(type(sigs) is list and len(sigs) == len(ins), "one owner signature per input")
    tid = tx_id(tx)
    m = M.tx_owner(chain, tid)
    for c, s in zip(ins, sigs):
        require(fields(s, "pub sig") and pq.valid_public(s["pub"]) and pq.key_id(s["pub"]) == c["owner"],
                "owner public key does not match the coin address")
        require(pq.verify(s["pub"], m, s["sig"]), "missing owner authorization")
    encode(tx)
    return tid


def output_coins(tx: dict) -> list:
    tid = tx_id(tx)
    return [{"id": output_coin_id(tid, i), "owner": o["owner"], "amount": o["amount"],
             "origin": {"tx": {"txid": tid, "index": i}}} for i, o in enumerate(tx["outputs"])]


def refund_coin(txid: str, coin: dict) -> dict:
    return {"id": refund_coin_id(txid, coin["id"]), "owner": coin["owner"], "amount": coin["amount"],
            "origin": {"refund": {"txid": txid, "coin": coin["id"]}}}


def check_commit(q: object, configs, chain: str, coin: dict, value: str | None = None) -> dict:
    """COMMIT certificate for spending ``coin`` under the configuration that
    the certificate names. ``configs`` maps version -> ConfigView."""
    require(type(q) is dict and integer(q.get("version")), "certificate version")
    cfg = configs(q["version"]) if callable(configs) else configs[q["version"]]
    require(isinstance(cfg, ConfigView), "unknown configuration version")
    return check_qc(q, cfg, chain=chain, obj=coin["id"], step=COIN_STEP, parent=coin_digest(coin),
                    phase="commit", value=value)


def verify_completion(proof: object, configs, chain: str) -> tuple[str, int]:
    """Proof that a transaction completed: every input committed to it."""
    require(fields(proof, "tx certs"), "completion proof fields")
    tx, certs = proof["tx"], proof["certs"]
    tid = check_tx(tx, chain)
    require(type(certs) is list and len(certs) == len(tx["inputs"]), "one certificate per input")
    for c, q in zip(tx["inputs"], certs):
        check_commit(q, configs, chain, c, tid)
    return tid, tx["fee"]
