"""Count all binary availability masks by grouping equivalent local cases."""

from collections import Counter
import csv
from math import comb
from omunta.core.quorum import Geometry

g = Geometry(
    tuple(("r" + str(i), tuple(f"s{i}_{j}" for j in range(4))) for i in range(7))
)
assert (g.flat, g.regional, g.local) == (19, 5, (3,) * 7)


def calculate(copies):
    dp = Counter({(0, 0, 0): 1})
    for c in copies:
        dp2 = Counter()
        for (total, regions, data), count in dp.items():
            for mask in range(16):
                alive = mask.bit_count()
                dp2[
                    total + alive,
                    regions + (alive >= 3),
                    data + bool(mask & ((1 << c) - 1)),
                ] += count
        dp = dp2
    assert sum(dp.values()) == 2**28
    rows = []
    for failed in range(29):
        r = Counter()
        for (total, regions, data), count in dp.items():
            if total != 28 - failed:
                continue
            live = total >= g.flat and regions >= g.regional
            r["all"] += count
            if live:
                r["live"] += count
            if data >= 5:
                r["readable"] += count
            if live and data < 5:
                r["gap"] += count
            if live and data >= 6:
                r["sixplus"] += count
        assert r["all"] == comb(28, failed)
        rows.append(
            [failed] + [r[s] for s in ["all", "live", "readable", "gap", "sixplus"]]
        )
    return rows


if __name__ == "__main__":
    with open("research/heal/placement.csv", "w") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "copies",
                "absent",
                "cases",
                "quorum_possible",
                "recoverable",
                "quorum_without_data",
                "quorum_and_sixplus",
            ]
        )
        for c in (1, 2, 3, 4):
            rows = calculate([c] * 7)
            for row in rows:
                w.writerow([c] + row)
            print(
                c,
                "quorum,readable,gap,sixplus",
                *[sum(r[i] for r in rows) for i in range(2, 6)],
            )
    assert sum(r[4] for r in calculate([2] * 7)) == 0
    assert sum(r[4] for r in calculate([1] + [4] * 6)) > 0
