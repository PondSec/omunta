"""VAULT-001b: vault service with seven holder processes (synthetic data, throwaway keys)."""
import os
import random
import subprocess
import sys
import time

import pytest

from omunta.research.vault import Keys, paper_code
from omunta.v32 import vault_service as VS

SRC = os.path.join(os.path.dirname(__file__), "..", "..", "src")
MARKER = b"SYNTHETIC-PLAINTEXT-MARKER-7f3a"


class Holders:
    def __init__(self, base, count=7):
        self.base, self.procs, self.addr = base, {}, {}
        os.makedirs(base, exist_ok=True)
        for i in range(count):
            self.start(f"h{i}", f"r{i}")

    def start(self, hid, region, port=0):
        env = dict(os.environ, PYTHONPATH=os.path.abspath(SRC))
        p = subprocess.Popen([sys.executable, "-m", "omunta.v32.vault_service", "holder",
                              "--dir", os.path.join(self.base, hid), "--region", region, "--port", str(port),
                              "--log", os.path.join(self.base, hid + ".log")],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        line = p.stdout.readline().decode()
        assert line.startswith("READY "), p.stderr.read().decode()
        self.procs[hid] = p
        self.addr[hid] = ("127.0.0.1", int(line.split()[1]), region)

    def stop(self, hid):
        p = self.procs.pop(hid)
        p.terminate()
        p.wait(10)

    def close(self):
        for hid in list(self.procs):
            self.stop(hid)


@pytest.fixture
def net(tmp_path):
    h = Holders(str(tmp_path / "holders"))
    yield h
    h.close()


def _doc(n=150_000):
    return MARKER + random.Random(1).randbytes(n)


def test_upload_list_retrieve_audit_across_processes(net, tmp_path):
    keys = Keys(bytes(range(32)))
    c = VS.VaultClient(keys, net.addr, str(tmp_path / "wallet"))
    aid = c.upload("akte.pdf", _doc())
    assert c.pending() == [] and c.list()[0]["complete"]
    assert c.retrieve(aid) == ("akte.pdf", _doc())
    assert c.status(aid)["level"] == "ok" and all(c.audit(aid, 1))
    # every holder process stored exactly one fragment, in its own directory
    held = {hid: VS.call(net.addr[hid][:2], {"op": "inventory"})[0]["items"] for hid in net.addr}
    assert sorted(i for items in held.values() for _, i in items) == list(range(7))
    # a new client instance (same keys) finds the anchor again from the catalogue
    c2 = VS.VaultClient(keys, net.addr, str(tmp_path / "wallet"))
    assert [r["anchor"] for r in c2.list()] == [aid]
    # another owner sees nothing
    assert VS.VaultClient(Keys(bytes(32)), net.addr, str(tmp_path / "wallet")).list() == []


def test_two_holders_down_still_readable_third_fails_cleanly(net, tmp_path):
    c = VS.VaultClient(Keys(bytes(range(32))), net.addr, str(tmp_path / "w"))
    aid = c.upload("a.txt", _doc(40_000))
    order = c.catalog[aid]["holders"]
    net.stop(order[0])
    net.stop(order[3])
    assert c.status(aid)["level"] == "degraded"
    assert c.retrieve(aid)[1] == _doc(40_000)
    net.stop(order[5])
    st = c.status(aid)
    assert st["level"] == "unavailable" and st["fragments"].count("unreachable") == 3
    with pytest.raises(VS.VaultError, match="nur 4 von 5"):
        c.retrieve(aid)


def test_corrupted_fragment_on_disk_is_detected_and_skipped(net, tmp_path):
    c = VS.VaultClient(Keys(bytes(range(32))), net.addr, str(tmp_path / "w"))
    aid = c.upload("a.txt", _doc(40_000))
    hid = c.catalog[aid]["holders"][2]
    path = os.path.join(net.base, hid, aid, "2.frag")
    raw = bytearray(open(path, "rb").read())
    raw[100] ^= 0xFF
    open(path, "wb").write(bytes(raw))
    assert c.status(aid)["fragments"][2] == "corrupt"
    assert any(c.audit(aid, e)[2] is False for e in range(1, 6))        # byte 100 sits in leaf 0 of 2
    assert c.retrieve(aid)[1] == _doc(40_000)


def test_holder_rejects_fragment_that_misses_the_root(net):
    addr = net.addr["h0"][:2]
    h, _ = VS.call(addr, {"op": "put", "aid": "ab" * 32, "idx": 0, "root": "00" * 32, "frag_len": 4096},
                   bytes(4096))
    assert h["ok"] == 0 and "root" in h["error"]
    assert VS.call(addr, {"op": "inventory"})[0]["items"] == []


def test_interrupted_upload_resumes_after_restart(net, tmp_path):
    keys = Keys(bytes(range(32)))
    home = str(tmp_path / "w")
    # stop two holders before the upload: the journal keeps both fragments pending
    victims = ["h1", "h4"]
    ports = {v: net.addr[v][1] for v in victims}
    for v in victims:
        net.stop(v)
    c = VS.VaultClient(keys, net.addr, home)
    aid = c.upload("b.bin", _doc(60_000))
    assert c.pending() == [aid] and len(c.catalog[aid]["confirmed"]) == 5
    assert os.path.exists(c._staging(aid))
    # wallet restarts, holders come back on the same ports
    for v in victims:
        net.start(v, net.addr[v][2], ports[v])
    c2 = VS.VaultClient(keys, net.addr, home)
    assert c2.resume() == {aid: 7}
    assert c2.pending() == [] and not os.path.exists(c2._staging(aid))
    assert c2.status(aid)["level"] == "ok"
    assert c2.retrieve(aid)[1] == _doc(60_000)


def test_no_plaintext_or_key_material_in_holder_files_or_logs(net, tmp_path):
    keys = Keys(bytes(range(32)))
    c = VS.VaultClient(keys, net.addr, str(tmp_path / "w"))
    aid = c.upload("geheim.txt", _doc(30_000))
    c.retrieve(aid)
    c.audit(aid, 2)
    time.sleep(0.2)
    secrets = [MARKER, b"geheim.txt", keys.master.hex().encode(), keys.kem_seed.hex().encode(),
               keys.dsa_seed.hex().encode(), paper_code(keys.master).encode()]
    for root, _, files in os.walk(net.base):
        for f in files:
            blob = open(os.path.join(root, f), "rb").read()
            for s in secrets:
                assert s not in blob, (f, s[:8])
    logs = b"".join(open(os.path.join(net.base, h + ".log"), "rb").read() for h in net.addr)
    assert b"put anchor=" in logs and aid.encode() not in logs     # only a 12-character prefix
    catalog = open(c.catalog_path, "rb").read()
    for s in secrets:
        assert s not in catalog
