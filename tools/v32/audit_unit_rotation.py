"""SYBIL-001a. Audit an isolated frozen roster, never a live security attestation."""
import argparse
import json
from pathlib import Path

from omunta.v32.unit_rotation import audit_cycle


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roster", type=Path, help="ordered JSON array of [unit, control domain] pairs")
    parser.add_argument("--max-colluding", required=True, type=int)
    args = parser.parse_args(argv)
    try:
        records = json.loads(args.roster.read_text(encoding="utf-8"))
        if not isinstance(records, list):
            raise ValueError("expected ordered array")
        units, domains = [], {}
        for row in records:
            if (not isinstance(row, list) or len(row) != 2 or
                    not all(isinstance(s, str) and s.strip() == s and s for s in row)):
                raise ValueError("expected [unit, control domain] string pairs")
            unit, domain = row
            units.append(unit)
            domains.setdefault(domain, []).append(unit)
        result = audit_cycle(units, domains, args.max_colluding)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps({"model": "frozen-7x4-lab", "max_colluding": args.max_colluding, **result}))
    return 0 if result["within_budget"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
