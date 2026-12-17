"""Guardian configurations (per registry version) and quorum certificates."""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property

from . import messages as M, pq
from .codec import H, fields, hexstr, integer, require
from .quorum import DUAL, Geometry

MAX_VIEW = 2**31 - 1


@dataclass(frozen=True)
class ConfigView:
    """Who may sign under registry ``version``.

    ``keys`` maps every seat to its current guardian public key or ``None``
    (vacant). ``eligible`` are seats whose occupant is active (not retired,
    evicted or banned). Thresholds come from ``geometry`` and never shrink.
    """
    version: int
    geometry: Geometry
    keys: tuple            # tuple[(seat, pubkey|None)] in geometry seat order
    eligible: frozenset = field(default_factory=frozenset)

    def __post_init__(self):
        require(integer(self.version), "config version")
        require(tuple(s for s, _ in self.keys) == self.geometry.seats, "config seats")
        require(all(k is None or pq.valid_public(k) for _, k in self.keys), "config keys")
        require(self.eligible <= {s for s, k in self.keys if k is not None}, "eligible seats need keys")

    @cached_property
    def key_of(self) -> dict:
        return dict(self.keys)

    @cached_property
    def seat_of_key(self) -> dict:
        return {k: s for s, k in self.keys if k is not None}

    def wire(self) -> dict:
        w = {"version": self.version, "geometry": self.geometry.wire(),
             "keys": [[s, k] for s, k in self.keys], "eligible": sorted(self.eligible)}
        if self.geometry.rule != DUAL:
            # v0.28: the rule is part of the signed configuration digest.
            # Dual configurations keep their historical bytes and digests.
            w["quorum"] = self.geometry.rule
        return w

    @cached_property
    def digest(self) -> str:
        return H([M.PROTOCOL, "config", self.wire()])

    def capacity(self) -> bool:
        return self.geometry.capacity(self.eligible)


def check_sigs(cfg: ConfigView, sigs: object, message) -> set:
    """Verify a signature set [[seat, sig], ...] sorted by seat; return signer seats."""
    require(type(sigs) is list and 1 <= len(sigs) <= cfg.geometry.n, "signature list")
    seats = []
    for item in sigs:
        require(type(item) is list and len(item) == 2, "signature entry")
        seat, sig = item
        require(seat in cfg.eligible, "signer not eligible in this configuration")
        require(pq.verify(cfg.key_of[seat], message, sig), "invalid signature")
        seats.append(seat)
    require(seats == sorted(set(seats)), "duplicate or unsorted signers")
    return set(seats)


def qc_message(q: dict) -> list:
    return M.vote(q["chain"], q["obj"], q["step"], q["parent"], q["version"], q["config"],
                  q["view"], q["phase"], q["value"])


QC_FIELDS = "chain obj step parent version config view phase value sigs"


def check_qc(q: object, cfg: ConfigView, *, chain: str, obj: str, step: int, parent: str | None,
             phase: str, value: str | None = None) -> dict:
    """A quorum certificate valid under ``cfg`` for the given instance."""
    require(fields(q, QC_FIELDS), "certificate fields")
    require(q["chain"] == chain and q["obj"] == obj and q["step"] == step, "certificate instance")
    require(parent is None or q["parent"] == parent, "certificate parent")
    require(hexstr(q["parent"], 32) and hexstr(q["value"], 32) and hexstr(q["config"], 32), "certificate hashes")
    require(q["phase"] == phase and phase in M.PHASES and integer(q["view"], 0, MAX_VIEW), "certificate phase/view")
    require(value is None or q["value"] == value, "certificate value")
    require(q["version"] == cfg.version and q["config"] == cfg.digest, "certificate configuration")
    signers = check_sigs(cfg, q["sigs"], qc_message(q))
    require(cfg.geometry.satisfied(signers), "certificate does not satisfy the quorum rule of its configuration")
    return q


def ready_message(chain, step, parent, value, new_cfg: ConfigView) -> list:
    return M.ready(chain, step, parent, value, new_cfg.version, new_cfg.digest)


def check_ready(sigs: object, new_cfg: ConfigView, *, chain, step, parent, value) -> set:
    signers = check_sigs(new_cfg, sigs, ready_message(chain, step, parent, value, new_cfg))
    require(new_cfg.geometry.satisfied(signers), "readiness does not satisfy the quorum rule of the new configuration")
    return signers
