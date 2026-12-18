"""ECON-001b: atom-exact conservation through certified state changes."""
from helpers import Driver, ready_sigs
from test_discipline import conflicting_commits
from test_membership import candidate, probation_receipt, retire

from omunta import snapshot
from omunta.core import messages as M, params as P, pq
from omunta.core.registry import REGISTRY, step_value
from omunta.ledger import Ledger


def money(reg):
    s = reg.s
    ops = s["ops"].values()
    held = sum(o["available"] + o["locked"] for o in ops)
    backlog = sum(st["fee_ready"] for st in s["seats"].values())
    return s["issued"] + s["absorbed_fees"], s["claimed"] + s["pool"] + held + backlog


def test_conservation_across_halving_replacement_and_checkpoint(tmp_path):
    d = Driver((4,), params=P.accelerated())
    ledger = Ledger(d.g)
    d.reg = ledger.reg
    records = []
    scheduled = 0

    def step(*, successor=False, **kw):
        nonlocal scheduled
        b = d.body(**kw)
        cfg = d.reg.config()
        value = step_value(b)
        message = M.vote(d.chain, REGISTRY, b["step"], b["parent"], cfg.version, cfg.digest, 0, "commit", value)
        sigs = [[seat, pq.sign(d.seed_of_seat_key(cfg, seat), message)] for seat in sorted(cfg.eligible)]
        qc = dict(chain=d.chain, obj=REGISTRY, step=b["step"], parent=b["parent"], version=cfg.version,
                  config=cfg.digest, view=0, phase="commit", value=value, sigs=sigs)
        record = {"body": b, "qc": qc, "ready": ready_sigs(d, b) if successor else None}
        ledger._apply_registry(record)
        records.append(record)
        if b["round"] is not None:
            d.slot = b["round"]["slot"]
            scheduled += P.reward(d.slot)
        state = d.reg.s
        assert state["scheduled"] == state["issued"] + state["unissued"] == scheduled
        lhs, rhs = money(d.reg)
        assert lhs == rhs
        supply = ledger.supply()
        assert supply["sum"] == supply["issued"] and supply["burned"] == 0

    for _ in range(3):
        step()
    step(slot=P.HALVING_INTERVAL - 3)
    for i in range(6):
        seats = sorted(d.reg.config().eligible)[:3] if i % 2 else None   # one seat misses service
        step(seats=seats)
    assert P.reward(d.slot) == P.reward(P.HALVING_INTERVAL - 1) // 2
    assert d.reg.s["unissued"] > 0

    leaver = d.ops[3]
    outputs = [{"owner": pq.key_id(leaver.payout_key), "amount": 12345}]
    claim = {"op": leaver.op_id, "nonce": 0, "outputs": outputs,
             "sig": pq.sign(leaver.payout_seed, M.claim(d.chain, leaver.op_id, 0, outputs))}
    step(claims=[claim], change=retire(d, leaver))
    for _ in range(d.reg.params.rotation_cooldown):
        step()
    newcomer, nomination = candidate(d, leaver.seat)
    step(change=nomination)
    d.extra_seeds[newcomer.op_id] = newcomer.guardian_seed
    for _ in range(d.reg.params.probation_rounds):
        step(probation=probation_receipt(d, newcomer))
    step(round_=False, successor=True, change={"kind": "activate", "op": newcomer.op_id})
    assert d.reg.config().key_of[leaver.seat] == newcomer.guardian_key
    step()
    assert d.reg.s["ops"][newcomer.op_id]["last_service_round"] == d.reg.s["rounds"] - 1

    step(round_=False, evidence=[conflicting_commits(d, d.ops[0])])
    pool = d.reg.s["pool"]
    assert pool > 0
    step()
    summary = d.reg.summary()
    assert 0 < summary["recycled"] < pool
    assert summary["pool"] + summary["recycled"] == pool
    assert summary["claimed"] == ledger.supply()["unspent_coins"] == outputs[0]["amount"]

    replay_path = str(tmp_path / "replay.sqlite")
    replay = Ledger(d.g, replay_path)
    for record in records:
        replay._apply_registry(record)
    trusted = {replay.config().digest}
    replay.close()

    snap = snapshot.export(ledger)
    cfg = ledger.config()
    snap["attestations"] = [snapshot.attest(snap, seat, d.seed_of_seat_key(cfg, seat)) for seat in sorted(cfg.eligible)]
    checkpoint_path = str(tmp_path / "checkpoint.sqlite")
    Ledger(d.g, checkpoint_path, snapshot=snap, trusted_configs=trusted).close()
    for path in (replay_path, checkpoint_path):
        reopened = Ledger(d.g, path)
        try:
            assert reopened.reg.s == ledger.reg.s
            assert reopened.unspent() == ledger.unspent()
            assert reopened.supply() == ledger.supply()
            reopened.reg.check_invariants()
        finally:
            reopened.close()
