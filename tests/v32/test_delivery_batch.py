from contextlib import ExitStack, closing

import pytest

from epoch_lab import CHAIN, Lab, seed_of
from omunta import devnet
from omunta.audit.reserve import ReserveAccounts
from omunta.cli import service_registration
from omunta.consensus.engine import leader
from omunta.core import custody, pq, rewards
from omunta.core.codec import H, Reject
from omunta.core.params import AQ7_BATCH_PROFILE
from omunta.core.registry import REGISTRY, Registry, step_value
from omunta.node.logic import NodeLogic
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

    collector = batch.Collector(CHAIN, cfg.view, assignment, roster, rows)
    result = None
    with pytest.raises(Reject, match="delivery batch signature"):
        collector.add(native_cert[0][0], cert[0][1])
    assert collector.add(*native_cert[0]) is None
    assert collector.add(*native_cert[0]) is None
    assert len(collector.acknowledgments) == 1
    for seat, signature in reversed(native_cert[1:]):
        result = collector.add(seat, signature)
        assert bool(result) == cfg.view.geometry.satisfied(collector.acknowledgments)
        if result is not None:
            break
    assert result is not None
    assert verify_registry(CHAIN, cfg.view, assignment, roster, **result) == tuple(sorted(tasks))
    assert collector.add(*native_cert[0]) is None


def test_batch_requires_opt_in_genesis():
    world = aq7_world()
    rnd = world.round_body()
    rnd["full_service"] = {"receipts": [], "acknowledgments": []}
    with pytest.raises(Reject, match="full delivery list bounds"):
        world.apply(world.base(rnd=rnd))


@pytest.mark.parametrize("withhold", [False, True])
def test_detached_and_individual_receipts_have_identical_settlement(withhold, tmp_path):
    world = aq7_world(profile=AQ7_BATCH_PROFILE, tasks=2, service_admit_interval=1)
    detached = Registry(world.genesis)
    audit = ReserveAccounts(world.genesis)
    records = []

    def certified(body):
        cfg = world.reg.config()
        qc = devnet.sign_qc(cfg, world.seat_seeds(cfg), chain=world.chain, obj=REGISTRY,
                            step=body["step"], parent=body["parent"], view=0, phase="commit", value=step_value(body))
        return {"body": body, "ready": None, "qc": qc}

    def apply_both(body):
        records.append(certified(body))
        baseline = world.apply(body)
        converted = detached.apply(body, step_value(body))
        assert converted == baseline
        assert detached.s == world.reg.s
        audit.apply(body, converted)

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
    receipt_message = batch.registry_statement(world.chain, view, assignment, roster, rows)
    qc = signatures(receipt_message)
    grouped = dict(rnd, full_service={"receipts": rows, "acknowledgments": qc})
    incomplete = dict(grouped, full_service={"receipts": rows, "acknowledgments": qc[:1]})
    with pytest.raises(Reject, match="delivery batch quorum"):
        detached.preview(world.base(rnd=incomplete))
    path = str(tmp_path / "ledger.sqlite3")
    now = world.genesis["start_unix"] + rnd["slot"] * world.params.round_seconds
    lead = leader(view, REGISTRY, assignment["step"], 0)
    witness = next(seat for seat in sorted(guardians) if seat != lead)
    gateway = next(seat for seat in sorted(guardians) if seat not in {lead, witness})
    with ExitStack() as stack:
        leader_node, witness_node, gateway_node = [NodeLogic(world.genesis, guardian_seed=guardians[seat])
                                                 for seat in (lead, witness, gateway)]
        sender = NodeLogic(world.genesis, service_seed=seeds[operators[0]])
        stack.enter_context(closing(sender.ledger))
        for record in records:
            sender.ledger._apply_registry(record)
        for participant in (leader_node, witness_node, gateway_node):
            stack.enter_context(closing(participant.signer))
            stack.enter_context(closing(participant.ledger))
            for record in records:
                participant.ledger._apply_registry(record)
        [(destination, first)] = sender.worker.send(now - 5)
        assert destination == "all" and first["request_ack"] is False
        assert gateway_node.handle(first, now - 5) == []
        [(destination, retry)] = sender.worker.send(now - 2)
        assert destination == "all" and retry["request_ack"] is True
        [(destination, legacy_ack)] = gateway_node.handle(retry, now - 2)
        assert destination == "reply" and legacy_ack["t"] == "fragment_ack"
        pieces = custody.split(records[-1]["body"], len(assignment["tasks"]))
        fragments = [{"t": "fragment", "op": r["op"], "slot": rnd["slot"], "sig": r["signature"],
                      "data": pieces[assignment["tasks"][r["op"]]["index"]].hex()} for r in rows]
        for fragment in fragments:
            leader_node.handle(fragment, now)
        [(destination, offer)] = leader_node.worker.offer_batch(now, lead, leader_node.signer)
        assert destination == "guardians"
        assert witness_node.handle(offer, now) == []
        for fragment in fragments:
            witness_node.handle(fragment, now)
        witness_node.signer.pause("test pause")
        assert witness_node.handle(offer, now) == []
        witness_node.signer.resume()
        [(destination, ack)] = witness_node.handle(offer, now)
        assert destination == "reply" and ack["seat"] == witness
        assert pq.verify(view.key_of[witness], receipt_message, ack["sig"])

    node = NodeLogic(world.genesis, db_path=path, clock=lambda: now)
    with closing(node.ledger) as ledger:
        for record in records:
            ledger._apply_registry(record)
        message = {"t": "full_delivery", "delivery": {"slot": rnd["slot"], "batch": grouped["full_service"]}}
        assert node.handle(message, now) == [("all", message)]
        assert node.handle(message, now) == []

    node = NodeLogic(world.genesis, db_path=path, clock=lambda: now)
    with closing(node.ledger) as ledger:
        proposal, _ = ledger.proposal(REGISTRY, ledger.reg.step, now)
        assert proposal["round"]["full_service"] == grouped["full_service"]
        body = world.base(rnd=grouped)
        assert ledger._apply_registry(certified(body)) == detached.preview(body)[1]
        assert not ledger.delivery_batches
        assert ledger.db.execute("SELECT COUNT(*) FROM delivery_batches").fetchone()[0] == 0
        assert ledger.supply()["conserved"]

    earned_before = {op: world.reg.s["ops"][op]["minted"] for op in recipients}
    body = world.base(rnd=grouped)
    effect = detached.apply(body, step_value(body))
    assert effect == world.apply(world.base(rnd=rnd))
    assert detached.s["ops"] == world.reg.s["ops"]
    assert detached.s["last_reward_budget"] == world.reg.s["last_reward_budget"]
    audit.apply(body, effect)
    audit.compare(detached.s)
    assert [op for op in recipients if world.reg.s["ops"][op]["minted"] > earned_before[op]] == operators
    budget = world.reg.s["last_reward_budget"]
    assert 0 < budget["full_paid"] <= budget["full_budget"]
    assert (budget["full_paid"] < budget["full_budget"]) == withhold
