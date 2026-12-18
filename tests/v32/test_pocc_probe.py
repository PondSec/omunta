"""POCC-001: concurrent upload probe over real TCP with an emulated shared uplink.

Margins are wide (half and double the predicted limit) so that scheduling
jitter cannot flip the result; the boundary itself is measured by
tools/v32/pocc_probe.py and documented in docs/v32/aq7/POCC.md."""
import importlib.util
import os

import pytest

_spec = importlib.util.spec_from_file_location(
    "pocc_probe", os.path.join(os.path.dirname(__file__), "..", "..", "tools", "v32", "pocc_probe.py"))
PP = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(PP)

UP = 8_000_000            # 8 Mbit/s emulated uplink
PROBE = 100_000           # bytes per probe
WINDOW = 1.0              # seconds -> predicted limit 10


def test_predicted_limit():
    assert PP.T.per_ticket_overhead_limit(UP, PROBE, WINDOW) == 10


def test_half_the_limit_passes_concurrently():
    r = PP.experiment(5, UP, PROBE, WINDOW, "concurrent")
    assert r["passed"] == 5


def test_double_the_limit_is_capped_concurrently_but_passes_sequentially():
    """The same uplink presented one prover after another passes every probe:
    only the concurrent window stops one uplink from counting many times."""
    conc = PP.experiment(20, UP, PROBE, WINDOW, "concurrent")
    assert conc["passed"] <= conc["predicted_max"] == 10     # bytes through one uplink are bounded
    assert PP.experiment(20, UP, PROBE, WINDOW, "sequential")["passed"] == 20


def test_response_is_bound_to_nonce_and_prover():
    a = PP.expected(bytes(32), 1, 64)
    assert a != PP.expected(bytes(31) + b"\x01", 1, 64) and a != PP.expected(bytes(32), 2, 64)
    assert len(PP.expected(os.urandom(32), 0, PROBE)) == PROBE


@pytest.mark.parametrize("rate", [1e6, 4e6])
def test_bucket_rate(rate):
    import time
    b = PP.Bucket(rate)
    t = time.monotonic()
    for _ in range(int(rate // 4 // PP.CHUNK)):
        b.take(PP.CHUNK)
    dt = time.monotonic() - t
    assert 0.2 <= dt <= 0.6          # a quarter second of tokens, generous bounds
