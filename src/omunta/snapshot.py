"""Authenticated state snapshots (v0.22, experimental storage mode).

Trust basis (explicit checkpoint rule)

A snapshot at registry step N is accepted only if *all* of this holds:

1. The local genesis is pinned independently (unchanged rule) and the
   snapshot's first configuration equals the genesis configuration.
2. The anchor record (step N-1) carries a COMMIT certificate that is valid
   under a configuration whose digest the importing node already trusts.
   The genesis configuration is always trusted. A later configuration is
   trusted only if the caller passes its digest (for example after verifying
   the certified membership lineage on an archive node). Otherwise the
   snapshot is refused: an old group's signatures do not prove the newest
   membership (historical key compromise, see docs/v22/SNAPSHOTS.md).
3. A quorum of the configuration that certifies step N signed a state
   attestation over (chain, N, head, registry state root, digest of the
   registry-created coins, digest of the configuration list).
4. The restored registry state reproduces that root, its head, version and
   all registry invariants (money conservation included).
5. Every coin decision is carried as the original certified record and is
   re-verified and re-applied on import, so open multi-input payments,
   refunds and commit-once outcomes are reconstructed, not trusted.
6. Verified evidence travels as self-verifying proofs.

What a snapshot node cannot do: it has no registry records before N-1, so
it cannot detect a conflicting finality certificate for those steps and it
cannot serve that history. It reports ``history_from`` and never claims to
be an archive. No history is deleted on an existing node: importing works
only into a new data directory. Signer journals are never part of a
snapshot; a guardian started from a snapshot must use its existing journal.
"""
from __future__ import annotations

from .core import coins as C, messages as M, pq
from .core.certs import ConfigView, check_qc, check_sigs
from .core.codec import H, Reject, encode, fields, integer, require
from .core.quorum import DUAL, geometry
from .core.registry import REGISTRY, next_head, step_value

FORMAT = "omunta-snapshot-v1"
FIELDS = "format chain step head anchor registry registry_coins coin_records evidence attestations"


def state_wire(x):
    """Registry state uses public keys as map keys (longer than the codec's
    128-byte key limit). Such maps travel as sorted pair lists."""
    if type(x) is dict:
        if any(len(k) > 128 for k in x) or "__pairs__" in x:
            return {"__pairs__": [[k, state_wire(v)] for k, v in sorted(x.items())]}
        return {k: state_wire(v) for k, v in x.items()}
    if type(x) in (list, tuple):
        return [state_wire(v) for v in x]
    return x


def state_unwire(x):
    if type(x) is dict:
        if set(x) == {"__pairs__"}:
            pairs = x["__pairs__"]
            require(type(pairs) is list and all(type(p) is list and len(p) == 2 and type(p[0]) is str for p in pairs)
                    and [p[0] for p in pairs] == sorted({p[0] for p in pairs}), "state pair map")
            return {k: state_unwire(v) for k, v in pairs}
        return {k: state_unwire(v) for k, v in x.items()}
    if type(x) is list:
        return [state_unwire(v) for v in x]
    return x


def attestation_message(chain: str, step: int, head: str, root: str, coins: str, configs: str) -> list:
    return [M.PROTOCOL, "state-attestation", chain, step, head, root, coins, configs]


def config_from_wire(w: dict) -> ConfigView:
    """Parse a configuration wire. The rule it names is only a claim: callers
    compare the result with the genesis configuration or a trusted digest,
    and the digest binds the rule (v0.28)."""
    if type(w) is dict and "quorum" in w:
        require(fields(w, "version geometry keys eligible quorum") and w["quorum"] != DUAL, "config wire")
        rule = w["quorum"]
    else:
        require(fields(w, "version geometry keys eligible"), "config wire")
        rule = DUAL
    return ConfigView(w["version"], geometry(w["geometry"], rule), tuple((s, k) for s, k in w["keys"]),
                      frozenset(w["eligible"]))


def _digests(snap: dict) -> tuple[str, str, str]:
    from .core.registry import Registry
    reg = Registry.__new__(Registry)
    reg.s = state_unwire(snap["registry"]["s"])
    root = Registry.state_root(reg)
    rows = snap["registry"]["configs"]
    if snap.get("format") == COMPACT:
        rows = expand_configs(rows)   # attest the configuration content, not its table encoding
    return root, coins_digest(snap["registry_coins"]), configs_digest(rows)


def coins_digest(registry_coins) -> str:
    return H([M.PROTOCOL, "snapshot-registry-coins", registry_coins])


def configs_digest(rows) -> str:
    """Digest of the configuration content. Content whose plain encoding
    exceeds MAX_WIRE (only reachable through the compact key table) is
    hashed row by row; below the limit the original digest is unchanged."""
    try:
        return H([M.PROTOCOL, "snapshot-configs", rows])
    except Reject:
        return H([M.PROTOCOL, "snapshot-configs-rows", [H(row) for row in rows]])


COMPACT = "omunta-snapshot-keytable-v1"


def compact_configs(rows):
    # Every old key appears exactly once, in lexical order. No changes to wire limits.
    table = sorted({key for row in rows for _, key in row["keys"] if key is not None})
    index = {k: i for i, k in enumerate(table)}
    return {"table": table, "rows": [dict(row, keys=[[s, index[k] if k is not None else None]
                                                     for s, k in row["keys"]]) for row in rows]}


def expand_configs(data):
    require(fields(data, "table rows"), "key table")
    table, rows = data["table"], data["rows"]
    require(type(table) is list and all(type(k) is str for k in table)
            and table == sorted(set(table)) and type(rows) is list and 1 <= len(rows) <= 256, "key order")
    result = []
    total = 0
    for row in rows:
        # Same row shapes as config_from_wire: Dual rows have four fields, Q7 rows add "quorum" (v0.28).
        if type(row) is dict and "quorum" in row:
            require(fields(row, "version geometry keys eligible quorum") and row["quorum"] != DUAL
                    and type(row["keys"]) is list, "config row")
        else:
            require(fields(row, "version geometry keys eligible") and type(row["keys"]) is list, "config row")
        keys = []
        total += len(row["keys"])
        require(total <= 16384, "key table limit")
        for pair in row["keys"]:
            require(type(pair) is list and len(pair) == 2 and type(pair[0]) is str, "key pair")
            seat, i = pair
            require(i is None or integer(i, 0, len(table)-1), "key reference")
            keys.append([seat, None if i is None else table[i]])
        result.append(dict(row, keys=keys))
    require(compact_configs(result) == data, "noncanonical table")
    return result


def export(ledger, *, compact=False) -> dict:
    """Unsigned snapshot of a ledger at its current step (caller holds no lock)."""
    with ledger.mu:
        reg = ledger.reg
        require(reg.step >= 1, "nothing certified yet")
        anchor = ledger.records[reg.step - 1]
        coins = sorted(([ledger.claim_origin[c], ledger.coins[c]] for c in ledger.claim_origin), key=lambda x: x[1]["id"])
        snap = {"format": FORMAT, "chain": ledger.chain, "step": reg.step, "head": reg.head, "anchor": anchor,
                "registry": {"s": state_wire(reg.s), "absorbed": sorted(reg.absorbed),
                             "configs": [c.wire() for c in reg.configs],
                             "vote_contexts": [list(v) for v in reg.vote_contexts]},
                "registry_coins": coins,
                "coin_records": [ledger.coin_record(i) for i in range(len(ledger.coin_history))],
                "evidence": [p for _, p in sorted(ledger.mem_evidence.items())],
                "attestations": []}
        if compact:
            snap["format"] = COMPACT
            snap["registry"]["configs"] = compact_configs(snap["registry"]["configs"])
        if "live" in reg.s.get("ocgp", {}):
            live_bytes(snap)
        else:
            encode(snap["registry"])   # canonical and bounded per part
        return snap


def live_bytes(snap):
    """Bound a local AQ7 checkpoint independently from the network frame limit."""
    from .core.codec import _check
    from .heal.manifest import snapshot_bytes
    _check(snap)
    return snapshot_bytes(snap)


def load_live(raw):
    import json
    from .heal.manifest import MAX_SNAPSHOT
    require(0 < len(raw) <= MAX_SNAPSHOT, "live checkpoint size")
    try:
        snap = json.loads(raw.decode("ascii"))
        require(live_bytes(snap) == raw, "noncanonical live checkpoint")
    except (ValueError, RecursionError, KeyError, TypeError) as exc:
        raise Reject("invalid live checkpoint") from exc
    return snap


def attest(snap: dict, seat: str, seed: bytes) -> list:
    root, coins, configs = _digests(snap)
    sig = pq.sign(seed, attestation_message(snap["chain"], snap["step"], snap["head"], root, coins, configs))
    return [seat, sig]


def verify(snap: dict, genesis_chain: str, genesis_config: ConfigView, trusted: set[str] = frozenset(),
           *, live_aq7=False) -> dict:
    """Check a snapshot against the explicit checkpoint rule. Returns parsed parts."""
    require(fields(snap, FIELDS) and snap["format"] in (FORMAT, COMPACT), "snapshot fields")
    require(snap["chain"] == genesis_chain, "snapshot for another chain")
    n = snap["step"]
    require(integer(n, 1), "snapshot step")
    r = snap["registry"]
    require(fields(r, "s absorbed configs vote_contexts"), "registry part")
    rows = expand_configs(r["configs"]) if snap["format"] == COMPACT else r["configs"]
    require(type(rows) is list and rows, "registry configs")
    configs = [config_from_wire(w) for w in rows]
    require([c.version for c in configs] == list(range(len(configs))), "configuration versions")
    require(configs[0].wire() == genesis_config.wire(), "first configuration differs from genesis")
    trust = {genesis_config.digest} | set(trusted)
    # Only the caller's validated genesis may enable a changed layout.
    for previous, successor in zip(configs, configs[1:]):
        if previous.geometry == successor.geometry:
            continue
        require(live_aq7, "configuration geometry or quorum rule differs from genesis")
        from .v32.live import check_step
        check_step(previous.geometry, successor.geometry)
        require(successor.digest in trust, "untrusted AQ7 transition in snapshot")
    anchor = snap["anchor"]
    require(fields(anchor, "body ready qc") and type(anchor["body"]) is dict, "anchor record")
    body = anchor["body"]
    require(body.get("step") == n - 1 and integer(body.get("version"), 0, len(configs) - 1), "anchor step")
    acfg = configs[body["version"]]
    require(acfg.digest in trust, "anchor configuration is not locally trusted (unconfirmed snapshot)")
    value = step_value(body)
    check_qc(anchor["qc"], acfg, chain=genesis_chain, obj=REGISTRY, step=n - 1, parent=body["parent"],
             phase="commit", value=value)
    require(snap["head"] == next_head(genesis_chain, n - 1, body["parent"], value), "snapshot head")
    s = state_unwire(r["s"])
    require(type(s) is dict and s.get("step") == n and s.get("head") == snap["head"]
            and s.get("version") == len(configs) - 1, "registry state header")
    current = configs[-1]
    require(current.digest in trust or current.digest == acfg.digest, "current configuration not locally trusted")
    root, coins, cdig = _digests(snap)
    signers = check_sigs(current, snap["attestations"],
                         attestation_message(genesis_chain, n, snap["head"], root, coins, cdig))
    require(current.geometry.satisfied(signers), "state attestations do not satisfy the quorum")
    require(type(r["vote_contexts"]) is list and len(r["vote_contexts"]) == n, "vote contexts")
    return {"configs": configs, "root": root, "signers": sorted(signers)}


def restore(ledger, snap: dict, parsed: dict) -> None:
    """Install a verified snapshot into an empty ledger (no stored registry rows)."""
    reg = ledger.reg
    require(reg.step == 0 and not ledger.coins and not ledger.spent, "snapshot needs an empty ledger")
    r = snap["registry"]
    reg.s = state_unwire(r["s"])
    reg.absorbed = set(r["absorbed"])
    reg.configs = parsed["configs"]
    reg.geometry = reg.configs[-1].geometry
    if reg.ocgp is not None:
        reg.ocgp.geometry = reg.geometry
    require(set(reg.s["seats"]) == set(reg.geometry.seats), "snapshot seats differ from configuration")
    require(reg._config(reg.s, reg.s["version"]) == reg.configs[-1], "snapshot roster differs from configuration")
    reg.vote_contexts = [tuple(v) for v in r["vote_contexts"]]
    reg.check_invariants()
    require(reg.state_root() == parsed["root"], "restored state root")
    for origin, coin in snap["registry_coins"]:
        require("claim" in C.check_coin(coin)["origin"], "registry coin")
        ledger.coins[coin["id"]] = coin
        ledger.claim_origin[coin["id"]] = origin
    ledger.records.start_at(snap["step"] - 1, encode(snap["anchor"]))
    ledger.history_from = snap["step"] - 1


def apply_coins(ledger, snap: dict) -> int:
    """Re-verify and apply every carried coin decision in dependency order."""
    pending = list(snap["coin_records"])
    applied, progress = 0, True
    while pending and progress:
        progress, rest = False, []
        for rec in pending:
            if rec["coin"] in ledger.coins:
                ledger._apply_coin(rec)
                applied += 1
                progress = True
            else:
                rest.append(rec)
        pending = rest
    require(not pending, "coin decision without a known coin in the snapshot")
    for proof in snap["evidence"]:
        try:
            ledger.add_evidence(proof)
        except Reject:
            pass
    return applied
