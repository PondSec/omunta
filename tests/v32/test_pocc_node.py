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


def test_signed_reports_and_combination(tmp_path, capsys):
    from omunta import cli, keys

    w = PoccWorld(profile=STRICT_POCC_PROFILE)
    cid = w.admit("r0")
    t = Plots(tmp_path).ticket(1)
    w.register(cid, t, "home")
    w.to_epoch_open()
    work, claims = tmp_path / "work.json", tmp_path / "claims.json"
    work.write_text(json.dumps(request(w, [cid])))
    claims.write_text(json.dumps({cid: 5_000_000}))
    opts = ["--work", str(work), "--chain", w.chain, "--cred", cid,
            "--beacon", w.book["beacon"], "--claims", str(claims)]
    seeds = w.seat_seeds()
    args = []
    for seat in w.assigned("home"):
        path = str(tmp_path / seat / "guardian.key")
        keys.write_key(path, "guardian", seeds[seat])
        report = ["pocc", "report", *opts, "--guardian-key", path, "--received-bytes", "6250000"]
        with pytest.raises(SystemExit, match="not assigned"):
            cli.main([*report, "--seat", "unknown"])
        cli.main([*report, "--seat", seat])
        signed = tmp_path / seat / "report"
        signed.write_text(capsys.readouterr().out)
        assert json.loads(signed.read_text())[1] == 7_500_000
        args.extend(["--report", str(signed)])
    combine = ["pocc", "combine", *opts]
    original = signed.read_text()
    tampered = json.loads(original)
    tampered[1] += 1
    signed.write_text(json.dumps(tampered))
    with pytest.raises(SystemExit, match="signature"):
        cli.main(combine + args)
    signed.write_text(original)
    with pytest.raises(SystemExit, match="majority"):
        cli.main(combine + args[:2])
    with pytest.raises(SystemExit, match="duplicate"):
        cli.main(combine + args[:2] * 2)
    claims.write_text(json.dumps({cid: 6_000_000}))
    with pytest.raises(SystemExit, match="signature"):
        cli.main(combine + args)
    claims.write_text(json.dumps({cid: 5_000_000}))
    cli.main(combine + args)
    envelope = json.loads(capsys.readouterr().out)
    w.step(envelope["change"], with_round=False)
    assert w.book["cur"]["bw"][cid] == 5_000_000


def test_beacon_restart_and_reveal_window(tmp_path, capsys):
    from omunta import cli, keys

    w = PoccWorld(profile=STRICT_POCC_PROFILE)
    cid = w.ops[0].op_id
    work, journal = tmp_path / "work", tmp_path / "secret"
    key = tmp_path / "guardian.key"
    keys.write_key(str(key), "guardian", w.seed[cid])
    row = request(w, [cid])
    work.write_text(json.dumps(row))
    opts = ["--work", str(work), "--chain", w.chain, "--cred", cid,
            "--epoch", "2", "--seat", row["guardian_seat"], "--journal", str(journal)]
    commit = ["pocc", "commit", *opts, "--guardian-key", str(key)]
    reveal = ["pocc", "reveal", *opts]
    cli.main(commit)
    output = capsys.readouterr().out
    assert journal.stat().st_mode & 0o777 == 0o600
    assert json.loads(journal.read_text())[4] not in output
    change = json.loads(output)["change"]
    cli.main(commit)
    assert json.loads(capsys.readouterr().out)["change"]["commit"] == change["commit"]
    w.step(change, with_round=False)
    with pytest.raises(SystemExit, match="outside reveal"):
        cli.main(reveal)
    w.to_epoch_open()
    work.write_text(json.dumps(request(w, [cid])))
    journal.chmod(0o644)
    with pytest.raises(SystemExit, match="permissions"):
        cli.main(reveal)
    journal.chmod(0o600)
    cli.main(reveal)
    w.step(json.loads(capsys.readouterr().out)["change"], with_round=False)
    work.write_text(json.dumps(request(w, [cid])))
    with pytest.raises(SystemExit, match="no matching"):
        cli.main(reveal)
    w.to_epoch_open()
    assert w.book["rand"]["status"] == "ok" and not w.book["counters"]["withheld"]


def test_lab_tail_read_preserves_challenge_indices(tmp_path, monkeypatch):
    from unittest.mock import Mock
    from omunta.v32 import pocc_prover as mod

    path = tmp_path / "tail.plot"
    path.write_bytes(bytes(1024))
    disk = Mock()
    disk.get_size.return_value = 18
    disk.get_full_proof.return_value = b"proof"
    prover = object.__new__(mod.Prover)
    prover.pub, prover.paths, prover.provers = "ticket", {0: path}, {0: disk}
    monkeypatch.setattr(mod.T, "epoch_challenges", lambda *args: [b"a", b"b"])
    tail = RuntimeError("badbit or failbit after reading size 9998 at position 512")
    disk.get_qualities_for_challenge.side_effect = [tail, [b"quality"]]
    with pytest.warns(RuntimeWarning, match="challenge 0 omitted"):
        row, = prover.space_entries("id", "beacon", 0, 2)
    assert row["proofs"] == [[1, b"proof".hex()]]
    disk.get_full_proof.assert_called_once_with(b"b", 0)
    for k, size, error in [(32, 1024, tail), (18, 512, tail), (18, 10510, tail),
                           (18, 1024, RuntimeError("disk unavailable"))]:
        path.write_bytes(bytes(size))
        disk.get_size.return_value = k
        disk.get_qualities_for_challenge.side_effect = error
        with pytest.raises(RuntimeError) as caught:
            prover.space_entries("id", "beacon", 0, 2)
        assert caught.value is error
