"""Domain-separated SHA3-256 Merkle tree with unpaired nodes carried up."""

from hashlib import sha3_256


def leaf_hash(data: bytes) -> bytes:
    return sha3_256(b"\x00" + data).digest()


def _node_hash(left: bytes, right: bytes) -> bytes:
    return sha3_256(b"\x01" + left + right).digest()


def merkle_levels(leaf_hashes: list) -> list:
    """Odd nodes are carried up unchanged; node (h, i) covers leaves [i*2^h, (i+1)*2^h)."""
    levels = [leaf_hashes]
    while len(levels[-1]) > 1:
        current = levels[-1]
        levels.append([_node_hash(current[i], current[i + 1]) if i + 1 < len(current) else current[i]
                       for i in range(0, len(current), 2)])
    return levels


def merkle_path(levels: list, index: int) -> list:
    path = []
    for level in levels[:-1]:
        sibling = index ^ 1
        path.append(level[sibling] if sibling < len(level) else None)
        index >>= 1
    return path


def merkle_verify(root: bytes, index: int, n_leaves: int, leaf: bytes, path: list) -> bool:
    digest, width = leaf_hash(leaf), n_leaves
    for sibling in path:
        expect_sibling = (index ^ 1) < width
        if expect_sibling != (sibling is not None):
            return False
        if sibling is not None:
            digest = _node_hash(digest, sibling) if index % 2 == 0 else _node_hash(sibling, digest)
        index >>= 1
        width = -(-width // 2)
    return width == 1 and digest == root
