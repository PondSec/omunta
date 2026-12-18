from hashlib import file_digest
import random

import pytest

from omunta.heal import coding, stream


@pytest.mark.parametrize("mode", ["MSR", "RS"])
def test_file_fragments_match_existing_layout(tmp_path, monkeypatch, mode):
    monkeypatch.setattr(stream, "SLICE", 4)
    data = random.Random(12).randbytes(15_123)
    source = tmp_path / "source"
    source.write_bytes(data)
    regions = tmp_path / "regions"
    manifest = stream.encode_file(source, regions, mode)
    originals = coding.encode(data, mode)
    assert manifest == coding.manifest(originals, data, mode)
    assert {i: (regions / str(i)).read_bytes() for i in originals} == originals

    fragments = {i: regions / str(i) for i in (0, 2, 4, 5, 6)}
    restored = tmp_path / "restored"
    stream.restore_file(manifest, fragments, restored)
    assert restored.read_bytes() == data


def test_interrupted_restore_preserves_destination_and_can_retry(tmp_path, monkeypatch):
    source = tmp_path / "source"
    source.write_bytes(b"snapshot" * 1000)
    regions = tmp_path / "regions"
    manifest = stream.encode_file(source, regions)
    fragments = {i: regions / str(i) for i in (0, 2, 4, 5, 6)}
    restored = tmp_path / "restored"
    restored.write_bytes(b"previous")
    write = stream._write_rows

    def interrupted(*args):
        write(*args)
        raise OSError("interrupted write")

    with monkeypatch.context() as patch:
        patch.setattr(stream, "_write_rows", interrupted)
        with pytest.raises(OSError, match="interrupted write"):
            stream.restore_file(manifest, fragments, restored)
    assert restored.read_bytes() == b"previous"

    original = fragments[6].read_bytes()
    fragments[6].write_bytes(bytes([original[0] ^ 1]) + original[1:])
    with pytest.raises(ValueError, match="bad fragment"):
        stream.restore_file(manifest, fragments, restored)
    assert restored.read_bytes() == b"previous"

    fragments[6].write_bytes(original)
    stream.restore_file(manifest, fragments, restored)
    assert restored.read_bytes() == source.read_bytes()


def test_file_snapshot_above_64_mib(tmp_path):
    source = tmp_path / "source"
    block = random.Random(12).randbytes(1024 * 1024)
    with source.open("wb") as file:
        for _ in range(65):
            file.write(block)
        file.write(b"partial tail")

    regions = tmp_path / "regions"
    manifest = stream.encode_file(source, regions)
    fragments = {i: regions / str(i) for i in (0, 1, 3, 5, 6)}
    restored = tmp_path / "restored"
    stream.restore_file(manifest, fragments, restored)
    assert restored.stat().st_size == source.stat().st_size
    with restored.open("rb") as file:
        assert file_digest(file, "sha3_384").hexdigest() == manifest["root"]
