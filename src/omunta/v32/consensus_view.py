"""``/v1/consensus`` view (v0.32): "Consensus & Decentralization".

Every figure carries a provenance label:

* OBSERVED  read from the verified ledger state of the connected node
* COMPUTED  derived exactly from the quorum rule of the current configuration
* SIMULATED from a stored, seeded research run (file and SHA-256 given)
* MODELLED  from a stated probability model (assumptions listed)
* ASSUMED   an input assumption
* UNKNOWN   not determinable here

There is no single "security percentage". The page marks lab profiles as not
fit for a main network.
"""
from __future__ import annotations

import json
import os

from ..core import aq7
from ..core.quorum import AQ7, DUAL, Q7
from . import controller as C

DATA = os.path.join(os.path.dirname(__file__), "data", "sizing_summary.json")


def _sizing() -> dict | None:
    try:
        with open(DATA) as f:
            return json.load(f)
    except OSError:
        return None


def lab(value, label: str, note: str | None = None) -> dict:
    d = {"value": value, "label": label}
    if note:
        d["note"] = note
    return d


def modelled_fraction(n: int, sizing: dict | None, eps: str = "1/100") -> dict:
    """Largest studied adversary fraction whose modelled requirement is met by n."""
    if sizing is None or n is None:
        return lab(None, "UNKNOWN", "no stored sizing run")
    best = None
    for f, r in sizing["required_n"][eps].items():
        need = r["intersection_n"]
        blk = r["blocking_n"]
        if need is not None and blk is not None and need <= n and blk <= n:
            if best is None or eval_fraction(f) > eval_fraction(best):
                best = f
    return lab(best, "MODELLED", f"risk bound {eps} over {sizing['elections']} elections, {sizing['model']}; "
                                 + sizing["caveat"])


def eval_fraction(f: str) -> float:
    a, b = f.split("/")
    return int(a) / int(b)


ASSUMPTIONS = {
    "en": ["Seats are counted, not people: one operator may hold several seats (no identity check exists).",
           "The adversarial fraction of the candidate pool is not measurable; modelled values are conditional on it.",
           "Modelled risk assumes independent seat sampling; correlated operators, ISPs or data centres break it.",
           "Intersection guarantees are combinatorial; they are not a full BFT safety or liveness proof.",
           "PoCC bandwidth is measured by probers, not proven cryptographically."],
    "de": ["Gezählt werden Sitze, nicht Menschen: ein Betreiber kann mehrere Sitze halten (es gibt keine Identitätsprüfung).",
           "Der unehrliche Anteil des Kandidatenpools ist nicht messbar; modellierte Werte gelten nur unter dieser Annahme.",
           "Das Risikomodell nimmt unabhängige Sitzauswahl an; korrelierte Betreiber, Provider oder Rechenzentren verletzen das.",
           "Schnittgarantien sind kombinatorisch; sie sind kein vollständiger BFT-Sicherheits- oder Fortschrittsbeweis.",
           "PoCC-Bandbreite wird von Prüfern gemessen, nicht kryptografisch bewiesen."],
}
OPEN_PROBLEMS = {
    "en": ["Unbiased randomness without a post-quantum VRF (commit-reveal allows withholding bias).",
           "Independent live resize tests beyond a single host.",
           "Maximality of AQ7 for even d (n = 16, 28, 80, ...): the compatible family is not admissible.",
           "Certificate size grows linearly (no PQ signature aggregation): frame limit near 2 MiB.",
           "Proving independent resources (PoCC bounds resource quantity, not the number of people)."],
    "de": ["Unverzerrbare Zufallsquelle ohne Post-Quanten-VRF (Commit-Reveal erlaubt Zurückhalte-Bias).",
           "Unabhängige Größenwechsel über mehrere Rechner.",
           "Maximalität von AQ7 bei geradem d (n = 16, 28, 80, ...): die kompatible Familie ist nicht zulässig.",
           "Zertifikatsgröße wächst linear (keine PQ-Signaturaggregation): Rahmengrenze nahe 2 MiB.",
           "Nachweis unabhängiger Ressourcen (PoCC begrenzt Ressourcenmenge, nicht die Zahl der Menschen)."],
}


def view(reg, cfg) -> dict:
    """Build the view from a Registry and its current ConfigView."""
    geo = cfg.geometry
    rule = geo.rule
    eligible = set(cfg.eligible)
    per_region = [{"region": name, "seats": len(ss), "eligible": sum(s in eligible for s in ss)}
                  for name, ss in geo.regions]
    out = {
        "profile": reg.params.profile,
        "lab_profile": True,
        "mainnet_ready": lab(False, "COMPUTED", "every Omunta profile is a test or research profile"),
        "quorum_rule": lab(rule, "OBSERVED"),
        "guardians": lab(geo.n, "OBSERVED"),
        "regions": lab(geo.m, "OBSERVED"),
        "geometry": lab([len(ss) for _, ss in geo.regions], "OBSERVED"),
        "per_region": lab(per_region, "OBSERVED"),
        "eligible": lab(len(eligible), "OBSERVED"),
        "config_version": lab(cfg.version, "OBSERVED"),
        "config_digest": lab(cfg.digest, "OBSERVED"),
    }
    a = geo.analysis()
    out["min_quorum"] = lab(geo.min_quorum_size(), "COMPUTED")
    out["min_blocking"] = lab(geo.min_blocking_keys(), "COMPUTED")
    out["static_tolerance"] = lab(geo.min_blocking_keys() - 1, "COMPUTED",
                                  "any this many missing seats leave an accepted set (static, not a liveness proof)")
    out["max_non_quorum"] = lab(geo.max_non_quorum(), "COMPUTED")
    out["global_overlap"] = lab(a.get("combined_min_conflict_keys"), "COMPUTED")
    if rule == AQ7:
        p = aq7.params(geo.per_region)
        out["parameters"] = lab(p.wire(), "COMPUTED")
        out["regional_overlap"] = lab({"regions": 3, "seats": p.r}, "COMPUTED")
        out["target_F_met"] = lab(aq7.guaranteed_tolerance(geo.per_region) >= p.F, "COMPUTED")
        out["modelled_adversary_fraction"] = modelled_fraction(geo.per_region, _sizing())
    elif rule == Q7:
        out["regional_overlap"] = lab({"regions": 3, "seats": 2}, "COMPUTED")
        out["modelled_adversary_fraction"] = modelled_fraction(4, _sizing())
    else:
        out["regional_overlap"] = lab(None, "UNKNOWN", "dual rule: see /v1/quorum")
        out["modelled_adversary_fraction"] = lab(None, "UNKNOWN", "sizing model covers q7/aq7 only")
    out["capacity_now"] = lab(cfg.capacity(), "OBSERVED", "eligible seats alone can form a certificate")
    out["qualified_capacity"] = lab(None, "UNKNOWN", "This view has no independently measured PoCC capacity.")
    pol = C.Policy()
    out["reconfiguration"] = {
        "ladder": lab([7 * n for n in pol.ladder], "COMPUTED"),
        "next": lab(None, "UNKNOWN"),
        "blocked_reason": lab("This genesis profile fixes the initial seat layout.", "OBSERVED"),
        "policy": lab(pol.wire(), "ASSUMED", "lab defaults; genesis-pinned in a real network"),
    }
    if rule == AQ7 and geo.per_region in pol.ladder:
        i = pol.ladder.index(geo.per_region)
        if i + 1 < len(pol.ladder):
            out["reconfiguration"]["next"] = lab({"guardians": 7 * pol.ladder[i + 1],
                                                  "needs_qualified_per_region": pol.pool_factor * pol.ladder[i + 1],
                                                  "confirmed_periods": pol.k_up}, "COMPUTED")
    live = reg.s.get("ocgp", {}).get("live")
    if live is not None:
        phase = reg.resize_phase()
        decision = live["decision"] or {}
        blocked = decision.get("blocked")
        if not phase and not blocked:
            blocked = decision.get("reason", "Awaiting a certified election cutoff")
        out["reconfiguration"].update(
            policy=lab(pol.wire(), "COMPUTED", "Rules of the genesis-selected live AQ7 profile"),
            phase=lab(phase or "idle", "OBSERVED"),
            blocked_reason=lab(blocked, "OBSERVED"),
            last_change=lab(live["last_change"], "OBSERVED"),
            decision=lab(live["decision"], "COMPUTED"),
            history=lab(live["history"], "OBSERVED"),
        )
    out["assumptions"] = ASSUMPTIONS
    out["open_problems"] = OPEN_PROBLEMS
    out["measured"] = lab({"source": "research/v32/scaling/scaling.json"}, "SIMULATED",
                          "lab measurements on a 4-core container, not this network")
    return out
