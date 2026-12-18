"""SCALE-001f: certify a fixture-built delivery batch over real loopback peers.

By default the probe builds two real fragments and signs their shared receipt
locally with the disposable lab keys. Only one Full Node receives the HTTP
submission. With --automatic the nodes exchange their own fragments and
acknowledgments over existing P2P sessions.
"""
from __future__ import annotations

import argparse
import json
import tempfile
import time
from contextlib import closing
from pathlib import Path
from urllib.request import Request, urlopen

from process_aq7 import Net, agree, wait_for_resume

from omunta import keys
from omunta.core import custody, pq, rewards
from omunta.core.codec import H, encode
from omunta.core.params import AQ7_BATCH_PROFILE
from omunta.ledger import Ledger
from omunta.v32.delivery_batch import registry_statement


def request(net, node, endpoint, data=None):
    base = f"http://127.0.0.1:{net.ports[node][1]}"
    req = Request(base + endpoint, None if data is None else encode(data))
    with urlopen(req, timeout=10) as response:
        return json.load(response)


def replay(net, ledger, until):
    effects = None
    while ledger.reg.step < until:
        endpoint = f"/v1/registry/step/{ledger.reg.step}"
        effects = ledger._apply_registry(request(net, "full0", endpoint)["record"])
    return effects


def signed_batch(net, ledger, assignment):
    root = Path(net.root)
    service_seeds = [keys.read_key(str(root / node / "keys/service.key"), "service") for node in net.full_nodes]
    services = {pq.key_id(pq.public_key(seed)): seed for seed in service_seeds}
    tasks = assignment["tasks"]
    pieces = custody.split(ledger.records[-1]["body"], len(tasks))
    receipts = []
    for op, task in sorted(tasks.items()):
        piece = pieces[task["index"]]
        content = H([custody.DOMAIN, piece.hex()])
        message = custody.message(assignment, op, content)
        receipts.append({"op": op, "content": content, "signature": pq.sign(services[op], message)})
    cfg = ledger.config()
    seeds = {seat: keys.read_key(str(root / seat / "keys/guardian.key"), "guardian") for seat in sorted(cfg.eligible)}

    def acknowledgments(message):
        return [[seat, pq.sign(seed, message)] for seat, seed in seeds.items()]

    roster = ledger.reg.pool(ledger.reg.s)
    statement = registry_statement(ledger.chain, cfg, assignment, roster, receipts)
    batch = {"receipts": receipts, "acknowledgments": acknowledgments(statement)}
    separate = [dict(receipt, acknowledgments=acknowledgments([
        rewards.DOMAIN, "received", H(custody.message(assignment, receipt["op"], receipt["content"]))
    ])) for receipt in receipts]
    return batch, separate


def automatic_batch(net, ledger, round_seconds):
    for step in range(1, 9):
        if wait_for_resume(net, step, time.monotonic() + 3 * round_seconds) is None:
            raise RuntimeError(f"network did not finalize step {step}")
        effect = replay(net, ledger, step + 1)["round"]
        round_body = ledger.records[step]["body"]["round"]
        batch = None if round_body is None else round_body["full_service"]
        if type(batch) is not dict or len(batch["receipts"]) != 2:
            continue
        operators = sorted(receipt["op"] for receipt in batch["receipts"])
        if sorted(effect["full_delivered"]) != operators or not ledger.supply()["conserved"]:
            raise RuntimeError("batch payout or monetary accounting differs from the certified receipts")
        if not agree(net, step + 1):
            raise RuntimeError("processes disagree on certified history")
        return {"profile": AQ7_BATCH_PROFILE, "processes": len(net.nodes), "verified_step": step,
                "deliveries_paid": len(operators), "agreed_history": True, "conserved": True,
                "mode": "automatic", "batch_bytes": len(encode(batch)), "acknowledgments": len(batch["acknowledgments"])}
    raise RuntimeError("no automatic two-operator batch in eight certified steps")


def run(net, round_seconds, *, automatic=False):
    for node in net.nodes:
        net.start(node)
    try:
        if wait_for_resume(net, 0, time.monotonic() + 180) is None:
            raise RuntimeError("network did not finalize the first registry step")
        genesis = json.loads((Path(net.root) / "full0/genesis.json").read_bytes())
        with closing(Ledger(genesis)) as ledger:
            if automatic:
                return automatic_batch(net, ledger, round_seconds)
            assignment = request(net, "full0", "/v1/rewards")["assignment"]
            if len(assignment["tasks"]) != 2:
                raise RuntimeError("expected a task for each Full Node")
            step = assignment["step"]
            replay(net, ledger, step)
            batch, separate = signed_batch(net, ledger, assignment)
            envelope = {"t": "full_delivery", "delivery": {"slot": assignment["slot"], "batch": batch}}
            request(net, "full0", "/v1/submit", envelope)
            if wait_for_resume(net, step, time.monotonic() + 3 * round_seconds) is None:
                raise RuntimeError("a round with the delivery batch did not finalize")
            effect = replay(net, ledger, step + 1)["round"]
            if ledger.records[step]["body"]["round"]["full_service"] != batch:
                raise RuntimeError("the certified round did not include the submitted batch")
            if sorted(effect["full_delivered"]) != sorted(assignment["tasks"]):
                raise RuntimeError("certified payout differs from the submitted delivery receipts")
            if not agree(net, step + 1) or not ledger.supply()["conserved"]:
                raise RuntimeError("certified history or atom accounting did not agree")
            return {"profile": AQ7_BATCH_PROFILE, "processes": len(net.nodes), "verified_step": step,
                    "deliveries_paid": len(effect["full_delivered"]), "agreed_history": True,
                    "conserved": True, "batch_bytes": len(encode(batch)), "separate_bytes": len(encode(separate))}
    finally:
        net.stop(*list(net.procs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=int, default=34800)
    parser.add_argument("--automatic", action="store_true", help="let nodes collect their own delivery batch")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    round_seconds = 25 if args.automatic else 30
    with tempfile.TemporaryDirectory(prefix="aq7-batch-") as temp:
        report = run(Net(temp, AQ7_BATCH_PROFILE, args.base, round_seconds, full_nodes=2), round_seconds,
                     automatic=args.automatic)
    output = json.dumps(report, indent=2) + "\n"
    if args.out:
        args.out.write_text(output)
    print(output, end="")


if __name__ == "__main__":
    main()
