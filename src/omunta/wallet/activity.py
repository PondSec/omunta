"""Presentation of wallet movements. No spending decisions depend on this module."""
from ..core import memo
from ..core.codec import Reject
from . import address


def sent_item(tid, item, status, mine):
    # WalletService.send always constructs a payment first and optional change second.
    tx = item["tx"]
    payment, *change = tx["outputs"]
    return dict(direction="out", txid=tid, time=item["time"], status=status,
                amount=payment["amount"], fee=tx["fee"], self_payment=payment["owner"] in mine,
                change=sum(o["amount"] for o in change),
                change_address=address.encode(change[0]["owner"]) if change else None,
                recipient=address.encode(payment["owner"]),
                sources=list(dict.fromkeys(address.encode(c["owner"]) for c in tx["inputs"])),
                has_message=bool(payment.get("memo")), message=item.get("message"))


def incoming(w, rows, addresses, proofs, seen, now):
    indices = {a["key_id"]: a["index"] for a in addresses}
    for row in rows:
        c = row["coin"]
        if not c.get("origin") or c["owner"] not in indices:
            continue
        kind, origin = next(iter(c["origin"].items()))
        tid = origin.get("txid")
        if kind == "tx" and tid in w.data["sent"]:
            continue  # Both change and self-transfers are accounted for in sent_item.
        verified = row["origin"] == "verified"
        result = dict(direction="in", coin=c["id"], amount=c["amount"], origin=kind,
                      txid=tid, step=origin.get("step"), recipient=address.encode(c["owner"]),
                      status="finalized" if verified else "unverified", spend_state=row["state"],
                      time=seen.setdefault(c["id"], now) if verified else None)
        proof = proofs.get(tid)
        if verified and kind == "tx" and proof and proof["final"]:
            tx = proof["tx"]
            result["sources"] = list(dict.fromkeys(address.encode(i["owner"]) for i in tx["inputs"]))
            result["fee"] = tx["fee"]
            output = tx["outputs"][origin["index"]]
            if output["memo"]:
                result["has_message"] = True
                try:
                    result["message"] = memo.open_memo(w.kem_seed(indices[c["owner"]]), output["memo"])
                except Reject:
                    result["message"] = None
        yield result
