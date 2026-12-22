"""UX-001. Deterministic wallet observations, no production account or node."""
from threading import Event, Thread
from types import SimpleNamespace

import pytest

from omunta.core import coins, memo
from omunta.core.codec import Reject
from omunta.wallet import address
from omunta.wallet.service import WalletService
from omunta.wallet.verify import Verifier


def wallet(tmp_path):
    svc = WalletService(str(tmp_path / "test"), "http://localhost", "11" * 32)
    svc.create("local fixture only")
    v = svc.verifier
    v.ledger = SimpleNamespace(reg=SimpleNamespace(s=dict(issued=1, rounds=1, last_slot=1,
                                                         version=1, pool=0)),
                               params=SimpleNamespace(accelerated=False))
    v.state = v.sync = lambda: {"sync": "synchronized", "verified_step": 42}
    return svc


def test_receive_message_once_and_resume(tmp_path, monkeypatch):
    svc = wallet(tmp_path)
    w, v = svc.need(), svc.verifier
    a = w.addresses()[0]
    message = "Kaffee <b>10</b>"
    tx = coins.make_tx(svc.fingerprint, [coins.claim_coin(1, "aa"*32, 0, 0, "bb"*32, 11)],
                       [dict(owner=a["key_id"], amount=10, memo=memo.seal(a["kem_public"], message))],
                       1, "aa"*16)
    tid = coins.tx_id(tx)
    v.tx_cache[tid] = dict(tx=tx, final=True)
    row = dict(coin=coins.output_coins(tx)[0], origin="verified", state="unspent-per-node")
    calls = []
    v.coins_of = lambda keys: calls.append(keys) or [row]
    item, = svc.dashboard()["activity"]
    assert item["message"] == message and item["sources"] == [address.encode("bb"*32)]
    assert item["recipient"] == a["address"] and len(calls) == 1
    assert b"Kaffee" not in (tmp_path / "test.preview").read_bytes()
    svc.lock()
    with pytest.raises(Reject):
        svc.opening()
    svc.unlock("local fixture only")
    monkeypatch.setattr("time.time", lambda: item["time"] + 864000)
    assert svc.opening()["activity"] == [item] and len(calls) == 1
    assert svc.dashboard()["activity"][0]["time"] == item["time"]
    row["origin"] = "unverified-origin"
    unverified, = svc.dashboard()["activity"]
    assert "message" not in unverified and unverified["time"] is None


def test_payment_change_and_local_message(tmp_path):
    svc = wallet(tmp_path)
    w, v = svc.need(), svc.verifier
    owner = w.key_id(0)
    tx = coins.make_tx(svc.fingerprint, [coins.claim_coin(1, "aa"*32, 0, 0, owner, 26)],
                       [dict(owner="bb"*32, amount=10, memo=memo.seal(w.addresses()[0]["kem_public"], "coffee")),
                        dict(owner=owner, amount=15, memo=None)], 1, "cc"*16)
    tid = coins.tx_id(tx)
    w.remember_sent(tid, tx, "coffee")
    assert b"coffee" not in (tmp_path / "test").read_bytes()
    svc.lock()
    svc.unlock("local fixture only")
    v.tx_cache[tid] = dict(tx=tx, final=True)
    v.coins_of = lambda keys: [dict(coin=coins.output_coins(tx)[1], origin="verified", state="unspent-per-node")]
    item, = svc.history()
    assert item["direction"] == "out" and item["amount"] == 10 and item["change"] == 15
    assert item["fee"] == 1 and item["message"] == "coffee"
    assert item["change_address"] == address.encode(owner) and item["recipient"] == address.encode("bb"*32)


def test_locked_warmup_does_not_block_addresses_or_lock(tmp_path):
    svc = wallet(tmp_path)
    svc.lock()
    started, finish = Event(), Event()
    svc.verifier.sync = lambda: (started.set(), finish.wait(3))
    worker = Thread(target=svc.warm_registry)
    worker.start()
    try:
        assert started.wait(1)
        svc.unlock("local fixture only")
        assert svc.opening()["addresses"][0]["address"].startswith("omt")
        assert svc.dashboard()["checking"]
        svc.lock()
        assert worker.is_alive()
    finally:
        finish.set()
        worker.join()


def test_prefetch_keeps_sequential_verification(tmp_path):
    v = Verifier(str(tmp_path), "http://localhost", "11"*32)
    steps = []
    def apply(record):
        steps.append(record["body"]["step"])
        v.ledger.reg.step += 1
    v.ledger = SimpleNamespace(reg=SimpleNamespace(step=8), _apply_registry=apply)
    def get(path):
        start = int(path.split("=")[1].split("&")[0])
        return {"from": start, "total": 12, "records": [{"body": {"step": start}}]}
    v.client.get = get
    v._catch_up(8)
    assert steps == [8, 9, 10, 11]
    v.client.get = lambda path: {"from": 12, "total": 14, "records": [{"body": {"step": 13}}]}
    with pytest.raises(Reject):
        v._catch_up(12)
    assert steps == [8, 9, 10, 11]
