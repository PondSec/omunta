# Final report · Omunta v0.28 Q7 (blocking resistance, safe guardian change)

*English version of [ABSCHLUSSBERICHT.md](ABSCHLUSSBERICHT.md). If the two differ, the German file is the reference.*

State: 2026-12-17. Assessment terms: **passed**, **partial**, **failed**, **unchecked**.

## 1. Frame

| Item | Value |
|---|---|
| Repository | `pondsec/omunta` |
| Worktree | `/home/user/omunta-dev-q7` (kept) |
| Branch | `dev-q7` (pushed to GitHub after later approval; no merge, no PR) |
| Base | `1faf85a90d9336bdfe362164e1dc391f9a71d36f` = `origin/dev` (v0.26) |
| HEAD | see the commit list in section 10 (the last commit contains this report) |
| dev, dev-quorum, main | unchanged, not checked out, not written |

**Deviation from the assignment:** a local branch `dev` did not exist in this container (fresh clone). The base is
therefore the current remote state `origin/dev` = `1faf85a`. The recovery thread names `cc9536c` as the base of
dev-quorum; that is an ancestor of `1faf85a` (28 commits older).

**Push:** the original assignment prohibited pushes. After the later instruction to push directly to GitHub in all
threads, `dev-q7` is now also on GitHub. Merges and changes to dev, dev-quorum and main stayed excluded.

Environment: Python 3.13 venv `/tmp/q7venv`, pyca `cryptography` 50; for the ML-DSA legacy package OpenSSL 3.5.4
(SHA-256 checked) was built into `/tmp/openssl35` and linked via `LD_LIBRARY_PATH`. Without OpenSSL 3.5, 300 legacy
tests already fail on the base (environment, not code).

## 2. Result in brief

Q7 is implemented as a separate, version-bound test-network profile `v28-q7`. The rule
`sum(s) >= 19 and sum(max(0, x - 1) for x in sorted(s)[:5]) >= 8` is bound to the genesis (profile in the
fingerprint), geometry digest, configuration digest, signed messages and snapshots. All other profiles keep their
bytes and hashes. There is one implementation (`omunta.core.quorum`), no fallback rule, no lowering after a timeout.
The required numbers were reproduced exactly with the real implementation and an independent reference checker. A
guardian change with an open payment works under Q7 with 2+2+2, 2+2+2+1, 4+4 and 4+4+1 failures; with 3+3+2 and
2+2+2+2 the network waits safely with a concrete reason. A real multi-process run with 28 guardian daemons confirms
progress at 2+2+2 and 2+2+2+1 and a safe halt at score 7.

## 3. Implementation

| Area | File(s) | Content |
|---|---|---|
| Rule | `core/quorum.py` | `Geometry.rule` (`dual`/`q7`), `q7_accept`, `q7_score`, exact figures, `accepts_counts`, `unsupported()`, digest `OMUNTA/v0.28/geometry` only for Q7 |
| Profile | `core/params.py` | `v28-q7` (v26 parameters, only the rule is new), `Params.quorum_rule` |
| Genesis | `core/genesis.py` | geometry with rule; Q7 only with exactly 7 × 4 |
| Configuration | `core/certs.py` | `ConfigView.wire()` + `"quorum": "q7"`; rule-neutral error messages |
| Snapshot | `snapshot.py` | configuration rows with rule; all configurations must have the genesis geometry and rule |
| Admission | `core/registry.py` | tag limit stays at the dual value (5) |
| Audit/economics | `audit/*.py`, `econ/*.py`, `ocgp/security.py`, `ocgp/state.py` | profile admitted, rule-dependent figures, "not supported" instead of wrong regional values |
| Diagnosis | `ocgp/transition.py`, `node/operator_ui.py`, `explorer/static/app.js` | reason for waiting (no-plan, await-freeze, await-seal, await-ready, handover-refused), capacity diagnosis, display of the Q7 rule |
| Tests | `tests/v28/` | 59 tests |
| Labs | `tools/v28/` | network matrix, 28-process test, recovery probe, B+ check |
| Docs | `docs/v028/Q7.md`, `RECOVERY-INTEGRATION.md`, `TESTNETZ.md`, `docs/v19/PROTOCOL.md` §6, `CHANGELOG.md` | |

Unchanged: 54/46, emission, admission, cohort cap (pinned to 1 in the genesis), election policy, timeouts,
freeze/seal/READY/handover flow, signature checking.

## 4. Mathematical evidence (details in [Q7.en.md](Q7.en.md))

The independent reference checker `tests/v28/q7_reference.py` evaluates over all 21 groups of five instead of via
sorting and shares no code with `core/quorum.py`.

| Statement | Result | Status |
|---|---|---|
| 330 sorted profiles, 78,125 vectors, weight sum 2^28 | exact | passed |
| Comparison with `Q7-Pruefvektoren.json` (all 330 profiles) | identical | passed |
| Blocking at 6/7/8/9 missing seats: Q7 0 / 0 / 1,722,000 / 5,974,640 | exact | passed |
| Old rule 7,560 / 136,080 / 1,026,900 / 4,281,200 | exact | passed |
| Every combination of 7 missing seats is tolerable (Q7) | proof + full enumeration | passed |
| 3+3+1+1: old rule yes, Q7 no | checked | passed |
| Intersection of two Q7 quorums ≥ 10 seats and ≥ 2 in ≥ 3 regions | proof + 840 × 840 minimal pairs | passed |
| Q7 figures: min. conflict 10, min. blocking 8, max. non-quorum 20, min. quorum 19 | exact | passed |
| Intersection coverage lab 4.2 (10: 4,278,246, 11: 16,248,708; no new group up to 11) | recomputed | passed |
| Limit eight (counterexample) | checked | passed |

Limits: no complete BFT proof for Q7 (TLA+ model v0.19 not recomputed), seat counts are not operator counts, static
availability is no proof of progress.

## 5. Tests and results

### 5.1 Regression

| Run | Result | Run time |
|---|---|---|
| Base `1faf85a` (export, OpenSSL 3.5) | 1294 passed, 0 failed, 0 skipped | 562 s |
| dev-q7 (state `75277a3`, export) | 1353 passed (1294 existing + 59 new), 0 failed, 0 skipped | 1579 s (of which 943 s for the two network tests in `tests/v28/test_q7_network.py`) |

Command:
```
PYTHONPATH=src LD_LIBRARY_PATH=/tmp/openssl35/lib python -m pytest -q -p no:cacheprovider tests
```

### 5.2 Q7 tests (`tests/v28`, 59 tests)

| File | Tests | Content |
|---|---|---|
| `test_q7_math.py` | 25 | all numbers from section 4 |
| `test_q7_profile.py` | 18 | binding to genesis/digest/configuration, unknown profiles and rules rejected, default bytes unchanged, Q7 signature sets rejected under dual and vice versa, duplicates/foreign/ineligible seats/wrong keys |
| `test_q7_handover_signed.py` | 11 | signed guardian change with an open two-input payment on persistent SQLite ledgers; cases 2+2+2, 2+2+2+1, 4+4, 4+4+1 (successful), 3+3+2, 2+2+2+2 (waiting), READY only from the new configuration, returner, second change, conflicting old commit beyond the fault limit → SafetyHalt |
| `test_q7_recovery_rules.py` | 3 | recovery-relevant rules: state attestation, older records, offline checkpoint checker |
| `test_q7_network.py` | 2 | simulator from genesis: v28-q7 seed 17 "2+2+2" (progress), seed 25 "3+3+2" (safe waiting) |

### 5.3 Network simulations from genesis (SimNet, 28 guardians, open payment)

Per run: failures from round 1, a payment with two inputs open across the change, replacement election,
freeze/seal/READY/handover. Result files `research/v28/netlab/*.json`.

| Profile | Seed | Scenario | Failure | Change | Payment | Unique | Remark |
|---|---:|---|---:|---|---|---|---|
| v28-q7 | 29 | clean | 0 | yes (16.0 s virt.) | paid | yes | |
| v28-q7 | 17 | 2+2+2 | 6 | yes (64.5 s) | paid | yes | |
| v28-q7 | 31 | 2+2+2 | 6 | yes (64.5 s) | paid | yes | second seed |
| v28-q7 | 21 | 2+2+2+1 | 7 | yes (64.5 s) | paid | yes | |
| v28-q7 | 22 | 4+4 | 8 | yes (49.25 s) | paid | yes | |
| v28-q7 | 24 | 4+4+1 | 9 | yes (67.5 s) | paid | yes | |
| v28-q7 | 25 | 3+3+2 | 8 | no | open | yes | waiting: score 7 < 8, `quorum-capacity-missing` |
| v28-q7 | 26 | 2+2+2+2 | 8 | no | open | yes | waiting: score 7 < 8 |
| v28-q7 | 23 | partition 14/14 + late messages (12,298) | 6 | yes after healing | paid | yes | no progress on either side during the partition |
| v28-q7 | 27 | successor fails before freeze | 7 | yes (107 s) | paid | yes | |
| v28-q7 | 28 | successor fails after freeze | 7 | yes (107 s) | paid | yes | waited `await-ready`, then return |
| v26-decentralized | 17 | 2+2+2 | 6 | no | open | yes | control: old rule waits (region at 4, needs 5) |
| v26-decentralized | 22 | 4+4 | 8 | yes (49.5 s) | paid | yes | control |

In all runs: balance preserved, no two finalizations, audit passed (where there was a change), the returner does not
get a seat back. Status: **passed**.

### 5.4 Multi-process test (`tools/v28/process_q7.py`, real processes)

29 processes (28 `omuntad` + full node), own keys, SQLite and loopback addresses, TLS P2P, 15 s round.

| Phase | v28-q7 progress (steps) | old rule (control) |
|---|---|---|
| all active | 5 | 5 |
| 2+2+2 down | 5 | 0 (region with 2 < local 3) |
| 2+2+2+1 down | 4 | 0 |
| 2+2+2+1+1 down (score 7) | 0, all nodes on the same head | 0, same head |
| r4-g0 back | 4–5, progress resumed | 0 (2+2+2+1 is not enough under the old rule) |

All live nodes agree in all 26 certified steps. This test shows **actual consensus progress**, but no guardian change
(that runs in the simulator, 5.3) and no WAN.

### 5.5 Static availability vs. actual progress

| Evidence | Kind |
|---|---|
| Blocking numbers, "7 missing tolerable", `capacity_diagnosis` | static |
| `test_q7_handover_signed.py` | signed messages, ledger transitions, no network |
| Network simulations 5.3, multi-process test 5.4 | actual progress |

### 5.6 B+

B+ does not exist in the base (no implementation in `1faf85a`). Only the supplied band data were checked separately
(`tools/v28/bplus_check.cpp`, `research/v28/bplus/bplus-check.txt`): k = 8 blocks at most 43 of 44; k = 9 blocks all
of the first 44 in 81,823 cases, but in none all 197; k = 10 blocks all. This confirms 27 for the old and 30 for the
197 plan at band level. The phase/section argument was not checked independently. Status: **partial** (data check),
implementation **unchecked** (not present).

## 6. Recovery integration

No parallel recovery was built in dev-q7. Plan and API in [RECOVERY-INTEGRATION.en.md](RECOVERY-INTEGRATION.en.md).
Probe against the recovery patch (`tools/v28/recovery_probe.py`, result `research/v28/recovery-probe.json`): the patch
applies cleanly to dev-q7; `Vault.check` is rule-neutral (ok). Three gaps for dev-quorum: `snapshot.expand_configs`
rejects Q7 configuration rows, `heal.geometry.plan` and `heal.rejoin.ReturnQueue.poll` use `geo.local` ("not
supported" under Q7). These places must be switched to `Geometry.satisfied`/`accepts_counts` when merging.

Integration order (proposal): finish dev-quorum, then bring dev-q7 to the new state (merge by humans), close the three
gaps, run `tests/v28` and the recovery tests together, repeat the network matrix.

## 7. Assessment per area

| Area | Status |
|---|---|
| Q7 rule, one implementation | passed |
| Profile binding (genesis, digest, configuration, messages, snapshot) | passed |
| Default profiles unchanged (bytes/hashes) | passed |
| Mathematics (independent) | passed |
| Signed positive/negative tests of both profiles | passed |
| Guardian change 2+2+2, 2+2+2+1, 4+4, 4+4+1 | passed |
| Safe waiting 3+3+2, 2+2+2+2 with reason | passed |
| Partition 14/14, late messages | passed (simulator) |
| Successor failure before/after freeze | passed (simulator) |
| Open two-input payment across the change | passed |
| Multi-process test | passed for consensus progress; guardian change in multi-process operation unchecked |
| Recovery integration | partial (plan, probe; three gaps open) |
| B+ | partial / unchecked (not in base) |
| Full regression | passed (1353/1353) |
| WAN, mainnet, Sybil resistance, self-healing | unchecked, no statement |

## 8. Open problems and risks

1. **Conflicting old commit beyond the fault limit:** a commit certificate of the old configuration for a conflicting
   value is adopted by `_apply_coin` as long as the coin is unspent (behaviour of base v0.26). A later commit of the
   new configuration triggers `SafetyHalt`; two finalizations do not arise. Requires more Byzantine seats than the
   fault limit. Not changed, because it is existing behaviour; should be assessed separately.
2. **Cohort parameters in tests:** the tests use `cohort_rounds=1` and qualification minima of 0, because otherwise
   genesis cohort 0 blocks the replacement election in the short test run. The profile itself keeps the v26 values.
3. **Cohort cap:** `recommended_cap(min_blocking)` would give 2 instead of 1 under Q7; not applied, the cap stays
   pinned to 1 in the genesis.
4. **No overall BFT proof for Q7**; only intersection guarantees (section 4).
5. **Recovery gaps** (section 6) until integration.
6. **No WAN test**, no multi-process guardian change.
7. The state of dev-quorum after the patch could not be seen.

## 9. Start guide and reproducible commands

See [TESTNETZ.en.md](TESTNETZ.en.md). Short form:

```
PYTHONPATH=src python -m pytest -q -p no:cacheprovider tests/v28
PYTHONPATH=src python tools/v28/netlab.py --jobs 3 --out /tmp/netlab v28-q7:17:222 v28-q7:25:332
PYTHONPATH=src python tools/v28/process_q7.py --profile v28-q7 --out /tmp/process-q7.json
```

Generated keys, databases and lab trees are in `/tmp` and not in the repository.

## 10. Commit list (dev-q7, oldest first)

| Commit | Description |
|---|---|
| `dc17118` | v0.28 quorum: Q7 rule as a selectable geometry rule (7 x 4 seats only) |
| `7a768ce` | v0.28 profile v28-q7: bind the Q7 rule to genesis, config digest and snapshots |
| `6ffa139` | v0.28 diagnostics: rule-aware analysis and concrete transition wait reasons |
| `fd9054e` | v0.28 explorer: show the Q7 rule instead of dual-floor thresholds |
| `6e57903` | v0.28 snapshot: place the genesis-geometry check after the trust set |
| `b55652d` | v0.28 quorum: Geometry.accepts_counts for analysis over count vectors |
| `3f5f880` | tests/v28: exact Q7 geometry checks against an independent 21-group reference |
| `af7acf1` | tests/v28: profile binding of v28-q7 and signature-level negatives |
| `40d7f5e` | tests/v28: signed guardian change with an open payment on persistent ledgers |
| `9206b15` | v0.28 network and process labs for Q7, recovery integration probe |
| `de8db52` | docs/v028: Q7 proof with limits, recovery integration plan |
| `d556b62` | docs: v28-q7 testnet guide, protocol section 6 and changelog; B+ research check |
| `fc39e6d` | research/v28: netlab matrix results (13 runs) and recovery integration probe |
| `75277a3` | research/v28: 28-guardian multi-process runs (v28-q7 and dual control) |
| (last) | docs/v028: final report, SHA256SUMS regenerated |

## 11. Changed files

| File | + | − |
|---|---:|---:|
| `CHANGELOG.md` | 7 | 0 |
| `docs/v028/Q7.md` | 144 | 0 |
| `docs/v028/RECOVERY-INTEGRATION.md` | 106 | 0 |
| `docs/v028/TESTNETZ.md` | 86 | 0 |
| `docs/v19/PROTOCOL.md` | 12 | 0 |
| `research/v28/bplus/bplus-check.txt` | 4 | 0 |
| `research/v28/bplus/expanded.txt` | 197 | 0 |
| `research/v28/bplus/maps.txt` | 44 | 0 |
| `research/v28/netlab/summary.jsonl` | 13 | 0 |
| `research/v28/netlab/v26-decentralized-17-222.json` | 66 | 0 |
| `research/v28/netlab/v26-decentralized-22-44.json` | 49 | 0 |
| `research/v28/netlab/v28-q7-17-222.json` | 49 | 0 |
| `research/v28/netlab/v28-q7-21-2221.json` | 49 | 0 |
| `research/v28/netlab/v28-q7-22-44.json` | 49 | 0 |
| `research/v28/netlab/v28-q7-23-split.json` | 92 | 0 |
| `research/v28/netlab/v28-q7-24-441.json` | 49 | 0 |
| `research/v28/netlab/v28-q7-25-332.json` | 67 | 0 |
| `research/v28/netlab/v28-q7-26-2222.json` | 67 | 0 |
| `research/v28/netlab/v28-q7-27-succ-before.json` | 69 | 0 |
| `research/v28/netlab/v28-q7-28-succ-after.json` | 77 | 0 |
| `research/v28/netlab/v28-q7-29-clean.json` | 48 | 0 |
| `research/v28/netlab/v28-q7-31-222.json` | 49 | 0 |
| `research/v28/process-q7.json` | 95 | 0 |
| `research/v28/process-v26-control.json` | 95 | 0 |
| `research/v28/recovery-probe.json` | 30 | 0 |
| `src/omunta/audit/accounting.py` | 1 | 1 |
| `src/omunta/audit/cooperative.py` | 2 | 2 |
| `src/omunta/audit/reserve.py` | 1 | 1 |
| `src/omunta/core/certs.py` | 10 | 5 |
| `src/omunta/core/genesis.py` | 5 | 2 |
| `src/omunta/core/params.py` | 15 | 5 |
| `src/omunta/core/quorum.py` | 163 | 7 |
| `src/omunta/core/registry.py` | 7 | 3 |
| `src/omunta/econ/concentration.py` | 6 | 6 |
| `src/omunta/econ/decentralization.py` | 3 | 1 |
| `src/omunta/explorer/static/app.js` | 4 | 2 |
| `src/omunta/node/operator_ui.py` | 17 | 1 |
| `src/omunta/ocgp/security.py` | 3 | 3 |
| `src/omunta/ocgp/state.py` | 2 | 2 |
| `src/omunta/ocgp/transition.py` | 110 | 0 |
| `src/omunta/snapshot.py` | 14 | 3 |
| `tests/v28/conftest.py` | 7 | 0 |
| `tests/v28/fixtures/Q7-Pruefvektoren.json` | 7922 | 0 |
| `tests/v28/q7_lab.py` | 115 | 0 |
| `tests/v28/q7_netlab.py` | 273 | 0 |
| `tests/v28/q7_reference.py` | 51 | 0 |
| `tests/v28/test_q7_handover_signed.py` | 264 | 0 |
| `tests/v28/test_q7_math.py` | 240 | 0 |
| `tests/v28/test_q7_network.py` | 23 | 0 |
| `tests/v28/test_q7_profile.py` | 252 | 0 |
| `tests/v28/test_q7_recovery_rules.py` | 139 | 0 |
| `tools/v28/bplus_check.cpp` | 71 | 0 |
| `tools/v28/netlab.py` | 66 | 0 |
| `tools/v28/process_q7.py` | 214 | 0 |
| `tools/v28/recovery_probe.py` | 101 | 0 |
| `docs/v028/ABSCHLUSSBERICHT.md` | new | |
| `SHA256SUMS` | regenerated | |
