"""WAN-003: actual AQ7 certificates, synthetic UTXOs and no payout."""
from omunta.core import coins, pq
from omunta.core.certs import qc_message
from omunta.core.codec import MAX_WIRE, encode
from omunta.core.registry import REGISTRY, step_value
from omunta.ledger import Ledger
from ocgp_world import World


def test_recover_zero_fee_burst_in_whole_batches(monkeypatch):
    w = World((4,) * 7, full=0, profile="v32-adaptive-q7", cohort_rounds=40)
    monkeypatch.setenv("OMUNTA_RESEARCH_SEAL_REFS", w.chain)
    led, peer = Ledger(w.genesis), Ledger(w.genesis)
    cfg = led.config()
    seeds = w.seat_seeds(cfg)
    seats = [s for n, s in enumerate(sorted(seeds)) if n%4 != 3 and n not in (22, 26)]
    assert len(seats) == 19 and cfg.geometry.satisfied(seats)

    def commit(obj, step, parent, value):
        qc = dict(obj=obj, step=step, parent=parent, value=value, chain=w.chain,
                  config=cfg.digest, phase="commit", view=175, version=0)
        msg = qc_message(qc)
        qc["sigs"] = [[s, pq.sign(seeds[s], msg)] for s in seats]
        return qc

    wallet = pq.new_seed()
    owner = pq.key_id(pq.public_key(wallet))
    for n, count in enumerate([8, 3, 4] + [4]*24):
        inputs = [coins.claim_coin(1, owner, n, k, owner, 42) for k in range(count)]
        led.coins.update((c["id"], c) for c in inputs)
        tx = coins.sign_tx(coins.make_tx(w.chain, inputs, [dict(owner=owner, amount=42*count, memo=None)],
                                         0, f"{n:032x}"), {owner: wallet})
        for c in inputs:
            qc = commit(c["id"], 0, coins.coin_digest(c), coins.tx_id(tx))
            led._apply_coin(dict(coin=c["id"], tx=tx, qc=qc))
    assert len(led.unabsorbed) == 27 and led.freeze_over_budget(0)
    assert led._seal_over_budget(0)
    while led.unabsorbed:
        batch = led._fee_proofs()
        assert batch and len(encode(batch)) < MAX_WIRE * 2 // 3
        body = dict(w.base(), fees=batch, parent=led.reg.head, step=led.reg.step)
        qc = commit(REGISTRY, led.reg.step, led.reg.head, step_value(body))
        rec = dict(body=body, ready=None, qc=qc)
        assert len(encode(rec)) <= MAX_WIRE
        led._apply_registry(rec)
        peer._apply_registry(rec)
        assert led.reg.head == peer.reg.head
    assert led.reg.s["absorbed_fees"] == 0 and led.reg.s["absorbed_count"] == 27
    assert not led.freeze_over_budget(0) and not led._seal_over_budget(0)
    claims, proofs = led.freeze_claims([], 0)
    assert len(proofs) == len(peer.reg.fee_proofs.by_coin) == 111
    for claim, ref in zip(claims, proofs, strict=True):
        assert peer.reg.fee_proofs.expand(claim, ref)["qc"]["obj"] == claim[0]

    # Early reports were signed before these inputs were archived. Use
    # individual reports small enough to transmit, but a union that cannot
    # fit uncompressed. The verifier still checks every signed claim.
    from omunta.ocgp import messages as OM
    plan = "aa"*32
    fz = dict(plan=plan, step=led.reg.step, sealed=False, version=0)
    led.reg.s["ocgp"]["freeze"] = fz
    for i, seat in enumerate(seats):
        subset = claims[i::len(seats)]
        full = [peer.reg.fee_proofs.expand(c, p) for c, p in zip(subset, proofs[i::len(seats)], strict=True)]
        sig = pq.sign(seeds[seat], OM.freeze_report(w.chain, 0, cfg.digest, fz["step"], plan, subset))
        assert led.add_freeze_report(seat, subset, sig, full, persist=False)
    assert not led._completion_sizes
    assert led._seal_change(fz)["proofs"] == proofs
    assert all("qc" in p for r in led.freeze_reports.values() for p in r["proofs"])
    # The archive may lack individual entries. Do not elide them.
    missing = claims[0][0]
    del led.reg.fee_proofs.by_coin[missing]
    seal = led._seal_change(fz)
    assert seal["proofs"][0]["qc"]["obj"] == missing
    assert seal["proofs"][1:] == proofs[1:]
