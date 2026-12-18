"""SYBIL-001. Conditional snapshot audit, independent of election probabilities."""
from collections import Counter

from ..core import aq7
from ..core.params import STRICT_POCC_PROFILE


def audit_control(registry, config_digest, control_by_key, max_colluding):
    """Check a trusted registry snapshot against externally verified control.

    The caller supplies one common-control label per eligible public key,
    bound to this exact configuration. Never derive labels from key IDs.
    Results expire on configuration or control changes. Unavailable seats
    consume the static fault budget in addition to the largest coalition.
    """
    cfg = registry.config()
    if registry.params.profile != STRICT_POCC_PROFILE:
        raise ValueError("strict PoCC required")
    if cfg.digest != config_digest:
        raise ValueError("stale control evidence")
    if type(max_colluding) is not int or max_colluding < 1:
        raise ValueError("invalid coalition size")
    keys = [key for seat, key in cfg.keys if seat in cfg.eligible]
    if set(control_by_key) != set(keys) or len(set(keys)) != len(keys):
        raise ValueError("expected exact eligible key coverage")
    if any(type(d) is not str or not d or d.strip() != d for d in control_by_key.values()):
        raise ValueError("invalid control domain")
    n = cfg.geometry.per_region
    unavailable = cfg.geometry.n - len(keys)
    coalition = Counter(control_by_key[k] for k in keys).most_common(max_colluding)
    bad = sum(count for _, count in coalition)
    assigned = min(registry.params.pocc_probers, len(keys))
    return {
        "config": cfg.digest, "max_colluding": max_colluding,
        "controlled": bad, "unavailable": unavailable, "assigned": assigned,
        "static_availability_bound": bad + unavailable <= aq7.guaranteed_tolerance(n),
        "intersection_bound": bad < aq7.global_overlap(n),
        "honest_probe_majority_bound": 2 * bad < assigned,
    }
