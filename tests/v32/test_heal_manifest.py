"""BASE-001d: keep the Heal subset consistent with the source release."""
import hashlib
from pathlib import Path


def test_heal_manifest_matches_release():
    root = Path(__file__).resolve().parents[2]
    release = set((root / "SHA256SUMS").read_text().splitlines())
    entries = (root / "HEAL-SHA256SUMS").read_text().splitlines()
    assert entries
    seen = set()
    for entry in entries:
        digest, name = entry.split("  ", 1)
        assert name not in seen
        seen.add(name)
        assert entry in release, name
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, name
