"""Heal integration for the v0.32 epoch engine: certified, erasure-coded
checkpoints across the seven AQ7 regions and restore from any five regions.

* A checkpoint is ``Node.snapshot()`` serialised canonically. It is split with
  the Omunta-Heal code (``heal.coding``, seven regional fragments, five
  systematic) and described by a manifest (fragment digests).
* An AQ7 quorum of the epoch configuration that finalised the head signs the
  checkpoint statement (snapshot root, manifest root, epoch, height). Older
  checkpoints stay verifiable after reconfigurations: the signing
  configuration is derived from the verified lineage, never from the
  checkpoint itself.
* Coverage: ``heal.geometry.plan`` (exact monotone planner for aq7) checks that
  every accepted set of online guardians can still read five regions given
  the per-region copy counts and a withholding budget.
* Restore: five verified fragments -> bytes -> ``Node.restore`` (lineage from
  genesis, head finality certificate, supply and state roots). Works while a
  reconfiguration is frozen between COMMIT and READY.
"""
from __future__ import annotations

import json

from ..core import messages as M, pq
from ..core.codec import H, require
from ..heal import coding
from ..heal.geometry import plan
from . import epochs as E

DOMAIN = "OMUNTA/v0.32/heal-checkpoint"
MODE = "RS"


def serialise(snap: dict) -> bytes:
    return json.dumps(snap, sort_keys=True, separators=(",", ":")).encode()


def statement(chain: str, cfg: E.EpochConfig, snap_root: str, manifest_root: str, height: int) -> list:
    return [M.PROTOCOL, "v32-checkpoint", chain, cfg.epoch, height, snap_root, manifest_root, cfg.digest]


def make_checkpoint(node: E.Node) -> tuple:
    snap = node.snapshot()
    blob = serialise(snap)
    parts = coding.encode(blob, MODE)
    man = coding.manifest(parts, blob, MODE)
    root = E.Node.snapshot_root(snap)
    return snap, parts, man, root


def manifest_root(man: dict) -> str:
    return H([DOMAIN, "manifest", man])


def sign_checkpoint(guardians, chain: str, cfg: E.EpochConfig, snap_root: str, man: dict, height: int) -> list:
    msg = statement(chain, cfg, snap_root, manifest_root(man), height)
    sigs = []
    for g in guardians:
        seat = g.seat_in(cfg)
        if seat is not None:
            sigs.append([seat, pq.sign(g.seed, msg)])
    return sorted(sigs)


def verify_checkpoint_cert(chain: str, genesis_cfg: E.EpochConfig, tcs: list, epoch: int, snap_root: str,
                           man: dict, height: int, sigs: list) -> E.EpochConfig:
    cfg = E.n_config_at(genesis_cfg, tcs, epoch)
    E.verify_lineage(chain, genesis_cfg, tcs[:epoch])
    E.check_quorum(cfg, sigs, statement(chain, cfg, snap_root, manifest_root(man), height), "checkpoint")
    return cfg


def coverage(cfg: E.EpochConfig, copies: list, budget: int) -> dict:
    """Every accepted online set must leave >= 5 readable regions."""
    r = plan(cfg.view.geometry, list(copies), 5, [budget] * 7)
    r["copies"] = list(copies)
    return r


def restore(chain: str, genesis_cfg: E.EpochConfig, policy, payout_of, man: dict, fragments: dict,
            expected_root: str) -> E.Node:
    require(len(fragments) >= 5, "need five regional fragments")
    pick = dict(sorted(fragments.items())[:5])
    blob = coding.restore(man, pick)
    snap = json.loads(blob)
    require(E.Node.snapshot_root(snap) == expected_root, "checkpoint root")
    return E.Node.restore(snap, genesis_cfg, policy, payout_of)
