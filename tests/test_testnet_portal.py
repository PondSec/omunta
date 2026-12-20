"""WEB-002: check privacy boundary, readiness and static install instructions."""
import hashlib
import ipaddress
from pathlib import Path
import re
import runpy
import socket

import pytest

root = Path(__file__).resolve().parents[1]
site = root / "site" / "testnet"
join = runpy.run_path(str(site/"join.py"))
report = runpy.run_path(str(root/"tools/portal/sample.py"))["summary"]


def status():
    return dict(genesis_fingerprint=join["CHAIN"], profile="v32-adaptive-q7",
                peers_connected=31, slot_now=100, step=405, supply={"conserved": True},
                halted={}, ocgp_transport_blocker=None, identity="secret",
                registry=dict(last_slot=100, rounds=98, skipped_slots=2,
                              service_pool={"active": 3, "queue": 1, "queue_head": ["secret"]},
                              ocgp=dict(statuses={"active": 21}, election=4,
                                        next_election_round=100, frozen=False)))


def test_only_counters_leave_collector():
    rows = [{"status": "finalized", "txid": "secret"}]*49 + [{"status": "pending"}]*2
    data = report(status(), {"recent": rows, "pending": ["secret"]}, 10)
    assert data == dict(sampled=10, step=405, rounds=98, guardians=21, services=3,
                        queue=1, election=4, nextElection=100, observed=50,
                        finalized=49, pending=1, skipped=2, current=True)


@pytest.mark.parametrize("changes", [dict(halted={"registry": True}), dict(slot_now=102),
                                    dict(supply={"conserved": False}), dict(peers_connected=0),
                                    dict(ocgp_transport_blocker="blocked")])
def test_unhealthy(changes):
    s = dict(status(), **changes)
    assert not report(s, {"recent": [], "pending": []}, 10)["current"]
    assert not join["synced"](s)


@pytest.mark.parametrize("changes", [dict(genesis_fingerprint="other"), dict(profile="other"),
                                    dict(step="secret"), dict(step=-1), dict(step=True)])
def test_wrong_network_or_invalid_counter(changes):
    with pytest.raises(ValueError):
        report(dict(status(), **changes), {"recent": [], "pending": []}, 10)


def test_website_pins_installer():
    digest = hashlib.sha256((site/"join.py").read_bytes()).hexdigest()
    for lang in ["", "en"]:
        doc = (site/lang/"index.html").read_text()
        assert digest in doc and 'id="reading"' in doc and '--join' in doc
        assert 'github.com/PondSec/omunta/discussions' in doc
        assert '/testnet/' in (root/"site"/lang/"index.html").read_text()
    for path in site.rglob("*"):
        if path.is_file() and path.suffix in {".js", ".css", ".py", ".html"}:
            assert not re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", path.read_text())


def test_private_dns_and_duplicate_guardian_fail_closed(monkeypatch):
    legacy = dict(operators=[dict(region=f"r{i//4}", endpoint=dict(port=19650+i%4),
                                  p2p_key=str(i)) for i in reversed(range(28))])
    monkeypatch.setattr(socket, "gethostbyname", lambda _: "localhost")
    with pytest.raises(ValueError):
        join["contacts"](legacy, str)
    monkeypatch.setattr(socket, "gethostbyname", lambda _: str(ipaddress.IPv4Address(0x7f000001)))
    with pytest.raises(SystemExit):
        join["contacts"](legacy, str)
    monkeypatch.setattr(socket, "gethostbyname", lambda _: str(ipaddress.IPv4Address(0x08080808)))
    invites = join["contacts"](legacy, str)
    assert len(set(invites)) == 31 and invites[3].endswith(":19700/0") and invites[-1].endswith(":19727/27")
    with pytest.raises(SystemExit):
        join["contacts"](legacy, lambda _: "same")


def test_public_routes(monkeypatch):
    monkeypatch.syspath_prepend(str(root/"tools/portal"))
    import gateway as g
    for route in ("status", "peers", "admin", "events", "submit", "genesis", "txs?x=y",
                  "registry/records?from=0&limit=33", "tx/"+"x"*64, "coin/../status"):
        assert not g.READ.fullmatch("/v1/"+route)
    for route in ("txs", "supply", "tx/"+"a"*64, "address/"+"f"*64+"?after="+"0"*64,
                  "registry/records?from=388&limit=32", "registry/steps?from=1&limit=1"):
        assert g.READ.fullmatch("/v1/"+route)
    assert g.public(b'{"endpoint": null}') == b'{"endpoint":null}'
    for data in (b'{"endpoint":{}}', b'{"peers":[]}', b'{"label":"::1"}',
                 b'{"label":"192.0.2.1"}', b'{"secret":"no"}'):
        with pytest.raises(ValueError):
            g.public(data)


def test_relay_requires_signed_test_payment(monkeypatch):
    import json
    from omunta.core import coins, pq
    monkeypatch.syspath_prepend(str(root/"tools/portal"))
    import gateway as g
    seed = pq.new_seed()
    owner = pq.key_id(pq.public_key(seed))
    coin = dict(id=coins.claim_coin_id(owner, 1, 0), owner=owner, amount=42,
                origin=dict(claim=dict(step=1, op=owner, nonce=1, index=0)))
    tx = coins.make_tx(g.CHAIN, [coin], [dict(owner=owner, amount=40, memo=None)], 2, "ab"*16)
    valid = coins.sign_tx(tx, {owner: seed})
    assert g.signed(json.dumps(dict(t="tx", tx=valid)))[0] == coins.tx_id(valid)
    for obj in (dict(t="tx", tx=tx), dict(t="claim", tx=valid), dict(t="tx", tx=valid, admin=True),
                dict(t="tx", tx=dict(valid, chain="a"*64)), dict(t="tx", tx=dict(valid, nonce="cd"*16))):
        with pytest.raises(ValueError):
            g.signed(json.dumps(obj))


def test_compose_download(tmp_path):
    import zipfile
    package = runpy.run_path(str(root/"tools/portal/package.py"))
    path = tmp_path/"desktop.zip"
    package["build"](path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    for lang in ("", "en"):
        assert digest in (site/lang/"index.html").read_text()
    with zipfile.ZipFile(path) as z:
        assert z.read("join.py") == (site/"join.py").read_bytes()
        assert z.getinfo("Wallet.command").external_attr >> 16 & 0o100
        assert b"127.0.0.1:8650:8650" in z.read("compose.yaml")
        assert b"start.py link" in z.read("Wallet.cmd")


def test_explorer_cache_and_genesis(tmp_path):
    import json
    from shutil import copyfile
    build = runpy.run_path(str(root/"tools/portal/explorer.py"))["build"]
    source, output = tmp_path/"src", tmp_path/"dist"
    for filename in ("assets/style.css", "assets/mode.js", "explorer/app.js",
                     "explorer/index.html", "explorer/style.css"):
        (source/filename).parent.mkdir(exist_ok=True, parents=True)
        copyfile(root/"site"/filename, source/filename)
    app = (source/"explorer/app.js").read_text()
    launch = json.loads(app.split("const genesis = ", 1)[1].split("async function details", 1)[0])
    assert launch["chain"] == join["CHAIN"] and launch["sha256"] == join["GENESIS"]
    assert set(launch) == {"chain", "sha256", "start", "protocol", "profile", "regions",
                           "seats", "seconds", "reward", "limit", "premine", "founder"}

    def publish():
        build(output, source)
        html = (output/"explorer/index.html").read_text()
        refs = set(re.findall(r'"/(assets/explorer-[^"]+)"', html))
        assert len(refs) == 4
        for path in refs:
            assert hashlib.sha256((output/path).read_bytes()).hexdigest()[:20] in path
        return refs

    before = publish()
    css = source/"explorer/style.css"
    css.write_text(css.read_text()+"\n/* next version */\n")
    after = publish()
    assert len(before & after) == 3
    assert all((output/path).exists() for path in before | after)
