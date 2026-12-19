"""HEAL-001b: large fragment pieces carry bounded independently checked proofs."""

from io import BytesIO

import pytest

from omunta.core.codec import Reject
from omunta.heal import manifest, pieces, stream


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


def test_piece_layout_verifies_codec_digests_and_binds_expected_pin(tmp_path):
    source = tmp_path / "snapshot"
    source.write_bytes(b"valid snapshot bytes" * 1024)
    directory = tmp_path / "fragments"
    code = stream.encode_file(source, directory)
    paths = {i: directory / str(i) for i in range(7)}
    body = {"step": 42}
    layout, indexes = manifest.make_piece_layout(body, code, paths)
    manifest.check_piece_layout(layout, body)
    with pytest.raises(Reject, match="piece layout fields"):
        manifest.check_piece_layout(layout, {"step": 43})
    for i, path in paths.items():
        pieces.check_piece(layout["pieces"][i], 0, path.read_bytes(), pieces.proof(indexes[i], 0))
    with pytest.raises(Reject, match="fragment piece manifest size"):
        wrong_size = [dict(layout["pieces"][0], bytes=1), *layout["pieces"][1:]]
        manifest.check_piece_layout(dict(layout, pieces=wrong_size), body)
    with paths[0].open("r+b") as f:
        first = f.read(1)
        f.seek(0)
        f.write(bytes([first[0] ^ 1]))
    with pytest.raises(Reject, match="fragment file digest"):
        manifest.make_piece_layout(body, code, paths)

    size = manifest.MAX_SNAPSHOT + 1
    width = (size + 639) // 640
    large_code = dict(code, bytes=size, w=width)
    large_pieces = [dict(entry, bytes=128 * width) for entry in layout["pieces"]]
    manifest.check_piece_layout(dict(layout, code=large_code, pieces=large_pieces), body)
    with pytest.raises(Reject, match="layout code"):
        legacy = {"pin": layout["pin"], "code": large_code, "chunk": manifest.CHUNK, "chunks": []}
        manifest.check_layout(legacy, body)
