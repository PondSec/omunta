"""Model capacity-limited, capital-free service admission and reserve risk.

A grant represents an already certified decision. There is no identity
oracle, voting right or integration into the ledger.
"""
from collections import Counter
import json
from itertools import product
from math import gcd


def assignments(owners, width, rounds):
    counts = Counter()
    for step in range(rounds):
        for offset in range(width):
            counts[owners[(step * width + offset) % len(owners)]] += 1
    assert sum(counts.values()) == rounds * width
    return counts


def scenarios():
    result = []
    for initial in (28, 1_000, 100_000):
        for capacity, grants in ((initial, 0), (initial + 1500, 1500), (initial, 1500)):
            owners = list(range(initial))
            new_rights = min(grants, capacity - initial)
            owners.extend([0] * new_rights)
            # One full cycle (including partial batching at larger roster sizes).
            width = 4
            rounds = len(owners) // gcd(len(owners), width)
            work = assignments(owners, width, rounds)
            total = sum(work.values())
            result.append({"initial": initial, "capacity": capacity, "grants_requested": grants,
                           "new_rights": new_rights, "rounds": rounds, "work_items": total,
                           "aliased_operator_fraction": work[0] / total,
                           "hhi": sum(count**2 for count in work.values()) / total**2})
    return result


def deterrence():
    """Expected net in atoms times one trillion to avoid rounding probabilities."""
    return [
        {"detect_bps": detect, "enforce_bps_conditional": enforce, "retained_penalty_bps": retained,
         "reserve_atoms": reserve, "profit_atoms": profit, "cost_atoms": cost,
         "net_atoms_times_1e12": (profit - cost) * 10**12 - detect * enforce * retained * reserve}
        for detect, enforce, retained, reserve, profit, cost in product(
            (1000, 9000), (1000, 9000), (1000, 10000), (46_000_000,), (1_000_000, 10_000_000), (100_000,))
    ]


if __name__ == "__main__":
    print(json.dumps({"admission": scenarios(), "deterrence": deterrence()}, indent=2))
