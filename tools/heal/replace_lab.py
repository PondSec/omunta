"""Private certificate-level experiment. No network scheduler, no production keys."""

import os, json, tempfile
from pathlib import Path
from helpers import Driver
from omunta.core import messages as M, coins as C, pq, params
from omunta.core.registry import REGISTRY, step_value
from omunta.core.certs import ready_message
from omunta import devnet, snapshot
from omunta.ledger import Ledger
from omunta.heal.service import Holder, CheckpointStore, prepare, statement

if not __debug__:
    raise RuntimeError("Assertions required")


def experiment(root):
    d = Driver((4,) * 7, params.accelerated(inactivity_rounds=4))
    l = Ledger(d.g)
    from omunta.heal.manifest import replacement_path
    replacement_path(l.params, lab_driver=True)   # refuses any profile other than accelerated-test
    d.reg = l.reg
    alive = dict(d.by_seat)

    def log(**kw):
        print(json.dumps(dict(step=l.reg.step, **kw)), flush=True)

    def votes(cfg, msg):
        out = [
            [s, pq.sign(o.guardian_seed, msg)]
            for s, o in sorted(alive.items())
            if cfg.key_of.get(s) == o.guardian_key
        ]
        assert cfg.geometry.satisfied({s for s, _ in out})
        return out

    def qc(obj, step, parent, value):
        cfg = l.config()
        msg = M.vote(
            d.chain, obj, step, parent, cfg.version, cfg.digest, 0, "commit", value
        )
        return dict(
            chain=d.chain,
            obj=obj,
            step=step,
            parent=parent,
            value=value,
            view=0,
            phase="commit",
            version=cfg.version,
            config=cfg.digest,
            sigs=votes(cfg, msg),
        )

    def advance(change=None, prob=None, claims=(), activate=None):
        last = l.reg.s["last"]
        proofs = (
            []
            if not prob
            else [
                [
                    prob.op_id,
                    pq.sign(
                        prob.guardian_seed,
                        M.probation(d.chain, last["step"], last["value"]),
                    ),
                ]
            ]
        )
        body = d.body(
            seats=set(alive),
            change=change,
            probation=proofs,
            claims=claims,
            round_=activate is None,
        )
        v = step_value(body)
        q = qc(REGISTRY, l.reg.step, l.reg.head, v)
        ready = None
        if activate:
            cfg = l.reg.successor(body)
            alive[activate.seat] = activate
            ready = votes(cfg, ready_message(d.chain, l.reg.step, l.reg.head, v, cfg))
        l._apply_registry(dict(body=body, qc=q, ready=ready))
        d.slot = l.reg.s["last_slot"]
        assert l.supply()["conserved"]

    def checkpoint(name):
        cfg = l.config()
        holders = {
            s: Holder(
                root / name / s, s, lambda msg, o=o: pq.sign(o.guardian_seed, msg)
            )
            for s, o in alive.items()
        }
        vault = CheckpointStore(root / name / "meta", d.g, cfg, holders)
        snap = snapshot.export(l, compact=True)
        log(
            phase="compact",
            registry_bytes=len(json.dumps(snap["registry"], separators=(",", ":"))),
        )
        snap["attestations"] = [
            snapshot.attest(snap, s, o.guardian_seed) for s, o in sorted(alive.items())
        ]
        b = prepare(snap, cfg)
        return vault, vault.publish(snap, b, votes(cfg, statement(b)), alive), b

    advance()
    o = alive["r4-g1"]
    sk = os.urandom(32)
    owner = pq.key_id(pq.public_key(sk))
    outs = [dict(owner=owner, amount=100)]
    advance(
        claims=[
            dict(
                op=o.op_id,
                nonce=0,
                outputs=outs,
                sig=pq.sign(o.payout_seed, M.claim(d.chain, o.op_id, 0, outs)),
            )
        ]
    )
    old, pin, body = checkpoint("before")
    lost = sorted(s for s in alive if s.startswith(("r0-", "r1-")))
    for s in lost:
        del alive[s]
        old.holders.pop(s).path(body).unlink(missing_ok=True)
    restored = old.recover(pin, alive, root / "replay.sqlite")

    def pay():
        coin = l.balances(owner)["unspent"][0]
        tx = C.sign_tx(
            C.make_tx(
                d.chain,
                [coin],
                [dict(owner=owner, amount=100, memo=None)],
                0,
                os.urandom(16).hex(),
            ),
            {owner: sk},
        )
        tid = C.tx_id(tx)
        q = qc(coin["id"], 0, C.coin_digest(coin), tid)
        l._apply_coin(dict(coin=coin["id"], tx=tx, qc=q))
        assert tid in l.completed
        log(phase="paid", votes=len(q["sigs"]))

    pay()
    for _ in range(l.params.inactivity_rounds + 1):
        advance()
    for seat in lost:
        advance(dict(kind="evict", op=d.by_seat[seat].op_id))
    log(phase="vacant", active=len(l.config().eligible))
    for seat in lost:
        c = devnet.Operator(
            seat, seat.split("-")[0], "replacement", *(os.urandom(32) for i in range(3))
        )
        d.extra_seeds[c.op_id] = c.guardian_seed
        while (
            l.reg.s["rounds"] - l.reg.s["last_change_round"]
            < l.params.rotation_cooldown
        ):
            advance()
        advance(
            dict(kind="nominate", seat=seat, application=c.declaration(d.g["network"]))
        )
        for _ in range(l.params.probation_rounds):
            advance(prob=c)
        advance(dict(kind="activate", op=c.op_id), activate=c)
        assert l.config().key_of[seat] == c.guardian_key != d.by_seat[seat].guardian_key
        log(phase="new key", seat=seat, active=len(l.config().eligible))
        if seat == lost[3]:
            pay()
    advance()
    pay()
    for i in range(restored.reg.step, l.reg.step):
        restored._apply_registry(l.records[i])
    for i in range(len(l.coin_history)):
        restored._apply_coin(l.coin_record(i))
    restored.close()
    r = Ledger(d.g, str(root / "replay.sqlite"))
    assert (
        r.reg.head == l.reg.head
        and r.config().digest == l.config().digest
        and l.unspent() == r.unspent()
        and l.completed == r.completed
        and r.supply() == l.supply()
    )
    r.close()
    v, new, _ = checkpoint("after")
    fresh = v.recover(new, set(alive) - set(lost), root / "final.sqlite")
    assert (
        fresh.unspent() == l.unspent()
        and fresh.completed == l.completed
        and fresh.supply()["conserved"]
        and fresh.reg.head == l.reg.head
    )
    fresh.close()
    log(
        phase="done",
        payments=len(l.completed),
        new_keys=8,
        replayed=True,
        new_snapshot=True,
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        experiment(Path(t))
