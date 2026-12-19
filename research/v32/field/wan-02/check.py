"""Recompute WAN-02 summaries without wallet access or network I/O."""
import csv
import math
import statistics
from pathlib import Path


def summarize(path):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 100:
        raise ValueError("expected 100 measurements")
    last = 0.0
    ack, final = [], []
    for i, row in enumerate(rows, 1):
        a, t, total = (float(row[k]) for k in ("ack_ms", "final_ms", "cumulative_ms"))
        if not (int(row["sequence"]) == i and int(row["inputs"]) >= 1
                and int(row["amount_atoms"]) == 1_000_000 and int(row["fee_atoms"]) == 10_000
                and 0 < a <= t <= total - last + 0.002 and math.isfinite(total)):
            raise ValueError(f"inconsistent measurement {i}")
        last = total
        ack.append(a)
        final.append(t)
    for label, series in (("ack", ack), ("final", final)):
        print(f"{label} ms  min {min(series):.3f}  median {statistics.median(series):.3f}"
              f"  mean {statistics.mean(series):.3f}  p95 {sorted(series)[94]:.3f}"
              f"  max {max(series):.3f}")
    print(f"elapsed {last / 1000:.3f} s  serial rate {len(rows) * 1000 / last:.5f}/s")
    for key in ("amount_atoms", "fee_atoms"):
        print(key, sum(int(row[key]) for row in rows))


if __name__ == "__main__":
    summarize(Path(__file__).with_name("payments.csv"))
