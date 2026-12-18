"""POCC-002e. Check local signature uniqueness and replay the recorded two-seed model."""
import json
from pathlib import Path

from omunta.core import pq
from sybil_attacks import section_beacon


def main():
    reference = Path(__file__).resolve().parents[2] / "research/v32/sybil/sybil.json"
    baseline = json.loads(reference.read_text())["beacon"]
    # Reuse the same population and election draws as the original report.
    rows = section_beacon(baseline["trials"], choices=(1, 2))["best_of_n_seeds"]
    if rows != baseline["best_of_n_seeds"][:2]:
        raise ValueError(f"baseline changed: {rows}")
    pub, seed = pq.keypair()
    message = ["POCC-002e lab only", 1]
    signatures = [pq.sign(seed, message) for _ in range(32)]
    if not all(pq.verify(pub, message, sig) for sig in signatures):
        raise ValueError("invalid signature")
    print(json.dumps({"valid": len(signatures), "distinct": len(set(signatures)),
                      "model": rows}, indent=2))


if __name__ == "__main__":
    main()
