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
