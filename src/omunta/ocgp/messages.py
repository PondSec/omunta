"""Canonical OCGP messages and signature domains (v23-cooperative).

Every signed OCGP statement is a canonical list starting with its own domain
string, so no OCGP signature can be replayed as a vote, READY, claim or any
earlier membership message (all of those start with ``OMUNTA/v0.19``), nor
between OCGP purposes. Each message binds the chain id (which itself commits
to the genesis, the profile and all parameters).

Signatures use the existing ML-DSA-65 primitive (``core.pq``); there is no
new cryptography here.
"""
from __future__ import annotations

from ..core.codec import H

VERSION = "OMUNTA/v0.23-cooperative"
D_APPLICATION = VERSION + "/application"
D_ENDORSEMENT = VERSION + "/endorsement"
D_MEMBER = VERSION + "/member-request"
D_FREEZE = VERSION + "/freeze-report"
D_ELECTION = VERSION + "/election"
D_SNAPSHOT = VERSION + "/qualification-snapshot"
D_CREDENTIAL = VERSION + "/credential"
D_PLAN = VERSION + "/election-plan"

DECISIONS = ("accept", "reject", "revoke")
# Reason codes shown to applicants (no personal data, codes only).
REASONS = {
    "ok": "accepted",
    "conflict-of-interest": "reviewer sees an undisclosed dependency on existing seats",
    "insufficient-independence": "organisational independence not demonstrated",
    "insufficient-service": "service history below the pinned qualification",
    "missing-information": "required public information missing",
    "duplicate": "applicant appears to control an existing credential",
    "capacity": "admission capacity of this election exhausted",
    "other": "other documented reason",
}
MEMBER_ACTIONS = ("pause", "resume", "withdraw", "rotate-key")


def application(chain: str, body: dict) -> list:
    """``body``: credential (None for a first application), region, keys
    (guardian, payout, p2p), endpoint, label, registry_head, epoch, expires,
    service (public service reference digest or None), disclosure (hash of
    off-chain disclosure document or None)."""
    return [D_APPLICATION, chain, body]


def application_hash(chain: str, body: dict) -> str:
    return H(application(chain, body))


def endorsement(chain: str, version: int, config: str, app_hash: str, credential: str, decision: str,
                reason: str, expires: int) -> list:
    return [D_ENDORSEMENT, chain, version, config, app_hash, credential, decision, reason, expires]


def member_request(chain: str, credential: str, action: str, body: dict) -> list:
    return [D_MEMBER, chain, credential, action, body]


def credential_id(chain: str, first_guardian_key: str) -> str:
    """Stable pseudonymous credential id. Fixed at admission; key rotation
    does not change it (no fresh history from a fresh key)."""
    return H([D_CREDENTIAL, chain, first_guardian_key])


def freeze_report(chain: str, version: int, config: str, freeze_step: int, plan: str, claims: list) -> list:
    return [D_FREEZE, chain, version, config, freeze_step, plan, H(claims)]


def snapshot_root(chain: str, election: int, cutoff: int, parent: str, pool: list) -> str:
    return H([D_SNAPSHOT, chain, election, cutoff, parent, pool])


def plan_hash(chain: str, plan: dict) -> str:
    return H([D_PLAN, chain, plan])
