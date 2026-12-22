# Adaptive reconfiguration

*English version of [RECONFIGURATION.md](RECONFIGURATION.md). If the two differ, the German file is the reference.*

## Ladder

28 → 56 → 84 → 140 → 196 → 308 → 420 → 560 → 840 seats (n = 4, 8, 12, 20, 28, 44, 60, 80,
120). Only neighbouring steps are allowed, in both directions.

## Deterministic controller (`src/omunta/v32/controller.py`)

Every full node computes the decision itself from certified measurement records (per period:
qualified candidates per region and a digest of the candidate list). A proposal with a
different decision is invalid.

| Parameter | Default | Effect |
|---|---|---|
| `pool_factor` | 2 | growth only if every region has ≥ 2 · n_new qualified candidates |
| `k_up` | 3 | number of consecutive periods in which growth must be sustainable |
| `k_down` | 6 (≥ k_up) | number of periods the current step must be unfillable before shrinking |
| `min_periods` | 6 | minimum distance between two changes (hysteresis) |
| `floor_n` | 4 | safety floor that is never undercut |

A timeout, a short dip or missing votes never trigger a shrink. Below the floor the profile
waits with the decision `wait` and a plain-text reason. There is no emergency authority.

## Transition (`src/omunta/v32/epochs.py`)

1. **Proposal**: new configuration from the controller decision, beacon and seat planning.
   On growth all incumbents stay. On shrinking those with the longest tenure leave. The
   proposal contains the state root, reserve root and old configuration ID.
2. **COMMIT** by a quorum of the *old* configuration. After that the old epoch finalizes no
   more blocks (frozen epoch).
3. **READY** by a quorum of the *new* configuration over the same proposal.
4. The **transition certificate** (proposal, COMMIT, READY) is appended to the lineage.
   `verify_lineage` checks every chain from genesis independently.

## Safety properties (tested in `tests/v32/test_reconfig.py`)

| Property | Test |
|---|---|
| Growth 28 → 56 → 84 with independent lineage check | `test_growth_28_56_84_with_independent_lineage_check` |
| Hysteresis, no spontaneous change | `test_hysteresis_and_no_spontaneous_change` |
| Shrink only after confirmed periods, never below the floor | `test_shrink_only_after_confirmed_periods_and_never_below_floor` |
| Missing READY: wait with reason, blocks frozen | `test_missing_ready_waits_with_reason_and_blocks_are_frozen` |
| Competing successor refused by honest journals | `test_competing_successor_refused_by_honest_journals` |
| Equivocation beyond the bound: SafetyHalt with evidence | `test_equivocation_beyond_bound_halts_with_evidence` |
| No rollback to an older configuration | `test_no_rollback_to_an_older_configuration` |
| Tampered decision or state root refused | `test_tampered_decision_or_state_root_refused` |
| Open multi-input transaction across the transition | `test_open_multi_input_transaction_across_reconfiguration` |
| Crash and restart, verified log replay | `test_crash_and_restart_replays_verified_log` |
| Snapshot restore during the transition | `test_snapshot_restore_during_reconfiguration` |
| Reserve survives shrinking, released exactly once | `test_reserve_survives_shrink_and_is_released_exactly_once` |

The journal (SQLite, `synchronous=FULL`) stores every signature before it is sent. A guardian
signs only one block per height, only one COMMIT per epoch and only one READY per proposal.

## Live registry handover (Q7-003a)

Use a fresh isolated network with the explicit genesis profile `v32-aq7-live`.
Existing `v32-adaptive-q7` and PoCC chains retain their original rules.
The live profile uses the controller above and the cooperative registry's
authenticated admission process. Each election measures eligible incumbents
and qualified candidates present at the cutoff. The node records at most
six consecutive measurements. A gap resets that window. Candidates must
still qualify at the election. Growth retains incumbents, applies the
global admission cohort cap and waits for enough candidates in every
region. Shrinking keeps the most recent mandates. A pending recycling
tranche or a credit on a seat scheduled for removal blocks the resize.

The live format uses three consecutive registry records. The old quorum
certifies a freeze naming the roster plan, then seals pending payment
constraints. The new quorum signs READY for the precise successor and
parent. The old quorum commits that handover with the READY certificate.
Each signer journals its resize readiness before sending it. Replay checks
both quorums against their respective keys. The first emission after a
change checks service proofs against the configuration that signed them.
A restored checkpoint needs a separately trusted digest for each change
of geometry. The checkpoint itself cannot grant that trust.

Inspect `/v1/consensus` for the decision, history, phase and blocking reason.
The delivery budget currently blocks growth to 196 seats or more. The
ladder through 840 describes the controller model. The real network still
needs larger receipt and certificate transport and independent WAN tests.

### Reproduction

```sh
python -m pytest -q tests/v32/test_live_aq7.py tests/v32/test_resize_journal.py tests/v32/test_resize_replay.py
python tools/v32/process_resize.py
```

The process probe uses disposable keys, loopback and an accelerated,
signed admission history with zero minimum service tasks and one-round
cohorts. It starts at the election checkpoint, kills one guardian during
the change and replays the following four records on each ledger.
These admission settings are for testing only.
