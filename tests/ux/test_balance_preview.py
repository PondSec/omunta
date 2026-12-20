import pytest

from omunta.core.codec import Reject
from omunta.wallet.service import WalletService


def test_preview_is_private_and_never_spendable(tmp_path):
    path = tmp_path / "wallet"
    svc = WalletService(str(path), "http://localhost:8650", "ab" * 32)
    password = "temporary test password for preview"
    svc.create(password)
    original = path.read_bytes()
    assert svc.balance_preview() is None
    stale = {"sync": "verified-but-possibly-stale", "verified_step": 426}
    v = svc.verifier
    v.sync = v.state = lambda: stale
    from types import SimpleNamespace
    v.ledger = SimpleNamespace(reg=SimpleNamespace(s=dict(issued=1, rounds=1, last_slot=1,
                                                         version=1, pool=0)),
                               params=SimpleNamespace(accelerated=False))
    rows = [{"origin": "verified", "state": "stale-node-data", "coin": {"amount": 123456789}}]
    v.coins_of = lambda keys: rows
    ov = svc.overview()
    assert ov["balance"]["spendable"] == 0
    assert ov["preview"]["amount"] == 123456789
    with pytest.raises(Reject):
        svc.plan(1, 0)
    assert path.read_bytes() == original
    cache = tmp_path / "wallet.preview"
    assert b"123456789" not in cache.read_bytes()
    svc.lock()
    with pytest.raises(Reject):
        svc.balance_preview()
    svc.unlock(password)
    assert svc.balance_preview() == ov["preview"]
    rows[0]["origin"] = "unverified-origin"
    assert svc.overview()["preview"] == ov["preview"]
    stale["sync"] = "conflict"
    assert svc.overview()["preview"] is None
    cache.write_bytes(b"corrupt")
    assert svc.balance_preview() is None
