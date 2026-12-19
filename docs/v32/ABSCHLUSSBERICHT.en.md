# Final report: TODO.md and overall assignment (working state 2026-12-17)

*English version of [ABSCHLUSSBERICHT.md](ABSCHLUSSBERICHT.md). If the two differ, the German file is the reference.*

Current working state: **[TODO.md](../../TODO.md)** (authoritative). This report is a snapshot.

## 1. Frame

| Item | Value |
|---|---|
| Repository | `pondsec/omunta` |
| Starting point | `dev` = `c8bac69` (content identical with `main` after PR #7); contains Q7 (v0.28), Heal (checkpoint recovery), vault v0.31 and the burn-free vault settlement (`8893af4`) together |
| Work branch | `dev-todo` (local), commits `919574b`, `37071bd`, `d706b08`, `64ef94d`, `32e839b` and a final documentation commit |
| Push, merge, tag | none (per the assignment); backup as a Git bundle in the project files |
| Boundary | Q7-001, Q7-002, Q7-003 and POCC-001 are handled by the thread "Build v0.32 Adaptive Q7 and PoCC" on `dev-adaptive-q7`; listed here only as IN_ARBEIT and not touched |

## 2. Result

1. **Binding overview:** [TODO.md](../../TODO.md) with 76 entries (stable IDs, sub-items, required fields, change
   log, resumption). Checker [tools/todo/todo_check.py](../../tools/todo/todo_check.py) (standard library only) with
   content, generation and change checks; make targets, an optional pre-commit check on the index, the CI workflow
   `todo` (job `todo-check`), rules in CLAUDE.md, AGENTS.md, CONTRIBUTING.md, links in README, ROADMAP,
   RELEASE_CHECKLIST and the PR template. 30 positive and negative tests.
   **Enforcement currently only local.** In CI only after a push, mandatory only with branch protection (TODO-001e, external).
2. **Size limits (SCALE-001):** confirmed with real ML-DSA-65 messages: 5/2/1/1/0/0 allowed delivery tasks at
   28/56/84/140/196/308 seats. New: from ≈ 316 seats no complete certificate fits into a 2 MiB frame. Heal planner
   exact and efficient (proof, reference comparison; 7 × 44 in 2 ms instead of 45^7 steps). Format draft for bounded
   receipts. [SKALIERUNG.en.md](SKALIERUNG.en.md)
3. **Compensation (PAY-001):** roles and grounds for claims described. The qualification is only reachable within
   180 days up to 2,073 (4 tasks per round) or 4,147 (8) active members. New: with a full pool the wait of newcomers
   is unbounded. A rotation prototype shows a bounded wait with atom-exact splitting in the model. The limit at large
   participant numbers is the volume of work, not the scheduling. [VERGUETUNG.en.md](VERGUETUNG.en.md)
4. **New P0 finding (HEAL-001d):** every issued coin is in the snapshot with its own certificate. After at most 532
   (28 seats) or 49 (308 seats) coin decisions the snapshot reaches 64 MiB, after which the proposer refuses
   checkpoints. Heal is also fixed to 7 × 4. [HEAL_UND_TRESOR_BESTAND.en.md](HEAL_UND_TRESOR_BESTAND.en.md)
5. **Money (ECON-001):** default values shown by test. Conservation across the first halving boundary and across a
   restart via replay tested: no burn, unearned shares stay unissued.
6. **Rotation (ROT-001a):** 307 weeks of admission history at 308 seats confirmed; alternatives with a K1 bound.
   [ROTATION_HORIZONT.en.md](ROTATION_HORIZONT.en.md)
7. **Release (RELEASE-001):** verifiable criteria per stage, question catalogues for an external security review and
   legal advice, a status draft for Omunta.org (not published), eCash interfaces. [FREIGABE.en.md](FREIGABE.en.md)

## 3. Status counts (generated from TODO.md)

| | OFFEN | IN_ARBEIT | IN_PRUEFUNG | EXTERN | ERLEDIGT | VERSCHOBEN | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| P0 | 9 | 13 | 8 | 0 | 11 | 0 | 41 |
| all | 26 | 17 | 11 | 8 | 13 | 1 | 76 |

Completed P0 items: TODO-001a, TODO-001d, BASE-001a, BASE-001c, BASE-001d, SCALE-001a, SCALE-001b, SCALE-001c,
PAY-001c, ECON-001a, HEAL-001a. No umbrella item (BASE-001, SCALE-001, PAY-001, HEAL-001, ECON-001, ROT-001) is
fully done.

## 4. Tests

On code state `32e839b`: **1,775 passed, 0 failed, 1 skipped** (chiapos), e2e **30/30**, source manifest, heal
checksums, `git diff --check` and TODO check OK. Not run: TLA+, Docker interop and images, GitHub Actions. Baseline
before: 1,237 passed, 431 failures, all caused by the environment (OpenSSL < 3.5, numpy missing). Details:
[research/v32/TEST_REPORT_V32.en.md](../../research/v32/TEST_REPORT_V32.en.md).

**Largest network size actually measured in this assignment:** 4 guardian processes plus full nodes (e2e) and SimNet
runs with 28 guardians in the test suite. The historical 28-daemon process run (v0.28) was not repeated. Larger
numbers in this report are models or size measurements of single messages, not network runs.

## 5. Remaining technical limits (selection)

- No geometry above 64 seats. Delivery receipts, certificates and snapshots are too large for large geometries (SCALE-001f/h, HEAL-001d).
- Compensation: qualification unreachable for large pools, newcomers can starve when the pool is full (PAY-001g).
- Heal only 7 × 4, snapshot ≤ 64 MiB, an old backup not recognizable locally, a second instance cannot be excluded.
- No Sybil resistance. Keys, regions and cohorts do not count people (SYBIL-001).
- No forward-secure signatures (ROT-001d).

## 6. External tasks

TODO-001e branch protection · BASE-001e GitLab CI and arm64 · PERF-001b hardware measurements · PERF-001c private run
with 2/4 participants · PERF-001d 7- and 30-day runs · RELEASE-001d security review · RELEASE-001e legal and data
protection · RELEASE-001f licence (since decided: Apache-2.0).

## 7. Release status

Local lab: released for research. Private test network, public test network, mainnet: **not released** (criteria in
[FREIGABE.en.md](FREIGABE.en.md)).

## 8. Reproduction

```sh
python3 -m venv /tmp/ov && /tmp/ov/bin/pip install -e '.[test,research]' pytest-xdist
make todo-check && make todo-test
PYTHONPATH=src python tools/v32/scale_limits.py
PYTHONPATH=src python tools/v32/pay_qualification.py
PYTHONPATH=src python tools/v32/pay_rotation_scale.py
python tools/v32/rot_horizon.py
LD_LIBRARY_PATH=/tmp/openssl35/lib /tmp/ov/bin/python -m pytest -q -n 4 tests   # OpenSSL 3.5, see TODO.md, resumption
python tools/v19/e2e_acceptance.py --report e2e-acceptance.md
```

## 9. Addendum 2026-12-18: results on `dev`

Only results that are backed in [TODO.md](../../TODO.md) by a test, report or data. The status per entry is shown in
the generated [acceptance matrix](ABNAHMEMATRIX.md) (German, generated). The recovery report contains process data for Q7 and Adaptive Q7.
[Q7-003b](aq7/TEST_REPORT.en.md#q7-003b--restart-and-partition-with-28-guardians)

1. **Money (ECON-001, IN_PRUEFUNG):** conservation now also holds across guardian changes, confiscation, recycling and
   checkpoint recovery (ECON-001b). All 31 halving boundaries and the end of emission are checked exactly. After 30
   years 99.42 % of the cap is scheduled. The 46 % reserve stays atom-exact over all eras. The 30-year cost model
   separates three kinds of costs and reports the enforceable loss as unknown (ECON-001c).
   [ECONOMIC_SECURITY.en.md](aq7/ECONOMIC_SECURITY.en.md)
2. **Rotation (ROT-001a–c, ERLEDIGT):** AQ7 blocking limits in the diversity horizon, paired rule comparison with the
   same application sequence and seeds, mandate kinds and special cases in the registry lab.
   [ROTATION_HORIZONT.en.md](ROTATION_HORIZONT.en.md). ROT-001 itself stays open (ROT-001d).
3. **PoCC (POCC-001, IN_ARBEIT):** the register binds plot IDs to the registered ticket key. The 1.75 MiB probe was
   measured over TCP with an emulated shared uplink. Concurrently never more than the uplink limit pass; one after
   another all pass. At the limit honest provers fail, and the v0.31 probe shows only 2.94 instead of 5 Mbit/s.
   [POCC.en.md](aq7/POCC.en.md)
4. **Vault (VAULT-001b/c, IN_PRUEFUNG):** lab service with seven holder processes for upload, list, retrieval,
   integrity, error display and resumption, without secrets in logs ([TRESOR_DIENST.en.md](TRESOR_DIENST.en.md)).
   The variant comparison shows: from 20/50 correlated region and operator failures dominate, and every repair
   downloads the whole file ([TRESOR_VARIANTEN.en.md](TRESOR_VARIANTEN.en.md)). Integration into `omuntad` is open
   as VAULT-001f.

Limits unchanged: all new measurements run on one machine (loopback). They do not replace WAN, hardware or long-running
tests (PERF-001b–d).

## 10. Checkpoint after recovery and scaling work

The work started at commit `553b540`. This checkpoint records evidence
through `6b0a41d`. Q7-003b is complete for 28 guardians. The six restart
trials and two partition trials on a 29-process network resumed
finalization with consistent certified histories. Finalization resumed
within 19.3 to 293.9 s in the six restart trials.
[Process data](../../research/v32/scaling/q7-recovery-repeats.json)

The pinned interim regression on `1e00f7c` passed 2,027 tests with one
tmpfs skip and passed all 30 v19 end-to-end checks. On `6b0a41d`,
all 14 focused payment and fragment tests and all 30 v19 end-to-end
checks passed. [Interim regression](../../research/v32/DEV_REGRESSION.en.md)

Importing the same 32.4 MB snapshot with 1,024 payments reduced median
peak RSS from 108,356 to 90,824 KiB. Median import time rose from
9.132 to 10.062 s. Every resulting ledger file was 17,051,648 bytes.
[Individual measurements](../../research/v32/heal_snapshot_import_memory.json)

The 56-seat probe on the cloud host missed its three-step startup
criterion. Network retrieval of larger snapshots, the full Heal matrix
and the final regression remain open. The evidence supports further
private 28-seat lab runs. A public testnet release still needs independent
review, field measurements and soak runs.
[Scaling](SKALIERUNG.en.md) · [Release criteria](FREIGABE.en.md)
