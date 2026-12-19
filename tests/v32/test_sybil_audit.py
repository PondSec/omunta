"""SYBIL-001: conditional static checks against real research registries."""
import pytest

from omunta.audit.sybil import audit_control
from omunta.core.params import STRICT_POCC_PROFILE
from pocc_world import PoccWorld


@pytest.mark.parametrize("probers", [3, 15])
def test_control_bounds(probers):
    reg = PoccWorld(profile=STRICT_POCC_PROFILE, pocc_probers=probers).reg
    cfg = reg.config()
    labels = {key: f"lab-{i}" for i, (_, key) in enumerate(cfg.keys)}
    for k in (1, 2, 7, 8, 9, 10):
        result = audit_control(reg, cfg.digest, labels, k)
        assert result["static_availability_bound"] == (k <= 7)
        assert result["intersection_bound"] == (k < 10)
        assert result["honest_probe_majority_bound"] == (k <= probers // 2)
    for key in list(labels)[:8]:
        labels[key] = "shared"
    assert audit_control(reg, cfg.digest, labels, 1)["controlled"] == 8
    with pytest.raises(ValueError, match="stale"):
        audit_control(reg, "old", labels, 1)
    labels.popitem()
    with pytest.raises(ValueError, match="coverage"):
        audit_control(reg, cfg.digest, labels, 1)


def test_original_profile_cannot_claim_strict_bounds():
    reg = PoccWorld().reg
    with pytest.raises(ValueError, match="strict"):
        audit_control(reg, reg.config().digest, {}, 1)


def test_unavailable_seat_consumes_budget_and_changes_digest(monkeypatch):
    from dataclasses import replace

    reg = PoccWorld(profile=STRICT_POCC_PROFILE, pocc_probers=15).reg
    old = reg.config()
    cfg = replace(old, eligible=old.eligible - {old.keys[0][0]})
    monkeypatch.setattr(reg, "config", lambda: cfg)
    labels = {key: f"lab-{i}" for i, (_, key) in enumerate(cfg.keys[1:])}
    with pytest.raises(ValueError, match="stale"):
        audit_control(reg, old.digest, labels, 7)
    r = audit_control(reg, cfg.digest, labels, 7)
    assert r["unavailable"] == 1 and not r["static_availability_bound"]
    assert r["honest_probe_majority_bound"] and r["intersection_bound"]


def test_same_registry_allows_opposite_control_assumptions():
    """Neither the public keys nor their regional assignments identify operators."""
    reg = PoccWorld(profile=STRICT_POCC_PROFILE, pocc_probers=15).reg
    cfg = reg.config()
    separate = {key: f"lab-{i}" for i, (_, key) in enumerate(cfg.keys)}
    shared = dict.fromkeys(separate, "one-operator")
    low = audit_control(reg, cfg.digest, separate, 1)
    high = audit_control(reg, cfg.digest, shared, 1)
    assert low["config"] == high["config"] == reg.config().digest
    assert (low["controlled"], high["controlled"]) == (1, 28)
    for bound in ("static_availability_bound", "intersection_bound", "honest_probe_majority_bound"):
        assert low[bound] is True
        assert high[bound] is False


def test_strict_payload_floor_tracks_qualified_units_not_key_count():
    from omunta.core.params import cooperative
    from omunta.v32.pocc import qualified_from_history

    p = cooperative(profile=STRICT_POCC_PROFILE)
    per_epoch = p.pocc_b0_bps * p.pocc_probe_seconds // 8
    window = p.pocc_probation_epochs

    def weight(history):
        return qualified_from_history(history, window, p.pocc_availability_permille,
                                      p.pocc_validity_epochs)

    assert window == 180
    for units in (1, 2, 4):
        history = [0] * 3 + [units] * 177
        assert weight(history) == units
        assert sum(history) * per_epoch == units * 2_212_500_000
        assert weight(history[1:]) == 0  # incomplete history
        assert weight([0] * 4 + [units] * 176) == 0
        assert weight(history[1:] + [0]) == 0  # same payload, expired
        assert weight(history[:-1] + [1]) == 1
