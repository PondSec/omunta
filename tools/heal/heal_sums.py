#!/usr/bin/env python3
"""Refresh or check HEAL-SHA256SUMS (the list of heal-relevant files and their digests).

The file list stays as it is; ``write`` only updates the digests of the listed
files, ``check`` reports stale lines. Run ``write`` before
``python tools/v20/manifest.py write`` whenever a listed file changed, so that
SHA256SUMS, HEAL-SHA256SUMS and tests/v32/test_heal_manifest.py agree.

Usage: python tools/heal/heal_sums.py {write,check}
"""
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAME = ROOT / "HEAL-SHA256SUMS"


def entries():
    for line in NAME.read_text().splitlines():
        digest, name = line.split("  ", 1)
        yield digest, name, hashlib.sha256((ROOT / name).read_bytes()).hexdigest()


def main(argv):
    if len(argv) != 2 or argv[1] not in ("write", "check"):
        print(__doc__)
        return 2
    rows = list(entries())
    stale = [name for old, name, new in rows if old != new]
    if argv[1] == "write":
        NAME.write_text("".join(f"{new}  {name}\n" for _, name, new in rows))
        print(f"{len(rows)} Einträge, {len(stale)} aktualisiert: {', '.join(stale) or '–'}")
        return 0
    for name in stale:
        print(f"veraltet: {name}")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
