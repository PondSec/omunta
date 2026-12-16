"""Helpers to run real node logic in the deterministic simulator."""
import os

from omunta import devnet, sim
from omunta.core import coins as C, messages as M, params as P, pq
from omunta.node.logic import NodeLogic


class Net:
    def __init__(self, sizes=(4,), seed=1, params=None, loss=0.0, latency=(0.01, 0.05), full_nodes=1,
                 tmpdir=None, base_timeout=1.0):
        self.ops = devnet.make_operators(list(sizes))
        self.params = params or P.accelerated()
        self.g = devnet.make_genesis(self.ops, params=self.params, start_unix=1000)
        self.net = sim.SimNet(seed=seed, start=1000.0, loss=loss, latency=latency)
        self.tmp = tmpdir
        self.base_timeout = base_timeout
        for o in self.ops:
            self.net.add(o.seat, self.make(o.seat, o.guardian_seed))
        for i in range(full_nodes):
            self.net.add(f"full{i}", self.make(f"full{i}", None))

    def make(self, name, seed):
        db = sg = None
        if self.tmp is not None:
            db = os.path.join(self.tmp, f"{name}.ledger")
            sg = os.path.join(self.tmp, f"{name}.signer")
        return NodeLogic(self.g, db_path=db, guardian_seed=seed, signer_path=sg or ":memory:",
                         clock=self.net.clock, base_timeout=self.base_timeout, name=name)

    def restart(self, name):
        seed = next((o.guardian_seed for o in self.ops if o.seat == name), None)
        old = self.net.nodes[name]
        old.ledger.close()
        if old.signer:
            old.signer.close()
        self.net.restart(name, self.make(name, seed))

    def run(self, seconds):
        self.net.run(self.net.t + seconds)

    def node(self, name):
        return self.net.nodes[name]

    def heads(self, names=None):
        names = names or [n for n in self.net.nodes if n not in self.net.crashed]
        return {n: (self.node(n).ledger.reg.step, self.node(n).ledger.reg.head) for n in names}

    def agree(self):
        """All live nodes are consistent: equal heads at equal steps (prefix agreement)."""
        live = [self.node(n).ledger for n in self.net.nodes if n not in self.net.crashed]
        m = min(l.reg.step for l in live)
        vals = {tuple(r["qc"]["value"] for r in l.records[:m]) for l in live}
        return len(vals) == 1

    def op(self, seat):
        return next(o for o in self.ops if o.seat == seat)

    def claim(self, seat, owner_key, amount=None, via=None):
        o = self.op(seat)
        led = self.node(via or seat).ledger
        acct = led.reg.s["ops"][o.op_id]
        amount = acct["available"] if amount is None else amount
        outs = [{"owner": owner_key, "amount": amount}]
        c = {"op": o.op_id, "nonce": acct["claim_nonce"], "outputs": outs,
             "sig": pq.sign(o.payout_seed, M.claim(led.chain, o.op_id, acct["claim_nonce"], outs))}
        self.net.submit(via or seat, {"t": "claim", "claim": c})
        return amount

    def pay(self, via, coins_and_seeds, outputs, fee=0):
        led = self.node(via).ledger
        tx = C.make_tx(led.chain, [c for c, _ in coins_and_seeds], outputs, fee, os.urandom(16).hex())
        tx = C.sign_tx(tx, {c["owner"]: s for c, s in coins_and_seeds})
        self.net.submit(via, {"t": "tx", "tx": tx})
        return C.tx_id(tx), tx


def wallet():
    seed = os.urandom(32)
    return seed, pq.key_id(pq.public_key(seed))
