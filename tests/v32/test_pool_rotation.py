"""PAY-001g: FIFO admission under saturation, including independent replay."""
from collections import Counter
from contextlib import closing

import pytest

from ocgp_world import World
from omunta import devnet
from omunta.audit.cooperative import CooperativeAccounts
from omunta.cli import service_registration
from omunta.core import custody, messages as M, params, pq, rewards
from omunta.core.codec import H, Reject
from omunta.core.registry import REGISTRY, step_value
from omunta.ledger import Ledger
from omunta.wallet.verify import Verifier

PROFILE = "v32-service-rotation"


def register(w, expiry, keys=None):
    if keys is None:
        keys = {k: pq.new_seed() for k in ("service", "payout")}
    s = w.reg.s
    request = service_registration(keys, w.chain, s["step"], s["head"], expiry, "lab")
    w.step(request["change"], with_round=False)
    return pq.key_id(pq.public_key(keys["service"]))


def signed_receipt(w, assignment, op, fragment, seed):
    digest = H([custody.DOMAIN, fragment.hex()])
    message = custody.message(assignment, op, digest)
    ack = [rewards.DOMAIN, "received", H(message)]
    return {"op": op, "content": digest, "signature": pq.sign(seed, message),
            "acknowledgments": [[seat, pq.sign(key, ack)] for seat, key in sorted(w.seat_seeds().items())]}


def test_fifo_at_capacity():
    w = World(profile=PROFILE, full=2, service_pool_max=2, service_queue_max=2,
              service_admit_interval=2)
    audit = CooperativeAccounts(w.genesis)
    apply = w.apply

    def checked(body, ready=None):
        effect = apply(body, ready)
        audit.apply(body, effect)
        state = w.reg.s
        audit.compare(state)
        pool = state["service_pool"]
        assert audit.svc_active == pool["active"]
        assert audit.svc_queue == [[op, until] for op, _, until in pool["queue"]]
        assert audit.svc_misses == pool["misses"]
        return effect

    w.apply = checked
    founders = w.reg.s["service_pool"]["active"][:]
    first = register(w, 2)
    with pytest.raises(Reject, match="expires before"):
        register(w, 3)
    second = register(w, 4)
    for r, member in enumerate([first, second, *founders], 1):
        w.rounds(2)
        pool = w.reg.s["service_pool"]
        assert len(pool["active"]) == len(pool["queue"]) == 2
        assert w.reg.s["ops"][member]["admitted_round"] == 2 * r
        assert member in pool["active"]
        assert pool["counters"]["inactive"] == pool["counters"]["expired"] == 0
    # Empty delivery sets must still trigger inactivity across rotations.
    w.rounds(8)
    assert w.reg.s["service_pool"]["counters"]["inactive"] > 0


@pytest.mark.parametrize(("task_limit", "interval", "skipped_slots", "outages"), [
    (1, 2, {}, {12}),
    (2, 2, {}, set()),
    (1, 3, {0: 2, 5: 1, 12: 3, 25: 2, 40: 1}, {12, 13, 26}),
])
def test_saturated_pool_with_certified_deliveries(task_limit, interval, skipped_slots, outages, monkeypatch):
    w = World(profile=PROFILE, full=0, tasks=task_limit, service_pool_max=2, service_queue_max=2,
              service_admit_interval=interval)
    audit = CooperativeAccounts(w.genesis)
    apply = w.apply
    last_body = None
    assignments_built = 0
    full_assignment = w.reg.full_assignment

    def count_assignment(state, slot):
        nonlocal assignments_built
        assignments_built += 1
        return full_assignment(state, slot)

    monkeypatch.setattr(w.reg, "full_assignment", count_assignment)

    def checked(body, ready=None):
        nonlocal last_body
        before = assignments_built
        effects = apply(body, ready)
        assert assignments_built - before == int(body["round"] is not None)
        audit.apply(body, effects)
        audit.compare(w.reg.s)
        last_body = body
        return effects

    w.apply = checked
    keys = {}

    def enroll(expiry):
        key_index = (0, 1, 3, 2)[len(keys)]
        member = {kind: bytes.fromhex(H(["pay-rotation-lab", key_index, kind])) for kind in ("service", "payout")}
        op = register(w, expiry, member)
        keys[op] = member["service"]
        return op

    def deliver_round(*, withhold=False):
        rnd = w.round_body()
        assignment = w.reg.full_assignment(w.reg.s, rnd["slot"])
        fragments = custody.split(last_body, len(assignment["tasks"]))
        for op, task in sorted(assignment["tasks"].items()):
            if withhold:
                continue
            rnd["full_service"].append(signed_receipt(w, assignment, op, fragments[task["index"]], keys[op]))
        effects = w.apply(w.base(rnd=rnd))
        assigned = assignment["operators"]
        assert effects["round"]["full_delivered"] == ([] if withhold else assigned)
        budget = w.reg.s["last_reward_budget"]
        if withhold:
            assert len(assigned) == 1
            assert budget["full_paid"] == 0 < budget["full_budget"]
            return assigned[0]
        if assigned:
            assert budget["full_paid"] == budget["full_budget"] > 0
        return None

    founders = (enroll(interval), enroll(2 * interval))
    for _ in range(2 * interval):
        deliver_round()
    pool = w.reg.s["service_pool"]
    assert pool["active"] == sorted(founders)
    registered_at = w.reg.s["rounds"]
    entrants = (enroll(registered_at + interval), enroll(registered_at + 2 * interval))
    first_admitted, first_paid = {}, {}
    before = {op: dict(w.reg.s["ops"][op]) for op in keys}
    missed_by = Counter()
    for offset in range(48):
        w.slot += skipped_slots.get(offset, 0)
        missed = deliver_round(withhold=offset in outages)
        if missed is not None:
            missed_by[missed] += 1
            assert w.reg.s["service_pool"]["misses"][missed] >= 1
        state = w.reg.s
        pool = state["service_pool"]
        assert len(pool["active"]) == len(pool["queue"]) == 2
        for op in entrants:
            if op in pool["active"]:
                first_admitted.setdefault(op, state["rounds"])
            if state["ops"][op]["minted"]:
                first_paid.setdefault(op, state["rounds"])
    assert [first_admitted[op] - registered_at for op in entrants] == [interval, 2 * interval]
    wait_after_admission = [first_paid[op] - first_admitted[op] for op in entrants]
    assert all(1 <= wait <= (1 if task_limit == 2 else 2) for wait in wait_after_admission)
    assert state["skipped_slots"] == sum(skipped_slots.values())
    assert sum(missed_by.values()) == len(outages)
    assert all(pool["misses"][op] == 0 for op in missed_by)
    assignments = {op: state["ops"][op]["assigned"] - before[op]["assigned"] for op in keys}
    assert sum(assignments.values()) == 48 * task_limit
    for op, assigned in assignments.items():
        assert state["ops"][op]["service"] - before[op]["service"] == assigned - missed_by[op]
    if interval == 2:
        assert set(assignments.values()) == {12 * task_limit}
    else:
        assert sorted(assignments.values()) == [8, 12, 12, 16]
    assert pool["counters"]["inactive"] == pool["counters"]["expired"] == pool["counters"]["exited"] == 0


def test_genesis_capacity_and_legacy_saturation():
    with pytest.raises(Reject, match="rotation genesis capacity"):
        World(profile=PROFILE, full=2, service_pool_max=1)
    w = World(profile="v26-decentralized", service_pool_max=1)
    op = register(w, 2)
    w.rounds(3)
    assert w.reg.s["ops"][op]["status"] == "service-exited"


def test_native_custody_assignment_only_reads_the_selected_members():
    w = World(profile=PROFILE, full=32, tasks=4)
    w.rounds(1)
    state = w.reg.s
    expected = custody.snapshot(state, w.reg.pool(state), w.params.full_task_limit)

    class IndexedPool(list):
        reads = 0

        def __iter__(self):
            pytest.fail("the assignment scanned the certified roster")

        def __getitem__(self, index):
            self.reads += 1
            return super().__getitem__(index)

    active = IndexedPool(state["service_pool"]["active"])
    state["service_pool"]["active"] = active
    assert w.reg.full_assignment(state, state["last_slot"] + 1)["tasks"] == expected
    assert active.reads == len(expected) == 4


def test_guardian_and_service_earn_separately_and_duplicate_work_is_rejected():
    w = World(profile=PROFILE, full=0, tasks=2, service_pool_max=2, service_queue_max=2,
              service_admit_interval=1)
    guardian = w.ops[0]
    service_keys = {kind: pq.new_seed() for kind in ("service", "payout")}
    service = register(w, 10, service_keys)
    other_service = register(w, 10)
    w.rounds(1)
    previous = w.base(rnd=w.round_body())
    w.apply(previous)
    rnd = w.round_body()
    assignment = w.reg.full_assignment(w.reg.s, rnd["slot"])
    assert set(assignment["operators"]) == {service, other_service}
    pieces = custody.split(previous, len(assignment["tasks"]))
    receipt = signed_receipt(w, assignment, service, pieces[assignment["tasks"][service]["index"]],
                             service_keys["service"])
    before = w.reg.s
    with pytest.raises(Reject, match="unique sorted full delivery recipients"):
        w.apply(w.base(rnd=dict(rnd, full_service=[receipt, receipt])))
    assert w.reg.s == before

    effects = w.apply(w.base(rnd=dict(rnd, full_service=[receipt])))["round"]
    assert effects["full_delivered"] == [service]
    guardian_credit = w.reg.s["ops"][guardian.op_id]["minted"] - before["ops"][guardian.op_id]["minted"]
    assert guardian_credit == effects["paid"][guardian.seat]
    assert w.reg.s["ops"][service]["minted"] == w.reg.s["last_reward_budget"]["full_paid"] == 4 * params.ATOMS
    assert w.reg.s["ops"][other_service]["earned"] == 0

    owner = pq.key_id(pq.public_key(pq.new_seed()))
    claims = []
    for op, key in ((guardian.op_id, guardian.payout_seed), (service, service_keys["payout"])):
        outputs = [{"owner": owner, "amount": w.reg.s["ops"][op]["available"]}]
        claims.append({"op": op, "nonce": 0, "outputs": outputs,
                       "sig": pq.sign(key, M.claim(w.chain, op, 0, outputs))})
    coins = w.apply(dict(w.base(), claims=claims))["coins"]
    assert {coin["origin"]["claim"]["op"] for coin in coins} == {guardian.op_id, service}
    assert {coin["owner"] for coin in coins} == {owner} and len({coin["id"] for coin in coins}) == 2
    with pytest.raises(Reject, match="claim nonce"):
        w.apply(dict(w.base(), claims=claims))
    w.reg.check_invariants()


def test_rotation_payment_reaches_verified_wallet_across_restarts(tmp_path):
    w = World(profile=PROFILE, full=0, tasks=1, service_pool_max=1, service_queue_max=2,
              service_admit_interval=2, lock_rounds=3)
    path = str(tmp_path / "rotation.sqlite3")
    now = w.genesis["start_unix"]
    ledger = Ledger(w.genesis, path, clock=lambda: now)
    w.reg = ledger.reg

    def certified(body, ready=None):
        cfg = w.reg.config()
        qc = devnet.sign_qc(cfg, w.seat_seeds(cfg), chain=w.chain, obj=REGISTRY,
                           step=body["step"], parent=body["parent"], view=0, phase="commit", value=step_value(body))
        return ledger._apply_registry({"body": body, "ready": ready, "qc": qc})

    w.apply = certified
    with closing(ledger):
        keys = {kind: pq.new_seed() for kind in ("service", "payout")}
        first = register(w, 10, keys)
        next_member = register(w, 10)
        w.rounds(2)
        assert w.reg.s["service_pool"]["active"] == [first]
        rnd = w.round_body()
        slot = rnd["slot"]
        now = w.genesis["start_unix"] + slot * w.params.round_seconds
        assignment = w.reg.full_assignment(w.reg.s, slot)
        assert assignment["operators"] == [first]
        fragment, = custody.split(ledger.records[-1]["body"], 1)
        receipt = signed_receipt(w, assignment, first, fragment, keys["service"])
        assert ledger.submit_delivery({"slot": slot, "receipt": receipt}, now)

    ledger = Ledger(w.genesis, path, clock=lambda: now)
    w.reg = ledger.reg
    with closing(ledger):
        rnd["full_service"] = [ledger.full_receipts[slot, first]]
        paid = w.apply(w.base(rnd=rnd))["round"]
        assert paid["full_delivered"] == [first]
        assert slot == 2 and ledger.reg.s["rounds"] == 3
        operator = ledger.reg.s["ops"][first]
        assert operator["minted"] == ledger.reg.s["last_reward_budget"]["full_paid"] == 8 * params.ATOMS
        assert operator["locked"] == operator["minted"] * 46 // 100
        assert operator["available"] + operator["locked"] == operator["minted"]

        with pytest.raises(Reject, match="outside the local intake window"):
            ledger.submit_delivery({"slot": slot, "receipt": receipt}, now)
        w.rounds(1)
        assert ledger.reg.s["last_reward_budget"]["full_paid"] == 0
        assert w.reg.s["service_pool"]["active"] == [next_member]
        assert ledger.reg.s["ops"][first]["locked"] == operator["locked"]
        expected = ledger.supply()
        assert expected["conserved"]

    ledger = Ledger(w.genesis, path, clock=lambda: now)
    w.reg = ledger.reg
    with closing(ledger):
        assert ledger.supply() == expected
        assert w.reg.s["service_pool"]["active"] == [next_member]
        owner = pq.key_id(pq.public_key(pq.new_seed()))

        def claim(amount):
            nonce = ledger.reg.s["ops"][first]["claim_nonce"]
            outputs = [{"owner": owner, "amount": amount}]
            body = w.base()
            body["claims"] = [{"op": first, "nonce": nonce, "outputs": outputs,
                               "sig": pq.sign(keys["payout"], M.claim(w.chain, first, nonce, outputs))}]
            coin, = w.apply(body)["coins"]
            return coin

        def reply(path):
            if path == "/v1/genesis":
                return {"genesis": w.genesis}
            assert path.startswith("/v1/registry/records?from=")
            index = int(path.split("from=", 1)[1].split("&", 1)[0])
            return {"from": index, "total": len(ledger.records), "records": ledger.records[index:index + 32]}

        wallet = Verifier(str(tmp_path / "wallet"), "http://127.0.0.1:1", w.chain)
        wallet.client.get = reply
        spendable, reserve = operator["available"], operator["locked"]
        with pytest.raises(Reject, match="exceeds available"):
            claim(spendable + reserve)
        first_credit = claim(spendable)
        assert first_credit["origin"]["claim"]["step"] == 6
        assert wallet.sync()["verified_step"] == ledger.reg.step
        with closing(wallet.ledger):
            assert wallet.verify_coin(first_credit) == "verified"
            assert first_credit["amount"] == 432_000_000
            maturity = min(int(key) for key in ledger.reg.s["ops"][first]["maturities"])
            assert maturity == 5
            w.until_round(maturity)
            assert ledger.reg.s["ops"][first]["locked"] == reserve
            w.rounds(1)
            assert ledger.reg.s["ops"][first]["locked"] == 0
            reserve_credit = claim(reserve)
            assert reserve_credit["origin"]["claim"]["step"] == 9
            assert wallet.sync()["verified_step"] == ledger.reg.step
            assert wallet.verify_coin(reserve_credit) == "verified" and reserve_credit["amount"] == 368_000_000
            assert wallet.ledger.balances(owner)["total_unspent"] == 8 * params.ATOMS
            assert ledger.supply()["conserved"] and wallet.ledger.supply() == ledger.supply()


@pytest.mark.parametrize(("options", "digest"), [
    ({"round_seconds": 15}, "04ae805f9224b837a46742a7a0552aef3a33839665f9bcc512b0d956cd4fe300"),
    ({"round_seconds": 300, "tasks": 2, "weight": 10}, "9293f0c8cdf644dd866c6ccbbd9e7114dcd573952a630772dd4b9da46885aecb"),
    ({"round_seconds": 60, "tasks": 1, "weight": 30}, "267a1cdef80b6c4782e0e06b2e9b7a67a51db74991471b61bf8141b03d038a58"),
])
def test_legacy_parameter_bytes(options, digest):
    old = ("v23-cooperative", "v24-open", "v24-objective", "v25-secure",
           "v26-decentralized", "v28-q7", "v32-adaptive-q7")
    # Canonical parameter digest measured before adding the profile, 5b70f2c.
    assert H([params.cooperative(profile=p, **options).wire() for p in old]) == digest
    p = params.cooperative(15, profile=PROFILE)
    assert params.parse(p.wire()) == p
    assert p.quorum_rule == "dual"
