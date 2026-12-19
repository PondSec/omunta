"""v0.22 authenticated snapshots against an independent full replay."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "v20"))
from test_stabilization import Chain, wire_roundtrip  # noqa: E402

from omunta import snapshot as SN, storage  # noqa: E402
from omunta.core import coins as C, pq  # noqa: E402
from omunta.core.codec import Reject  # noqa: E402
from omunta.ledger import Ledger  # noqa: E402
from omunta.node.logic import NodeLogic  # noqa: E402


def attested(chain, seats=None):
    snap = SN.export(chain.ledger)
    ops = sorted(chain.ops, key=lambda o: o.seat)
    for op in ops if seats is None else [o for o in ops if o.seat in seats]:
        snap["attestations"].append(SN.attest(snap, op.seat, op.guardian_seed))
    snap["attestations"].sort()
    return snap


def multi_input(chain, coins, nonce):
    owner_out = [{"owner": chain.owner, "amount": sum(c["amount"] for c in coins), "memo": None}]
    tx = C.sign_tx(C.make_tx(chain.ledger.chain, coins, owner_out, 0, f"{nonce:032x}"), {chain.owner: chain.seed})
    return tx, [{"coin": c["id"], "tx": tx, "qc": chain.qc(c["id"], 0, C.coin_digest(c), C.tx_id(tx))} for c in coins]


def state(led):
    return (led.reg.head, led.reg.state_root(), sorted(led.spent), sorted(led.completed), sorted(led.failed),
            {k: led.coin_status(k) for k in sorted(led.coins)}, led.supply())


def sync(target, source, start):
    request = {"t": "get_registry", "from": start}
    while request:
        [(_, page)] = source.handle(request)
        request = next((m for d, m in target.handle(wire_roundtrip(page)) if d == "reply"), None)


@pytest.fixture
def chain():
    c = Chain(4)
    coins = c.fund(2)
    c.ledger._apply_coin(c.decision(coins[0], 0))                 # settled payment
    tx, recs = multi_input(c, coins[1:3], 1)
    c.ledger._apply_coin(recs[0])                                  # open multi-input payment at snapshot time
    c.pending = recs[1]
    c.other = coins[2]
    return c


def test_snapshot_plus_later_data_equals_full_replay(chain, tmp_path, monkeypatch):
    snap = attested(chain)
    # the network continues: the second input of the open payment is decided later
    chain.ledger._apply_coin(chain.pending)
    chain.round()
    chain.round()
    path = str(tmp_path / "snap.sqlite3")
    node = NodeLogic(chain.genesis, db_path=path, clock=lambda: 1000)
    node.ledger.close()
    restored = Ledger(chain.genesis, path, snapshot=snap)
    assert restored.history_from == snap["step"] - 1
    restored._apply_coin(chain.pending)
    late = NodeLogic(chain.genesis)
    late.ledger = restored
    sync(late, chain.node, restored.reg.step)
    full = NodeLogic(chain.genesis)
    sync(full, chain.node, 0)
    for rec in [chain.ledger.coin_record(i) for i in range(len(chain.ledger.coin_history))]:
        full.ledger._apply_coin(rec)
    assert state(restored) == state(full.ledger) == state(chain.ledger)
    restored.close()

    decoded, applied = [], []
    load = storage.load
    apply = Ledger._apply_coin

    def watch_load(raw):
        record = load(raw)
        if type(record) is dict and set(record) == {"coin", "tx", "qc"}:
            assert decoded == applied
            decoded.append(record["coin"])
        return record

    def watch_apply(ledger, record, **kwargs):
        result = apply(ledger, record, **kwargs)
        applied.append(record["coin"])
        return result

    monkeypatch.setattr(storage, "load", watch_load)
    monkeypatch.setattr(Ledger, "_apply_coin", watch_apply)
    again = Ledger(chain.genesis, path)                              # restart from the stored snapshot
    assert decoded == applied == restored.coin_history
    assert state(again) == state(chain.ledger)
    with pytest.raises(Reject):
        again.records[0]                                              # honest: no pre-anchor history
    again.close()


def test_open_payment_later_conflict_refunds_after_restore(chain):
    snap = attested(chain)
    # A conflicting spend of the second input is certified after the snapshot.
    other_tx = C.sign_tx(C.make_tx(chain.ledger.chain, [chain.other], [
        {"owner": chain.owner, "amount": chain.other["amount"], "memo": None}], 0, "f" * 32), {chain.owner: chain.seed})
    conflict = {"coin": chain.other["id"], "tx": other_tx,
                "qc": chain.qc(chain.other["id"], 0, C.coin_digest(chain.other), C.tx_id(other_tx))}
    restored = Ledger(chain.genesis, snapshot=snap)
    restored._apply_coin(conflict)
    chain.ledger._apply_coin(conflict)
    assert state(restored) == state(chain.ledger)
    assert len(restored.failed) == 1 and restored.supply()["conserved"]


@pytest.mark.parametrize("damage", ["quorum", "state", "coins", "anchor", "chain", "config"])
def test_forged_or_incomplete_snapshots_are_refused(chain, damage):
    snap = attested(chain, seats=None if damage != "quorum" else {"r0-g0", "r0-g1"})
    if damage == "state":
        snap["registry"]["s"]["claimed"] += 1
    elif damage == "coins":
        snap["registry_coins"] = snap["registry_coins"][1:]
    elif damage == "anchor":
        snap["anchor"]["qc"]["sigs"] = snap["anchor"]["qc"]["sigs"][:1]
    elif damage == "chain":
        snap["chain"] = "0" * 64
    elif damage == "config":
        snap["registry"]["configs"][0]["eligible"] = snap["registry"]["configs"][0]["eligible"][:2]
    with pytest.raises(Reject):
        Ledger(chain.genesis, snapshot=snap)


def test_snapshot_only_into_an_empty_directory(chain, tmp_path):
    path = str(tmp_path / "l.sqlite3")
    Ledger(chain.genesis, path).close()
    led = Ledger(chain.genesis, path)
    led._apply_registry(chain.ledger.records[0])
    led.close()
    with pytest.raises(Reject, match="new data directory"):
        Ledger(chain.genesis, path, snapshot=attested(chain))
