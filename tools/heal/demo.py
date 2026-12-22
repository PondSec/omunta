"""Private 28-Guardian lab. Temporary directories, disposable dev secrets, no sockets."""

from pathlib import Path
import tempfile, json
from simkit import Net, wallet
from omunta.core import pq
from omunta.core.codec import Reject
from omunta import snapshot
from omunta.ledger import Ledger
from omunta.heal.service import CheckpointStore, Holder, prepare, statement

if not __debug__:
    raise RuntimeError("Assertions required")


def demo(root):
    net = Net((4,) * 7, seed=13)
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
    lost = {f"r{i}-g{j}" for i in [0, 1] for j in range(4)} | {"r2-g0"}
    for name in sorted(lost):
        net.net.crash(name)
        holders[name].path(b).unlink(missing_ok=True)
    online = allseats - lost
    coin = ledger.balances(pk)["unspent"][0]
    _, dest = wallet()
    tx, _ = net.pay(
        "r2-g1", [(coin, sk)], [dict(owner=dest, amount=coin["amount"], memo=None)], 0
    )
    net.run(18)
    assert net.agree() and tx in ledger.completed
    log(
        phase="nine offline",
        step=ledger.reg.step,
        paid=True,
        **vault.tick(first, online),
    )
    s2, b2, sigs2 = candidate(first, online)
    try:
        vault.publish(s2, b2, sigs2, online)
    except Reject as err:
        assert str(err) == "insufficient live receipts"
    else:
        raise AssertionError
    assert vault.current(first) == b
    tailpath = root / "tail.sqlite"
    vault.recover_to_peer(first, online, tailpath, ledger).close()
    replay = Ledger(net.g, str(tailpath))
    assert (
        tx in replay.completed
        and replay.unspent() == ledger.unspent()
        and replay.reg.head == ledger.reg.head
        and replay.supply() == ledger.supply()
    )
    replay.close()
    log(
        phase="old checkpoint + full peer journal",
        from_step=b["step"],
        to_step=ledger.reg.step,
        paid=True,
        activation_refused=True,
    )
    # Return of storage only. No vote or private key is regenerated.
    vault = CheckpointStore(root / "vault", net.g, cfg, holders)
    fixed = vault.tick(first, allseats)
    assert fixed["pass_check"] and fixed["method"] == "MDS"
    log(phase="storage returned", **fixed)
    second = vault.publish(s2, b2, sigs2, allseats)
    for i in range(4):
        holders[f"r1-g{i}"].path(b2).unlink(missing_ok=True)
    single = vault.tick(second, allseats)
    assert single["pass_check"] and single["method"] == "MSR"
    log(phase="new checkpoint, single repair", **single)
    path = root / "restored.sqlite"
    fresh = vault.recover(second, online, path)
    assert fresh.unspent() == ledger.unspent() and fresh.supply() == ledger.supply()
    fresh.close()
    again = Ledger(net.g, str(path))
    assert (
        again.reg.head == ledger.reg.head
        and tx in again.completed
        and again.supply()["conserved"]
    )
    again.close()
    log(
        phase="reopened",
        snapshot_step=b2["step"],
        old_retained=True,
        paid=True,
        conserved=True,
        online_seats=len(online),
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        demo(Path(t))
