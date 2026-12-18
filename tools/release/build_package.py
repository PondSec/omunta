"""Build a wheel and deterministic source archive from a committed revision."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile
import tempfile


ROOT = Path(__file__).resolve().parents[2]
BUILD = """
import sys
from setuptools import build_meta
kind, output = sys.argv[1:]
if kind == "wheel":
    build_meta.build_wheel(output)
else:
    build_meta.build_sdist(output)
"""


def canonical_sdist(source: Path, destination: Path, timestamp: int) -> None:
    with tarfile.open(source, "r:gz") as original, destination.open("wb") as target:
        members = sorted(original.getmembers(), key=lambda entry: entry.name)
        seen = set()
        with gzip.GzipFile(filename="", mode="wb", fileobj=target, mtime=timestamp) as zipped:
            with tarfile.open(mode="w", fileobj=zipped, format=tarfile.PAX_FORMAT) as archive:
                for member in members:
                    name = PurePosixPath(member.name)
                    if name.is_absolute() or ".." in name.parts or name in seen:
                        raise ValueError(f"invalid source archive member {member.name!r}")
                    if not (member.isdir() or member.isfile()):
                        raise ValueError(f"unsupported source archive member {member.name!r}")
                    seen.add(name)
                    entry = tarfile.TarInfo(member.name)
                    entry.type = member.type
                    entry.mode = member.mode & 0o777
                    entry.size = member.size
                    entry.mtime = timestamp
                    if member.isfile():
                        with original.extractfile(member) as content:
                            archive.addfile(entry, content)
                    else:
                        archive.addfile(entry)


def build(revision: str, output: Path) -> list[Path]:
    commit = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", revision + "^{commit}"], cwd=ROOT, text=True,
    ).strip()
    timestamp = int(subprocess.check_output(["git", "show", "-s", "--format=%ct", commit], cwd=ROOT, text=True))
    env = dict(os.environ, SOURCE_DATE_EPOCH=str(timestamp))
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        source_archive = root / "source.tar"
        with source_archive.open("wb") as archive:
            subprocess.run(["git", "archive", commit], cwd=ROOT, stdout=archive, check=True)
        artifacts = root / "artifacts"
        artifacts.mkdir()
        for kind in ("wheel", "sdist"):
            tree = root / kind
            tree.mkdir()
            with tarfile.open(source_archive, "r:") as archive:
                archive.extractall(tree, filter="data")
            subprocess.run([sys.executable, "-c", BUILD, kind, str(artifacts)], cwd=tree,
                           env=env, stdout=subprocess.DEVNULL, check=True, umask=0o022)
        wheel, = artifacts.glob("*.whl")
        raw_sdist, = artifacts.glob("*.tar.gz")
        sdist = root / raw_sdist.name
        canonical_sdist(raw_sdist, sdist, timestamp)
        output.mkdir(parents=True, exist_ok=False)
        return [Path(shutil.move(artifact, output / artifact.name)) for artifact in (wheel, sdist)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default="HEAD")
    parser.add_argument("--out", type=Path, required=True, help="new directory for the two package artifacts")
    args = parser.parse_args()
    for path in build(args.revision, args.out):
        with path.open("rb") as artifact:
            digest = hashlib.file_digest(artifact, "sha256").hexdigest()
        print(f"{digest}  {path.name}")


if __name__ == "__main__":
    main()
