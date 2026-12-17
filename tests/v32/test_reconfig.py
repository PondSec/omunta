"""v0.32 certified AQ7 reconfiguration (omunta.v32.epochs + controller) with
real ML-DSA-65 signatures, SQLite journals and node logs."""
import copy
import hashlib
import os

import pytest

import epoch_lab as L
from omunta.core import coins, pq
from omunta.core.codec import Reject
from omunta.v32 import controller as C
from omunta.v32 import epochs as E


def run_to_boundary(lab, txs=None):
    while True:
        lab.step(txs)
        txs = None
        if lab.node.height % E.PERIOD == 0:
            return


def grow_once(lab):
    for _ in range(20):
        run_to_boundary(lab)
        tc, dec = lab.reconfigure()
        if tc:
            return tc
    raise AssertionError("no growth")


def test_growth_28_56_84_with_independent_lineage_check(tmp_path):
    lab = L.Lab(4, workdir=str(tmp_path))
    t1 = grow_once(lab)
    assert lab.node.cfg.n == 8 and lab.node.cfg.epoch == 1
    t2 = grow_once(lab)
    assert lab.node.cfg.n == 12 and lab.node.cfg.epoch == 2
    # a fresh full node verifies the whole history from genesis
    final = E.verify_lineage(L.CHAIN, lab.genesis, [t1, t2])
    assert final.digest == lab.node.cfg.digest
    # every growth keeps every previous holder (continuity) and adds new ones
    g0, g1 = set(lab.genesis.holders), set(E.new_config_of(t1["proposal"]).holders)
    assert g0 < g1 and len(g1) == 56
    E.supply_check(lab.node.state)
    # compact signer bitmaps are an index aid only
    assert int(E.bitmap(lab.node.cfg, set(s for s, _ in t2["ready"])), 16).bit_count() == len(t2["ready"])


def test_hysteresis_and_no_spontaneous_change(tmp_path):
    lab = L.Lab(4, workdir=str(tmp_path), policy=C.Policy(min_periods=3, k_up=2, k_down=3))
    run_to_boundary(lab)
    assert lab.node.decision()["action"] == "stay" and "hysteresis" in lab.node.decision()["reason"]
    # supportable capacity only in one period, then a dip: no growth
    lab.qualified = [16] * 7
    run_to_boundary(lab); run_to_boundary(lab)
    lab.qualified = [15] * 7
    run_to_boundary(lab)
    assert lab.node.decision()["action"] == "stay"
    lab.qualified = [16] * 7
    run_to_boundary(lab)
    assert lab.node.decision()["action"] == "stay"          # only 1 of k_up=2 periods
    run_to_boundary(lab)
    assert lab.node.decision()["action"] == "grow"


def test_shrink_only_after_confirmed_periods_and_never_below_floor(tmp_path):
    pol = C.Policy(min_periods=2, k_up=2, k_down=3, floor_n=4)
    lab = L.Lab(4, workdir=str(tmp_path), policy=pol)
    grow_once(lab)
    assert lab.node.cfg.n == 8
    lab.qualified = [64] * 6 + [7]        # region r6 cannot fill 8 seats
    for _ in range(2):
        run_to_boundary(lab)
        assert lab.node.decision()["action"] == "stay"
    run_to_boundary(lab)
    dec = lab.node.decision()
    assert dec["action"] == "shrink" and dec["target_n"] == 4
    old = lab.node.cfg
    tc, _ = lab.reconfigure()
    assert lab.node.cfg.n == 4
    # longest tenure leaves first: all epoch-0 holders of a region leave before newer ones
    new_holders = set(lab.node.cfg.holders)
    for r in E.region_names():
        seats = [(s, h, e) for s, h, e in zip(old.view.geometry.seats, old.holders, old.since)
                 if s.startswith(r + "-")]
        assert all(h not in new_holders for s, h, e in seats if e == 0)
    # at the floor the profile waits transparently
    lab.qualified = [3] * 7
    run_to_boundary(lab)
    dec = lab.node.decision()
    assert dec["action"] == "wait" and "security floor" in dec["reason"]
    st = lab.node.transition_status()
    assert st["phase"] == "waiting"


def test_missing_ready_waits_with_reason_and_blocks_are_frozen(tmp_path):
    lab = L.Lab(4, workdir=str(tmp_path))
    run_to_boundary(lab); run_to_boundary(lab)
    body, pdig, new, dec = lab.proposal()
    assert dec["action"] == "grow"
    old = lab.node.cfg
    rc = lab.recompute(lab.node)
    commit = E.collect([lab.guardian(h).sign_commit(L.CHAIN, old, body, rc) for h in old.holders])
    lab.node.freeze({"proposal": body, "commit": commit})
    newcomers = [h for h in new.holders if h not in old.holders]
    ready = E.collect([lab.guardian(h).sign_ready(L.CHAIN, body, rc) for h in new.holders if h not in newcomers[:19]])
    st = lab.node.transition_status(ready_signers=[s for s, _ in ready])
    assert st["phase"] == "await-ready" and not st["ready"]["satisfied"] and st["ready"]["missing"]
    with pytest.raises(Reject, match="aq7"):
        lab.node.accept_transition({"proposal": body, "commit": commit, "ready": ready})
    # old guardians refuse finality in the frozen epoch; the node refuses blocks
    b = lab.next_block()
    assert all(lab.guardian(h).sign_finality(L.CHAIN, old, b["height"], lab.node.block_hash(b)) is None
               for h in old.holders)
    with pytest.raises(Reject, match="frozen"):
        lab.node.accept_block(b, [])
    # newcomers come online: READY completes the transition
    ready = E.collect([lab.guardian(h).sign_ready(L.CHAIN, body, rc) for h in new.holders])
    lab.node.accept_transition({"proposal": body, "commit": commit, "ready": ready})
    assert lab.node.cfg.n == 8


def test_competing_successor_refused_by_honest_journals(tmp_path):
    lab = L.Lab(4, workdir=str(tmp_path))
    run_to_boundary(lab); run_to_boundary(lab)
    body, pdig, new, dec = lab.proposal()
    old = lab.node.cfg
    rc = lab.recompute(lab.node)
    commit = E.collect([lab.guardian(h).sign_commit(L.CHAIN, old, body, rc) for h in old.holders])
    assert len(commit) == 28
    rival = copy.deepcopy(body)
    rival["beacon"] = "00" * 32                        # different seat draw
    sigs = [lab.guardian(h).sign_commit(L.CHAIN, old, rival, lambda b: True) for h in old.holders]
    assert all(s is None for s in sigs)               # sign-once per epoch, also after "restart":
    again = E.Guardian(old.holders[0], L.seed_of(old.holders[0]), os.path.join(str(tmp_path), f"j-{old.holders[0]}.sqlite"))
    assert again.sign_commit(L.CHAIN, old, rival, lambda b: True) is None


def test_equivocation_beyond_bound_halts_with_evidence(tmp_path):
    lab = L.Lab(4, workdir=str(tmp_path))
    run_to_boundary(lab); run_to_boundary(lab)
    body, pdig, new, dec = lab.proposal()
    old = lab.node.cfg
    rc = lab.recompute(lab.node)
    commit = E.collect([lab.guardian(h).sign_commit(L.CHAIN, old, body, rc) for h in old.holders])
    lab.node.freeze({"proposal": body, "commit": commit})
    rival = copy.deepcopy(body)
    rival["beacon"] = "00" * 32
    rd = E.proposal_digest(rival)
    # Byzantine seats bypass their journals and sign the rival (19 seats = a full quorum)
    seats = old.view.geometry.seats
    byz = [s for s in seats if int(s.split("-s")[1]) < 3][:19]
    forged = sorted([[s, pq.sign(L.seed_of(h), E.commit_msg(L.CHAIN, old, rd))]
                     for s, h in zip(seats, old.holders) if s in byz])
    with pytest.raises(E.SafetyHalt) as ex:
        lab.node.freeze({"proposal": rival, "commit": forged})
    ev = ex.value.evidence
    assert ev["count"] >= 10 and lab.node.halt is not None       # >= 2T - N double signers
    with pytest.raises(Reject, match="halted"):
        lab.node.accept_block(lab.next_block(), [])


def test_no_rollback_to_an_older_configuration(tmp_path):
    lab = L.Lab(4, workdir=str(tmp_path))
    t1 = grow_once(lab)
    t2 = grow_once(lab)
    lab.node.accept_transition(t1)                    # identical old certificate: ignored
    assert lab.node.cfg.n == 12
    with pytest.raises(Reject):
        E.verify_transition(L.CHAIN, lab.node.cfg, t1)   # does not extend the current epoch
    with pytest.raises(Reject):
        E.verify_lineage(L.CHAIN, lab.genesis, [t2])     # skipping an epoch is impossible


def test_tampered_decision_or_state_root_refused(tmp_path):
    lab = L.Lab(4, workdir=str(tmp_path))
    run_to_boundary(lab); run_to_boundary(lab)
    body, pdig, new, dec = lab.proposal()
    rc = lab.recompute(lab.node)
    for field, val in (("state_root", "11" * 32), ("decision", dict(body["decision"], target_n=12))):
        bad = copy.deepcopy(body); bad[field] = val
        assert not rc(bad)
        assert all(lab.guardian(h).sign_commit(L.CHAIN, lab.node.cfg, bad, rc) is None
                   for h in lab.node.cfg.holders)


def _fund(lab):
    """Two payout coins of one holder -> a two-input transaction."""
    holder = lab.node.cfg.holders[0]
    owner = L.payout_of(holder)
    mine = sorted([c for c in lab.node.state["utxo"].values() if c["owner"] == owner], key=lambda c: c["id"])[:2]
    assert len(mine) == 2
    dest = pq.key_id(pq.public_key(L.seed_of("dest")))
    total = sum(c["amount"] for c in mine)
    tx = coins.make_tx(L.CHAIN, mine, [{"owner": dest, "amount": total - 1000, "memo": None}], 1000, "ab" * 16)
    return coins.sign_tx(tx, {owner: L.seed_of("payout:" + holder)}), mine


def test_open_multi_input_transaction_across_reconfiguration(tmp_path):
    lab = L.Lab(4, workdir=str(tmp_path))
    run_to_boundary(lab); run_to_boundary(lab)
    tx, ins = _fund(lab)
    tid = coins.tx_id(tx)
    tc, dec = lab.reconfigure(carry=[tid])           # pending at H, carried by the proposal
    assert tc["proposal"]["carry"] == [tid]
    lab.step([tx])                                   # first block of the new epoch includes it
    st = lab.node.state
    assert all(c["id"] not in st["utxo"] and st["spent"][c["id"]] == tid for c in ins)
    with pytest.raises(Reject, match="replay|unspent"):
        lab.step([tx])
    E.supply_check(lab.node.state)
    assert lab.node.state["fees_paid"] == 1000      # fee paid to guardians, nothing burned


def test_crash_and_restart_replays_verified_log(tmp_path):
    lab = L.Lab(4, workdir=str(tmp_path))
    grow_once(lab)
    lab.step()
    root, head, cfg = E.state_root(lab.node.state), lab.node.head, lab.node.cfg.digest
    lab.node.db.close()
    again = E.Node(L.CHAIN, lab.genesis, lab.policy, L.payout_of, os.path.join(str(tmp_path), "node.sqlite"))
    assert (E.state_root(again.state), again.head, again.cfg.digest) == (root, head, cfg)


def test_snapshot_restore_during_reconfiguration(tmp_path):
    lab = L.Lab(4, workdir=str(tmp_path))
    run_to_boundary(lab); run_to_boundary(lab)
    body, pdig, new, dec = lab.proposal()
    old = lab.node.cfg
    rc = lab.recompute(lab.node)
    commit = E.collect([lab.guardian(h).sign_commit(L.CHAIN, old, body, rc) for h in old.holders])
    lab.node.freeze({"proposal": body, "commit": commit})
    snap = copy.deepcopy(lab.node.snapshot())
    restored = E.Node.restore(snap, lab.genesis, lab.policy, L.payout_of)
    assert restored.frozen is not None and restored.cfg.n == 4
    ready = E.collect([lab.guardian(h).sign_ready(L.CHAIN, body, lab.recompute(restored)) for h in new.holders])
    restored.accept_transition({"proposal": body, "commit": commit, "ready": ready})
    assert restored.cfg.n == 8
    # a manipulated snapshot is refused
    bad = copy.deepcopy(snap)
    bad["state"]["minted"] += 1
    with pytest.raises(Reject):
        E.Node.restore(bad, lab.genesis, lab.policy, L.payout_of)
    bad = copy.deepcopy(snap)
    bad["epoch_config"]["holders"][0] = "intruder"
    with pytest.raises(Reject):
        E.Node.restore(bad, lab.genesis, lab.policy, L.payout_of)


def test_reserve_survives_shrink_and_is_released_exactly_once(tmp_path):
    pol = C.Policy(min_periods=2, k_up=2, k_down=2, floor_n=4)
    lab = L.Lab(4, workdir=str(tmp_path), policy=pol)
    grow_once(lab)
    lab.qualified = [7] * 7
    for _ in range(10):
        run_to_boundary(lab)
        tc, dec = lab.reconfigure()
        if tc:
            break
    assert lab.node.cfg.n == 4
    st = lab.node.state
    leavers = [h for h in E.new_config_of(lab.node.tcs[0]["proposal"]).holders if h not in lab.node.cfg.holders]
    assert any(h in st["reserve"] for h in leavers)       # locked reserve stays bound after leaving
    for _ in range(E.LOCK_BLOCKS + 1):
        lab.step()
    st = lab.node.state
    assert not any(h in st["reserve"] for h in leavers)   # matured and paid out
    E.supply_check(st)
    minted, released = st["minted"], st["released"]
    assert released <= minted * E.RESERVE_PERCENT // 100 + 7 * 12
