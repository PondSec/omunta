"""POCC-002. Exercise node work and local operator tools on a real registry."""
import asyncio
import json

import pytest

pytest.importorskip("chiapos")
from pocc_world import PoccWorld, Plots
from omunta.core.params import STRICT_POCC_PROFILE
from omunta.http import HTTPError, Request
from omunta.node.api import build
from omunta.node.logic import NodeLogic


def request(w, ids):
    node = NodeLogic(w.genesis)
    node.ledger.reg = w.reg
    handler, _ = build(node).match("GET", "/v1/pocc")
    req = Request("GET", "/v1/pocc", {"cred": ids}, {}, b"", None)
    return json.loads(asyncio.run(handler(req)).body)


def test_work_tracks_epoch_and_submissions(tmp_path):
    w = PoccWorld(profile=STRICT_POCC_PROFILE)
    cid = w.admit("r0")
    for ids in ([], [cid, cid], ["bad"], ["0" * 64]):
        with pytest.raises(HTTPError):
            request(w, ids)
    assert request(w, [cid])["ticket"] is None
    t = Plots(tmp_path).ticket(1)
    w.register(cid, t, "home")
    assert not request(w, [cid])["probers"]
    w.to_epoch_open()
    row = request(w, [cid])
    assert row["pending"] == [0] and row["members"] == [cid]
    assert set(row["probers"]) == set(w.assigned("home"))
    assert row["deadline_round"] == w.book["opened"] + 1
    assert t["seed"].hex() not in json.dumps(row)
    w.honest_epoch({cid: t}, advance=False)
    row = request(w, [cid])
    assert not row["pending"] and row["group_reported"]


def test_operator_envelopes(tmp_path, capsys):
    from omunta import cli, keys

    def execute(*args):
        cli.main(["pocc", *map(str, args)])
        return json.loads(capsys.readouterr().out)

    w = PoccWorld(profile=STRICT_POCC_PROFILE)
    cid = w.admit("r0")
    guardian = tmp_path / "guardian.key"
    ticket = tmp_path / "ticket.key"
    keys.write_key(str(guardian), "guardian", w.seed[cid])
    pub = execute("keygen", "--ticket-key", ticket)["ticket"]
    assert ticket.stat().st_mode & 0o777 == 0o600
    path = execute("plot", "--directory", tmp_path, "--index", 0, "--k", 18, "--ticket-key", ticket)["path"]
    work = tmp_path / "work.json"
    work.write_text(json.dumps(request(w, [cid])))
    opts = ["--work", work, "--chain", w.chain, "--cred", cid, "--plot", f"0={path}"]
    registration = ["register", *opts, "--ticket-key", ticket, "--guardian-key", guardian, "--group", "g"]
    envelope = execute(*registration)
    assert envelope["change"]["ticket"] == pub
    assert envelope["t"] == "change" and w.seed[cid].hex() not in json.dumps(envelope)
    w.step(envelope["change"], with_round=False)
    w.to_epoch_open()
    w.to_epoch_open()
    work.write_text(json.dumps(request(w, [cid])))
    with pytest.raises(SystemExit, match="restarts probation"):
        execute(*registration)
    with pytest.raises(SystemExit, match="wrong epoch"):
        execute("prove", *opts, "--beacon", "0" * 64)
    proof = execute("prove", *opts, "--beacon", w.book["beacon"])
    w.step(proof["change"], with_round=False)
    assert w.book["cur"]["space"][cid] > 0
