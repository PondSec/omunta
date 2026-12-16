"""v0.22 storage migration on an isolated copy: interrupt, rollback, corruption, restart."""
import json
import os
import shutil
import sqlite3
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "v20"))
from test_stabilization import Chain  # noqa: E402

from omunta import storage as S  # noqa: E402
from omunta.node.logic import NodeLogic  # noqa: E402

TOOL = os.path.join(os.path.dirname(__file__), "..", "..", "tools", "v22", "migrate_storage.py")


def run(*args, env=None):
    e = dict(os.environ, **(env or {}))
    p = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True, env=e)
    return p.returncode, (json.loads(p.stdout) if p.stdout.strip().startswith("{") else p.stderr)


@pytest.fixture
def legacy_db(tmp_path, monkeypatch):
    monkeypatch.setenv("OMUNTA_STORAGE", "legacy")
    path = str(tmp_path / "ledger.sqlite3")
    chain = Chain(4, db_path=path)
    coins = chain.fund(2)
    for i, coin in enumerate(coins[:6]):
        chain.ledger._apply_coin(chain.decision(coin, i))
    head, spent = chain.ledger.reg.head, set(chain.ledger.spent)
    chain.ledger.close()
    monkeypatch.delenv("OMUNTA_STORAGE")
    return chain, path, head, spent


def reopen(chain, path):
    node = NodeLogic(chain.genesis, db_path=path, clock=lambda: 1000)
    state = node.ledger.reg.head, set(node.ledger.spent), node.ledger.supply()["conserved"]
    node.ledger.close()
    return state


def packed_rows(path):
    db = sqlite3.connect(path)
    n = sum(S.is_packed(b) for (b,) in db.execute("SELECT record FROM registry UNION ALL SELECT record FROM coin_decisions"))
    db.close()
    return n


def test_compact_interrupt_rollback_and_restart(legacy_db, tmp_path):
    chain, original, head, spent = legacy_db
    copy = str(tmp_path / "copy.sqlite3")
    shutil.copy(original, copy)                       # never migrate the live file
    code, out = run("compact", copy, "--limit", "3")   # interrupted after three rows
    assert code == 0 and out["changed_rows"] == 3 and out["canonical_bytes_unchanged"]
    assert reopen(chain, copy) == (head, spent, True)  # mixed rows replay
    code, out = run("compact", copy, "--vacuum")
    assert code == 0 and out["canonical_bytes_unchanged"]
    _, base = run("manifest", original)
    for table in ("registry", "coin_decisions"):
        assert out["after"][table]["stored_bytes"] < 0.7 * base[table]["stored_bytes"]
        assert out["after"][table]["canonical_sha3"] == base[table]["canonical_sha3"]
    assert reopen(chain, copy) == (head, spent, True)
    code, out = run("legacy", copy)                    # data rollback, signer untouched
    assert code == 0 and out["canonical_bytes_unchanged"] and packed_rows(copy) == 0
    assert reopen(chain, copy) == (head, spent, True)


def test_corrupt_compact_row_is_detected(legacy_db, tmp_path):
    chain, original, head, _ = legacy_db
    copy = str(tmp_path / "copy.sqlite3")
    shutil.copy(original, copy)
    assert run("compact", copy)[0] == 0
    db = sqlite3.connect(copy)
    (blob,) = db.execute("SELECT record FROM registry WHERE step=1").fetchone()
    bad = bytearray(blob)
    bad[len(bad) // 2] ^= 0x55
    db.execute("UPDATE registry SET record=? WHERE step=1", (bytes(bad),))
    db.commit()
    db.close()
    with pytest.raises(Exception):
        reopen(chain, copy)


def test_refuses_signer_and_active_wal(tmp_path):
    signer = tmp_path / "signer.sqlite3"
    sqlite3.connect(signer).close()
    code, err = run("compact", str(signer))
    assert code != 0 and "signer" in err
    live = str(tmp_path / "live.sqlite3")
    db = sqlite3.connect(live)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE registry(step INTEGER PRIMARY KEY, record BLOB)")
    db.execute("INSERT INTO registry VALUES(0, x'7b7d')")
    db.commit()
    code, err = run("compact", live)
    db.close()
    assert code != 0 and "WAL" in err
