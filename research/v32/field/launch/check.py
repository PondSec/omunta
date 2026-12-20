"""Check the launch archive offline, optionally replaying the private originals."""
import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).parent


def rows(name):
    with (ROOT / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.reader(stream))[1:]


def check(files):
    genesis = json.loads((ROOT / "genesis-summary.json").read_text())
    steps, txs = rows("registry.csv"), rows("transactions.csv")
    assert [int(r[0]) for r in steps] == list(range(62))
    assert [int(r[1]) for r in steps if r[1]] == list(range(37))
    assert sum(int(r[4]) for r in steps) == 18
    assert [int(t[0]) for t in txs] == [36, 37, 39, 53]
    assert sum(int(r[6]) for r in steps) == len(txs)
    for step, inputs, outputs, first, second, fee, proofs in txs:
        assert inputs == proofs == "1" and outputs == "2"
        assert int(first) > 0 and int(second) > 0
        assert steps[int(step)][6:] == ["1", fee] and fee == "10000"
    assert genesis["operators"] == sum(len(r["seats"]) for r in genesis["geometry"]) == 28
    assert genesis["premine"] == genesis["founder_allocation"] == 0
    print("Public tables consistent")
    if not files:
        return
    from omunta.core import genesis as G
    from omunta.core.coins import tx_id
    from omunta.ledger import Ledger

    original, records = map(Path, files)
    data = original.read_bytes()
    assert hashlib.sha256(data).hexdigest() == genesis["sha256"]
    g = json.loads(data)
    assert G.validate(g)["chain"] == genesis["network_fingerprint"]
    for key in ("params", "geometry", "protocol", "network", "start_unix", "premine", "founder_allocation"):
        assert g[key] == genesis[key]
    ledger = Ledger(g)
    replayed = []
    for row, rec in zip(steps, json.loads(records.read_bytes()), strict=True):
        body = rec["body"]
        assert body["step"] == ledger.reg.step
        fees, claims = body["fees"], body["claims"]
        values = [body["step"], (body["round"] or {}).get("slot", ""),
                  (body["change"] or {}).get("kind", ""), len({s[0] for s in rec["qc"]["sigs"]}),
                  len(claims), sum(o["amount"] for c in claims for o in c["outputs"]),
                  len(fees), sum(f["tx"]["fee"] for f in fees)]
        assert list(map(str, values)) == row
        for proof in fees:
            tx = proof["tx"]
            for qc in proof["certs"]:
                ledger._apply_coin(dict(coin=qc["obj"], tx=tx, qc=qc))
            assert tx_id(tx) in ledger.completed
            replayed.append(list(map(str, [body["step"], len(tx["inputs"]), len(tx["outputs"]),
                                           *[o["amount"] for o in tx["outputs"]],
                                           tx["fee"], len(proof["certs"])])))
        ledger._apply_registry(rec)
        assert ledger.supply()["conserved"]
    assert replayed == txs
    print("Private records verified and supply balanced")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without Python optimization")
    check(sys.argv[1:])
