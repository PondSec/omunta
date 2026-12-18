"""POCC-002c. Local stopwatch and compression guard, no consensus deadline."""
import sys
from pathlib import Path

import pytest

pytest.importorskip("chiapos")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "v32"))

import pocc_deadline as bench  # noqa: E402


def test_local_probe_checks_compression_and_deadline(tmp_path, monkeypatch):
    ticket, _ = bench.pq.keypair()
    path = Path(bench.create_plot(str(tmp_path), ticket, 0, 18)[0])
    other, _ = bench.pq.keypair()
    with pytest.raises(ValueError, match="plot not bound"):
        bench.Prover(other, {0: str(path)})
    with pytest.raises(ValueError, match="compressed k32"):
        bench.measure(path, ticket, 0, 1, compressed=True)
    ticks = iter([0, 19_000_000_000, 20_000_000_001])
    monkeypatch.setattr(bench.time, "perf_counter_ns", lambda: next(ticks))
    result = bench.measure(path, ticket, 0, 1)
    assert result["k"] == 18 and result["compression"] == 0
    assert result["passed"] == 0 and result["samples"][0]["verify_ns"] == 1_000_000_001
