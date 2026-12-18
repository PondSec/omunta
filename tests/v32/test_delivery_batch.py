import pytest

from epoch_lab import CHAIN, Lab, seed_of
from omunta.cli import service_registration
from omunta.core import custody, pq, rewards
from omunta.core.codec import H, Reject
from omunta.core.registry import Registry, step_value
from omunta.v32 import delivery_batch as batch, cert_parts, epochs
from test_aq7_profile import aq7_world
from test_decision_batch import sign


def test_detached_custody():
    cfg = Lab(n0=4, max_candidates_per_region=4).genesis
    roster = {H([i]): pq.public_key(seed_of(str(i))) for i in range(4)}
    state = dict(last=True, rounds=1, head=H(["head"]), step=2,
                 fragments=[H(["fragment", i]) for i in range(4)])
    tasks = custody.snapshot(state, roster, 4)
    assignment = dict(chain=CHAIN, parent=state["head"], step=2, slot=3,
                      config=cfg.view.digest, tasks=tasks, operators=sorted(tasks))
    rows = []
    for i, op in enumerate(roster):
        digest = tasks[op]["digest"]
        msg = custody.message(assignment, op, digest)
        rows.append(dict(op=op, content=digest, signature=pq.sign(seed_of(str(i)), msg)))
    rows.sort(key=lambda r: r["op"])
    message = batch.statement(cfg, assignment, roster, rows)
    signatures = sign(cfg, message)
    pin, frames = cert_parts.split(cfg, message, signatures)
    rx = cert_parts.Receiver(cfg, message, len(signatures), pin)
    for frame in frames:
        rx.add(frame)
    cert = rx.finish()
    verify = batch.verified_operators
    assert verify(cfg, assignment, roster, rows, cert) == tuple(sorted(tasks))
    for bad in ([], rows[:-1], rows[::-1], [rows[0]] * 2, rows * 3,
                [dict(rows[0], content=H(["other"]))],
                [dict(rows[0], signature=rows[1]["signature"])] + rows[1:]):
        with pytest.raises(Reject):
            verify(cfg, assignment, roster, bad, cert)
    for bad in (dict(assignment, slot=4), dict(assignment, config=CHAIN),
                dict(assignment, chain=H(["different"]))):
        with pytest.raises(Reject):
            verify(cfg, bad, roster, rows, cert)
    with pytest.raises(Reject):
        verify(cfg, assignment, roster, rows, cert[:1])
    subset = rows[:-1]
    subcert = sign(cfg, batch.statement(cfg, assignment, roster, subset))
    assert verify(cfg, assignment, roster, subset, subcert) == tuple(sorted(tasks)[:-1])

    registry = batch.registry_statement(CHAIN, cfg.view, assignment, roster, rows)
    verify_registry = batch.registry_operators
    native_cert = sign(cfg, registry)
    assert verify_registry(CHAIN, cfg.view, assignment, roster, rows, native_cert) == tuple(sorted(tasks))
    with pytest.raises(Reject):
        verify_registry(CHAIN, cfg.view, assignment, roster, rows, cert)
    with pytest.raises(Reject):
        verify_registry(H(["other genesis"]), cfg.view, assignment, roster, rows, native_cert)
    with pytest.raises(Reject):
        verify_registry(CHAIN, cfg.view, assignment, roster, rows, native_cert[:1])


@pytest.mark.parametrize("withhold", [False, True])
def test_detached_and_individual_receipts_have_identical_settlement(withhold, monkeypatch):
    world = aq7_world(tasks=2, service_admit_interval=1)
    detached = Registry(world.genesis)

    def apply_both(body):
        baseline = world.apply(body)
        converted = detached.apply(body, step_value(body))
        assert converted == baseline
        assert detached.s == world.reg.s

    seeds = {}
    for i in range(2):
        keys = {kind: seed_of(f"delivery:{kind}:{i}") for kind in ("service", "payout")}
        state = world.reg.s
        req = service_registration(keys, world.chain, state["step"], state["head"], 10, "lab")
        apply_both(world.base(change=req["change"]))
        seeds[pq.key_id(pq.public_key(keys["service"]))] = keys["service"]
    for _ in range(2):
        apply_both(world.base(rnd=world.round_body()))

    rnd = world.round_body()
    assignment = world.reg.full_assignment(world.reg.s, rnd["slot"])
    roster = world.reg.pool(world.reg.s)
    view = world.reg.config()
    occupants = {op.seat: op.op_id for op in world.ops}
    cfg = epochs.EpochConfig(view.version, "", view, tuple(occupants[seat] for seat in view.geometry.seats),
                             (0,) * view.geometry.n)
    guardians = world.seat_seeds(view)

    def signatures(message):
        return [[seat, pq.sign(seed, message)] for seat, seed in sorted(guardians.items())]

    recipients = assignment["operators"]
    assert len(recipients) == 2
    operators = recipients[:-1] if withhold else recipients
    rows = []
    for op in operators:
        digest = assignment["tasks"][op]["digest"]
        msg = custody.message(assignment, op, digest)
        receipt = {"op": op, "content": digest, "signature": pq.sign(seeds[op], msg)}
        rows.append(receipt)
        rnd["full_service"].append(dict(receipt, acknowledgments=signatures([rewards.DOMAIN, "received", H(msg)])))

    message = batch.statement(cfg, assignment, roster, rows)
    cert = signatures(message)
    verified = batch.verified_operators(cfg, assignment, roster, rows, cert)
    assert tuple(operators) == verified
    # Test adapter feeds only the authenticated operators into the production
    # settlement. The experimental wire format is outside the Registry body.
    seen = []

    def detached_delivery(state, slot, receipt):
        assert detached.full_assignment(state, slot) == assignment
        op = receipt["op"]
        assert op in verified
        seen.append(op)
        return op

    monkeypatch.setattr(detached, "verify_delivery", detached_delivery)
    earned_before = {op: world.reg.s["ops"][op]["minted"] for op in recipients}
    apply_both(world.base(rnd=rnd))
    assert seen == operators
    assert [op for op in recipients if world.reg.s["ops"][op]["minted"] > earned_before[op]] == operators
    budget = world.reg.s["last_reward_budget"]
    assert 0 < budget["full_paid"] <= budget["full_budget"]
    assert (budget["full_paid"] < budget["full_budget"]) == withhold
