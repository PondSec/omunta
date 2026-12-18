"""Measure the native custody assignment on a synthetic ordered service pool."""
import argparse
import hashlib
import json
import platform
from statistics import median
from time import perf_counter_ns

from omunta import devnet
from omunta.core import params
from omunta.core.codec import encode
from omunta.core.registry import Registry

SIZES = (100, 1_000, 10_000, 65_536)


def sample(genesis, size, count):
    registry = Registry(genesis)
    state = registry.s
    keys = [f"{i + 1:064x}" for i in range(size)]
    state["service_pool"]["active"] = keys
    # The assignment only reads participant IDs. The common value is a
    # placeholder service key and these rows are not certified registrations.
    placeholder = {"keys": [["00", None, None]]}
    state["ops"].update(dict.fromkeys(keys, placeholder))
    state["last"] = {"value": "37" * 32}
    state["fragments"] = [f"{i + 1:096x}" for i in range(registry.params.full_task_limit)]
    times, digest = [], hashlib.sha3_256()
    for i in range(count):
        state["rounds"] = size - 1 + i * size // count
        start = perf_counter_ns()
        assignment = registry.full_assignment(state, i + 1)
        times.append(perf_counter_ns() - start)
        digest.update(encode(assignment))
    return {"size": size, "samples": count, "median_us": round(median(times) / 1000, 3),
            "assignment_digest": digest.hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--genesis", required=True, help="path shared by the compared revisions")
    parser.add_argument("--create-genesis", action="store_true")
    parser.add_argument("--samples", type=int, default=128)
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("--samples must be positive")
    if args.create_genesis:
        with open(args.genesis, "x", encoding="utf-8") as file:
            genesis = devnet.make_genesis(
                devnet.make_operators([4]), params=params.cooperative(15, profile="v32-service-rotation", tasks=4, service_pool_max=65_536),
                start_unix=1000,
            )
            json.dump(genesis, file)
    with open(args.genesis, encoding="utf-8") as file:
        genesis = json.load(file)
    report = {"python": platform.python_version(), "arch": platform.machine(), "results": []}
    for size in SIZES:
        report["results"].append(sample(genesis, size, args.samples))
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
