"""Genesis ceremony objects.

Every genesis operator creates their keys *locally* and publishes only a
signed declaration of public keys. Anybody can assemble declarations into a
genesis document; every operator verifies it independently and compares the
fingerprint over an authenticated out-of-band channel (assumption A5).

The genesis group has no special rights after genesis: its seats are ordinary
seats subject to the same accountability, rotation and discipline rules.
There is no premine, no founder allocation and no administrative key.
"""
from __future__ import annotations

import re
from hashlib import sha3_256

from . import pq
from .codec import H, MAX_ITEMS, MAX_WIRE, canonical, decode, encode, fields, hexstr, integer, require
from .params import AQ7_LIVE_PROFILE, AQ7_PROFILES, Params, parse as parse_params
from .quorum import Geometry, NAME, geometry
from .rewards import MAX_ROSTER, delivery_task_bound

PROTOCOL = "OMUNTA/v0.19"
NOTICE = "Research private testnet. Test units have no intended monetary value."
NETWORK = re.compile(r"[a-z0-9][a-z0-9.-]{2,47}")
MAX_TAGS = 8
TAG = re.compile(r"[a-z0-9][a-z0-9:._/-]{0,63}")
LABEL = re.compile(r"[ -~]{1,64}")
AQ7_FILE_HEADER = b"OMUNTA/v32/aq7-genesis-lines/1\n"
DECLARATION_BYTES = 64 * 1024
DECLARATIONS_PER_PAGE = 16


def declaration_message(d: dict) -> list:
    body = {k: d[k] for k in ("network", "seat", "region", "label", "guardian_key", "payout_key",
                               "p2p_key", "tags", "endpoint")}
    return [PROTOCOL, "operator-declaration", body]


def make_declaration(network: str, seat: str, region: str, label: str, guardian_seed: bytes,
                     payout_seed: bytes, p2p_seed: bytes, tags=(), endpoint=None) -> dict:
    d = {"network": network, "seat": seat, "region": region, "label": label,
         "guardian_key": pq.public_key(guardian_seed), "payout_key": pq.public_key(payout_seed),
         "p2p_key": pq.public_key(p2p_seed), "tags": sorted(set(tags)), "endpoint": endpoint}
    m = declaration_message(d)
    d["guardian_pop"] = pq.sign(guardian_seed, m)
    d["payout_pop"] = pq.sign(payout_seed, m)
    d["p2p_pop"] = pq.sign(p2p_seed, m)
    check_declaration(d)
    return d


def check_endpoint(e) -> bool:
    if e is None:
        return True
    return (fields(e, "host port") and type(e["host"]) is str and 1 <= len(e["host"]) <= 253
            and re.fullmatch(r"[A-Za-z0-9.:-]+", e["host"]) is not None and integer(e["port"], 1, 65535))


def check_declaration(d: object) -> dict:
    require(fields(d, "network seat region label guardian_key payout_key p2p_key tags endpoint "
                      "guardian_pop payout_pop p2p_pop"), "declaration fields")
    require(type(d["network"]) is str and NETWORK.fullmatch(d["network"]) is not None, "network name")
    require(type(d["seat"]) is str and NAME.fullmatch(d["seat"]) is not None, "seat id")
    require(type(d["region"]) is str and NAME.fullmatch(d["region"]) is not None, "region")
    require(type(d["label"]) is str and LABEL.fullmatch(d["label"]) is not None, "label")
    keys = [d["guardian_key"], d["payout_key"], d["p2p_key"]]
    require(all(pq.valid_public(k) for k in keys) and len(set(keys)) == 3, "three distinct ML-DSA keys")
    require(type(d["tags"]) is list and len(d["tags"]) <= MAX_TAGS and d["tags"] == sorted(set(d["tags"]))
            and all(type(t) is str and TAG.fullmatch(t) for t in d["tags"]), "dependency tags")
    require(check_endpoint(d["endpoint"]), "endpoint")
    m = declaration_message(d)
    require(pq.verify(d["guardian_key"], m, d["guardian_pop"]), "guardian key proof of possession")
    require(pq.verify(d["payout_key"], m, d["payout_pop"]), "payout key proof of possession")
    require(pq.verify(d["p2p_key"], m, d["p2p_pop"]), "p2p key proof of possession")
    return d


def assemble(network: str, params: Params, start_unix: int, declarations: list, nonce: str,
             regions_order: list | None = None, full_rewards: list | None = None) -> dict:
    """Deterministically assemble a genesis from verified declarations."""
    require(type(params) is Params and integer(start_unix, 1) and hexstr(nonce, 32), "genesis inputs")
    decls = sorted((check_declaration(d) for d in declarations), key=lambda d: d["seat"])
    require(all(d["network"] == network for d in decls), "declaration for another network")
    regions: dict = {}
    for d in decls:
        regions.setdefault(d["region"], []).append(d["seat"])
    order = sorted(regions) if regions_order is None else list(regions_order)
    require(sorted(order) == sorted(regions), "region order")
    geo = geometry({r: regions[r] for r in order}, params.quorum_rule)
    g = {"protocol": PROTOCOL, "network": network, "notice": NOTICE, "params": params.wire(),
         "start_unix": start_unix, "nonce": nonce, "geometry": geo.wire(), "operators": decls,
         "premine": 0, "founder_allocation": 0}
    require(full_rewards is None or params.weighted_rewards, "full reward roster requires the weighted experiment")
    if params.weighted_rewards:
        g["full_rewards"] = sorted(full_rewards or [], key=lambda entry: entry["service_key"])
    validate(g)
    return g


def fingerprint(g: dict) -> str:
    if g.get("params", {}).get("profile") not in AQ7_PROFILES:
        return H([PROTOCOL, "genesis", g])
    digest = sha3_256()
    digest.update(encode([PROTOCOL, "genesis"])[:-1] + b",")
    for part in _aq7_document(g):
        digest.update(part)
    digest.update(b"]")
    return digest.hexdigest()


def _aq7_document(g: dict):
    """Yield the existing canonical genesis bytes, one declaration at a time."""
    yield b"{"
    for i, key in enumerate(sorted(g)):
        if i:
            yield b","
        yield encode(key) + b":"
        value = g[key]
        if key != "operators":
            yield encode(value)
            continue
        require(type(value) in (list, tuple) and len(value) <= MAX_ITEMS, "genesis operator array")
        yield b"["
        for index, declaration in enumerate(value):
            if index:
                yield b","
            yield encode(declaration)
        yield b"]"
    yield b"}"


def uses_genesis_pages(g: dict, envelope_bytes: int) -> bool:
    if g["params"]["profile"] not in AQ7_PROFILES:
        return False
    remaining = MAX_WIRE - envelope_bytes
    for part in _aq7_document(g):
        remaining -= len(part)
        if remaining < 0:
            return True
    return False


def write_file(g: dict, stream) -> None:
    """Keep the existing JSON format when it fits, otherwise write bounded AQ7 records."""
    if g.get("params", {}).get("profile") not in AQ7_PROFILES:
        stream.write(encode(g))
        return
    parts = []
    total = 0
    for part in _aq7_document(g):
        total += len(part)
        if total > MAX_WIRE:
            break
        parts.append(part)
    else:
        stream.writelines(parts)
        return
    header = {key: val for key, val in g.items() if key != "operators"}
    stream.write(AQ7_FILE_HEADER)
    stream.write(encode(header) + b"\n")
    for declaration in g["operators"]:
        raw = encode(declaration)
        require(len(raw) <= DECLARATION_BYTES, "genesis declaration file size")
        stream.write(raw + b"\n")


def read_file(stream) -> dict:
    """Reconstruct the original genesis document from local, bounded records."""
    first = stream.read(len(AQ7_FILE_HEADER))
    if first != AQ7_FILE_HEADER:
        raw = first + stream.read(MAX_WIRE + 1 - len(first))
        require(len(raw) <= MAX_WIRE, "genesis JSON file size")
        return decode(raw.strip())
    header = _read_file_record(stream, MAX_WIRE)
    require(type(header) is dict and "operators" not in header, "AQ7 genesis file header")
    params = parse_params(header.get("params"))
    require(params.profile in AQ7_PROFILES, "large genesis file requires an AQ7 profile")
    geo = geometry(header.get("geometry"), params.quorum_rule)
    declarations = [_read_file_record(stream, DECLARATION_BYTES) for _ in range(geo.n)]
    require(not stream.read(1), "unexpected trailing genesis data")
    return dict(header, operators=declarations)


def _read_file_record(stream, limit):
    raw = stream.readline(limit + 2)
    require(len(raw) <= limit + 1 and raw.endswith(b"\n"), "genesis file record size or missing record")
    return canonical(raw[:-1])


def validate(g: object) -> dict:
    """Return parsed objects; raise Reject on any deviation."""
    require(type(g) is dict, "genesis object")
    params = parse_params(g.get("params"))
    expected = "protocol network notice params start_unix nonce geometry operators premine founder_allocation"
    require(fields(g, expected + (" full_rewards" if params.weighted_rewards else "")), "genesis fields")
    require(g["protocol"] == PROTOCOL and g["notice"] == NOTICE, "protocol/notice")
    require(type(g["network"]) is str and NETWORK.fullmatch(g["network"]) is not None, "network")
    # v0.24: every profile is a test or research profile. A network name that
    # suggests a main network is refused, so test genesis files, fingerprints
    # and signature contexts can never be presented as a mainnet.
    require("main" not in g["network"], "test genesis cannot use a mainnet name")
    require(g["premine"] == 0 and g["founder_allocation"] == 0, "no premine, no founder allocation")
    require(integer(g["start_unix"], 1) and hexstr(g["nonce"], 32), "start/nonce")
    # v0.28: the certificate rule is selected only by the fingerprinted
    # genesis profile (``Params.quorum_rule``); q7 refuses any layout other
    # than 7 regions x 4 seats, unknown profiles were refused by parse_params.
    geo = geometry(g["geometry"], params.quorum_rule)
    if params.profile == AQ7_LIVE_PROFILE:
        from ..v32.live import layout, POLICY
        require(geo == layout(geo.per_region), "live AQ7 requires canonical seat names")
        floor = layout(POLICY.floor_n)
        require(params.cohort_seat_cap < floor.min_blocking_keys(), "cohort cap unsafe at AQ7 floor")
        require(params.full_task_limit <= delivery_task_bound(floor.n), "delivery limit unsafe at AQ7 floor")
    if params.weighted_rewards:
        require(params.full_task_limit <= delivery_task_bound(geo.n), "too many delivery receipts for a bounded round")
    ops = g["operators"]
    require(type(ops) is list and len(ops) == geo.n, "one declaration per seat")
    seen_keys = set()
    for d in ops:
        check_declaration(d)
        require(d["network"] == g["network"], "declaration network")
        require(geo.region_of.get(d["seat"]) == d["region"], "seat/region mismatch")
        for k in (d["guardian_key"], d["payout_key"], d["p2p_key"]):
            require(k not in seen_keys, "key reused across operators")
            seen_keys.add(k)
    require([d["seat"] for d in ops] == sorted(geo.seats), "declarations sorted by seat, all seats")
    roster = g.get("full_rewards", [])
    require(type(roster) is list and len(roster) <= MAX_ROSTER, "full reward roster bound")
    if params.profile == "v32-service-rotation":
        require(len(roster) <= params.service_pool_max, "rotation genesis capacity")
    services = []
    for member in roster:
        require(fields(member, "service_key payout_key"), "full operator fields")
        for key in (member["service_key"], member["payout_key"]):
            require(pq.valid_public(key) and key not in seen_keys, "reward key reused")
            seen_keys.add(key)
        services.append(member["service_key"])
    require(services == sorted(services), "full operators sorted by service key")
    require(geo.min_conflict_keys() is not None and geo.min_conflict_keys() >= 2,
            "geometry must tolerate at least one Byzantine seat")
    return {"params": params, "geometry": geo, "chain": fingerprint(g)}


def chain_id(g: dict) -> str:
    return fingerprint(g)


def dump(g: dict) -> bytes:
    return encode(g)
