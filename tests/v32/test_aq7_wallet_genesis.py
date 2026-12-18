"""SCALE-001d: a wallet verifies and caches a paged AQ7 genesis."""
import asyncio
import json
from urllib.parse import parse_qs, urlsplit

import pytest

from omunta.core import genesis as G
from omunta.core.codec import Reject
from omunta.http import Request
from omunta.node.api import build
from omunta.node.logic import NodeLogic
from omunta.wallet.verify import Verifier
from test_aq7_profile import aq7_world


def test_wallet_verifies_all_genesis_pages_before_caching(tmp_path, monkeypatch):
    genesis = aq7_world(12).genesis
    pin = G.fingerprint(genesis)
    router = build(NodeLogic(genesis))

    class Client:
        corrupt = False
        requests = 0

        def get(self, url):
            path = urlsplit(url)
            handler, _ = router.match("GET", path.path)
            request = Request("GET", path.path, parse_qs(path.query), {}, b"", None)
            self.requests += 1
            data = json.loads(asyncio.run(handler(request)).body)
            if self.corrupt and request.arg("from") == "16":
                data["from"] = 0
            return data

    wallet = Verifier(str(tmp_path), "http://127.0.0.1", pin)
    wallet.client = client = Client()
    client.corrupt = True
    with pytest.raises(Reject, match="wrong genesis declaration page"):
        wallet._genesis()
    assert not (tmp_path / "genesis.json").exists()

    client.corrupt = False

    def interrupted_write(genesis, stream):
        stream.write(G.AQ7_FILE_HEADER)
        raise OSError("cache write interrupted")

    with monkeypatch.context() as patch:
        patch.setattr(G, "write_file", interrupted_write)
        with pytest.raises(OSError, match="cache write interrupted"):
            wallet._genesis()
    assert not list(tmp_path.iterdir())

    client.requests = 0
    assert wallet._genesis() == genesis
    assert client.requests == 7
    assert (tmp_path / "genesis.json").read_bytes().startswith(G.AQ7_FILE_HEADER)
    assert wallet._genesis() == genesis
    assert client.requests == 7
