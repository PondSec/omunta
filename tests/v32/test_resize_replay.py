"""Q7-003a: real admission signatures, old COMMIT, successor READY and SQLite replay."""
from ocgp_world import World
from omunta import devnet
from omunta.core.params import AQ7_LIVE_PROFILE
from omunta.core.registry import REGISTRY, step_value
from omunta.node.logic import NodeLogic


def certify(w, ledger, body, ready=None):
    qc = devnet.sign_qc(w.reg.config(), w.seat_seeds(), chain=w.chain, obj=REGISTRY,
                        step=body["step"], parent=body["parent"], view=0, phase="commit",
                        value=step_value(body))
    return ledger._apply_registry(dict(body=body, ready=ready, qc=qc))


def test_replay_from_sealed_resize(tmp_path):
    w = World((4,) * 7, full=0, tasks=1, profile=AQ7_LIVE_PROFILE, cohort_rounds=1, admissions_per_election=16)
    path = str(tmp_path / "ledger.sqlite3")
    node = NodeLogic(w.genesis, db_path=path)
    led = node.ledger
    w.reg = led.reg
    w.apply = lambda body, ready=None: certify(w, led, body, ready)
    for i in range(84):
        w.admit(region=f"r{i % 7}")
    w.until_round(220)
    assert w.reg.resize_phase() == "freeze"
    body, ready = led.build_registry_body(99999)
    w.apply(body, ready)
    assert led.build_registry_body(99999) is None
    for seat in sorted(w.reg.config().eligible):
        _, claims, sig = w.freeze_report(seat, [])
        led.add_freeze_report(seat, claims, sig, [])
    body, ready = led.build_registry_body(99999)
    w.apply(body, ready)
    assert w.reg.resize_phase() == "handover"
    assert led.build_registry_body(99999) is None
    body, cfg = led.pending_ready_bodies()[0]
    incoming = w.reg.s["ocgp"]["plan"]["changes"][0][2]
    for seat, sig in w.ready(body):
        if seat in w.reg.config().eligible:
            led.add_ready(step_value(body), seat, sig)
    assert led.build_registry_body(99999) is None
    led.close()

    node = NodeLogic(w.genesis, db_path=path, guardian_seed=w.seed[incoming],
                     signer_path=str(tmp_path / "signer.sqlite3"))
    led = node.ledger
    w.reg = led.reg
    assert w.reg.resize_phase() == "handover" and len(led.ready_sigs[step_value(body)]) == 28
    assert node.seat() is None
    assert any(msg["t"] == "ready" for _, msg in node._duties(99999))
    for seat, sig in w.ready(body):
        led.add_ready(step_value(body), seat, sig)
    proposal, ready = led.build_registry_body(99999)
    assert proposal == body
    w.apply(proposal, ready)
    assert node.seat() in cfg.eligible
    assert w.reg.config() == cfg and cfg.geometry.n == 56
    w.step()
    root = w.reg.state_root()
    led.close()
    node.signer.close()
    restored = NodeLogic(w.genesis, db_path=path)
    assert restored.ledger.reg.state_root() == root
    assert restored.ledger.config().geometry.n == 56
    restored.ledger.close()
