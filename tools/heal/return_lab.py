"""Private 28-Guardian lab. Temporary directories, disposable dev secrets, loopback TCP."""

from pathlib import Path
import tempfile, json
from simkit import Net, wallet
from omunta.core import pq
from omunta.heal.routes import Map, advertisement
from omunta.heal.rejoin import seal, restore_guardian, ReturnQueue
from omunta import snapshot
from omunta.ledger import Ledger
from omunta.heal.service import CheckpointStore, Holder, prepare, statement

if not __debug__:
    raise RuntimeError("Assertions required")


def demo(root):
    net = Net((4,) * 7, seed=13, tmpdir=str(root))
    net.run(8)
    sk, pk = wallet()
    net.claim("r2-g1", pk)
    net.run(6)
    ledger = net.node("full0").ledger
    cfg = ledger.config()
    ops = sorted(net.ops, key=lambda o: o.seat)
    holders = {
        o.seat: Holder(
            root / o.seat, o.seat, lambda msg, o=o: pq.sign(o.guardian_seed, msg)
        )
        for o in ops
    }
    vault = CheckpointStore(root / "vault", net.g, cfg, holders)
    allseats = set(holders)

    def candidate(parent, active):
        signers = [o for o in ops if o.seat in active]
        s = snapshot.export(ledger)
        s["attestations"] = [
            snapshot.attest(s, o.seat, o.guardian_seed) for o in signers
        ]
        b = prepare(s, cfg, parent)
        return s, b, [[o.seat, pq.sign(o.guardian_seed, statement(b))] for o in signers]

    s, b, sigs = candidate(None, allseats)
    first = vault.publish(s, b, sigs, allseats)

    def log(**kw):
        print(json.dumps(kw), flush=True)

    log(phase="initial", step=b["step"], **vault.tick(first, allseats))
    lost = {f"r{i}-g{j}" for i in [0, 1] for j in range(4)}
    online = allseats - lost
    seals = {}
    for name in sorted(lost):
        net.net.crash(name)
        n = net.node(name)
        n.ledger.close()
        n.signer.close()
        journal = root / (name + ".signer")
        seals[name] = seal(journal, vault.chain, cfg.key_of[name])
        (root / (name + ".ledger")).unlink()
        holders[name].path(b).unlink(missing_ok=True)

    def pay(sk, pk, phase):
        coin = ledger.balances(pk)["unspent"][0]
        dest_sk, dest = wallet()
        tx, _ = net.pay(
            "r4-g1",
            [(coin, sk)],
            [dict(owner=dest, amount=coin["amount"], memo=None)],
            0,
        )
        for t in range(30):
            net.run(1)
            if tx in ledger.completed:
                break
        assert tx in ledger.completed
        signers = {k for k, _ in ledger.spent[coin["id"]]["qc"]["sigs"]}
        log(
            phase=phase,
            step=ledger.reg.step,
            elapsed=t + 1,
            signatures=len(signers),
            returned_signatures=sorted(lost & signers),
            paid=True,
        )
        return dest_sk, dest, signers, tx

    sk, pk, _, tx1 = pay(sk, pk, "outage")
    net.run(3)
    q = ReturnQueue(cfg)
    for name in sorted(lost):
        q.request(name, seals[name])

    def resume(name, digest):
        i = len(online) - 20

        routes = Map(vault.chain, cfg)
        now = int(net.net.clock())
        for seat in sorted(online):
            edges = {
                s: 1 if s[:2] == seat[:2] else 20 + abs(int(s[1]) - int(seat[1])) * 10
                for s in online - {seat}
            }
            sig = pq.sign(
                net.op(seat).guardian_seed,
                advertisement(vault.chain, cfg, seat, i, now, edges),
            )
            routes.receive(seat, i, now, edges, sig, now)
        costs = routes.costs("r4-g1", now)
        assert len(costs) == len(online)
        node = restore_guardian(
            vault,
            first,
            online,
            ledger,
            name,
            net.op(name).guardian_seed,
            root / (name + ".signer"),
            digest,
            root / (name + ".ledger"),
            net.net.clock,
            costs=costs,
        )
        assert tx1 in node.ledger.completed
        net.net.restart(name, node)
        online.add(name)
        log(phase="rejoin", seat=name, step=node.ledger.reg.step)

    for probe in range(12):
        reachable = {s for s in lost if s.startswith("r0-") or probe >= 6}
        seat = q.poll(probe, reachable, online, resume)
        if seat and len(online) == 24:
            from overlap import overlap

            info, (sk, pk, _, tx2) = overlap(
                vault,
                first,
                online,
                holders,
                b,
                lambda: pay(sk, pk, "during TCP repair"),
            )
            log(phase="half", payment_while_pending=True, **info)
            net.run(3)
    assert not q.waiting and online == allseats
    log(phase="recovered", **vault.tick(first, online))
    net.run(6)
    assert all(tx2 in net.node(name).ledger.completed for name in allseats)
    for name in allseats:
        if name.startswith(("r2-", "r3-")) or name == "r4-g0":
            net.net.crash(name)
    sk, pk, sigs, tx3 = pay(sk, pk, "mandatory returned votes")
    assert lost <= sigs
    net.run(6)
    for name in lost:
        l = net.node(name).ledger
        assert (
            l.supply()["conserved"]
            and tx3 in l.completed
            and l.unspent() == ledger.unspent()
        )
    log(phase="done", all_eight_signed=True, step=ledger.reg.step)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        demo(Path(t))
