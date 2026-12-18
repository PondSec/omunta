"""HEAL-001b: large fragment pieces carry bounded independently checked proofs."""

from io import BytesIO

import pytest

from omunta.core.codec import Reject
from omunta.heal import pieces


def test_large_fragment_with_independently_verifiable_pieces(tmp_path):
    size = 65 * 1024 * 1024 + 3
    fragment = tmp_path / "fragment"
    with fragment.open("w+b") as stream:
        stream.truncate(size)
        stream.seek(size - 3)
        stream.write(b"end")
        stream.seek(0)
        manifest, levels = pieces.index_file(stream, size)
    last = len(levels[0]) - 1
    zeroes = bytes(pieces.PIECE_BYTES)
    first_proof = pieces.proof(levels, 0)
    last_proof = pieces.proof(levels, last)
    pieces.check_piece(manifest, 0, zeroes, first_proof)
    pieces.check_piece(manifest, last, b"end", last_proof)
    assert len(last_proof) == 9
    with pytest.raises(Reject, match="proof"):
        pieces.check_piece(manifest, last, b"bad", last_proof)
    with pytest.raises(Reject, match="proof"):
        pieces.check_piece(manifest, 1, zeroes, first_proof)
    with pytest.raises(Reject, match="proof path"):
        pieces.check_piece(manifest, last, b"end", last_proof + [None])
    with pytest.raises(Reject, match="bounds"):
        pieces.check_piece(manifest, last, b"en", last_proof)


def test_piece_index_requires_exact_length():
    with pytest.raises(Reject, match="truncated"):
        pieces.index_file(BytesIO(b"a"), 2)
    with pytest.raises(Reject, match="trailing data"):
        pieces.index_file(BytesIO(b"aa"), 1)
