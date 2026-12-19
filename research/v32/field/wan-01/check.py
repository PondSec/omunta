"""PERF-001c: offline consistency checks for the December field observations."""

import csv
from collections import Counter
from datetime import datetime
from pathlib import Path


def table(name):
    with Path(__file__).with_name(name + ".csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def check():
    if not __debug__:
        raise RuntimeError("Run without -O to enable evidence checks")
    rounds = table("rounds")
    assert [int(r["slot"]) for r in rounds] == list(range(20, 30))
    assert [int(r["wan_delivered"]) for r in rounds] == [0] * 7 + [1] * 3
    assert [int(r["step"]) for r in rounds[-3:]] == [43, 46, 47]
    for r in rounds:
        assert int(r["assigned_nodes"]) == 2
        assert int(r["delivered_nodes"]) == 1 + int(r["wan_delivered"])
        assert len(bytes.fromhex(r["registry_value"])) == 32

    samples = table("samples")
    times = [datetime.fromisoformat(r["utc"]) for r in samples]
    assert len(times) == 21 and all(a < b for a, b in zip(times, times[1:]))
    assert (times[-1] - times[0]).total_seconds() >= 300
    assert {r["step"] for r in samples} == {"47", "48"}
    for r in samples:
        previous = [s for s in rounds if int(s["step"]) < int(r["step"])]
        assert len(previous) == int(r["assigned"])
        assert sum(int(s["wan_delivered"]) for s in previous) == int(r["delivered"])
        assert int(r["misses"]) == 0 and int(r["tcp_sessions"]) == 29
        assert 0 < float(r["median_srtt_ms"]) <= float(r["p95_srtt_ms"])
        assert int(r["earned_atoms"]) == 400_000_000 * int(r["delivered"])
        assert int(r["claimed_atoms"]) == 216_000_000
        assert sum(int(r[k + "_atoms"]) for k in ("claimed", "available", "locked")) == int(r["earned_atoms"])

    replicas = table("replicas")
    assert len(replicas) == 58
    seats = {"seed"} | {f"r{i}-g{j}" for i in range(7) for j in range(4)}
    for name, sample in (("snap1", samples[0]), ("snap2", samples[-1])):
        rows = [r for r in replicas if r["snapshot"] == name]
        assert {r["seat"] for r in rows} == seats
        assert len({r["head"] for r in rows}) == 1
        for r in rows:
            assert r["step"] == sample["step"] and r["peers"] == "30"
            assert int(r["full_peers"]) == (2 if r["seat"] == "seed" else 3)
            assert r["wan_earned_atoms"] == sample["earned_atoms"]
            assert r["wan_delivered"] == sample["delivered"]

    probes = table("tcp")
    assert Counter(r["endpoint"] for r in probes) == dict.fromkeys(
        ["seed", "guardian-0", "guardian-13", "guardian-27"], 2
    )
    assert all(float(r["connect_ms"]) > 0 for r in probes)
    print("WAN-01 consistent: 10 assignments, 21 samples, 58 replica reads, 8 TCP connects")


if __name__ == "__main__":
    check()
