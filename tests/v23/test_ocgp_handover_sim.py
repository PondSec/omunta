"""Certified handover through real NodeLogic and signers on a virtual network."""
from omunta import sim
from omunta.audit.cooperative import CooperativeAccounts
from omunta.ledger import Ledger
import sqlite3

import pytest
from omunta import snapshot
from omunta.core.codec import H, Reject, encode
from omunta.ocgp.checkpoint import verify_checkpoint
from omunta.core import coins, messages, pq
from omunta.core.registry import REGISTRY
from omunta.node.logic import NodeLogic
from ocgp_world import World


@pytest.mark.parametrize("compact,zero", [(False, False), (True, False), (True, True)])
def test_open_payment_survives_certified_handover(tmp_path, monkeypatch, capsys, compact, zero):
    world = World(full=0, **({"profile": "v24-open"} if compact else {}))
    if compact:
        monkeypatch.setenv("OMUNTA_RESEARCH_SEAL_REFS", world.chain)
    net = sim.SimNet(start=1000)
    applicant = world.new_applicant()
    seeds = {op.seat: op.guardian_seed for op in world.ops}
    seeds["successor"] = applicant["seeds"]["guardian"]
    seeds["observer"] = None

    def open_node(name):
        return NodeLogic(world.genesis, db_path=str(tmp_path / (name + ".ledger")),
                         guardian_seed=seeds[name], signer_path=str(tmp_path / (name + ".signer")),
                         clock=net.clock, base_timeout=1)

    for name in seeds:
        net.add(name, open_node(name))
    if zero:
        # Model a previous proposer: validate all records, but do not
        # volunteer zero-fee proofs. A different leader can publish them.
        legacy = net.nodes[world.ops[0].seat].ledger
        collect = legacy._fee_proofs
        monkeypatch.setattr(legacy, "_fee_proofs", lambda: [p for p in collect() if p["tx"]["fee"]])
    observer = net.nodes["observer"].ledger

    def until(check, seconds=100):
        deadline = net.t + seconds
        while not check() and net.t < deadline:
            net.run(net.t + 0.25)
        assert check(), (net.t, observer.reg.summary().get("ocgp"))

    try:
        # Bind the application to a common certified head.
        until(lambda: all(n.ledger.reg.step >= 1 for n in net.nodes.values()))
        world.reg = observer.reg
        change, app = world.application(applicant)
        net.submit("observer", {"t": "change", "change": change})
        until(lambda: all(app in net.nodes[op.seat].ledger.reg.s["ocgp"]["apps"] for op in world.ops))
        for op in world.ops[:3]:
            endorsement = net.nodes[op.seat].endorse(app, applicant["cid"], "accept", "ok")
            net.route(op.seat, [("all", endorsement)])
        until(lambda: applicant["cid"] in observer.reg.s["ocgp"]["members"])

        wallet = pq.new_seed()
        owner = pq.key_id(pq.public_key(wallet))
        founder = world.ops[0]
        outputs = [{"amount": 100, "owner": owner}] * 2
        if compact:
            outputs = [dict(amount=203, owner=owner)] * 2
        claim = dict(op=founder.op_id, nonce=0, outputs=outputs,
                     sig=pq.sign(founder.payout_seed, messages.claim(world.chain, founder.op_id, 0, outputs)))
        net.submit("observer", dict(t="claim", claim=claim))
        until(lambda: len(observer.coins) == 2)
        inputs = sorted(observer.coins.values(), key=lambda c: c["id"])
        if compact:
            # Exercise mixed proposers without waiting an epoch for each
            # payment when the legacy leader has no proposal of its own.
            for index in range(104):
                fee = 0 if zero and index >= 100 else 1
                first = coins.sign_tx(coins.make_tx(world.chain, [inputs[0]],
                    [dict(owner=owner, amount=inputs[0]["amount"]-fee, memo=None)], fee, "%032x" % index), {owner: wallet})
                net.submit("observer", dict(t="tx", tx=first))
                until(lambda: coins.tx_id(first) in observer.reg.absorbed)
                if zero and index == 103:
                    assert observer.reg.s["absorbed_fees"] == 100
                inputs[0] = coins.output_coins(first)[0]
            cs, ps = observer.freeze_claims([], 0)
            assert len(ps) == 104 and all(set(p) == {"fee_proof"} for p in ps)
            verify = observer.reg.ocgp.verify_coin_proof
            assert coins.tx_id(verify(cs[0], ps[0])["body"]) == cs[0][-1]
            with pytest.raises(Reject, match="unknown certified"):
                verify(cs[0], {"fee_proof": "00"*32})
            with pytest.raises(Reject):
                verify(cs[0][:-1] + ["00"*32], ps[0])
            with pytest.raises(Reject, match="message too large"):
                encode([verify(c, p) for c, p in zip(cs, ps)])
            with pytest.raises(Reject, match="full replay"):
                observer._install_snapshot({}, set(), False)
        carried = inputs[1]["id"]
        payment = coins.sign_tx(coins.make_tx(world.chain, inputs,
            [dict(owner=owner, amount=sum(c["amount"] for c in inputs)-1, memo=None)], 1, "02"*16), {owner: wallet})
        txid = coins.tx_id(payment)

        def keep_open(_src, dst, message):
            if net.nodes[dst].ledger.config().version != 0:
                return message
            vote = message.get("vote", {})
            cert = message.get("qc", {})
            if vote.get("obj") == carried and vote.get("phase") == "commit":
                return None
            if cert.get("obj") == carried and cert.get("phase") == "commit":
                return None
            return message

        net.filters.append(keep_open)
        # Work close to the cutoff to avoid simulating repeated timeouts for
        # the same intentionally delayed input throughout the first epoch.
        until(lambda: observer.reg.s["rounds"] == 19, 320)
        net.submit("observer", dict(t="tx", tx=payment))
        until(lambda: inputs[0]["id"] in observer.spent)
        assert carried not in observer.spent
        assert txid not in observer.completed
        until(lambda: observer.config().version == 1, 45)
        assert observer.reg.s["ocgp"]["carry"][carried]["value"] == txid
        until(lambda: all(txid in n.ledger.completed for n in net.nodes.values()), 45)
        until(lambda: observer.reg.s["rounds"] >= 21)
        assert all(n.ledger.config().version == 1 for n in net.nodes.values())
        auditor = CooperativeAccounts(world.genesis)
        archive = Ledger(world.genesis)
        for record in observer.records:
            effects = archive._apply_registry(record)
            auditor.apply(record["body"], effects)
            auditor.compare(archive.reg.s)
        assert net.nodes["successor"].seat() is not None
        if compact:
            assert archive.reg.head == observer.reg.head
            assert cs[0][0] not in archive.reg.fee_proofs.by_coin
            seal = next(r["body"]["change"] for r in observer.records
                        if (r["body"]["change"] or {}).get("kind") == "seal")
            assert seal["service_upgrade"] == "grace-rejoin-v1"
            assert archive.reg.s["service_pool"]["upgrade_until"] == auditor.upgrade_until > 0
            assert all(p in seal["proofs"] for p in ps)
            restarted = net.nodes["successor"]
            restarted.ledger.close()
            restarted.signer.close()
            net.restart("successor", open_node("successor"))
            assert txid in net.nodes["successor"].ledger.completed
            with monkeypatch.context() as patch:
                patch.setenv("OMUNTA_RESEARCH_SEAL_REFS", "00"*32)
                legacy = Ledger(world.genesis)
                with pytest.raises(Reject, match="invalid service upgrade"):
                    for record in observer.records:
                        legacy._apply_registry(record)
            output = coins.output_coins(payment)[0]
            child = coins.sign_tx(coins.make_tx(world.chain, [output],
                [dict(owner=owner, amount=output["amount"]-1, memo=None)], 1, "03"*16), {owner: wallet})
            net.submit("observer", dict(t="tx", tx=child))
            until(lambda: coins.tx_id(child) in observer.completed)
            assert observer.supply()["conserved"]
            return
        snap = snapshot.export(observer)
        for node in net.nodes.values():
            if node.seat() in observer.config().eligible:
                snap["attestations"].append(snapshot.attest(snap, node.seat(), node.guardian_seed))
        snap["attestations"].sort()
        pin = H(snap)
        now = int(net.t)
        assert verify_checkpoint(world.genesis, snap, pin=pin, now=now)["conserved"]
        with pytest.raises(Reject, match="stale"):
            verify_checkpoint(world.genesis, snap, pin=pin,
                              now=now + 1 + world.params.checkpoint_max_age * world.params.round_seconds)
        with pytest.raises(Reject, match="pin"):
            verify_checkpoint(world.genesis, snap, pin="00" * 32, now=now)

        for node in net.nodes.values():
            assert node.ledger.spent[carried]["qc"]["version"] == 1
            assert node.ledger.supply()["conserved"]
        from omunta import cli
        genesis_file, snapshot_file = tmp_path / "genesis.json", tmp_path / "snapshot.json"
        genesis_file.write_bytes(encode(world.genesis))
        snapshot_file.write_bytes(encode(snap))
        with monkeypatch.context() as patch:
            patch.setattr(cli.time, "time", lambda: now)
            cli.main(["ocgp", "verify-checkpoint", "--genesis", str(genesis_file), "--chain", world.chain,
                      "--snapshot", str(snapshot_file), "--digest", pin])
        assert observer.reg.head in capsys.readouterr().out
        restarted = net.nodes["successor"]
        restarted.ledger.close()
        restarted.signer.close()
        net.restart("successor", open_node("successor"))
        assert txid in net.nodes["successor"].ledger.completed
        # An independently final child may reach an archive before its
        # parent. Keep the sealed decision until normal Coin sync fills it.
        output = coins.output_coins(payment)[0]
        child = coins.sign_tx(coins.make_tx(world.chain, [output],
            [dict(owner=owner, amount=198, memo=None)], 1, "03"*16), {owner: wallet})
        child_id = coins.tx_id(child)
        net.submit("observer", dict(t="tx", tx=child))
        until(lambda: child_id in observer.completed)
        child_decision = next(observer.coin_record(i) for i in range(len(observer.coin_history))
                              if observer.coin_history[i] == output["id"])
        archive._apply_sealed_decisions([child_decision])
        assert archive.sealed_pending and not archive._handover_dependencies_known()
        parent_decision = next(observer.coin_record(i) for i in range(len(observer.coin_history))
                               if observer.coin_history[i] == carried)
        archive._apply_coin(parent_decision)
        assert not archive.sealed_pending and child_id in archive.completed
        assert archive.supply()["conserved"]
        archive.close()
        # Simulate the precise crash window between durable registry seal
        # and storing the Coin decisions. Only the test fixture is edited.
        seal = next(r["body"]["step"] for r in observer.records
                    if (r["body"]["change"] or {}).get("kind") == "seal")
        path = str(tmp_path / "interrupted.ledger")
        with sqlite3.connect(path) as interrupted:
            observer.db.backup(interrupted)
            interrupted.execute("DELETE FROM registry WHERE step > ?", (seal,))
            interrupted.execute("DELETE FROM coin_decisions")
        recovered = Ledger(world.genesis, path)
        try:
            assert recovered.reg.s["ocgp"]["freeze"]["sealed"]
            assert inputs[0]["id"] in recovered.spent
            assert carried not in recovered.spent
            assert recovered.supply()["conserved"]
        finally:
            recovered.close()
    finally:
        for node in net.nodes.values():
            node.ledger.close()
            if node.signer:
                node.signer.close()


def test_objective_evidence_preserves_money_and_historical_lineage():
    from omunta.core import evidence

    world = World()
    auditor = CooperativeAccounts(world.genesis)
    founder = world.ops[-1]

    def apply(body):
        effects = world.apply(body)
        auditor.apply(body, effects)
        auditor.compare(world.reg.s)

    first = world.base(rnd=world.round_body())
    apply(first)
    last = world.reg.s["last"]
    vote = dict(chain=world.chain, obj=REGISTRY, step=0, parent=last["parent"], version=0,
                config=last["config"], view=0, phase="commit", value=last["value"])
    conflict = dict(vote, value="ee"*32)
    proof = evidence.make(founder.guardian_key, vote, pq.sign(founder.guardian_seed, evidence.message(vote)),
                          conflict, pq.sign(founder.guardian_seed, evidence.message(conflict)))
    reserve = world.reg.s["ops"][founder.op_id]["locked"]
    assert reserve > 0
    apply(dict(world.base(), evidence=[proof]))
    assert world.reg.s["pool"] == reserve
    assert world.reg.s["ops"][founder.op_id]["penalty"] == reserve
    with pytest.raises(Reject):
        world.apply(dict(world.base(), evidence=[proof]))
    assert world.reg.s["pool"] == reserve
    apply(world.base(rnd=world.round_body()))
    assert world.reg.summary()["burned"] == 0


def test_all_founder_mandates_rotate_in_same_simulated_chain():
    world = World(full=0, admissions_per_election=4)
    applicants = [world.new_applicant() for _ in range(4)]
    net = sim.SimNet(start=1000, seed=23)
    founders = {op.op_id for op in world.ops}
    seeds = {op.seat: op.guardian_seed for op in world.ops}
    seeds.update({f"member{i}": app["seeds"]["guardian"] for i, app in enumerate(applicants)})
    seeds["observer"] = None
    for name, seed in seeds.items():
        net.add(name, NodeLogic(world.genesis, guardian_seed=seed, clock=net.clock, base_timeout=1))
    observer = net.nodes["observer"].ledger

    def until(check, seconds=25):
        limit = net.t + seconds
        while not check() and net.t < limit:
            net.run(net.t + 0.25)
        assert check(), (net.t, observer.reg.summary().get("ocgp"))

    try:
        until(lambda: all(node.ledger.reg.step >= 1 for node in net.nodes.values()))
        world.reg = observer.reg
        for applicant in applicants:
            change, app = world.application(applicant)
            net.submit("observer", dict(t="change", change=change))
            until(lambda: all(app in net.nodes[op.seat].ledger.reg.s["ocgp"]["apps"] for op in world.ops))
            for op in world.ops[:3]:
                message = net.nodes[op.seat].endorse(app, applicant["cid"], "accept", "ok")
                net.route(op.seat, [("all", message)])
            until(lambda: applicant["cid"] in observer.reg.s["ocgp"]["members"])

        until(lambda: all(node.ledger.config().version >= 4 for node in net.nodes.values()), 1250)
        expected = {app["cid"] for app in applicants}
        assert expected.isdisjoint(founders)
        for node in net.nodes.values():
            registry = node.ledger.reg
            assert {seat["occupant"] for seat in registry.s["seats"].values()} == expected
            assert registry.config().geometry.flat == 3
            assert registry.config(0).digest != registry.config().digest
            assert node.ledger.supply()["conserved"]
        height = min(node.ledger.reg.step for node in net.nodes.values()) - 1
        assert len({node.ledger.records[height]["qc"]["value"] for node in net.nodes.values()}) == 1
        assert all(net.nodes[op.seat].seat() is None for op in world.ops)
    finally:
        for node in net.nodes.values():
            node.ledger.close()
            if node.signer:
                node.signer.close()
