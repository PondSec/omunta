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

## What is missing

* **omuntad does not know the transition yet** (TODO Q7-003a). Everything above runs in the
  lab engine with real ML-DSA-65 signatures and SQLite journals, but not in the network
  daemon.
* In the real 28-seat network consensus did not resume after a halt (Q7-003b, SCALING.md).
* In the lab, measurement records come from the PoCC register. How they are certified in an
  open network is open (POCC.md).
