"""v0.22 storage guard and signer behaviour when the journal cannot persist."""
import os
import sqlite3
import subprocess
import tempfile
from types import SimpleNamespace

import pytest

from omunta.consensus.signer import Signer, SignerPaused
from omunta.core import messages as M
from omunta.node.diskguard import DiskGuard

CHAIN = "c" * 64


def vote(value, view=0, phase="commit"):
    return {"chain": CHAIN, "obj": "registry", "step": 3, "parent": "p" * 64, "version": 0,
            "config": "f" * 64, "view": view, "phase": phase, "value": value}


def fake_fs(free):
    return lambda path: SimpleNamespace(f_bavail=free[0], f_frsize=1)


def test_states_eta_and_hysteresis(tmp_path):
    free, own = [10_000], [0]
    g = DiskGuard(str(tmp_path), warn_bytes=5_000, halt_bytes=1_000, warn_hours=1,
                  statvfs=fake_fs(free), measure=lambda p: (own[0], own[0]))
    assert g.sample(0)["state"] == "ok"
    own[0], free[0] = 3_600, 6_400       # one byte per second of growth
    info = g.sample(3600)
    assert info["growth_bytes_per_hour"] == 3600 and info["state"] == "ok"
    assert info["hours_until_halt"] == pytest.approx(1.5, abs=0.01)
    own[0], free[0] = 6_000, 4_000
    assert g.sample(6000)["state"] == "warn"
    signer = Signer(":memory:", os.urandom(32), CHAIN)
    free[0] = 900
    g.sample(6100)
    g.apply(signer)
    assert signer.paused and g.state == "critical"
    with pytest.raises(SignerPaused):
        signer.vote(vote("a" * 64))
    with pytest.raises(SignerPaused):
        signer.sign_probation(1, "a" * 64)
    free[0] = 1_100                       # above halt but inside the hysteresis band
    g.sample(6200)
    g.apply(signer)
    assert signer.paused
    free[0] = 2_000
    g.sample(6300)
    g.apply(signer)
    assert signer.paused is None and signer.vote(vote("a" * 64))


def test_paused_signer_may_repeat_an_identical_journalled_vote():
    s = Signer(":memory:", os.urandom(32), CHAIN)
    sig = s.vote(vote("a" * 64))
    s.pause("free space test")
    assert s.vote(vote("a" * 64)) == sig
    with pytest.raises(SignerPaused):
        s.vote(vote("a" * 64, view=1, phase="prepare"))


def test_full_journal_releases_no_signature(tmp_path):
    path = str(tmp_path / "signer.sqlite3")
    s = Signer(path, os.urandom(32), CHAIN)
    pages = s.db.execute("PRAGMA page_count").fetchone()[0]
    s.db.execute(f"PRAGMA max_page_count={pages}")
    released = []
    for i in range(50):
        try:
            released.append(s.vote(vote(f"{i:064x}", view=i, phase="prepare")))
        except sqlite3.OperationalError as e:
            assert "full" in str(e)
            break
    else:
        pytest.fail("journal never filled")
    stored = s.db.execute("SELECT COUNT(*) FROM votes").fetchone()[0]
    assert stored == len(released)        # every released signature is durable, nothing else was released
    s.close()


def _tmpfs():
    if os.geteuid() != 0:
        return None
    d = tempfile.mkdtemp(prefix="omunta-enospc-")
    if subprocess.run(["mount", "-t", "tmpfs", "-o", "size=1m", "tmpfs", d], capture_output=True).returncode:
        os.rmdir(d)
        return None
    return d


def test_real_enospc_on_bounded_tmpfs():
    d = _tmpfs()
    if d is None:
        pytest.skip("needs root to mount a bounded tmpfs; host disk is never filled")
    try:
        s = Signer(os.path.join(d, "signer.sqlite3"), os.urandom(32), CHAIN)
        with open(os.path.join(d, "filler"), "wb") as f:
            try:
                while True:
                    f.write(b"\0" * 4096)
                    f.flush()
            except OSError:
                pass
        released, failed = [], 0
        for i in range(200):
            try:
                released.append(s.vote(vote(f"{i:064x}", view=i, phase="prepare")))
            except sqlite3.OperationalError:
                failed += 1
                break
        assert failed == 1
        assert s.db.execute("SELECT COUNT(*) FROM votes").fetchone()[0] == len(released)
        s.close()
    finally:
        subprocess.run(["umount", d])
        os.rmdir(d)


def test_prune_keeps_commit_once_and_votes():
    s = Signer(":memory:", os.urandom(32), CHAIN)
    s.vote(vote("a" * 64, phase="precommit"), lock={"x": 1}, high={"q": 1}, high_body={"b": "x" * 1000})
    s.vote(vote("a" * 64))
    assert s.db.execute("SELECT COUNT(*) FROM state").fetchone()[0] == 1
    s.prune_below("registry", 4)
    assert s.db.execute("SELECT COUNT(*) FROM state").fetchone()[0] == 0
    assert s.committed_value("registry", 3) == "a" * 64
    from omunta.consensus.signer import SignOnceViolation
    with pytest.raises(SignOnceViolation):
        s.vote(vote("b" * 64, view=2))            # commit-once still enforced after pruning
