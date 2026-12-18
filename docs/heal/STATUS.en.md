# Omunta Heal · Status, measurements and test logs (branch dev-quorum)

*English version of [STATUS.md](STATUS.md). If the two differ, the German file is the reference.*

State 17 December 2026 · Omunta 0.24.0 · protocol name `OMUNTA/v0.19` unchanged · private test network, disposable test
data only · nothing pushed, no mainnet, no outside machines contacted

Integration and assumptions: [INTEGRATION.en.md](INTEGRATION.en.md). Operation: [BETRIEB.en.md](BETRIEB.en.md). Raw
data: `research/heal/`.

## 1 · Overview

| Area | Implemented | Shown locally | Only simulated / lab | Open |
|---|---|---|---|---|
| Profile `[heal]`, off by default | yes | yes (hello without profile unchanged, unit test) | – | – |
| Versioned capability negotiation `info.caps` (`heal/2`) | yes | yes (unit test, 29 processes) | – | – |
| `MAX_WIRE` and canonical codec unchanged | yes | yes (all tests) | – | – |
| Separate signature roles, typed domain-separated messages, permanent rules | yes (`sign_checkpoint`, `sign_storage_receipt`, `sign_links`) | yes (unit tests incl. restart) | – | – |
| Canonical manifests (same pin with a different signature choice and coin order) | yes | yes (unit test, process run) | – | – |
| Replicated bundles (manifest, certificate, pin, configuration, receipts) | yes | yes (full node holds all bundles, index rebuilt) | – | configuration chain across bundles |
| Freshness only from a fresh authenticated quorum | yes | yes (unit test, cases 2 and 4) | – | – |
| Fixed geometry 7×4 (19 votes, 5 regions of 3, 5 of 7, `c ≥ 2+b`) | yes | yes | – | other geometries |
| Holding back incomplete checkpoints, safe retention | yes | yes (unit tests, process run) | – | – |
| Time-bound receipts, read probes | yes (TTL 1 h, remote piece probe) | yes (case 7: `probe_ok`/`probe_fail`) | – | – |
| Network and file work outside the ledger lock and event loop | yes (`to_thread`, snapshot copy only in the tick) | yes (payments during recovery) | – | – |
| Bounded queues, timeouts, backpressure, own repair budget | yes (priority 2, 1 MiB/64 per connection, token bucket) | yes (unit test, process run) | – | – |
| Authenticated P2P transfer in pieces, multiple sources, failover, parallel per region | yes | yes (unit test failover, cases 2 and 4) | Dijkstra comparison only in the lab | routing in the daemon |
| MSR partial-block repair over the network | yes (audit: region → MSR → five) | yes (case 7, unit test) | – | – |
| Safe start path: init marker, locked signer, gate, fence, floor, quarantine | yes | yes (unit tests, cases 1–4) | – | a journal from an old backup cannot be recognized locally |
| Isolated staging recovery, restart, comparison, idempotent swap | yes | yes (cases 2 and 4, incl. a crash during fetching) | – | – |
| Replacement follows the profile | yes (`replacement_path`) | yes (unit test; `replace_lab` under `accelerated-test`) | lab driver | real multi-process replacement under `v24-open`/`v24-objective` |
| Sybil bounds | tests and table | yes (`tests/field/test_sybil_bounds.py`) | – | no Sybil resistance claimed |
| Comparison full replication / 5+2 / MSR | `tools/heal/compare.py` | repair bytes measured in case 7 | table analytic | – |
| Seven real sites | ready to start (`sites.py install --heal`) | – | – | operation on distributed machines |

## 2 · Acceptance commands (§4)

All on the final state `82ce450` (code), Python 3.13, 4 CPUs. ML-DSA needs OpenSSL ≥ 3.5; the container's system
OpenSSL is 3.0.13, so everything ran with `LD_LIBRARY_PATH` pointing to OpenSSL 3.5.9 (conda-forge). Logs under
`research/heal/acceptance/`.

| Command | Result | Log |
|---|---|---|
| `pytest -q tests/field tests/heal` | 297 passed | `pytest-field-heal.log` |
| `pytest -n 3 -q -rs tests --ignore=tests/field --ignore=tests/heal` | 1038 passed, 0 skipped | `pytest-main.log` |
| `pytest -n 3 -q tests` (everything together) | 1335 passed | – |
| `python tools/field/live.py` | On the final state 3 of 4 runs PASS. Run 1 aborted right after the nodes returned at the immediate check `conserved` (one node was still catching up); the three repetitions passed. The Heal profile is off in this tool. Before, on `4b1797c`: PASS | `live-run1-fail.log`, `live-run2..4.log` |
| `PYTHONPATH=src:tests/v19 python tools/heal/return_lab.py` | rc 0, `all_eight_signed: true` | `return_lab.log` |
| `PYTHONPATH=src:tests/v19 python tools/heal/replace_lab.py` | rc 0, 8 new keys, replay ok | `replace_lab.log` |

Before all changes (patch state `b2a6618`): 266 and 1038 passed, live/return/replace passed. `live.py` was not changed;
whether its immediate check occasionally failed already before the patch has not been examined. A regression that only
`replace_lab` showed (configuration digest above `MAX_WIRE`) is fixed and has its own test.

## 3 · Real multi-process tests

Tool: `tools/heal/process_probe.py`. Every run starts 29 real daemon processes (7 regions × 4 guardians + 1 full node)
on 127.0.0.1 with TLS 1.3 and ML-DSA-65, profile `accelerated-test` from `omunta devnet init`. These are local
processes on one machine, not distributed hosts and not a simulation. "WAN bytes" are the P2P bytes counted by the
nodes (all connections run over loopback). Two payment streams (a→b, b→a) run without pause via the wallet CLI against
the full node; latency is submission to `finalized`.

Cases:

1. Two regions (8 guardians) stopped, data intact, restart. The gate must open with a fresh quorum.
2. Two regions lose ledger and fragments, journal and fence stay. Recovery from five other regions via P2P, staging,
   restart, catching up, full redundancy.
3. Journal lost or empty: the seat stays locked, no certificates with the old seat.
4. As 2, but with slow sources and a crash in the middle of fetching; additionally a deleted index at one holder.
5. Nine other guardians stopped: a payment needs the votes of all eight returned ones.
6. Negative control: three regions lose two guardians each, the network must block and catch up afterwards.
7. A whole region loses its fragment of the newest checkpoint (nodes keep running), plus one guardian of a second
   region. The audit must repair; method and bytes are measured.

Procedure: first one region pair with all cases, then all 21 pairs. Cases 3, 4 and 6 do not depend on the pair and
only run for the first pair.

The repeat probe counts case 4 as an interrupted recovery only after the affected process selects a checkpoint. In case 6 the pair run fails if another step finalizes while quorum is unavailable.

### 3.1 Run A: all 21 pairs (`research/heal/process/all-pairs/`)

Commit `eaef3a40545a576b9b945f1172a3e076ac4ad467` · version 0.24.0 · profile accelerated-test (devnet init)\
Topology: 7 regions x 4 guardians + 1 full node, local processes on 127.0.0.1, TLS 1.3 + ML-DSA-65\
Kind: local-processes (not distributed hosts, not simulation)\
Hardware: 4 CPUs, x86_64, Linux-6.18.44-fc-v2771-x86_64-with-glibc2.39, Python 3.13.18\
Result: **20 of 21 pairs PASS**

| Pair | Result | C1 restart→gate open s | C2 fetch s (max) | C2 staging s (max) | C2 restart→gate s | C2 →full redundancy s | C2 →ledger agreement s | C2 fetched MB per node | C5 signatures | C7 repairs | WAN total GB |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0-1 | PASS | 11.49 | 6.99 | 17.24 | 29.69 | 36.57 | 44.00 | 7.50 | 19 | msr-halves ×1, region-copy ×4 | 38.19 |
| 0-2 | PASS | 9.77 | 2.92 | 24.84 | 31.31 | 33.50 | 45.11 | 6.21 | 19 | msr-halves ×2, region-copy ×3 | 24.56 |
| 0-3 | PASS | 10.21 | 2.31 | 12.64 | 19.42 | 21.45 | 34.64 | 1.96 | 19 | msr-halves ×4, region-copy ×1 | 17.24 |
| 0-4 | PASS | 8.59 | 5.29 | 14.06 | 25.86 | 30.04 | 75.30 | 5.40 | 19 | msr-halves ×1, region-copy ×4 (not-repaired) | 37.79 |
| 0-5 | FAIL {'common_step': 37, 'values': 1, 'supply_views': 2, 'conserved': True, 'nodes':  | 9.62 | 3.58 | 18.85 | 26.18 | 29.34 | 41.80 | 5.65 | 19 | msr-halves ×4, region-copy ×1 | – |
| 0-6 | PASS | 11.02 | 7.34 | 17.88 | 28.87 | 43.71 | 52.18 | 6.21 | 19 | msr-halves ×2, region-copy ×3 | 29.43 |
| 1-2 | PASS | 13.93 | 7.66 | 14.99 | 28.24 | 33.33 | 41.19 | 4.35 | 19 | msr-halves ×1, region-copy ×4 | 22.56 |
| 1-3 | PASS | 8.97 | 2.10 | 12.74 | 23.65 | 27.70 | 35.09 | 2.94 | 19 | msr-halves ×2, region-copy ×3 | 21.02 |
| 1-4 | PASS | 12.42 | 3.76 | 14.21 | 26.80 | 31.31 | 45.28 | 4.46 | 19 | msr-halves ×4, region-copy ×1 | 25.83 |
| 1-5 | PASS | 9.31 | 5.54 | 13.61 | 32.37 | 32.85 | 52.46 | 3.70 | 19 | msr-halves ×3, region-copy ×2 | 24.76 |
| 1-6 | PASS | 11.97 | 7.21 | 14.78 | 24.44 | 31.60 | 42.26 | 6.03 | 19 | msr-halves ×3, region-copy ×2 | 27.90 |
| 2-3 | PASS | 10.30 | 2.46 | 13.13 | 23.49 | 28.06 | 42.18 | 4.38 | 19 | msr-halves ×1, region-copy ×4 | 21.64 |
| 2-4 | PASS | 14.30 | 4.29 | 14.94 | 28.41 | 31.39 | 70.28 | 4.83 | 19 | msr-halves ×1, region-copy ×2, rs-five ×2 (not-repaired) | 45.11 |
| 2-5 | PASS | 13.55 | 6.15 | 17.05 | 28.45 | 33.52 | 57.61 | 5.92 | 19 | msr-halves ×3, region-copy ×2 | 30.79 |
| 2-6 | PASS | 9.84 | 3.84 | 19.37 | 28.25 | 38.20 | 44.11 | 3.81 | 19 | msr-halves ×2, region-copy ×3 | 20.65 |
| 3-4 | PASS | 10.32 | 2.46 | 13.12 | 26.17 | 30.23 | 51.38 | 5.14 | 19 | msr-halves ×2, region-copy ×2, rs-five ×1 (not-repaired) | 35.15 |
| 3-5 | PASS | 11.42 | 1.91 | 11.36 | 24.96 | 29.88 | 40.88 | 4.57 | 19 | msr-halves ×1, region-copy ×4 | 25.16 |
| 3-6 | PASS | 11.13 | 1.50 | 12.38 | 20.61 | 24.66 | 47.45 | 3.51 | 19 | region-copy ×3, rs-five ×2 | 15.79 |
| 4-5 | PASS | 11.70 | 2.90 | 9.13 | 23.02 | 33.92 | 68.87 | 4.68 | 19 | region-copy ×4, rs-five ×1 (not-repaired) | 37.36 |
| 4-6 | PASS | 12.71 | 1.53 | 11.75 | 22.16 | 22.30 | 39.36 | 4.24 | 19 | msr-halves ×2, region-copy ×3 | 22.50 |
| 5-6 | PASS | 11.87 | 5.20 | 15.20 | 26.05 | 28.09 | 55.05 | 4.88 | 19 | msr-halves ×2, region-copy ×3 (not-repaired) | 38.56 |

| Case | Phase | Payments | ok | Error rate | p50 s | p95 s | p99 s | max. gap s |
|---|---|---|---|---|---|---|---|---|
| 0 | before | 158 | 158 | 0.00 | 3.45 | 9.55 | 15.73 | 16.01 |
| None | setup | 42 | 42 | 0.00 | 2.04 | 3.11 | 3.13 | 1.54 |
| 1 | outage | 114 | 112 | 0.02 | 2.96 | 18.96 | 34.62 | 33.47 |
| 1 | restart | 288 | 287 | 0.00 | 3.75 | 10.14 | 16.08 | 12.32 |
| 1 | returned | 111 | 111 | 0.00 | 4.07 | 8.95 | 10.55 | 8.12 |
| 2 | outage | 108 | 105 | 0.03 | 4.48 | 16.41 | 31.60 | 32.32 |
| 2 | restoring | 303 | 281 | 0.07 | 5.11 | 14.93 | 39.07 | 45.08 |
| 2 | returned | 92 | 80 | 0.13 | 4.38 | 15.97 | 36.88 | 29.50 |
| 3 | journal-loss | 24 | 16 | 0.33 | 4.35 | 66.39 | 66.39 | 47.87 |
| 4 | disturbed-restore | 7 | 7 | 0.00 | 7.62 | 12.41 | 12.41 | 12.41 |
| 4 | returned | 4 | 4 | 0.00 | 5.68 | 13.02 | 13.02 | 10.75 |
| 5 | nine-stopped | 31 | 24 | 0.23 | 8.28 | 16.04 | 22.13 | 8.28 |
| 5 | recover | 134 | 120 | 0.10 | 5.63 | 13.62 | 24.43 | 64.38 |
| 6 | lifted | 3 | 3 | 0.00 | 3.44 | 5.20 | 5.20 | 5.20 |
| 7 | done | 36 | 36 | 0.00 | 4.37 | 7.16 | 12.37 | 3.74 |
| 7 | fragment-loss | 361 | 355 | 0.02 | 5.30 | 9.78 | 15.40 | 11.00 |

Error causes (count over all pairs):

- Case 1, outage: 2× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`
- Case 1, restart: 1× `not finalised within 120 s`
- Case 2, outage: 3× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`
- Case 2, restoring: 22× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`
- Case 2, returned: 12× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`
- Case 3, journal-loss: 8× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`
- Case 5, nine-stopped: 7× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`
- Case 5, recover: 14× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`
- Case 7, fragment-loss: 6× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`

Ledger agreement at the end: 21 of 21 pairs with exactly one state value across all 29 nodes and a preserved money
supply.

**Pair 0-5** only failed at the probe's final check: register value and money supply matched on all 29 nodes, but the
29 `issued` values read one after another spanned one register step (emission raises `issued` every step). The probe
now reads the value again (commit `9485599`). Repetition of 0-5 with the same code base: **PASS**
(`research/heal/process/pair-05-rerun/`):

| Pair | Result | C1 restart→gate open s | C2 fetch s (max) | C2 staging s (max) | C2 restart→gate s | C2 →full redundancy s | C2 →ledger agreement s | C2 fetched MB per node | C5 signatures | C7 repairs | WAN total GB |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0-5 | PASS | 14.75 | 6.58 | 17.80 | 29.82 | 33.92 | 62.24 | 5.94 | 19 | msr-halves ×1, region-copy ×4 | 32.94 |

**Case 7 in run A:** in 16 of 21 pairs all five damaged nodes repaired. In five pairs (0-4, 2-4, 3-4, 4-5, 5-6) not all
within 90 s. The logs showed two causes. (1) Proposals that were already signed were still released despite the
maintenance pause and overtook the damaged checkpoint (measurement problem of the probe). (2) **Real bug:** if
releases arrived in a different order (e.g. 80, then 76), `Store.gc` deleted freshly stored fragments of a newer
checkpoint whose bundle was still in transit as "unreferenced remains". Audits then failed with "fewer than five
fragment types". Fixed in `82ce450`: unreferenced directories are only removed after 15 minutes (regression test). The
probe now waits until the newest release has been stable for 20 s.

### 3.2 Run B: re-check of the fixes on `82ce450` (`research/heal/process/verify-fixes/`)

The three conspicuous pairs with cases 1, 2, 5 and 7:

Commit `82ce4509fcdc917e55f873da269f93c93f05d594` · version 0.24.0 · profile accelerated-test (devnet init)\
Topology: 7 regions x 4 guardians + 1 full node, local processes on 127.0.0.1, TLS 1.3 + ML-DSA-65\
Kind: local-processes (not distributed hosts, not simulation)\
Hardware: 4 CPUs, x86_64, Linux-6.18.44-fc-v2771-x86_64-with-glibc2.39, Python 3.13.18\
Result: **3 of 3 pairs PASS**

| Pair | Result | C1 restart→gate open s | C2 fetch s (max) | C2 staging s (max) | C2 restart→gate s | C2 →full redundancy s | C2 →ledger agreement s | C2 fetched MB per node | C5 signatures | C7 repairs | WAN total GB |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0-4 | PASS | 10.55 | 1.65 | 11.81 | 23.85 | 28.70 | 40.60 | 4.75 | 19 | msr-halves ×4, region-copy ×1 | 22.26 |
| 2-4 | PASS | 12.65 | 6.15 | 16.50 | 27.36 | 33.52 | 47.68 | 5.48 | 19 | msr-halves ×1, region-copy ×4 | 26.46 |
| 5-6 | PASS | 11.66 | 4.63 | 15.03 | 28.07 | 35.55 | 54.05 | 3.96 | 19 | msr-halves ×4, region-copy ×1 | 27.50 |

| Case | Phase | Payments | ok | Error rate | p50 s | p95 s | p99 s | max. gap s |
|---|---|---|---|---|---|---|---|---|
| 0 | before | 25 | 25 | 0.00 | 3.48 | 4.27 | 4.44 | 3.56 |
| None | setup | 6 | 6 | 0.00 | 2.03 | 2.52 | 2.52 | 0.05 |
| 1 | outage | 54 | 20 | 0.63 | 2.95 | 63.25 | 63.25 | 49.42 |
| 1 | restart | 34 | 33 | 0.03 | 3.08 | 9.22 | 30.20 | 22.87 |
| 1 | returned | 13 | 13 | 0.00 | 3.30 | 16.34 | 16.34 | 16.34 |
| 2 | outage | 4 | 4 | 0.00 | 5.73 | 17.06 | 17.06 | 17.06 |
| 2 | restoring | 41 | 41 | 0.00 | 4.53 | 17.20 | 63.47 | 63.47 |
| 2 | returned | 9 | 9 | 0.00 | 5.34 | 8.52 | 8.52 | 7.17 |
| 5 | nine-stopped | 5 | 5 | 0.00 | 7.78 | 13.06 | 13.06 | 4.53 |
| 5 | recover | 21 | 21 | 0.00 | 4.66 | 9.96 | 11.36 | 8.16 |
| 7 | done | 8 | 8 | 0.00 | 4.03 | 5.86 | 5.86 | 2.96 |
| 7 | fragment-loss | 57 | 57 | 0.00 | 4.13 | 6.24 | 11.39 | 4.73 |

Error causes (count over all pairs):

- Case 1, outage: 34× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`
- Case 1, restart: 1× `not finalised within 120 s`

Ledger agreement at the end: 3 of 3 pairs with exactly one state value across all 29 nodes and a preserved money
supply.

### 3.3 Preliminary run: first 21-pair attempt (`research/heal/process/all-pairs-attempt1-failed/`)

On `4b1797c` pair 0-1 got stuck after case 6 ("timeout waiting for released checkpoint"): newly started guardians
derived the predecessor from empty in-memory facts, the manifest lineages split permanently, and there was no manifest
quorum any more (23× "manifest quorum not reached"). Fixed in `eaef3a4` (predecessor only from released bundles,
regression test). Run A ran on this state.

### 3.4 How to read the payment values

Errors are almost exclusively `insufficient verified funds in at most 8 coins`: every test wallet has one coin chain,
and as long as the previous payment is not final it has no verifiable balance. This is a rejection in the client, not a
lost or duplicate payment. Real failures ("not finalised within 120 s") happened once (case 1). "Max. gap" is the
largest distance between two finalizations of the same wallet within a phase. Case 6 (blocking) shows hardly any
payments, as expected.

Context: all times come from 29 processes on 4 CPUs over loopback, with an accelerated profile. They are no prediction
for seven real sites.

### 3.4 Process probe with stricter criteria

On `1ebadf8`, 28 guardians and one full node ran over loopback TLS in the
`accelerated-test` profile. Case 4 deleted eight ledgers and their local
fragments. One holder rebuilt its index, another was throttled, and a
recovering guardian restarted while fetching pieces for its selected
checkpoint. All eight jobs reported completion in 31.27 s. The immediate
supply sample temporarily had `conserved: false` in the aggregate. This
probe did not isolate the cause.

In case 6 the network lacked quorum. The registry stayed at step 15 during
the 40 s observation window. Once the nodes returned it reached step 17
after 16.30 s. At the end, all 29 ledgers agreed at step 31 and conserved
supply. The run covered two cases on pair 0–1.

Newer runs record the affected node, the difference in atoms, and the contributing balances for each imbalance. All metrics in a sample come from the same API responses.

[Raw output](../../research/v32/heal_recovery_quorum_1ebadf8.jsonl)

On `b48e95a` all eight case 4 jobs completed within 35.27 s. Immediately
afterward the local balances of the eight restored nodes each exceeded
issued supply by 30,000 atoms. The other 21 nodes reported conserved supply
in the same round of API queries. At step 20 all 29 balances conserved
supply again and their certified registry value matched.

[Diagnostic run](../../research/v32/heal_recovery_supply_b48e95a.jsonl)

The registry can absorb fees from a certified payment before the receiver
obtains the corresponding coin record. The focused test reproduced a local
difference equal to the fee. Registry pages now send their embedded coin
certificates through the existing verified coin import. When input data is
still unknown, the bounded persistent dependency queue holds the pending
record. The tests cover the complete receive path and a restart before the
missing parent arrives.

On `630917e`, one restored guardian still reported a temporary imbalance
of 60,000 atoms after case 4. At step 20 all 29 balances conserved supply
again. Fragmented registry records now use the same verified coin import.
The focused test exercises both transfer paths and checks wallet credit
and supply after restarting.

[Diagnostic run after the first fix](../../research/v32/heal_recovery_supply_630917e.jsonl)

On `6b0a41d` the same disturbed-recovery scenario restored all eight
ledgers in 31.65 s. All 29 nodes reported conserved supply and matched
certified history in both the first post-recovery and final samples.
The measurement covers one region pair.

[Diagnostic run with both import paths](../../research/v32/heal_recovery_supply_6b0a41d.jsonl)

On `1190b32`, all five affected nodes repaired their fragments in case 7.
Two used a file-backed same-region copy and three used MSR helper halves.
The observed transfers were 390,272 and 1,170,816 bytes per repair,
respectively. All 29 nodes agreed on certified history and conserved
supply at the end.

[Raw case 7 data](../../research/v32/heal_fragment_repair_1190b32.jsonl)

Case 7 requires confirmed repairs on all five damaged holders. The
`--case7-helper-outage` variant keeps another region offline during
retrieval and requires an observed five-fragment repair. All holders
then return before the final agreement checks.

On `036c7e6`, five damaged holders repaired their fragments in 8.29 s.
Three used a file-backed same-region copy and two used file-backed
MSR repair. With an additional helper outage on `977c45f`, all five
repairs took 16.66 s. Three used the five-fragment path and two used
a same-region copy. Measured bytes include earlier fetch attempts.
After both runs all 29 nodes agreed on certified history and conserved
supply.

[MSR probe](../../research/v32/heal_fragment_msr_036c7e6.jsonl) ·
[Five-fragment probe](../../research/v32/heal_fragment_five_977c45f.jsonl)

## 4 · Comparison of the methods

Same fault budget: every reachable double quorum must be able to read, hence `c = 2 + b` copies per region. Bytes,
analytic from `tools/heal/compare.py` (abridged, `L` = snapshot):

| Snapshot L | b | Storage full (7 reg.) | Storage full (3 reg.) | Storage 5+2 | Recovery full | Recovery 5+2 | Single repair full | Single repair 5+2 (five fragments) | Single repair MSR |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1,198 720 | 0 | 16,782 080 | 7,192 320 | 3,356 416 | 1,198 720 | 1,198 720 | 1,198 720 | 1,198 720 | 719,232 |
| 4,194 304 | 0 | 58,720 256 | 25,165 824 | 11,744 768 | 4,194 304 | 4,194 560 | 4,194 304 | 4,194 560 | 2,516 736 |
| 4,194 304 | 2 | 117,440 512 | 50,331 648 | 23,489 536 | 4,194 304 | 4,194 560 | 4,194 304 | 4,194 560 | 2,516 736 |
| 67,108 864 | 0 | 939,524 096 | 402,653 184 | 187,905 536 | 67,108 864 | 67,109 120 | 67,108 864 | 67,109 120 | 40,265 472 |

In all methods the copy from the node's own region is added if there is still an intact holder there: one fragment
for 5+2 and MSR (`128w ≈ L/5`), `L` for full replication.

Measured in case 7 (real processes, bytes fetched by the repairing node; per checkpoint `L` = 5 fragments):

| Run | `region-copy` (1 fragment, ≈ 0.2 L) | `msr-halves` (6 halves, ≈ 0.6 L) | `rs-five` (5 fragments, ≈ 1.0 L) |
|---|---|---|---|
| A, 21 pairs | 39 repairs, 1.06–2.92 MB | 31 repairs, 4.11–8.76 MB | 2 repairs, 7.98 MB |
| B, 3 pairs | 6 repairs, 1.65–1.96 MB | 9 repairs, 4.95–5.87 MB | – |
| 0-5 rerun | 4 repairs, 2.37 MB | 1 repair, 7.12 MB | – |

For the same checkpoint the ratio of MSR to region copy is exactly 3 (e.g. 7,123,200 to 2,374,400 bytes), as computed.
The snapshot size differs per pair and point in time, hence the ranges. The first repair of a completely damaged region
uses MSR; the other nodes of the region then copy from the repaired neighbour.

Literature, separated by fault model (no speed or novelty claim): GeoBFT (Byzantine within available clusters), ORION
(failure of whole clusters, different protocol), DispersedLedger (asynchronous BFT with encoded block dispersal, no
checkpoint assignment rule). Details in [INTEGRATION.en.md](INTEGRATION.en.md) §9.

## 5 · Known limits

- The snapshot size grows with the coin records (each with a QC, about 125 KB) up to the limit `MAX_SNAPSHOT` = 64 MiB.
  Above that the proposer refuses the checkpoint.
- A configuration change starts a new checkpoint chain (`previous = null`).
- No real multi-process replacement under a v24 profile; under `accelerated-test` only the lab driver.
- A journal from an old backup cannot be recognized locally; floor and quarantine only limit the window.
- A second instance of the same key on another machine cannot be excluded technically; only the fence declaration
  covers this.
- Link reports with Dijkstra only in the lab; the daemon uses direct parallel fetches.
- Run A (21 pairs) ran before the `gc` fix `82ce450`. On the final state the three affected pairs were repeated (all
  PASS), not all 21. A complete repeat run takes about 100 minutes:
  `python tools/heal/process_probe.py --all-pairs --cases 1,2,3,4,5,6,7 --first-only 3,4,6 --out …`.
- All process measurements run on one machine over loopback. There is no measurement of WAN latencies between real
  sites.
- The system is not Sybil-resistant.

## 6 · Commits and checksums

| Commit | Content |
|---|---|
| `b2a6618` | patch imported unchanged, `PATCHED-SHA256SUMS` fully ok |
| `1e6d24b` | A/B/C: signature roles, capabilities, bundles, P2P fetching, start gate |
| `be49916` | process probe and fixes from it |
| `4b1797c` | case 7, maintenance pause, MSR in the audit, Sybil bounds, digest fix |
| `eaef3a4` | predecessor only from released bundles (bug from the first 21-pair attempt) |
| `9485599` | probe: read the money supply again at the final check |
| `82ce450` | `gc` keeps fresh fragments when releases arrive in a different order; probe waits for a stable release |
| last commit | documentation, measurement data, checksums |

`SHA256SUMS` is rewritten with `python tools/v20/manifest.py write`. `HEAL-SHA256SUMS` lists the files touched by the
patch and the new Heal files with their current checksums. Compared with `PATCHED-SHA256SUMS` (20 files) exactly four
deliberately changed files differ: `src/omunta/snapshot.py`, `src/omunta/node/daemon.py`, `tools/field/sites.py` and
`tools/heal/replace_lab.py`. The other 16 are unchanged. Check: `sha256sum -c HEAL-SHA256SUMS` and
`python tools/v20/manifest.py verify` (the latter in a clean export without `.git`).
