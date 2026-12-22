"""PAY-001h: distinguish a completed delivery from one valid on the final parent."""
from contextlib import closing
from time import perf_counter_ns

import pytest

from ocgp_world import World
from test_pool_rotation import register, signed_receipt
from omunta import devnet
from omunta.core import coins, custody, messages, pq
from omunta.core.codec import Reject
from omunta.core.registry import REGISTRY, step_value
from omunta.ledger import Ledger


@pytest.mark.parametrize("scenario,refresh,expected", [
    ("baseline", 0, 3), ("payment", 0, 3),
    *[("claim", count, count) for count in range(4)],
    *[("fee", count, count) for count in range(4)],
])
def test_receipts_across_registry_steps(tmp_path, scenario, refresh, expected):
    w = World((4,) * 7, full=0, profile="v32-adaptive-q7", cohort_rounds=40,
              service_admit_interval=1)
    now = w.genesis["start_unix"]
    with closing(Ledger(w.genesis, str(tmp_path / "lab.db"), clock=lambda: now)) as ledger:
        w.reg = ledger.reg

        def certified(body, ready=None):
            cfg = w.reg.config()
            qc = devnet.sign_qc(cfg, w.seat_seeds(cfg), chain=w.chain, obj=REGISTRY,
                               step=body["step"], parent=body["parent"], view=0,
                               phase="commit", value=step_value(body))
            return ledger._apply_registry({"body": body, "ready": ready, "qc": qc})

        w.apply = certified
        seeds = {}
        for _ in range(3):
            keys = {kind: pq.new_seed() for kind in ("service", "payout")}
            seeds[register(w, 20, keys)] = keys["service"]
        w.rounds(3)
        slot = w.reg.s["last_slot"] + 1
        now += slot * w.params.round_seconds

        arrivals = {}

        def deliver(count, *, offset=0, delay=0):
            assignment = w.reg.full_assignment(w.reg.s, slot)
            assert set(assignment["operators"]) == set(seeds)
            parts = custody.split(ledger.records[-1]["body"], len(seeds))
            for op, seed in list(seeds.items())[offset:offset + count]:
                part = parts[assignment["tasks"][op]["index"]]
                receipt = signed_receipt(w, assignment, op, part, seed)
                assert ledger.submit_delivery({"slot": slot, "receipt": receipt}, now + delay)
                arrivals[w.reg.head, op] = perf_counter_ns()
            return list(ledger.full_receipts.values())

        def stored():
            return set(ledger.db.execute("SELECT slot, op FROM deliveries"))

        def withdraw(wallet):
            guardian = w.ops[0]
            op = guardian.op_id
            outputs = [{"owner": pq.key_id(pq.public_key(wallet)),
                        "amount": w.reg.s["ops"][op]["available"]}]
            claim = dict(op=op, nonce=0, outputs=outputs,
                         sig=pq.sign(guardian.payout_seed, messages.claim(w.chain, op, 0, outputs)))
            return w.apply(dict(w.base(), claims=[claim]))["coins"][0]

        def pay(coin, wallet, fee):
            owner = coin["owner"]
            outputs = [dict(owner=owner, amount=coin["amount"] - fee, memo=None)]
            tx = coins.sign_tx(coins.make_tx(w.chain, [coin], outputs, fee, "02" * 16), {owner: wallet})
            cfg = w.reg.config()
            qc = devnet.sign_qc(cfg, w.seat_seeds(cfg), chain=w.chain, obj=coin["id"], step=0,
                                parent=coins.coin_digest(coin), view=0, phase="commit", value=coins.tx_id(tx))
            ledger._apply_coin(dict(coin=coin["id"], tx=tx, qc=qc))
            assert coins.tx_id(tx) in ledger.unabsorbed

        if scenario in ("payment", "fee"):
            wallet = pq.new_seed()
            coin = withdraw(wallet)
        original = deliver(3)
        assert len(original) == 3
        assert stored() == {(slot, op) for op in seeds}
        parent = w.reg.head
        if scenario in ("payment", "fee"):
            pay(coin, wallet, fee=1)
            assert w.reg.head == parent
            assert len(ledger.full_receipts) == 3
        if scenario == "fee":
            w.apply(dict(w.base(), fees=ledger._fee_proofs()))
            assert w.reg.s["absorbed_fees"] == 1
        if scenario == "claim":
            withdraw(pq.new_seed())
        intervene = w.reg.head != parent
        assert intervene == (scenario in ("claim", "fee"))
        if intervene:
            assert not ledger.full_receipts
            assert not stored()
            for receipt in original:
                with pytest.raises(Reject):
                    ledger.submit_delivery({"slot": slot, "receipt": receipt}, now)
            if refresh:
                deliver(refresh, delay=0.249)
        assert stored() == set(ledger.full_receipts)
        before_misses = w.reg.s["service_pool"]["misses"].copy()
        before = {op: w.reg.s["ops"][op].copy() for op in seeds}
        cutoff = now + 0.250
        started = perf_counter_ns()
        body, ready = ledger.proposal(REGISTRY, w.reg.step, cutoff)
        finished = perf_counter_ns()
        if scenario in ("payment", "fee"):
            assert len(body["fees"]) == int(scenario == "payment")
        assert body["round"]["slot"] == slot
        assert body["round"]["full_service"] == [v for _, v in sorted(ledger.full_receipts.items())]
        if intervene and refresh < 3:
            deliver(3 - refresh, offset=refresh, delay=0.251)
            assert len(ledger.full_receipts) == 3
            assert len(body["round"]["full_service"]) == refresh
            revised, _ = ledger.proposal(REGISTRY, w.reg.step, now + 0.252)
            assert revised["parent"] == body["parent"]
            assert len(revised["round"]["full_service"]) == 3
        included = {r["op"] for r in body["round"]["full_service"]}
        for op in seeds:
            accepted = arrivals[body["parent"], op]
            assert (accepted <= started) if op in included else (accepted >= finished)
            print(scenario, refresh, op[:8], "arrival minus proposal (ms)", (accepted - started) / 1e6)
        effect = w.apply(body, ready)["round"]
        assert len(effect["full_assigned"]) == 3
        assert len(effect["full_delivered"]) == expected
        paid = w.reg.s["last_reward_budget"]["full_paid"]
        assert paid in (800_000_000 * expected // 3, (800_000_000 * expected + 2) // 3)
        if intervene:
            assert set(effect["full_delivered"]) == set(list(seeds)[:refresh])
        assert sum(w.reg.s["ops"][op]["minted"] - before[op]["minted"] for op in seeds) == paid
        for op in seeds:
            account = w.reg.s["ops"][op]
            assert account["assigned"] == before[op]["assigned"] + 1
            delivered = op in effect["full_delivered"]
            assert account["service"] == before[op]["service"] + int(delivered)
            reward = account["minted"] - before[op]["minted"]
            assert (reward > 0) == delivered
            assert reward == account["available"] + account["locked"] - before[op]["available"] - before[op]["locked"]
            misses = w.reg.s["service_pool"]["misses"][op]
            assert misses == (0 if delivered else before_misses[op] + 1)
        assert not stored()
        assert ledger.supply()["conserved"]
