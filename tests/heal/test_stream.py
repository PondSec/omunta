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


@pytest.mark.parametrize("mode", ["MSR", "RS"])
@pytest.mark.parametrize("target", [1, 6])
def test_rebuild_one_fragment_from_files_preserves_installed_copy(tmp_path, monkeypatch, mode, target):
    monkeypatch.setattr(stream, "SLICE", 4)
    source = tmp_path / "source"
    data = random.Random(18).randbytes(15_123)
    source.write_bytes(data)
    regions = tmp_path / "regions"
    manifest = stream.encode_file(source, regions, mode)
    inputs = {i: regions / str(i) for i in range(7) if i not in (target, (target + 1) % 7)}
    target_path = tmp_path / "repaired"
    stream.rebuild_fragment_file(manifest, inputs, target, target_path)
    expected = coding.encode(data, mode)[target]
    assert target_path.read_bytes() == expected

    corrupt = next(iter(inputs.values()))
    original = corrupt.read_bytes()
    corrupt.write_bytes(bytes([original[0] ^ 1]) + original[1:])
    with pytest.raises(ValueError, match="bad fragment"):
        stream.rebuild_fragment_file(manifest, inputs, target, target_path)
    assert target_path.read_bytes() == expected


@pytest.mark.parametrize("target", [0, 6])
def test_file_msr_repair_matches_reference_and_rejects_bad_helper(tmp_path, monkeypatch, target):
    monkeypatch.setattr(stream, "SLICE", 4)
    data = random.Random(12).randbytes(15_123)
    fragments = coding.encode(data, "MSR")
    manifest = coding.manifest(fragments, data, "MSR")
    helpers = {}
    for i, fragment in fragments.items():
        if i != target:
            path = tmp_path / f"{i}.half"
            path.write_bytes(coding.half(fragment, target, manifest["w"]))
            helpers[i] = path
    recovered = tmp_path / "recovered"
    stream.rebuild_msr_file(manifest, helpers, target, recovered)
    assert recovered.read_bytes() == fragments[target]

    bad = next(iter(helpers.values()))
    contents = bad.read_bytes()
    bad.write_bytes(bytes([contents[0] ^ 1]) + contents[1:])
    with pytest.raises(ValueError, match="bad helper"):
        stream.rebuild_msr_file(manifest, helpers, target, recovered)
    assert recovered.read_bytes() == fragments[target]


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
