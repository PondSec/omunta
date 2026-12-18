# Heal with AQ7

*English version of [HEAL_INTEGRATION.md](HEAL_INTEGRATION.md). If the two differ, the German file is the reference.*

## Planner

`heal/geometry.py` now contains two exact planners for any monotone rule:

* `plan_monotone` (this thread): per region there are only two relevant states (readable or
  not). The planner searches 2^7 evaluations for the smallest set of readable regions whose
  vector is accepted.
* `plan_counts` (overall assignment, SCALE-001c): two-option reduction with the
  lexicographically smallest witness, equal to the reference `plan_counts_reference`.

`plan` uses `plan_monotone` for `aq7`. Both return the same minimal number of readable
regions. Checked: 7 × 4, 8, 12, 44 in `tests/v32/test_heal_planner_scale.py`, monotonicity of
AQ7 at 7 × 4 exhaustively, against the reference at 7 × 4
(`test_monotone_planner_equals_exhaustive_planner_on_7x4`). 308 seats take milliseconds.

## Returning nodes

`heal/rejoin.py`: with AQ7, returning nodes whose return lowers the heaviest group-of-five load
the most get priority (`test_aq7_returner_priority_lowers_worst_load`).

## Certified coded checkpoints (`src/omunta/v32/heal32.py`)

* The lab engine's snapshot is encoded into 7 fragments (5 systematic, `heal.coding`). The
  manifest is signed by a quorum of the configuration that the lineage assigns to that height.
* A checkpoint signed before a transition remains verifiable afterwards
  (`test_checkpoint_signed_before_reconfiguration_stays_verifiable`).
* Restoration from 5 fragments during a transition
  (`test_restore_during_reconfiguration_from_fragments`) checks lineage, head certificate and
  money supply.

## Open

* The heal manifests in the node are fixed to 7 × 4 (HEAL-001e, overall assignment).
* Snapshots with one certificate per coin grow too fast (HEAL-001d).
