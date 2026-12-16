"""Every signed message of the protocol, in one place.

Each message starts with the protocol version and a unique tag (domain
separation) and contains the chain id (genesis fingerprint), so a signature
can never be replayed across networks, message types, objects or phases.
Signers never sign caller-supplied raw bytes.
"""
from __future__ import annotations

from .codec import H

PROTOCOL = "OMUNTA/v0.19"
PHASES = ("prepare", "precommit", "commit")


def vote(chain: str, obj: str, step: int, parent: str, version: int, config: str,
         view: int, phase: str, value: str) -> list:
    """Consensus vote. Binds protocol, chain, consensus object, step and parent
    state, registry version and config digest (epoch), view, phase, value."""
    return [PROTOCOL, "vote", chain, obj, step, parent, version, config, view, phase, value]


def new_view(chain: str, obj: str, step: int, parent: str, version: int, config: str,
             view: int, high: dict | None) -> list:
    return [PROTOCOL, "new-view", chain, obj, step, parent, version, config, view, high]


def ready(chain: str, step: int, parent: str, value: str, new_version: int, new_config: str) -> list:
    """Successor readiness for a reconfiguration (old commit + new ready)."""
    return [PROTOCOL, "ready", chain, step, parent, value, new_version, new_config]


def genesis_accept(chain: str) -> list:
    return [PROTOCOL, "genesis-accept", chain]


def probation(chain: str, step: int, value: str) -> list:
    """Candidate liveness receipt: the candidate saw the decided step value.
    Proves availability and synchronisation, NOT consensus work."""
    return [PROTOCOL, "probation-receipt", chain, step, value]


def claim(chain: str, op: str, nonce: int, outputs: list) -> list:
    return [PROTOCOL, "claim", chain, op, nonce, outputs]


def membership(chain: str, kind: str, op: str, body: dict) -> list:
    return [PROTOCOL, "membership", chain, kind, op, H(body)]


def application(chain: str, body: dict) -> list:
    return [PROTOCOL, "application", chain, body]


def tx_owner(chain: str, txid: str) -> list:
    return [PROTOCOL, "tx-owner", chain, txid]


def peer_record(chain: str, body: dict) -> list:
    return [PROTOCOL, "peer-record", chain, body]


def handshake(chain: str, role: str, my_cert: str, peer_cert: str, my_nonce: str, peer_nonce: str) -> list:
    return [PROTOCOL, "p2p-handshake", chain, role, my_cert, peer_cert, my_nonce, peer_nonce]
