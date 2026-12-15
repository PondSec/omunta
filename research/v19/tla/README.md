# TLA+ model of the v0.19 commit rule

`DualFloorCommit.tla` models one object step (a registry step or one coin)
with dual-floor certificates, Byzantine seats that sign anything, and honest
seats that follow the v0.19 signer journal (sign once per view and phase,
COMMIT at most one value per step across all views).

Run: `TLA_JAR=/path/to/tla2tools.jar ./run_tlc.sh` (Java 11+).

## Results (TLC 2026.12.15 build of tla2tools v1.8.0, 2026-12-15)

| Model | Geometry | Byzantine seats | DP `min_conflict_keys` | Result |
|---|---|---:|---:|---|
| `MC_4_byz1` | 1 region × 4 | 1 | 2 | no violation, 11 999 states |
| `MC_4_byz2` | 1 region × 4 | 2 | 2 | Agreement violated (expected) |
| `MC_34_byz4` | regions 3 + 4 | 4 | 5 | no violation, 4 095 states |
| `MC_34_byz5` | regions 3 + 4 | 5 (optimal set) | 5 | Agreement violated (expected) |
| `MC_4_byz1_nojournal` | 1 region × 4, **no commit-once** | 1 | 2 | Agreement violated: the persistent journal is necessary |

Each run with fewer Byzantine seats than `min_conflict_keys` also checks
`HonestNoFraud`: honest behaviour, including voting in later views, never
yields a fraud proof.

## Limits

* Two values and two views only; the model abstracts leader election,
  timeouts, the precommit phase and networking (they matter for liveness,
  not for this safety argument).
* The 16-guardian geometry is covered by the exact DP and its brute-force
  cross-check (`tests/v19/test_properties.py`), not by TLC.
* Model checking is not a proof for unbounded parameters.
