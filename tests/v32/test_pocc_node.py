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
