"""Bounded Merkle proofs for the versioned Heal fragment layout under study."""

from hashlib import sha3_384

from ..core.codec import fields, hexstr, integer, require
from ..core.merkle import leaf_hash, merkle_levels, merkle_path, merkle_verify

DOMAIN = "OMUNTA/v32/heal/pieces/1"
PIECE_BYTES = 256 * 1024
MAX_FRAGMENT_BYTES = 1024 * 1024 * 1024


def _count(size):
    require(integer(size, 1, MAX_FRAGMENT_BYTES), "fragment file size")
    return -(-size // PIECE_BYTES)


def _payload(size, index, piece):
    return DOMAIN.encode("ascii") + size.to_bytes(8, "big") + index.to_bytes(4, "big") + piece


def index_file(stream, size, *, expected_digest=None):
    """Keep only hashes in the index, reading the source one piece at a time."""
    hashes = []
    full_digest = None if expected_digest is None else sha3_384()
    for i in range(_count(size)):
        expected = min(PIECE_BYTES, size - i * PIECE_BYTES)
        piece = stream.read(expected)
        require(len(piece) == expected, "fragment file truncated")
        if full_digest is not None:
            full_digest.update(piece)
        hashes.append(leaf_hash(_payload(size, i, piece)))
    require(not stream.read(1), "fragment file has trailing data")
    if full_digest is not None:
        require(full_digest.hexdigest() == expected_digest, "fragment file digest")
    levels = merkle_levels(hashes)
    return {"domain": DOMAIN, "bytes": size, "root": levels[-1][0].hex()}, levels


def proof(levels, index):
    require(integer(index, 0, len(levels[0]) - 1), "fragment piece index")
    return [digest.hex() if digest is not None else None for digest in merkle_path(levels, index)]


def check_manifest(manifest, expected_size=None):
    require(fields(manifest, "domain bytes root") and manifest["domain"] == DOMAIN
            and hexstr(manifest["root"], 32), "fragment piece manifest")
    count = _count(manifest["bytes"])
    require(expected_size is None or manifest["bytes"] == expected_size, "fragment piece manifest size")
    return count


def check_piece(manifest, index, piece, path):
    """Verify one piece against metadata already pinned by the caller."""
    count = check_manifest(manifest)
    size = manifest["bytes"]
    require(integer(index, 0, count - 1) and type(piece) is bytes
            and len(piece) == min(PIECE_BYTES, size - index * PIECE_BYTES), "fragment piece bounds")
    require(type(path) is list and len(path) == (count - 1).bit_length()
            and all(sibling is None or hexstr(sibling, 32) for sibling in path), "fragment piece proof path")
    siblings = [bytes.fromhex(sibling) if sibling is not None else None for sibling in path]
    require(merkle_verify(bytes.fromhex(manifest["root"]), index, count, _payload(size, index, piece), siblings),
            "fragment piece proof")
