# PERF-001a — local finality, 2026-12-19

Single-process Linux lab, seven regions, disposable SQLite journals, one warm-up
block and 100 empty blocks per run. Each guardian signs each block. The node
checks and applies it. Wall time includes block construction and application.
CPU time additionally includes certificate encoding. RSS is the process peak.
No network traffic is measured. Samples use nearest-rank percentiles.

| Tree | Seats | p50 ms | p95 ms | p99 ms | Peak KiB |
|---|---:|---:|---:|---:|---:|
| a12a4d4 | 28 | 175.05 | 305.23 | 468.90 | 65144 |
| Explorer and Heal edits | 28 | 186.00 | 274.34 | 356.35 | 64744 |
| a12a4d4 | 56 | 319.65 | 529.75 | 559.30 | 106056 |
| Explorer and Heal edits | 56 | 306.40 | 555.30 | 764.62 | 105276 |

The edits leave the measured engine unchanged. Concurrent tests shared four
CPU cores. The spread cannot establish a speedup or a regression.
[Raw results](local-finality.json) include provider, samples, CPU and encoded sizes.

Run from the repository root with the project environment active.
The commands reconstruct the measured engine from the shared baseline and overlay
the published Heal and Explorer changes. The rebased Explorer includes newer UI
translations. The benchmark does not load the UI.

```sh
set -e
base=$(mktemp -d)
edited=$(mktemp -d)
git archive a12a4d4 src tests/v32 | tar -x -C "$edited"
git archive 262a4aa src/omunta/heal/service.py src/omunta/explorer tests/v32/test_explorer_operator.py | tar -x -C "$edited"
git archive a12a4d4 src tests/v32 | tar -x -C "$base"
for n in 28 56; do
  python tools/v32/local_finality.py --root "$base" --seats "$n"
  python tools/v32/local_finality.py --root "$edited" --seats "$n"
done
```
