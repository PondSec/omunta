"""A1-A4: quorum admission, deduplication and negative controls (registry level)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))
from ocgp_world import World  # noqa: E402

from omunta.core import pq  # noqa: E402
from omunta.core.codec import Reject  # noqa: E402
from omunta.ocgp import messages as OM  # noqa: E402


@pytest.fixture
def w():
    return World()


def statuses(w):
    return {cid: w.reg.s["ops"][cid]["status"] for cid in w.reg.s["ocgp"]["members"]}


def test_quorum_admits_one_member_with_equal_weight(w):
    cid = w.admit()
    assert statuses(w)[cid] == "member"
    assert w.reg.s["ocgp"]["pool"][-1] == cid
    d = w.reg.s["ocgp"]["decisions"][-1]
    assert d["outcome"] == "admitted" and d["endorsers"] == ["r0-g0", "r0-g1", "r0-g2", "r0-g3"]
    # admission alone gives no seat, no vote, no reward
    assert cid not in w.reg.config().seat_of_key.values()
    assert w.reg.s["ops"][cid]["minted"] == 0


def test_application_alone_changes_nothing(w):
    a = w.new_applicant()
    ch, h = w.application(a)
    w.step(ch)
    assert h in w.reg.s["ocgp"]["apps"] and a["cid"] not in w.reg.s["ops"]
    assert w.reg.s["version"] == 0


def test_a1_unknown_keys_give_no_rights(w):
    """A1: keys that exist only off-chain (here 1500) produce no endorsement,
    seat, pool entry or vote. Endorsements need eligible seats of the current
    configuration; a non-seat key is rejected."""
    a = w.new_applicant()
    ch, h = w.application(a)
    w.step(ch)
    cfg = w.reg.config()
    rogue = [pq.new_seed() for _ in range(1500)]
    fake = []
    for i, seed in enumerate(rogue[:8]):
        m = OM.endorsement(w.chain, cfg.version, cfg.digest, h, a["cid"], "accept", "ok", w.reg.s["rounds"] + 3)
        fake.append([f"r0-g{i % 4}", "ok", w.reg.s["rounds"] + 3, pq.sign(seed, m)])
    with pytest.raises(Reject, match="endorsement signature"):
        w.step({"kind": "admit", "app": h, "endorsements": sorted(fake[:4])})
    # unknown seat ids are rejected before any signature work
    bad = [["x-g9", "ok", w.reg.s["rounds"] + 3, "00"]]
    with pytest.raises(Reject, match="not a current guardian seat"):
        w.step({"kind": "admit", "app": h, "endorsements": bad})
    assert a["cid"] not in w.reg.s["ops"]


def test_a1_application_queue_is_bounded(w):
    from omunta.ocgp.state import MAX_APPS
    o = w.reg.s["ocgp"]
    for i in range(MAX_APPS):
        o["apps"][f"{i:064x}"] = {"cred": f"{i:064x}", "region": "r0", "keys": {}, "endpoint": None, "label": "",
                                  "expires": 10**6, "registered": 0, "new": True}
    a = w.new_applicant()
    ch, _ = w.application(a)
    with pytest.raises(Reject, match="queue full"):
        w.step(ch)


def test_a2_minority_cannot_certify(w):
    a = w.new_applicant()
    ch, h = w.application(a)
    w.step(ch)
    for seats in (["r0-g0"], ["r0-g0", "r0-g1"]):
        with pytest.raises(Reject, match="dual floor"):
            w.step({"kind": "admit", "app": h, "endorsements": w.endorse(h, a["cid"], seats=seats)})


def test_a2_single_refuser_cannot_veto(w):
    a = w.new_applicant()
    ch, h = w.application(a)
    w.step(ch)
    # r0-g3 refuses: the other three still form a dual-floor quorum
    w.step({"kind": "admit", "app": h, "endorsements": w.endorse(h, a["cid"], seats=["r0-g0", "r0-g1", "r0-g2"])})
    assert statuses(w)[a["cid"]] == "member"


def test_a3_duplicate_endorsements_and_replays(w):
    a = w.new_applicant()
    ch, h = w.application(a)
    w.step(ch)
    e = w.endorse(h, a["cid"], seats=["r0-g0", "r0-g1"])
    with pytest.raises(Reject, match="one endorsement per seat"):
        w.step({"kind": "admit", "app": h, "endorsements": e + e[:1]})
    # an endorsement for another application cannot be reused
    b = w.new_applicant()
    ch2, h2 = w.application(b)
    w.step(ch2)
    with pytest.raises(Reject, match="endorsement signature"):
        w.step({"kind": "admit", "app": h2, "endorsements": w.endorse(h, b["cid"])})
    # a reject endorsement does not count as accept
    with pytest.raises(Reject, match="endorsement signature"):
        rej = w.endorse(h, a["cid"], decision="reject")
        w.step({"kind": "admit", "app": h, "endorsements": rej})
    w.step({"kind": "admit", "app": h, "endorsements": w.endorse(h, a["cid"])})
    # replay of the same admission
    with pytest.raises(Reject, match="unknown or expired"):
        w.step({"kind": "admit", "app": h, "endorsements": w.endorse(h, a["cid"])})


def test_a3_reused_keys_and_parallel_applications(w):
    a = w.new_applicant()
    ch, h = w.application(a)
    w.step(ch)
    # same credential applies twice in parallel
    ch2, _ = w.application(a, expires=w.reg.s["rounds"] + 9)
    with pytest.raises(Reject, match="one open application"):
        w.step(ch2)
    w.step({"kind": "admit", "app": h, "endorsements": w.endorse(h, a["cid"])})
    # the admitted keys can never back a second credential
    b = w.new_applicant()
    b["keys"]["payout"] = a["keys"]["payout"]
    b["seeds"]["payout"] = a["seeds"]["payout"]
    ch3, _ = w.application(b)
    with pytest.raises(Reject, match="used before"):
        w.step(ch3)
    # founders' keys are lineage too
    c = w.new_applicant()
    c["keys"]["guardian"] = w.ops[0].guardian_key
    c["seeds"]["guardian"] = w.ops[0].guardian_seed
    ch4, _ = w.application(c)
    with pytest.raises(Reject, match="used before|credential exists"):
        w.step(ch4)


def test_a3_foreign_chain_old_head_and_expiry(w):
    a = w.new_applicant()
    ch, h = w.application(a, head="00" * 32)
    with pytest.raises(Reject, match="bound to head"):
        w.step(ch)
    ch, h = w.application(a, epoch=7)
    with pytest.raises(Reject, match="bound to head"):
        w.step(ch)
    ch, h = w.application(a, expires=w.reg.s["rounds"] + 10**6)
    with pytest.raises(Reject, match="expiry"):
        w.step(ch)
    other = World()
    ch, h = other.application(a)  # signed for another chain id
    with pytest.raises(Reject):
        w.step(ch)
    ch, h = w.application(a, expires=w.reg.s["rounds"] + 2)
    w.step(ch)
    w.rounds(3)
    assert h not in w.reg.s["ocgp"]["apps"]
    assert w.reg.s["ocgp"]["decisions"][-1]["outcome"] == "expired"
    with pytest.raises(Reject, match="unknown or expired"):
        w.step({"kind": "admit", "app": h, "endorsements": w.endorse(h, a["cid"])})


def test_a3_endorsement_bound_to_configuration_version(w):
    a = w.new_applicant()
    ch, h = w.application(a)
    w.step(ch)
    cfg = w.reg.config()
    e = w.endorse(h, a["cid"], cfg=cfg)
    # forge: same signatures, but claim they were for another expiry
    tampered = [[s, r, x + 1, sig] for s, r, x, sig in e]
    with pytest.raises(Reject, match="endorsement signature"):
        w.step({"kind": "admit", "app": h, "endorsements": tampered})


def test_a4_quorum_refuses_no_automatic_bypass(w):
    """A4: no endorsement quorum -> no admission, whatever time passes."""
    a = w.new_applicant()
    ch, h = w.application(a, expires=w.reg.s["rounds"] + 5)
    w.step(ch)
    w.rounds(10)
    assert a["cid"] not in w.reg.s["ops"]
    assert w.reg.s["ocgp"]["counters"]["expired"] == 1


def test_decline_is_transparent_and_not_punitive(w):
    a = w.new_applicant()
    ch, h = w.application(a)
    w.step(ch)
    w.step({"kind": "decline", "app": h,
            "endorsements": w.endorse(h, a["cid"], decision="reject", reason="insufficient-independence")})
    d = w.reg.s["ocgp"]["decisions"][-1]
    assert d["outcome"] == "declined" and d["reasons"] == {"insufficient-independence": 4}
    assert a["cid"] not in w.reg.s["ops"]  # no state, no penalty, may re-apply later with fresh keys


def test_admission_capacity_per_election(w):
    w.admit()
    a = w.new_applicant()
    ch, h = w.application(a)
    w.step(ch)
    with pytest.raises(Reject, match="capacity"):
        w.step({"kind": "admit", "app": h, "endorsements": w.endorse(h, a["cid"])})
    w.until_round(20)  # next election resets the per-election capacity
    ch, h = w.application(a)
    w.step(ch)
    w.step({"kind": "admit", "app": h, "endorsements": w.endorse(h, a["cid"])})
    assert w.reg.s["ocgp"]["counters"]["admitted"] == 2
