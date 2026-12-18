"""Typed, domain-separated heal statements and the replicated checkpoint bundle.

Canonicalisation (why honest guardians sign the *same* manifest)
----------------------------------------------------------------
A manifest body binds only facts every honest node computes identically
from its own certified ledger at registry step ``step``:

* chain, configuration digest and version, the certified head,
* the registry state root, the digest of registry-created coins and the
  digest of the full configuration rows (always over the expanded rows,
  so the optional key-table format does not change it),
* the predecessor pin (the manifest of step ``step - interval``, a pure
  function of the earlier certified state), the storage budget and the
  fixed geometry tag.

It does **not** bind the snapshot bytes. Coin decisions are carried as
individually certified records and may differ in order and in the chosen
signature subsets between nodes; any such encoding restores the same
registry state, and each coin record is re-verified on import. The
storage *layout* (fragment digests of one concrete encoding) is a second,
separately verified object. Competing proposers therefore never split the
manifest vote; they can only offer different layouts of the same pin, and
the release certificate picks exactly one layout.
"""
from __future__ import annotations

from pathlib import Path

from ..core.codec import H, fields, hexstr, integer, require
from ..core.certs import ConfigView, check_sigs
from ..core import pq
from . import coding as ec
from . import stream

DOMAIN = "OMUNTA/HEAL/2"
CAP = "heal/2"
CAP_COMPACT = "snapshot-keytable-v1"
GEOMETRY = "7x4:19/5/3"
BODY_FIELDS = ("domain", "chain", "config", "version", "step", "head", "root", "coins", "configs",
               "previous", "budget", "geometry")
CHUNK = 256 * 1024             # stückweise Übertragung, far below MAX_WIRE
MAX_SNAPSHOT = 64 * 1024 * 1024
PIECE_LAYOUT = "OMUNTA/v32/heal/piece-layout/1"
MAX_INDEXED_SNAPSHOT = 256 * 1024 * 1024
RECEIPT_TTL = 3600             # seconds a storage receipt counts as fresh


def require_geometry(cfg: ConfigView) -> None:
    """First integration stage: fixed 7 x 4, thresholds derived from the registry."""
    g = cfg.geometry
    require(g.sizes == (4,) * 7 and g.flat == 19 and g.regional == 5 and tuple(g.local) == (3,) * 7,
            "heal requires the fixed 7x4 geometry with 19 votes and 5 regions of 3")
    require(len({k for _, k in cfg.keys if k is not None}) == len([k for _, k in cfg.keys if k is not None]),
            "distinct guardian keys")


def check_body(body: object) -> None:
    require(fields(body, " ".join(BODY_FIELDS)), "manifest fields")
    require(body["domain"] == DOMAIN and body["geometry"] == GEOMETRY, "manifest domain")
    require(hexstr(body["chain"], 32) and hexstr(body["config"], 32) and hexstr(body["head"], 32)
            and hexstr(body["root"], 32) and hexstr(body["coins"], 32) and hexstr(body["configs"], 32),
            "manifest hashes")
    require(integer(body["version"]) and integer(body["step"], 1) and integer(body["budget"], 0, 2),
            "manifest numbers")
    require(body["previous"] is None or hexstr(body["previous"], 32), "manifest predecessor")


def pin(body: dict) -> str:
    return H([DOMAIN, "pin", body])


def statement(body: dict) -> list:
    return [DOMAIN, "manifest", body["chain"], pin(body)]


def receipt_message(chain, pin_, seat, region, layout, fragment, nonce, expires) -> list:
    return [DOMAIN, "stored", chain, pin_, seat, region, layout, fragment, nonce, expires]


def links_message(chain, config, seat, seq, at, links) -> list:
    return [DOMAIN, "links", chain, config, seat, seq, at, links]


def local_facts(ledger, previous: str | None, budget: int) -> dict:
    """Body of the manifest for the ledger's *current* step (call when the
    step was just applied; holds ledger.mu only for in-memory reads)."""
    from .. import snapshot as SN
    from ..core.registry import Registry
    with ledger.mu:
        reg = ledger.reg
        cfg = reg.config()
        coins = sorted(([ledger.claim_origin[c], ledger.coins[c]] for c in ledger.claim_origin),
                       key=lambda x: x[1]["id"])
        rows = [c.wire() for c in reg.configs]
        facts = {"domain": DOMAIN, "chain": ledger.chain, "config": cfg.digest, "version": cfg.version,
                 "step": reg.step, "head": reg.head, "root": Registry.state_root(reg),
                 "coins": SN.coins_digest(coins), "configs": SN.configs_digest(rows),
                 "previous": previous, "budget": budget, "geometry": GEOMETRY}
    check_body(facts)
    return facts


def canonical_snapshot(snap: dict) -> dict:
    """Deterministic byte order for one node's snapshot: coin records sorted by
    coin id (import applies them in dependency order regardless)."""
    out = dict(snap)
    out["coin_records"] = sorted(snap["coin_records"], key=lambda r: r["coin"])
    return out


def snapshot_bytes(snap: dict) -> bytes:
    b = _json(canonical_snapshot(snap))
    require(0 < len(b) <= MAX_SNAPSHOT, "checkpoint size")
    return b


def _json(x) -> bytes:
    import json
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def body_matches_snapshot(body: dict, snap: dict, cfg: ConfigView) -> None:
    """The decoded snapshot reproduces every state field the manifest binds."""
    from .. import snapshot as SN
    root, coins, configs = SN._digests(snap)
    require(snap["chain"] == body["chain"] and snap["step"] == body["step"] and snap["head"] == body["head"]
            and root == body["root"] and coins == body["coins"] and configs == body["configs"]
            and cfg.digest == body["config"] and cfg.version == body["version"], "snapshot differs from manifest")


# --------------------------------------------------------------------- layout
def make_layout(body: dict, data: bytes) -> tuple[dict, dict]:
    """Encode one concrete snapshot encoding into 7 fragments (5+2, MSR)."""
    parts = ec.encode(data, "MSR")
    code = ec.manifest(parts, data, "MSR")
    chunks = [[ec.digest(parts[r][i:i + CHUNK]) for i in range(0, len(parts[r]), CHUNK)] for r in range(7)]
    layout = {"pin": pin(body), "code": code, "chunks": chunks, "chunk": CHUNK}
    return layout, parts


def make_layout_files(body: dict, snap: dict, directory: Path) -> tuple[dict, dict[int, Path]]:
    """Serialize and encode the existing MSR layout into temporary files."""
    import json

    snapshot = directory / "snapshot.json"
    size = 0
    encoder = json.JSONEncoder(sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    with snapshot.open("wb") as file:
        for token in encoder.iterencode(canonical_snapshot(snap)):
            data = token.encode("ascii")
            size += len(data)
            require(size <= MAX_SNAPSHOT, "checkpoint size")
            file.write(data)
    fragments = directory / "fragments"
    code = stream.encode_file(snapshot, fragments)
    parts = {r: fragments / str(r) for r in range(7)}
    chunks = []
    for path in parts.values():
        with path.open("rb") as file:
            chunks.append([ec.digest(chunk) for chunk in iter(lambda: file.read(CHUNK), b"")])
    return {"pin": pin(body), "code": code, "chunks": chunks, "chunk": CHUNK}, parts


def layout_id(layout: dict) -> str:
    return H([DOMAIN, "layout", layout])


def _check_code(m, max_snapshot):
    require(fields(m, "codec bytes root w full halves") and m["codec"] == "MSR"
            and integer(m["bytes"], 1, max_snapshot) and integer(m["w"], 1) and m["w"] == (m["bytes"] + 639) // 640
            and hexstr(m["root"], 48) and type(m["full"]) is list and len(m["full"]) == 7
            and all(hexstr(x, 48) for x in m["full"]) and type(m["halves"]) is dict
            and set(m["halves"]) == set(map(str, range(7))), "layout code")
    for i, row in m["halves"].items():
        require(type(row) is dict and set(row) == set(m["halves"]) - {i} and all(hexstr(x, 48) for x in row.values()),
                "layout halves")


def check_layout(layout: object, body: dict) -> None:
    require(fields(layout, "pin code chunks chunk") and layout["pin"] == pin(body) and layout["chunk"] == CHUNK,
            "layout fields")
    _check_code(layout["code"], MAX_SNAPSHOT)
    size = 128 * layout["code"]["w"]
    n = (size + CHUNK - 1) // CHUNK
    require(type(layout["chunks"]) is list and len(layout["chunks"]) == 7
            and all(type(c) is list and len(c) == n and all(hexstr(x, 48) for x in c) for c in layout["chunks"]),
            "layout chunks")


def check_chunk(layout: dict, r: int, i: int, data: bytes) -> None:
    size = 128 * layout["code"]["w"]
    start = i * CHUNK
    require(0 <= r < 7 and 0 <= i < len(layout["chunks"][r]) and len(data) == min(CHUNK, size - start),
            "chunk bounds")
    require(ec.digest(data) == layout["chunks"][r][i], "chunk digest")


def make_piece_layout(body, code, fragments):
    from . import pieces

    _check_code(code, MAX_INDEXED_SNAPSHOT)
    metadata, indexes = [], {}
    for region in range(7):
        with fragments[region].open("rb") as file:
            entry, indexes[region] = pieces.index_file(file, 128 * code["w"], expected_digest=code["full"][region])
        metadata.append(entry)
    return {"domain": PIECE_LAYOUT, "pin": pin(body), "code": code, "pieces": metadata}, indexes


def check_piece_layout(layout, body):
    from . import pieces

    require(fields(layout, "domain pin code pieces") and layout["domain"] == PIECE_LAYOUT
            and layout["pin"] == pin(body), "piece layout fields")
    m = layout["code"]
    _check_code(m, MAX_INDEXED_SNAPSHOT)
    require(type(layout["pieces"]) is list and len(layout["pieces"]) == 7, "piece layout region count")
    for metadata in layout["pieces"]:
        pieces.check_manifest(metadata, 128 * m["w"])


# ------------------------------------------------------------------- receipts
def check_receipts(cfg: ConfigView, chain: str, body: dict, layout: dict, receipts: object, now: int,
                   *, fresh: bool = True) -> list[int]:
    """Count distinct valid holder receipts per region. Receipts are bound to
    pin, layout, region fragment digest, nonce and an expiry time."""
    require(type(receipts) is list and len(receipts) <= 28, "receipt list")
    lid = layout_id(layout)
    regions = [set(group) for _, group in cfg.geometry.regions]
    seen, counts = set(), [0] * 7
    for item in receipts:
        require(type(item) is list and len(item) == 5, "receipt entry")
        seat, r, nonce, expires, sig = item
        require(integer(r, 0, 6) and seat in regions[r] and seat in cfg.eligible and seat not in seen
                and hexstr(nonce, 32) and integer(expires), "receipt fields")
        require(not fresh or expires > now, "stale receipt")
        msg = receipt_message(chain, pin(body), seat, r, lid, layout["code"]["full"][r], nonce, expires)
        require(pq.verify(cfg.key_of[seat], msg, sig), "receipt signature")
        seen.add(seat)
        counts[r] += 1
    return counts


def coverage(cfg: ConfigView, counts: list[int], budget: int) -> dict:
    """Release rule (Omunta-Heal §2): c_i >= 2 + b in every region and the
    exhaustive geometry check over all reachable double quorums."""
    from .geometry import plan
    rule = plan(cfg.geometry, list(counts), 5, [budget] * 7)
    rule.update(counts=list(counts), pass_check=rule["pass_check"] and min(counts) >= 2 + budget)
    return rule


# --------------------------------------------------------------------- bundle
def check_manifest_sigs(cfg: ConfigView, body: dict, sigs: object) -> set:
    signers = check_sigs(cfg, sigs, statement(body))
    require(cfg.geometry.satisfied(signers), "manifest quorum")
    return signers


def check_bundle(bundle: object, cfg: ConfigView, chain: str, now: int, *, fresh_receipts: bool = False) -> dict:
    """Self-verifying replicated release record: manifest + quorum signatures,
    state attestations (snapshot import), one layout and the release
    receipts. Returns the coverage report."""
    require(fields(bundle, "body sigs attestations layout receipts anchor"), "bundle fields")
    body = bundle["body"]
    check_body(body)
    require(body["chain"] == chain and body["config"] == cfg.digest and body["version"] == cfg.version,
            "bundle configuration")
    require_geometry(cfg)
    check_manifest_sigs(cfg, body, bundle["sigs"])
    from .. import snapshot as SN
    signers = check_sigs(cfg, bundle["attestations"],
                         SN.attestation_message(chain, body["step"], body["head"], body["root"], body["coins"],
                                                body["configs"]))
    require(cfg.geometry.satisfied(signers), "attestation quorum")
    check_layout(bundle["layout"], body)
    counts = check_receipts(cfg, chain, body, bundle["layout"], bundle["receipts"], now, fresh=fresh_receipts)
    rule = coverage(cfg, counts, body["budget"])
    require(rule["pass_check"], "bundle without sufficient storage coverage")
    anchor = bundle["anchor"]
    require(type(anchor) is dict and type(anchor.get("body")) is dict and anchor["body"].get("step") == body["step"] - 1,
            "bundle anchor")
    return rule


def lineage_ok(bundles: dict, tip: str) -> bool:
    """Every predecessor pin that the node still holds links to its bundle
    with a strictly smaller step (no cycles, no step regressions)."""
    seen = set()
    cur = tip
    while cur is not None and cur in bundles:
        if cur in seen:
            return False
        seen.add(cur)
        b = bundles[cur]["body"]
        prev = b["previous"]
        if prev is not None and prev in bundles and bundles[prev]["body"]["step"] >= b["step"]:
            return False
        cur = prev
    return True


# ------------------------------------------------------------ replacement
REPLACEMENT_PATHS = {
    "accelerated-test": "lab-driver: certified nomination, probation, reserves, activation and successor READY "
                        "(tools/heal/replace_lab.py, keys held by one test driver)",
    "v23-cooperative": "ocgp: endorsed application, election plan from the pool snapshot, freeze, seal and "
                       "handover certificates",
    "v24-open": "ocgp-open: service qualification, certified application with service proof, election, "
                "handover and READY certificates of the successor configuration",
    "v24-objective": "ocgp-objective: admission by certified service record, election, handover and READY "
                     "certificates; only fraud proofs remove credentials",
}


def replacement_path(params, *, lab_driver: bool = False) -> str:
    """Permanent seat loss follows the path of the profile actually in use.
    Fragments never carry keys or votes; a replacement is always a new key
    admitted by that profile's own certified rules. The lab driver exists
    only for accelerated-test."""
    profile = params.profile
    require(profile in REPLACEMENT_PATHS, "no replacement path defined for profile " + profile)
    require(not lab_driver or profile == "accelerated-test",
            "the replacement lab driver is only valid for accelerated-test, not for " + profile)
    return REPLACEMENT_PATHS[profile]
