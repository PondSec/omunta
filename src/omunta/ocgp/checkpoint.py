"""Offline weak-subjectivity check for a separately authenticated snapshot.

A trusted digest commits to every supplied snapshot byte in canonical form.
It must come from the operator's independently trusted recent network view.
This verifier does not discover that view or authorize a signer installation.
"""
from ..core.codec import H, hexstr, integer, require
from ..core.registry import Registry
from ..ledger import Ledger
from ..snapshot import config_from_wire, state_unwire


def verify_checkpoint(genesis, snap, *, pin, now):
    registry = Registry(genesis)
    params = registry.params
    require(params.profile == "v23-cooperative", "requires cooperative genesis")
    require(integer(now) and hexstr(pin, 32) and pin == H(snap), "missing or mismatched independent pin")
    state = state_unwire(snap["registry"]["s"])
    slot = state["last_slot"]
    require(integer(slot), "snapshot has no certified emission round")
    age = now - (genesis["start_unix"] + slot * params.round_seconds)
    require(0 <= age <= params.checkpoint_max_age * params.round_seconds, "checkpoint is stale or in the future")
    configs = snap["registry"]["configs"]
    current = config_from_wire(configs[-1])
    signer = config_from_wire(configs[snap["anchor"]["body"]["version"]])
    ledger = Ledger(genesis, snapshot=snap, trusted_configs={current.digest, signer.digest})
    try:
        supply = ledger.supply()
        require(supply["conserved"] and not ledger.halted, "checkpoint balance or safety mismatch")
        return {"head": ledger.reg.head, "step": ledger.reg.step, "configuration": current.digest,
                "age_seconds": age, "conserved": True}
    finally:
        ledger.close()
