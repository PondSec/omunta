"""v0.31 wallet: vault key endpoints (paper code, slips) through the real wallet process."""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

SRC = os.path.join(os.path.dirname(__file__), "..", "..", "src")
sys.path.insert(0, SRC)

from omunta.research import vault_keys as VK                 # noqa: E402


@pytest.fixture(scope="module")
def wallet(tmp_path_factory):
    d = tmp_path_factory.mktemp("wallet")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = dict(os.environ, PYTHONPATH=os.path.abspath(SRC) + os.pathsep + os.environ.get("PYTHONPATH", ""))
    p = subprocess.Popen([sys.executable, "-m", "omunta.wallet.server", "--port", str(port), "--network", "ab" * 32,
                          "--node", "http://127.0.0.1:1", "--data-dir", str(d)], env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    tok = Path(d, "wallet-ui.token")
    for _ in range(200):
        if tok.exists() and tok.stat().st_size:
            break
        time.sleep(.05)
    token = tok.read_text().strip()

    def call(path, body=None):
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/{path}",
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"X-Omunta-Token": token, "Content-Type": "application/json",
                                              "Host": f"127.0.0.1:{port}"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")
    for _ in range(100):
        try:
            if call("state")[0] == 200:
                break
        except OSError:
            time.sleep(.05)
    yield call
    p.terminate()
    p.wait(timeout=10)


def test_vault_needs_unlocked_wallet(wallet):
    status, _ = wallet("vault/new", {})
    assert status == 400


def test_vault_new_split_join(wallet):
    assert wallet("create", {"passphrase": "correct horse battery"})[0] == 200
    status, new = wallet("vault/new", {})
    assert status == 200 and len(new["code"].replace("-", "")) == 56
    assert VK.Keys(VK.from_paper_code(new["code"])).owner == new["owner"]
    status, sp = wallet("vault/split", {"code": new["code"], "t": 3, "n": 5})
    assert status == 200 and len(sp["shares"]) == 5
    status, back = wallet("vault/join", {"shares": [sp["shares"][4], sp["shares"][0], sp["shares"][2]]})
    assert status == 200 and back == new
    assert wallet("vault/join", {"shares": sp["shares"][:2]})[0] == 400
    typo = new["code"][:-1] + ("0" if new["code"][-1] != "0" else "1")
    assert wallet("vault/check", {"code": typo})[0] == 400
    assert wallet("vault/split", {"code": new["code"], "t": 6, "n": 5})[0] == 400
    assert wallet("vault/join", {"shares": "nope"})[0] == 400
