"""File-backed coding for the existing seven-fragment Heal layout."""
from contextlib import ExitStack
from hashlib import file_digest, sha3_384
from pathlib import Path
import os
import tempfile

from . import coding

ROWS = 128
DATA = 5
REGIONS = range(7)
SLICE = 4096


def _read_rows(stream, start, width, offset, size, *, pad=False):
    rows = []
    for row in range(ROWS):
        stream.seek(start + row * width + offset)
        data = stream.read(size)
        if pad:
            data = data.ljust(size, b"\0")
        elif len(data) != size:
            raise ValueError("short fragment")
        rows.append(int.from_bytes(data, "little"))
    return tuple(rows)


def _write_rows(stream, start, width, offset, size, rows):
    for row, value in enumerate(rows):
        stream.seek(start + row * width + offset)
        stream.write(value.to_bytes(size, "little"))


def _fragment_hashes(path, region, width, mode):
    whole = sha3_384()
    halves = {i: sha3_384() for i in REGIONS if i != region} if mode == "MSR" else {}
    with path.open("rb") as stream:
        for row in range(ROWS):
            selected = [digest for i, digest in halves.items() if not row & (1 << i)]
            left = width
            while left:
                data = stream.read(min(left, 256 * 1024))
                if not data:
                    raise ValueError("short fragment")
                whole.update(data)
                for digest in selected:
                    digest.update(data)
                left -= len(data)
        if stream.read(1):
            raise ValueError("long fragment")
    return whole.hexdigest(), {str(i): digest.hexdigest() for i, digest in halves.items()}


def encode_file(source: Path, destination: Path, mode="MSR"):
    """Write all seven legacy fragments into a new directory and return their manifest.

    The source is a stable snapshot file. Names in the destination are the
    numeric region indices. Each stripe uses at most SLICE bytes per row.
    """
    if mode not in ("MSR", "RS"):
        raise ValueError("unknown coding mode")
    if destination.exists():
        raise FileExistsError(destination)
    with source.open("rb") as original, tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        length = os.fstat(original.fileno()).st_size
        if length == 0:
            raise ValueError("empty snapshot")
        root = file_digest(original, "sha3_384").hexdigest()
        width = (length + DATA * ROWS - 1) // (DATA * ROWS)
        staging = Path(tmp) / "fragments"
        staging.mkdir()
        paths = {i: staging / str(i) for i in REGIONS}
        with ExitStack() as stack:
            files = {i: stack.enter_context(path.open("wb")) for i, path in paths.items()}
            for offset in range(0, width, SLICE):
                size = min(SLICE, width - offset)
                columns = {i: _read_rows(original, i * ROWS * width, width, offset, size, pad=True)
                           for i in range(DATA)}
                columns.update(coding.solve(columns, mode))
                for i, rows in columns.items():
                    _write_rows(files[i], 0, width, offset, size, rows)

        full = []
        halves = {str(i): {} for i in REGIONS} if mode == "MSR" else {}
        for i, path in paths.items():
            digest, half = _fragment_hashes(path, i, width, mode)
            full.append(digest)
            for target, digest in half.items():
                halves[target][str(i)] = digest
        staging.rename(destination)
    return {"codec": mode, "bytes": length, "root": root, "w": width, "full": full, "halves": halves}


def verify_fragment(manifest, region, stream):
    """Check a complete open fragment with bounded memory and return its digest."""
    if os.fstat(stream.fileno()).st_size != ROWS * manifest["w"]:
        raise ValueError("bad fragment")
    stream.seek(0)
    digest = file_digest(stream, "sha3_384").hexdigest()
    if digest != manifest["full"][region]:
        raise ValueError("bad fragment")
    return digest


def restore_file(manifest, fragments, destination: Path):
    """Verify five staged fragments and atomically replace a snapshot file.

    The caller supplies an authenticated manifest. An interruption leaves
    the previous destination and the input fragments available for retry.
    """
    _reconstruct_file(manifest, fragments, destination, region=None)


def rebuild_fragment_file(manifest, fragments, region: int, destination: Path):
    """Rebuild and verify a single region fragment from five complete files."""
    if type(region) is not int or region not in REGIONS:
        raise ValueError("invalid fragment region")
    _reconstruct_file(manifest, fragments, destination, region=region)


def _reconstruct_file(manifest, fragments, destination: Path, *, region):
    mode, length, width = manifest["codec"], manifest["bytes"], manifest["w"]
    if (mode not in ("MSR", "RS") or length <= 0 or width != (length + DATA * ROWS - 1) // (DATA * ROWS)
            or len(fragments) != DATA or not set(fragments) <= set(REGIONS)):
        raise ValueError("invalid fragment layout")
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp, ExitStack() as stack:
        files = {i: stack.enter_context(path.open("rb")) for i, path in fragments.items()}
        for i, stream in files.items():
            verify_fragment(manifest, i, stream)

        regions = range(DATA) if region is None else (region,)
        staged = Path(tmp) / "reconstructed"
        with staged.open("w+b") as output:
            for offset in range(0, width, SLICE):
                size = min(SLICE, width - offset)
                columns = {i: _read_rows(stream, 0, width, offset, size) for i, stream in files.items()}
                columns.update(coding.solve(columns, mode))
                for position, i in enumerate(regions):
                    _write_rows(output, position * ROWS * width, width, offset, size, columns[i])
            if region is None:
                output.truncate(length)
                output.seek(0)
                if file_digest(output, "sha3_384").hexdigest() != manifest["root"]:
                    raise ValueError("wrong state")
            else:
                output.flush()
                verify_fragment(manifest, region, output)
            os.fsync(output.fileno())
        staged.replace(destination)
