> **v0.9 evidence archive:** for new v0.10 measurements see [DSCE_TEST_REPORT.md](DSCE_TEST_REPORT.md).

# Executed evidence — C³T Cash v0.9.0a1

Reference execution: 15 December 2026 on Linux x86_64; environment recorded in `research/v09/environment.json`. The final full suite was executed against the updated source, not inherited from the earlier archives. All tests are local research tests. No HSM, TPM-backed state, physical power cuts, independently administered hosts, or external audit.

## Final regression suite

**147/147 tests passed, zero failures** (`147 passed in 103.35s`). The final JUnit XML and log are `research/v09/pytest.xml` and `research/v09/pytest.log`.

| Test category | Distinct tests |
|---|---:|
| Original v0.8 regression suite, executed again | 104 |
| New secure-state continuity regression cases | 43 |
| Total | 147 |

A previous intermediate whole-suite run timed out at the tool boundary; it is not counted. The final complete run passed. The old v0.8 report is preserved in `TEST_REPORT_V08.md` and the input v0.8 ZIP is archived byte-for-byte. The new suite adds actual abrupt process exits, current and stale DB backups, corruption, missing state, independent anchor mismatch, copied vault/DB cases, file permissions, no duplicate local signer, native capsule authentication, repeated restarts, persisted consensus votes, and the two negative security experiments below. Passing a negative test means the expected vulnerability was reproduced, not prevented.

## New continuity cases

| Test or scenario | Result |
|---|---|
| Native key wrapped/unwrapped; original public key and proof-of-possession after three restarts | Pass |
| Four real enrollment crash boundaries (key creation; anchor pending; DB commit; final anchor) | Pass; unpublished orphan cleaned or same published key recovered |
| Twelve real seal crash boundaries (including pending/commit/finalize of both stage and release, wrapping-file overwrite/unlink, before/after seal stage) | Pass; exact receipt recoverable; no published key regenerated |
| Missing/corrupt wrapping file, permission/symlink errors | Reject; original handle retained |
| Nine independent storage tampering/missing-component scenarios | Fail closed |
| Current logical database restored from SQLite backup | Pass; anchor unchanged |
| Stale DB plus old wrapping file restored after seal, authentic anchor intact | Reject; no automatic anchor reset |
| Invalid third digest during pending recovery (additional real abrupt exit) | Reject |
| Prepare vote and view locks after restart | Conflicting vote rejected; exact repeat accepted |
| Reappearing retired wrapping file | Removed after verified restart; no new signing |
| All seven durable witness instances restarted, spend succeeds with five | Pass |
| Deliberate full state-domain rollback of three seats | **Two conflicting valid receipts reproduced** |
| Deliberate copy of wrapping key and ciphertext | **Historical alternative signature reproduced, even with genuine current anchor** |

17 new targeted abrupt subprocess exits were executed (16 enrollment/seal boundary cases and the pending-anchor unknown-digest case); the original four abrupt-exit tests also ran in the final suite. This is process-crash evidence, not actual power-failure or physical key-erasure evidence. Normal identity keys still require protected storage.

## Actual TCP integration

`python tools/lab_smoke.py --durable --output research/v09/durable-tcp-smoke.json` was executed on final source. 7 witness and 3 relay processes started on loopback, all **7 witness processes were killed and relaunched after the initial mint**, and payment with change, early-second-mint rejection, fresh status and publishing to all relays succeeded. The JSON includes 10 passing checks and 13.066 seconds for the entire local scripted run. This is not a payment benchmark or evidence of independently operated physical nodes.

## New exhaustive finite abstraction

`python tools/continuity_model.py --output research/v09/continuity-model.json`.

| Model | States visited | Transitions examined | Conflict |
|---|---:|---:|---|
| Independently retained anchor, arbitrary prior DB snapshots, restored wrap-file presence, crash/reconcile | 176 | 558 | None found |
| Add joint security-domain rollback | 351 (until first conflict) | 1,233 | Found; trace in JSON |

The model tracks one object's stage/release/ack states, pending anchor and database snapshots. It is not a full implementation proof, not a proof of C³T consensus, and does not model pre-retirement secret exfiltration. It assumes atomic durable operations, a trusted signer and a non-rollbackable anchor in the positive model. Both separate code-level counterexamples are included in tests.

## Re-executed earlier model and topology suites

`research/v09/quorum-model.json`: 12,789 quorum-intersection checks, 609 historical-erasure checks, 1,248 partition checks (14,646 total), 616 invalid outsider-signature comparisons, 100,000 uniform rotation samples. All expected invariants and deliberate prior counterexamples reproduced. The model still assumes five of seven and at most two Byzantine relevant seats.

`research/v09/graph-stress.json`: 400 synthetic graphs of 100 identities, 90 malicious and two malicious roots, 400 signed admission checks. At 0, 1 and 2 honest-to-malicious trust edges, 0/50 admissions in each scenario. At 3, 5, 10, 20, and 50 edges the observed malicious admissions were 29, 40, 43, 43, 46 of 50. Counts depend on path generation and signing, and differ slightly from the preserved prior execution. These are synthetic trust grants and no measurement of independence in a real network. No new topology algorithm is claimed.

## Monetary invariants preserved

- 20 C3T initial emission, 420,420 rounds per halving, 300-second target interval.
- 1,681,679,994,534,540 atoms cumulative cap; 13,033,020 positive-reward rounds; zero premine.
- v0.8 signed wire domain and receipt rules unchanged. No new founder authority, consensus rule, or public network capability.

## Reproduction

```bash
make check
make research
make smoke
# Or run just the new experiments:
python -m pytest -q tests/test_continuity.py
python tools/continuity_model.py
python tools/lab_smoke.py --durable
```

The GitLab CI configuration is updated to execute the new tests and model/smoke commands; it has not been run on the owner's GitLab. Original reports, including the earlier v0.8 TCP runs, are preserved but not added to current test counts.

## Release decision

C3T-001 is **partial**: normal restart availability and an independently retained DB rollback protection model are implemented and tested. Hardware non-exportability, physical erasure, privileged host compromise, simultaneous rollback/clone of all security domains, certified hardware recovery and actual hardware tests remain open. No claims of a production-safe mainnet or arbitrary 90% Byzantine tolerance. The trust-graph, formal consensus, resource exhaustion, data availability, autonomous networking, PQ, privacy and economic security issues are still in `ROADMAP.md`.
