"""POCC-002 multi-process run: prober, uplink relays and provers are separate
OS processes; their measurement goes through the real ``v32-pocc`` registry
together with replica-verified chiapos proofs.

Scenario (tools/v32/pocc_multiprocess.py): an honest single credential on its
own uplink (B0), an honest household with two credentials declared in one
group (2 B0), a Sybil operator with four credentials in four declared groups
behind one 2 B0 uplink, and one with three credentials in one group behind
2 B0. MEASURED on loopback; not a WAN result.
"""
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
    return MP.run(MP.default_scenario(), b0=B0, lead=0.5, window=2.0)


def test_processes_and_content(measured):
    assert measured["processes"] == 1 + 4 + 10
    assert all(r["content_ok"] for r in measured["raw"].values())


def test_global_window_through_the_registry(measured, tmp_path):
    w = PoccWorld(pocc_b0_bps=B0)
    plots = Plots(tmp_path)
    scen = MP.default_scenario()
    names = sorted(c for u in scen.values() for c in u["creds"])
    group = {c: g for u in scen.values() for c, g in u["creds"].items()}
    cid, tk = {}, {}
    for n in names:
        cid[n] = w.admit(f"r{len(cid) % 7}")
        tk[n] = plots.ticket(1)
        w.register(cid[n], tk[n], group[n])
    w.to_epoch_open()
    space = [e for n in names for e in w.space(cid[n], tk[n])]
    probes = [w.probe(g, a["total_bps"], {cid[n]: b for n, b in a["members"].items()})
              for g, a in measured["attestations"].items()]
    w.evidence(space, probes)
    w.to_epoch_open()
    units = {n: w.book["history"][cid[n]][-1] for n in names}
    assert units["A"] == units["B1"] == units["B2"] == 1                 # honest: one unit each
    assert sum(units[f"C{i}"] for i in range(1, 5)) == 0                  # 4 groups on 2 B0: nobody reaches B0
    assert sum(units[f"D{i}"] for i in range(1, 4)) == 0                  # 3 claims on 2 B0: all scaled below B0
    rates = measured["rates"]
    assert sum(rates[f"C{i}"] for i in range(1, 5)) <= 2 * B0 * 1.03      # one uplink is never multiplied


def test_separate_windows_would_multiply_one_uplink():
    """Control: the same Sybil probed group by group in separate windows passes
    with all four credentials. This is why the profile requires one global
    window per epoch; the registry cannot check timing itself (attestation)."""
    r = MP.run({"sybil-c": MP.default_scenario()["sybil-c"]}, b0=B0, lead=0.5, window=2.0, sequential=True)
    passed = sum(rate * 1000 // 970 >= B0 for rate in r["rates"].values())
    assert passed == 4
