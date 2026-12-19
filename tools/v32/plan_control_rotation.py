"""Plan one isolated 28-seat term using externally checked nominations."""
import argparse
import json
from pathlib import Path

from omunta.core import aq7
from omunta.v32.control_rotation import allocation


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON field")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frozen", type=Path, help="ordered [domain, unit, signing key] triples")
    parser.add_argument("eligible", type=Path, help="currently qualified nominations")
    parser.add_argument("--election", required=True, type=int)
    parser.add_argument("--previous", type=Path, help="trusted previous plan, required after term zero")
    parser.add_argument("--probers", required=True, type=int, choices=range(1, 16, 2))
    parser.add_argument("--faults", required=True, type=int, help="collusion plus all other failures")
    args = parser.parse_args(argv)
    limit = min(aq7.guaranteed_tolerance(4), aq7.global_overlap(4) - 1, args.probers // 2)
    if not 0 <= args.faults <= limit:
        parser.error(f"combined fault budget must be between 0 and {limit}")
    if (args.previous is None) != (args.election == 0):
        parser.error("provide a predecessor exactly for elections after zero")

    def read(path):
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)

    try:
        prior = read(args.previous) if args.previous else None
        result = allocation(read(args.frozen), read(args.eligible), args.election, prior)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
