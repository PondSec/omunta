# Q7 and distributed checkpoint recovery · integration preparation

*English version of [RECOVERY-INTEGRATION.md](RECOVERY-INTEGRATION.md). If the two differ, the German file is the reference.*

State 2026-12-17. Branch `dev-q7` (base `1faf85a`). Distributed checkpoint recovery is being built in parallel on
`dev-quorum`; it is **not** part of dev-q7, and no parallel recovery was implemented in dev-q7. This analysis is based
on the companion package of the recovery assignment (`omunta-integration.patch`, 18 new files, changes to
`snapshot.py` and `node/daemon.py`, base according to the package `8f34976`, according to the status report of the
recovery thread dev-quorum from `cc9536c`). I could not see the current state of dev-quorum (its own commits after
the patch); it is not on the remote. All statements about heal code refer to the patch, not to the final state of
dev-quorum.

## 1. What dev-q7 provides (stable API)

| Call | Purpose | Note |
|---|---|---|
| `Params.quorum_rule` | `"q7"` for profile `v28-q7`, otherwise `"dual"` | the only source of the rule |
| `geometry(regions, rule)` / `Geometry(regions, rule)` | geometry with rule | `rule` only from a verified context (genesis, trusted configuration) |
| `Geometry.satisfied(signers)` | **the** quorum decision (both rules) | check signatures beforehand with `certs.check_sigs` |
| `Geometry.accepts_counts(counts)` | decision on region counts (order = geometry) | for analyses that enumerate count vectors |
| `Geometry.capacity(eligible)` / `ConfigView.capacity()` | static availability | no proof of progress |
| `Geometry.min_blocking_keys()`, `min_conflict_keys(bad_limit)`, `min_quorum_size()`, `max_non_quorum()` | exact figures, rule-dependent | Q7: 8, 10, 19, 20 |
| `Geometry.flat` | 19 (global lower bound, both rules) | |
| `Geometry.regional`, `Geometry.local` | dual only; with Q7 `Reject("… not supported …")` | deliberate, so that no wrong numbers arise |
| `ConfigView.wire()` | with Q7 an additional field `"quorum": "q7"` | part of the configuration digest |
| `snapshot.config_from_wire(w)` | accepts `version geometry keys eligible` or additionally `quorum` (≠ `dual`) | |
| `snapshot.verify(...)` | first configuration = genesis, all configurations with the genesis geometry and rule | |
| `ocgp.transition.quorum_diagnosis(cfg, seats)`, `capacity_diagnosis(cfg, reachable)`, `transition_wait(reg, …)` | read-only diagnosis, reason for waiting | decides nothing |

## 2. Overlaps found (probe `tools/v28/recovery_probe.py`)

Run in a disposable copy: dev-q7 working state + recovery patch applied unchanged (`git apply --check` clean, no
fuzz). Result: 1 ok, 3 gaps.

| Location (patch) | Finding with Q7 | Required change on dev-quorum |
|---|---|---|
| `snapshot.expand_configs` (compact format `omunta-snapshot-keytable-v1`) | **gap**: requires exactly `version geometry keys eligible` per row, a Q7 row additionally has `quorum` → `Reject("config row")` | check row fields like `config_from_wire`: optional `quorum` ≠ `dual`. `compact_configs` already carries the field via `dict(row, …)`; the canonicity check stays. |
| `heal/geometry.py::plan` | **gap**: reads `geo.local`, `geo.regional` → `not supported` | state space over region counts instead of (sum, regions): for 7 × 4 enumerate all `online` vectors (5^7) and use `geo.accepts_counts(online)`; readability per region as before. The dual result must stay unchanged (comparison test). |
| `heal/rejoin.py::ReturnQueue.poll` (priority) | **gap**: evaluation via `geometry.local[i]` | evaluate rule-neutrally, e.g. gain in `q7_score` or in reached local thresholds per returner; the decision `geometry.satisfied(active)` is already rule-aware. |
| `heal/service.py::CheckpointStore.check` | ok: `self.geo.satisfied(check_sigs(self.cfg, sigs, statement(body)))`; the manifest body binds `config` = digest | no change for the rule. But see section 3 (historical configuration). |
| `heal/service.py::CheckpointStore.__init__` | ok: requires `sizes == (4,)*7` | fits Q7 |
| `tools/heal/placement.py`, `tests/heal/test_heal.py` (`>= 19 … >= 3 … >= 5`) | research and test code with a hard-coded old rule | parametrize for Q7 or explicitly label as a dual study; do not delete |
| `snapshot.verify` (patch hunk) | ok: dev-q7 places its additional check after `trust = …`, the patch hunk fits unchanged | keep both checks when merging manually |
| `node/daemon.py` (`admin_socket`) | no overlap | – |
| `SHA256SUMS` | both branches regenerate it | regenerate once after the merge (`python tools/v20/manifest.py write`) |

## 3. Mandatory rules for merging

1. **Historical configuration**: a restored checkpoint is checked with the configuration that its manifest or anchor
   certificate names (`reg.config(version)` / digest from the verified history), never with the current one and never
   with a rule supplied by a peer. In the patch `Vault` is bound to exactly one configuration; after a guardian change
   each manifest needs the configuration of its version (lineage via handover certificates: old commit + READY of the
   new one).
2. **No rollback of newer finality**: a correctly signed but older checkpoint (smaller step or older configuration)
   must not replace a newer state that is already final locally. The probe in `tests/v28/test_q7_recovery_rules.py`
   checks this for the existing snapshot path (`snapshot.verify`/`restore` only into an empty ledger,
   `verify_checkpoint` with an age limit and an independent pin).
3. **Rule from the genesis**: `config_from_wire` only reads `quorum` as a claim; what counts is the comparison with
   the genesis configuration or a trusted digest. A manifest that presents a Q7 configuration as dual (or vice versa)
   has a different digest and fails.
4. **No lowering of thresholds** in the recovery path: no dual-OR-Q7, no "5 of 7 regions with 3 each" shortcuts in
   the code, only `satisfied`.
5. **Fragment rule ≠ quorum rule**: "5 of 7 fragment types" and "2+b holders per region" are storage rules. Q7 does
   not change them.

## 4. Affected paths

`src/omunta/core/quorum.py`, `core/certs.py`, `core/genesis.py`, `core/params.py`, `snapshot.py`,
`ocgp/checkpoint.py` (unchanged, uses `config_from_wire` + `snapshot.verify`), `ocgp/transition.py` (new),
`node/operator_ui.py`; in the recovery patch `snapshot.py`, `heal/geometry.py`, `heal/rejoin.py`, `heal/service.py`,
`tools/heal/placement.py`, `tests/heal/test_heal.py`.

## 5. Later joint tests (not yet runnable, outstanding)

| Test | Content | Status |
|---|---|---|
| R1 | Compact snapshot with Q7 configurations: export → expand → verify → restore, digest unchanged | outstanding (gap expand_configs) |
| R2 | `heal.geometry.plan` dual results unchanged, Q7 results against full enumeration | outstanding |
| R3 | Manifest of a Q7 configuration with 2+2+2 missing signatures accepted, 2+2+2+2 rejected, dual twin rejected | outstanding (vault fixture) |
| R4 | Recovery across a Q7 guardian change: manifest version 0 and version 1, each with its own configuration | outstanding |
| R5 | Outdated, correctly signed checkpoint against a newer final state: no rollback | tested for the existing snapshot path in dev-q7; outstanding for heal |
| R6 | Returner priority (`ReturnQueue`) under Q7 | outstanding |
| R7 | 21-region-pair process run of the recovery assignment with profile v28-q7 instead of dual | outstanding |

None of these items is counted as passed in dev-q7.

**State after the merge on dev (2026-12-17):** the three gaps are closed. `snapshot.expand_configs` accepts the same
row forms as `config_from_wire`. For Q7 `heal.geometry.plan` uses full enumeration via `accepts_counts`
(`plan_counts`); the dual path stays unchanged. Under Q7 `ReturnQueue.poll` prioritizes by gain in `q7_score`, under
dual as before. Tests in `tests/v28/test_q7_heal_integration.py`: R1, R2, R3 and R6 passed, as well as the dual
comparison `plan == plan_counts`. R4 (recovery across a Q7 change with manifests per version), R5 for the heal path
and R7 (process run) are still outstanding. New finding from R2: under Q7, 2 copies per region are no longer enough
for 5 readable fragment types in the worst case; 3 copies are (2+2+2 failures are allowed under Q7).
`tools/heal/placement.py` is still a dual study.

## 6. Integration plan for dev-quorum (not carried out)

1. Bring dev-q7 onto the then-current dev (check the base; dev-q7 hangs on `1faf85a`, dev-quorum according to its
   status on `cc9536c`, a predecessor).
2. Merge dev-quorum with dev (v0.25/v0.26) first and make its regression green, then include dev-q7.
3. Close the three gaps from section 2 on dev-quorum, each with a dual comparison test (no change to the dual
   results).
4. Add and run R1–R7, then a full regression of both parts (`tests/v28`, `tests/heal`, `tests/field`, legacy).
5. Regenerate `SHA256SUMS`.
