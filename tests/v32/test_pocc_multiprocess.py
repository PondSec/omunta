"""POCC-002 multi-process run: prober, uplink relays and provers are separate
OS processes; their measurement goes through the real ``v32-pocc`` registry
together with replica-verified chiapos proofs.

Scenario (tools/v32/pocc_multiprocess.py): an honest single credential on its
own uplink (B0), an honest household with two credentials declared in one
group (2 B0), a Sybil operator with four credentials in four declared groups
behind one 2 B0 uplink, and one with three credentials in one group behind
2 B0. MEASURED on loopback; not a WAN result.
"""
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("chiapos")

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "v32"))

import pocc_multiprocess as MP  # noqa: E402
from pocc_world import Plots, PoccWorld  # noqa: E402

B0 = MP.SCENARIO_B0


@pytest.fixture(scope="module")
def measured():
    return MP.run(MP.default_scenario(), b0=B0, lead=1.0, window=5.0)


def test_processes_and_content(measured):
    assert measured["processes"] == 3 + 4 + 10 and measured["probers"] == 3
    assert all(r["content_ok"] for rj in measured["raw"] for r in rj.values())
    for row in measured["raw"]:
        for r in row.values():
            assert r["bytes_rejected"] == 0
            assert r["bytes_before"] + r["bytes_in_window"] + r["bytes_after"] == r["bytes"]


@pytest.mark.parametrize("liar", [None, "inflate-sybil", "deflate-honest"])
def test_global_window_through_the_registry(measured, tmp_path, liar):
    """Three prober processes; optionally one of them lies in its report
    (POCC-002a): x20 for the Sybil groups or 0 for the honest ones."""
    w = PoccWorld(pocc_b0_bps=B0)
    plots = Plots(tmp_path)
    scen = MP.default_scenario()
    names = sorted(c for u in scen.values() for c in u["creds"])
    group = {c: g for u in scen.values() for c, g in u["creds"].items()}
    cid, tk = {}, {}
    for n in names:
        cid[n] = w.admit(f"r{len(cid) % 7}")
        tk[n] = plots.ticket(1)
        w.register(cid[n], tk[n], group[n], settle=False)
    w.to_epoch_open()
    w.to_epoch_open()                       # tickets count from epoch + 2 (POCC-002d)
    space = [e for n in names for e in w.space(cid[n], tk[n])]
    probes = []
    submitted = {}
    for g, a in measured["attestations"].items():
        totals = list(a["reports"])
        if liar == "inflate-sybil" and g.startswith(("gC", "gD")):
            totals[0] *= 20
        if liar == "deflate-honest" and g in ("gA", "gB"):
            totals[0] = 0
        submitted[g] = totals
        seats = w.assigned(g)
        probes.append(w.probe(g, 0, {cid[n]: b for n, b in a["members"].items()},
                              reports=dict(zip(seats, totals))))
    w.evidence(space, probes)
    w.to_epoch_open()
    units = {n: w.book["history"][cid[n]][-1] for n in names}
    rates = measured["rates"]
    cids = [f"C{i}" for i in range(1, 5)]
    aggregate = sum(rates[c] for c in cids)
    physical = sum(sum(row[c] for c in cids) for row in measured["per_prober"]) / measured["probers"]
    threshold = B0 * 970 // 1000
    medians = {g: sorted(row)[1] for g, row in submitted.items()}
    margins = {g: value - threshold * len(measured["attestations"][g]["members"])
               for g, value in medians.items()}
    print(json.dumps({"submitted_bps": submitted, "liar": liar, "units": units,
                      "median_bps": medians, "group_margin_bps": margins,
                      "measured_bps": measured["per_prober"],
                      "margin_bps": [{c: v - threshold for c, v in row.items()}
                                     for row in measured["per_prober"]],
                      "reports_bps": {g: a["reports"] for g, a in measured["attestations"].items()},
                      "C_median_sum_bps": aggregate, "C_received_bps": physical}, sort_keys=True))
    assert physical <= 2 * B0 * 1.03
    assert aggregate <= 2 * B0 * 1.03
    assert units["A"] == units["B1"] == units["B2"] == 1
    assert sum(units[c] for c in cids) == 0
    assert sum(units[f"D{i}"] for i in range(1, 4)) == 0


def test_separate_windows_would_multiply_one_uplink():
    """Control: the same Sybil probed group by group in separate windows passes
    with all four credentials. This is why the profile requires one global
    window per epoch; the registry cannot check timing itself (attestation)."""
    r = MP.run({"sybil-c": MP.default_scenario()["sybil-c"]}, b0=B0, lead=1.0, window=5.0, sequential=True)
    passed = sum(rate * 1000 // 970 >= B0 for rate in r["rates"].values())     # median of 3 probers
    assert passed == 4, r["per_prober"]


def test_export_preserves_window_counters(monkeypatch, tmp_path):
    path = tmp_path / "measurement.json"
    rows = [{"A": {"bytes_in_window": 73, "bytes_before": 5, "bytes_after": 11}}]

    def sample(*args, sequential, **kwargs):
        return dict(raw=rows, rates={}, per_prober=[], attestations={}, sequential=sequential,
                    probers=1, processes=3)

    monkeypatch.setattr(MP, "run", sample)
    MP.main(["--repeat", "1", "--out", str(path)])
    runs = json.loads(path.read_text())["runs"]
    assert [r["sequential"] for r in runs] == [False, True]
    assert [r["raw"] for r in runs] == [rows, rows]


def test_receipt_at_both_window_edges_counts():
    from unittest.mock import Mock

    data = MP.stream(b"x" * 32, "A", 10)
    conn = Mock()
    conn.recv.side_effect = [data[:1], data[1:3], data[3:6], data[6:], b""]
    times = iter([0.99, 1, 6, 6.01, 6.02])
    result = MP._receive("A", conn, b"x" * 32, 1, 6, 11, times.__next__)
    assert result == dict(bytes_before=1, bytes_in_window=5, bytes_after=4,
                          bytes_rejected=0, bytes=10, content_ok=True)
    conn.close.assert_called_once()


@pytest.mark.parametrize("first", [b"", TimeoutError()])
def test_missing_stream_is_not_a_valid_proof(first):
    from unittest.mock import Mock

    conn = Mock()
    conn.recv.side_effect = [first]
    result = MP._receive("A", conn, b"x" * 32, 1, 6, 11)
    assert result["content_ok"] is False
    assert result["bytes"] == result["bytes_in_window"] == 0
    conn.close.assert_called_once()


def test_result_timeout_reaps_all_workers():
    from queue import Empty
    from unittest.mock import Mock

    ctx = Mock()
    ctx.Queue.return_value.get.side_effect = Empty
    workers = [Mock() for _ in range(3)]
    ctx.Process.side_effect = workers
    for worker in workers:
        worker.is_alive.return_value = False
    with pytest.raises(Empty):
        MP._window({"a": {"rate": B0, "creds": ["A"]}}, B0, 1, 5, ctx, 1)
    for worker in workers:
        worker.terminate.assert_called_once()
        worker.join.assert_called_once_with(5)
    ctx.Queue.return_value.close.assert_called_once()


@pytest.mark.parametrize("stage,role", [(0, "prober"), (1, "relay"), (2, "prover")])
def test_start_timeout_stops_at_failed_worker(stage, role):
    from unittest.mock import Mock

    ctx = Mock()
    ctx.Event.return_value.wait.side_effect = [True] * stage + [False]
    with pytest.raises(TimeoutError, match=role):
        MP._window({"a": {"rate": B0, "creds": ["A"]}}, B0, 1, 5, ctx, 1)
    assert ctx.Process.call_count == stage + 1
    assert ctx.Process.return_value.terminate.call_count == stage + 1
    ctx.Queue.return_value.get.assert_not_called()


@pytest.mark.parametrize("profile,factor,expected", [
    ("v32-pocc", 1, 0), ("v32-pocc", 20, 1), ("v32-pocc-strict", 20, 0),
])
def test_replay_legacy_c3_rate_skew(tmp_path, profile, factor, expected):
    """50ed506 loopback replay, pass 3. Inflation selects the faster honest link."""
    w = PoccWorld(profile=profile, pocc_b0_bps=B0)
    cid = w.admit("r0")
    ticket = Plots(tmp_path).ticket(1)
    w.register(cid, ticket, "gC3", settle=False)
    w.to_epoch_open()
    w.to_epoch_open()
    path = Path(__file__).resolve().parents[2] / "research/v32/sybil/relay-skew.json"
    runs = json.loads(path.read_text())["runs"]
    rows = next(r["rows"] for r in runs if r["pair"] == 3 and r["variant"] == "old")
    rates = [row[2] for row in rows]
    rates[0] *= factor
    reports = dict(zip(w.assigned("gC3"), rates))
    probe = w.probe("gC3", 0, {cid: B0}, reports=reports)
    w.evidence(w.space(cid, ticket), [probe])
    w.to_epoch_open()
    assert w.book["history"][cid][-1] == expected
