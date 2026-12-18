"""v0.32 PoCC research profile: capacity model, exclusive binding, real
chiapos plots bound to ticket keys, concurrency of bandwidth, probation,
expiry, integration with the adaptive controller."""
import os

import pytest
from hypothesis import given, settings, strategies as st

from omunta.core import pq
from omunta.core.codec import H, Reject
from omunta.research import space_tickets as T
from omunta.v32 import controller as C
from omunta.v32 import pocc as P

GIB = P.GIB
MBIT = P.MBIT


def lab_params(**kw):
    kw.setdefault("min_k", 18)
    kw.setdefault("s0_bytes", P.plot_bytes(18))
    kw.setdefault("b0_bps", 5 * MBIT)
    kw.setdefault("probation_epochs", 10)
    kw.setdefault("availability_permille", 900)
    return P.PoCCParams(**kw)


def test_capacity_formula_and_defaults():
    p = P.PoCCParams()
    assert (p.s0_bytes, p.b0_bps, p.availability_permille, p.probation_epochs) == (64 * GIB, 5 * MBIT, 980, 180)
    assert P.capacity(130 * GIB, 11 * MBIT, p) == 2
    assert P.capacity(130 * GIB, 9 * MBIT, p) == 1
    assert P.capacity(63 * GIB, 100 * MBIT, p) == 0


def test_64_gib_is_incompatible_with_the_k32_floor():
    c = P.PoCCParams().compatibility()
    assert not c["compatible"] and c["k32_plot_gib"] > 64            # ~97.5 GiB per k=32 plot
    c31 = P.PoCCParams(min_k=31).compatibility()
    assert c31["compatible"] and c31["largest_k_fitting"] == 31 and c31["plots_per_unit"] == 1
    assert c31["bound_bytes_per_unit"] < 64 * GIB                     # ~47 GiB bound, rest unprovable
    c128 = P.PoCCParams(s0_bytes=128 * GIB).compatibility()
    assert c128["compatible"] and c128["largest_k_fitting"] == 32


@settings(max_examples=400, deadline=None)
@given(st.lists(st.tuples(st.integers(0, 10**13), st.integers(0, 10**10)), min_size=1, max_size=12),
       st.integers(1, 10**12), st.integers(1, 10**9))
def test_non_amplification_by_splitting(parts, s0, b0):
    p = P.PoCCParams(s0_bytes=s0, b0_bps=b0)
    split = sum(P.capacity(S, B, p) for S, B in parts)
    joint = P.capacity(sum(S for S, _ in parts), sum(B for _, B in parts), p)
    assert split <= joint


def _reg(n=10, **kw):
    r = P.Registry(lab_params(probation_epochs=n, **kw))
    return r


def _epoch(r, plots, probes, **kw):
    return r.close_epoch([{"pid": a, "plot_id": b, "k": k} for a, b, k in plots], probes, **kw)


def test_plot_counts_once_for_one_owner():
    r = _reg()
    r.register("a", "r0"); r.register("b", "r0")
    plot = "11" * 32
    u = _epoch(r, [("a", plot, 18), ("b", plot, 18), ("a", plot, 18)],
               [{"group": "g1", "total_bps": 50 * MBIT, "members": {"a": 10 * MBIT, "b": 10 * MBIT}}])
    assert u == {"a": 1, "b": 0}
    u = _epoch(r, [("b", plot, 18)], [{"group": "g", "total_bps": 50 * MBIT, "members": {"b": 10 * MBIT}}])
    assert u["b"] == 0                                               # binding is permanent


def test_shared_uplink_is_not_multiplied():
    r = _reg()
    for i in range(4):
        r.register(f"p{i}", "r0")
    plots = [(f"p{i}", f"{i:02x}" * 32, 18) for i in range(4)]
    # four identities behind one 10 Mbit/s uplink measured concurrently: 2.5 Mbit/s each -> 0 units
    u = _epoch(r, plots, [{"group": "home", "total_bps": 10 * MBIT,
                           "members": {f"p{i}": 10 * MBIT for i in range(4)}}])
    assert sum(u.values()) == 0
    with pytest.raises(Reject):
        _epoch(r, plots, [{"group": "a", "total_bps": 10 * MBIT, "members": {"p0": 5 * MBIT}},
                          {"group": "b", "total_bps": 10 * MBIT, "members": {"p0": 5 * MBIT}}])


def test_vault_storage_and_service_are_recorded_but_not_counted():
    r = _reg()
    r.register("v", "r0")
    u = _epoch(r, [], [{"group": "g", "total_bps": 100 * MBIT, "members": {"v": 100 * MBIT}}],
               vault=[{"pid": "v", "bytes": 10**15}], service=[{"pid": "v", "receipts": 10**6}])
    assert u["v"] == 0 and r.participants["v"]["vault"] == 10**15


def test_below_min_k_not_counted():
    r = _reg()
    r.register("a", "r0")
    u = _epoch(r, [("a", "22" * 32, 17)], [{"group": "g", "total_bps": 9 * MBIT, "members": {"a": 9 * MBIT}}])
    assert u["a"] == 0


def test_probation_availability_and_expiry():
    r = _reg(10)
    r.register("a", "r0")
    plot = "33" * 32
    probe = [{"group": "g", "total_bps": 6 * MBIT, "members": {"a": 6 * MBIT}}]
    for e in range(9):
        _epoch(r, [("a", plot, 18)], probe)
    assert r.qualified_units("a") == 0                               # probation not complete
    _epoch(r, [], probe)                                             # one failed epoch: 9/10 = 90 %
    assert r.qualified_units("a") == 1                               # still within validity (2 epochs)
    _epoch(r, [], probe)
    assert r.qualified_units("a") == 0                               # 8/10 < 90 % and proofs expired
    _epoch(r, [("a", plot, 18)], probe)
    assert r.qualified_units("a") == 0                               # 8 of last 10: still below 90 %
    while r.qualified_units("a") == 0:
        _epoch(r, [("a", plot, 18)], probe)
    assert r.epoch == 20                                             # first window with <= 1 miss: epochs 11..20


def test_controller_measurement_from_pocc_registry():
    r = _reg(3, availability_permille=1000)
    regions = [f"r{i}" for i in range(7)]
    keys = {}
    for i, reg in enumerate(regions):
        for j in range(10):
            pid = f"{reg}-p{j}"
            r.register(pid, reg)
            keys[pid] = pq.public_key(pq.new_seed()) if j == 0 else keys[f"{reg}-p0"]
    for e in range(3):
        plots = [(pid, H(["plot", pid]), 18) for pid in r.participants]
        probes = [{"group": pid, "total_bps": 5 * MBIT, "members": {pid: 5 * MBIT}} for pid in r.participants]
        _epoch(r, plots, probes)
    q = r.qualified_per_region(regions)
    assert q == [10] * 7
    m = C.measurement(1, q, "00" * 32)
    assert C.supportable(4, m, C.Policy()) and not C.supportable(8, m, C.Policy())
    assert len(r.candidates(keys)) == 70


def test_registered_ticket_key_binds_plot_ids_and_prevents_squatting():
    """POCC-001 plot binding: with a registered ticket key a plot id counts only
    if it is derived from that key. A participant who submits another
    participant's plot id first gets nothing and does not lock the owner out."""
    r = _reg(1)
    pub_a, pub_b = "aa" * 40, "bb" * 40
    r.register("a", "r0", ticket_pub=pub_a)
    r.register("b", "r0", ticket_pub=pub_b)
    plot_a = T.plot_id(pub_a, 0).hex()
    probes = [{"group": "a", "total_bps": 5 * MBIT, "members": {"a": 5 * MBIT}},
              {"group": "b", "total_bps": 5 * MBIT, "members": {"b": 5 * MBIT}}]
    # b front-runs with a's plot id (same epoch, listed first)
    u = r.close_epoch([{"pid": "b", "plot_id": plot_a, "k": 18, "index": 0},
                       {"pid": "a", "plot_id": plot_a, "k": 18, "index": 0}], probes)
    assert u == {"a": 1, "b": 0} and r.plot_owner[plot_a] == "a"
    # wrong index or missing index: not counted
    u = r.close_epoch([{"pid": "a", "plot_id": plot_a, "k": 18, "index": 1}], probes)
    assert u["a"] == 0
    u = r.close_epoch([{"pid": "a", "plot_id": plot_a, "k": 18}], probes)
    assert u["a"] == 0
    # an arbitrary id with no derivation is never owned by anyone
    r.close_epoch([{"pid": "b", "plot_id": "cd" * 32, "k": 18, "index": 0}], probes)
    assert "cd" * 32 not in r.plot_owner
    # participants without a ticket key keep the previous (upstream-checked) behaviour
    r.register("legacy", "r0")
    u = r.close_epoch([{"pid": "legacy", "plot_id": "ef" * 32, "k": 18}],
                      [{"group": "l", "total_bps": 5 * MBIT, "members": {"legacy": 5 * MBIT}}])
    assert u["legacy"] == 1


def test_real_plots_bound_to_ticket_feed_pocc(tmp_path, create_ticket_plot):
    chiapos = pytest.importorskip("chiapos")      # only this test needs chiapos, not the whole module
    d = str(tmp_path)
    pub, _ = pq.keypair()
    create_ticket_plot(d, T.plot_id(pub, 0))
    prover = chiapos.DiskProver(os.path.join(d, "a.plot"))
    proofs = T.Ticket(pub, {0: prover}).prove_epoch("beacon-1", 1, 32)
    ok = T.verify_epoch("beacon-1", 1, pub, {0: 18}, proofs, 32, min_k=18)
    assert ok >= 4
    r = _reg(1)
    r.register("t", "r0")
    plot_id = T.plot_id(pub, 0).hex()
    u = _epoch(r, [("t", plot_id, 18)] if ok >= 4 else [],
               [{"group": "t", "total_bps": 5 * MBIT, "members": {"t": 5 * MBIT}}])
    assert u["t"] == 1 and r.qualified_units("t") == 1
    # the same plot presented by another ticket key is rejected at the proof layer
    other, _ = pq.keypair()
    assert T.verify_epoch("beacon-1", 1, other, {0: 18}, proofs, 32, min_k=18) == 0


def test_honest_qualification_probability_model():
    pf = P.epoch_fail_probability(plots=1, challenges=16, min_proofs_per_plot=4)
    assert pf < 1e-3
    assert P.honest_qualification_probability(pf, 180, 980) > 0.99
    assert P.honest_qualification_probability(0.05, 180, 980) < 0.05     # 5 % daily outages: rarely qualifies


def test_windowed_probe_parameters_and_group_tolerance():
    """POCC-001: lead-in 4 s, window 20 s, 30 permille group tolerance
    (measured in tools/v32/pocc_probe_window.py and pocc_probe_tolerance.py)."""
    p = P.PoCCParams()
    assert (p.probe_lead_seconds, p.probe_seconds, p.probe_tolerance_permille) == (4, 20, 30)
    assert P.probe_bytes(p) == 15_000_000
    assert P.window_bps(12_500_000, p) == 5 * MBIT
    r = _reg()
    for pid in ("a", "b", "c", "d"):
        r.register(pid, "r0")
    plots = [(pid, f"{i + 1:02x}" * 32, 18) for i, pid in enumerate("abcd")]
    claims = {pid: 5 * MBIT for pid in "abcd"}
    # measured worst honest group total: 97.9 % of 4 * B0 -> all four units pass
    u = _epoch(r, plots, [{"group": "g", "total_bps": 20 * MBIT * 979 // 1000, "members": claims}])
    assert sum(u.values()) == 4
    # 96.9 % is outside the tolerance -> every member is scaled below B0
    u = _epoch(r, plots, [{"group": "g", "total_bps": 20 * MBIT * 969 // 1000, "members": claims}])
    assert sum(u.values()) == 0
    # over-claim bound of the tolerance: at most 1000 / 970 of the measured total
    assert P.tolerated_total(970, p) == 1000 and P.tolerated_total(10**9, p) * 970 <= 10**9 * 1000
