# Publication preparation

- RELEASE-001b: Hash-pinned runtime wheels cover CPython 3.12 on Linux x86-64/AArch64 and macOS arm64.

- RELEASE-001b: Hash-pinned Python build dependencies and deterministic source archives accompany a verified paired wheel and source build.

- DOC-003: English versions (`NAME.en.md`) of all current German documents in docs/v32, docs/v32/aq7, docs/heal, docs/v31, docs/v028 and research/v32; rules (CONTRIBUTING, AGENTS, CLAUDE, PR template) bilingual with English first; documentation index and README point to the English versions.
- RELEASE-001g: README rewritten as an entry point (status, disclaimer, quick start, layout, AI disclosure); new documentation index `docs/README.md`; `CITATION.cff`; project URLs and author in `pyproject.toml`; KNOWN_LIMITATIONS no. 18 updated to Apache-2.0; secret scan of the full history documented in `research/release/`. No code, protocol or consensus change.
- DOC-002: English whitepaper: web edition from `docs/whitepaper/omunta-whitepaper.md` (vendored KaTeX, MIT), PDF edition typeset with LaTeX from `docs/whitepaper/omunta-whitepaper.tex`; `make whitepaper` builds both.
- WEB-001: static website for omunta.org in `site/` (German and English, no cookies, no tracking, no third-party resources, security headers in `_headers`).

# License

- RELEASE-001f: Omunta is released under the Apache License 2.0 (`LICENSE`, `NOTICE`) with its explicit patent grant; `pyproject.toml` declares `license = "Apache-2.0"` and now requires setuptools>=77 to build.

# v0.32 PoCC in the consensus path on dev

- POCC-002: opt-in genesis profile `v32-pocc` (Adaptive Q7, cohort cap) with Proof of Continuous Capacity in the registry: changes `pocc_ticket` (ticket key, ticket-bound chiapos plots, uplink group; guardian and ticket signatures) and `pocc_epoch` (chiapos proofs verified by every replica within `pocc_response_rounds` of the epoch beacon; bandwidth attestations only from the beacon-assigned guardian seat, complete groups, 30 permille group tolerance). Units are `min(pocc_unit_cap, C(S, B))`; qualification needs sustained units over the probation; successors are drawn by a unit-weighted lottery under the cohort cap; genesis credentials form their own cohort (ROT-001e). S0 defaults to one k = 32 plot. No other profile changes. See [protocol](docs/v32/PROTOCOL.md#pocc-002--v32-pocc).
- POCC-002: multi-process probe (`tools/v32/pocc_multiprocess.py`, prober, uplink relays and provers as separate processes) through the real registry.
- SYBIL-001, POCC-002: attack simulations `tools/v32/sybil_attacks.py` (identities per operator, lottery against 28/56/112 seats, dynamic rotation, self-dealing, plot recomputation, shared uplink, switching groups, prober capacity, large operators) and the evaluation docs/v32/aq7/SYBIL_RESISTANCE.md (German and English).
- POCC-002a: bandwidth in `v32-pocc` now needs reports from `pocc_probers` (default 3, odd) beacon-assigned guardian seats per uplink group; the registry counts the majority value (m-th largest total, m = k/2+1), so one lying or silent prober out of three changes nothing. The multi-process run uses three prober processes and tests an inflating and a deflating prober.
- POCC-002d: in `v32-pocc` the guardian lottery and prober assignment use a commit-reveal value R_e (`pocc_commit` in epoch e-2, `pocc_reveal` in the first half of e-1, fallback from R_{e-1} without block content, `pocc_beacon_min_reveals`); seats that withhold are counted and barred for `pocc_probation_epochs`. The lottery uses one key per candidate (exact integer Efraimidis-Spirakis), so choosing which credentials stand no longer re-rolls the draw. Tickets count from epoch + 2. Measured in `tools/v32/sybil_attacks.py` section `beacon`.
- ROT-001e: simulator option `genesis_cohort` and `tools/v32/rot_genesis_cohort.py` compare the separate genesis cohort with rule F.

# v0.32 vault, PoCC, rotation and money lab work on dev

- SYBIL-001: Record two counterexamples to split neutrality, covering multiple lottery places and extrapolated bandwidth on unequal streams.
- POCC-002a: Linked the reproducible full-suite inflate-sybil discrepancy and the measurements needed to isolate it.
- BASE-001i, POCC-002a: Synchronize prober windows, reserve shared uplink slots and log measured and submitted rates before checking unit allocations.
- BASE-001i: Recorded the repeated shared-uplink observation under full-suite load after POCC-002a.
- BASE-001i: Recorded the full-suite PoCC observation, the separate passing v19 acceptance run, and the focused retest after POCC-002a.
- BASE-001h: The legacy PoEA polling regression waits for both evidence quarantine and ledger progress before restarting.
- DOC-001a: Regenerated the acceptance matrix and linked the verified restart evidence and snapshot measurements from the progress report.
- HEAL-001c: Recorded separate real-process runs for file-backed MSR and five-fragment repair with a helper outage.
- HEAL-001c: The fragment-loss probe requires every repair and offers a helper outage variant that must exercise five-fragment reconstruction.
- HEAL-001c: The 29-process fragment-loss probe exercised both file-backed same-region repair and MSR helper repair.
- HEAL-001c: The repeat disturbed-recovery probe recorded conserved supply on all 29 nodes in both post-recovery samples.
- HEAL-001c: Fragmented registry catch-up applies the same verified fee-payment import as registry pages.
- HEAL-001c: Registry catch-up imports embedded Coin certificates for absorbed fees through the existing verified Coin path and persistent dependency queue.
- HEAL-001c: Recorded the temporary imbalance on the eight restored nodes during the diagnostic run and their later convergence.
- HEAL-001c: Recovery process probes report per-node supply components and atom differences from one sample per node.
- HEAL-001c: Recorded the 29-process interrupted recovery and below-quorum run for region pair 0–1. All replicas converged to one certified step and conserved supply.
- HEAL-001c: The real-process probe fails if it misses the intended recovery interruption or sees finalization during the below-quorum control.
- HEAL-001d: Paired replay measurements preserve the certified registry head and coin prefix. Median peak RSS decreased by 532 KiB and median reopen time increased by 0.214 s across three runs per revision.
- HEAL-001d: Measured staging, validation and independent replay on one 32.4 MB snapshot. Median peak RSS fell from 108,356 to 90,824 KiB.
- HEAL-001d: Staging recovery releases the decoded snapshot and first ledger before reopening SQLite for independent replay.
- HEAL-001d: SQLite replay sorts only row IDs, decodes coin decisions one at a time and retains only records waiting for a missing input.
- SCALE-001i: Bounds fragment spool reads and validates the stored piece bitmap on restart.
- SCALE-001i: Registry catch-up removes fragment buffers and files for records behind the certified cursor, including on restart.
- SCALE-001f: The automatic 30-process delivery-batch probe passed with indexed service assignment.
- PAY-001f: Paired native custody assignment measurements use synthetic pools up to 65,536 and preserve the assignment digests.
- PAY-001f: Dynamic custody assignment reads the selected window from the certified sorted service roster.
- PAY-001f: Registry settlement reuses one assignment across individually signed receipts.
- PAY-001a: The registry regression covers separate guardian and service earnings at one recipient address, duplicate deliveries, and repeated claims.
- PAY-001b: The signed service-rotation lab traces a complete reward through an initial verified wallet credit and a separate claim after reserve maturity.
- PAY-001d: Certified service-rotation regression covers receipt persistence, late delivery, and the 54/46 split through restart.
- SCALE-001h: Native registry catch-up preserves the selected fragment manifest across peer changes.
- SCALE-001h: Native registry catch-up writes only the new staged fragment before updating its persistent piece list.
- HEAL-001b: Fragment storage commits the destination directory entries before returning a verified digest.
- HEAL-001b: Fast MSR repair downloads bounded helper pieces and reconstructs its target from verified half-fragment files.
- HEAL-001b: Five-fragment repair reconstructs only the target fragment with bounded file buffers and verifies the installed layout digest.
- HEAL-001b: Same-region repair resumes downloads into a temporary file and installs the verified fragment atomically.
- HEAL-001b: Periodic audits hash locally installed fragments through a bounded file buffer.
- HEAL-001b: Heal startup removes interrupted upload staging files while retaining resumable recovery downloads.
- HEAL-001b: The periodic audit drops idle partial uploads and frees their slots while preserving active writes.
- HEAL-001b: Fragment intake rejects new transfers at the admission limit before allocating state. Existing transfers still progress.
- HEAL-001b: Node recovery reuses one SQLite candidate across attempts and retains verified fragment pieces after an interrupted import.

- POCC-001: `pocc.Registry.register` accepts an optional ticket key; with it, a space record counts only if its plot id equals `space_tickets.plot_id(ticket_pub, index)`, and a foreign plot id no longer claims ownership. Lab profile only, no genesis or consensus change.
- POCC-001: `tools/v32/pocc_probe.py` measures the concurrent 1.75 MiB upload probe over TCP with an emulated shared uplink.
- VAULT-001b: lab vault service `omunta.v32.vault_service` with separate holder processes (atomic fragment files, Merkle check on upload, inventory, fetch, storage proofs) and a wallet-side client with catalogue, upload journal, resume and status. Runs next to `omuntad`, not inside it.
- VAULT-001c: fragment variant model `omunta.research.vault_variants` and `tools/v32/vault_variants.py` (5/7, 8/14, 20/50, 34/85).
- ECON-001, ROT-001e, DOC-001a: tests for all halving boundaries, the end of emission and reserve rounding; a test for the genesis-cohort wait under rule F; `tools/v32/acceptance_matrix.py`. No protocol change.

# v0.32 service rotation research

- PAY-001g adds the opt-in genesis profile `v32-service-rotation` with FIFO admission at capacity and independent accounting replay. See [protocol](docs/v32/PROTOCOL.md).

# v0.32 Adaptive Q7 and PoCC research profiles on dev-adaptive-q7

- Q7-001a: TLA+ models `research/v32/formal/tla` (finalisation and reconfiguration with two competing successors, partitions and regional outages; safe stall and resumption) checked with Apalache (inductive invariant, 28 → 56, 56 → 28, 560 → 840) and TLC (28 seats); report docs/v32/aq7/FORMAL_VERIFICATION.md.
- Q7-002: `tools/v32/correlated_risk.py` models correlated outages and compromise by zone, region, infrastructure provider and operator for 28 … 840 seats; results in docs/v32/aq7/CORRELATED_RISK.md.
- Q7-001: `tools/v32/aq7_budget.py` derives the exact fault budget of the planned geometries 28 … 840 (combined Byzantine and crash budget, remaining tolerance after whole-region outages, Byzantine seats needed outside fully Byzantine regions).
- Q7-001a: `tools/v32/aq7_smt.py` proves the AQ7 statements (monotonicity, 2T − N and three-region overlap, tolerance and its sharpness, Byzantine safety bounds) with Z3 for n = 4 and every n ≥ 8, n ≡ 0 mod 4; optional dependency `z3-solver` in the `research` extra.
- Q7-003b lets an eligible guardian with an intact ledger and verified journal count its own seat in the signer startup quorum for Q7 and Adaptive Q7. Authenticated peer heights still set the catch-up target, and lost-ledger recovery still requires an independent quorum.
- The Q7-003b process probe measures repeated restarts from the last halted step and checks the complete common certified history of all live processes.
- The Q7-003b partition probe interrupts the TLS paths between two groups of 14 running guardians and verifies certified histories during the split and after reconnection.
- Q7-003b probes poll live control endpoints concurrently and count a restart as timely only if all responses arrive within the observation deadline.
- Q7-003b records baseline stalls for both Q7 profiles and the first AQ7 recovery pilot after the startup gate fix. The AQ7 partition pilot resumed 21.74 seconds after reconnection.
- The AQ7 transition diagnostics report the worst five-region deficit load and its budget at the quorum boundary.
- Q7-003b passed three restart trials and a 14/14 partition trial on both 28-guardian profiles. The lab records include recovery times and verified common histories.
- SCALE-001i bounds the number of future-message buckets by allocating them only for accepted messages. The status API reports peak occupancy and dropped messages.
- The process probe allocates distinct P2P and API ports for larger groups and multiple Full Nodes.
- SCALE-001d: Completed the current limit inventory for AQ7 genesis, wire transport, future consensus messages and Heal snapshots. Larger deployment geometries remain tracked under SCALE-001g.
- SCALE-001d computes the AQ7 genesis fingerprint incrementally from the canonical declaration bytes. Wire frame limits and the fingerprint format stay the same.
- Large AQ7 local genesis files store bounded declaration records. The CLI, node and local wallet cache accept that format and retain the same genesis fingerprint.
- Large AQ7 genesis descriptors use `/v1/genesis/operators` pages of up to 16 declarations. The inline response remains available for genesis data that fits the existing API limit.
- Wallets fetch all pages of a large AQ7 genesis, verify the pinned fingerprint and install the cache atomically.
- SCALE-001h verifies native AQ7 registry COMMIT certificates reassembled from bounded frames after reconnecting in the TCP transport lab.
- Certificate reassembly holds at most two active sources per statement and round.
- Native AQ7 certificate transfers can resume from missing parts after re-authenticating the same signed offer.
- An 84-guardian scale probe records its startup failure on the shared four-core host. The probe now stops after a failed startup and signals its daemons together.
- HEAL-001b adds bounded Merkle piece proofs for large fragment files, checked with a 65 MiB fragment in the lab.
- The new Heal piece layout binds seven Merkle roots to the snapshot pin and validates codec digests while indexing. It is not enabled in the node transport yet.
- An interim BASE-001d regression on `1e00f7c` passed 2,027 tests and all 30 v19 end-to-end checks. The tmpfs ENOSPC case was skipped on the test host.
- Future AQ7 registry instances can buffer one authenticated COMMIT vote per eligible seat and deduplicate identical retransmissions within the existing global budget.
- Future-message buffers release their entries when the ledger has already passed the instance.
- SCALE-001f defines a separate delivery-batch signing domain that binds the genesis fingerprint, certified assignment and current AQ7 registry configuration.
- SCALE-001f adds `v32-aq7-delivery-batch` for private research. Certified registry rounds can carry a verified delivery batch, with the same settlement and independent reserve replay as individual receipts.
- The SCALE-001f opt-in profile accepts signed batches through existing delivery messages, persists the best candidate per intake slot, and includes it in proposals that cover all locally verified deliveries.
- A SCALE-001f loopback run with 30 processes verifies the complete submission, certification and reward path for a fixture-signed batch of two deliveries.
- The SCALE-001f collector verifies one acknowledgment per seat and evaluates AQ7 using incrementally maintained regional counts.
- The AQ7 delivery-batch profile now collects acknowledgments in `omuntad`. Guardians sign only for fragments they observed, and a 30-process pilot certified two deliveries in one automatically generated batch.
- The reproducible automatic batch probe certified two deliveries with 19 acknowledgments and verified monetary conservation.
- The batch profile requests individual acknowledgments on retry or near the round deadline if a batch has not arrived.
- The AQ7 profile regression checks the quorum rule for every registered AQ7 profile, including `v32-pocc`.
- Added the genesis-bound research profile `v32-adaptive-q7` with the rule `aq7` for 7 regions × n seats (n = 4 … 804, multiple of 4): T = ⌊2N/3⌋+1, F = ⌊0.3N⌋, d = ⌊2F/5⌋+1 (3 for n = 4), h = ⌊(5d−1)/2⌋; accept iff sum ≥ T and the five largest capped deficits min(n−s, d) sum to ≤ h. Identical to Q7 at n = 4; own geometry digest domain `OMUNTA/v0.32/geometry`; seat limit lifted only for aq7. All other profiles unchanged (Q7-001).
- Independent 21-group reference, exhaustive checks, proofs and maximality result; risk-based sizing over 30 years replaces factor 20 (Q7-002).
- Lab epoch/reconfiguration engine (`omunta.v32.epochs`, `controller`) with COMMIT/READY certificates, lineage, sign-once journals, SafetyHalt, carried transactions and reserve without burn; not yet in omuntad (Q7-003).
- Lab-only PoCC model (`omunta.v32.pocc`), heal planner `plan_monotone`, AQ7 returner priority, certified coded checkpoints, `GET /v1/consensus` and the "Consensus & Decentralization" UI (POCC-001). Docs: docs/v32/aq7.

# v0.32 work list and scaling groundwork on dev-todo (not merged)

- Added TODO.md as the single authoritative task list with a standard-library checker (`tools/todo/todo_check.py`), Makefile targets `todo-check`, `todo-update`, `todo-diff`, `todo-hook`, `todo-test`, an optional staged-index pre-commit check, the CI workflow `todo` (job `todo-check`) and rules in CLAUDE.md, AGENTS.md and CONTRIBUTING.md (TODO-001).
- CI: the fast job also runs tests/v22–v31, heal and field; new job `full` runs the historical suites (BASE-001b).
- `heal.geometry.plan_counts` no longer enumerates all per-region online vectors: an exact two-option reduction for monotone rules gives the same minimum and witness (reference kept as `plan_counts_reference`); 7 × 44 takes milliseconds instead of 45^7 steps (SCALE-001c). No consensus, money or wire change.
- Added size-limit measurements with real ML-DSA-65 messages (`tools/v32/scale_limits.py`), the qualification reachability model (`tools/v32/pay_qualification.py`), tests/v32 and docs/v32 (SCALE-001, PAY-001).

# v0.28 Q7 blocking resistance on dev-q7 (not merged)

- Added the isolated profile `v28-q7` (= `v26-decentralized` parameters) with the Q7 certificate rule for exactly 7 regions × 4 seats: `sum(s) >= 19 and sum(max(0, x - 1) for x in sorted(s)[:5]) >= 8`. Any 7 missing signatures still leave a quorum (dual floor: 6 can block); two Q7 quorums share ≥ 10 seats and ≥ 2 seats in ≥ 3 regions. The rule is bound to the genesis profile, the geometry digest and the configuration digest; all other profiles keep the dual floor and replay byte-identically.
- One shared decision (`Geometry.satisfied`) for certificates, new-view, registry, freeze, seal reports, READY, handover, endorsements, attestations, checkpoints, deliveries and audits. Rule-aware exact analysis; dual-only thresholds report "nicht unterstützt" under Q7. The admission tag limit keeps its dual value.
- Added read-only transition diagnostics (`ocgp/transition.py`) that separate missing quorum capacity from other obstacles, shown in the operator handover view and the explorer.
- Added tests/v28 (math against an independent reference, profile binding, signed guardian changes with open payments and restarts, network runs from genesis), tools/v28 (network matrix, 28-process probe, recovery integration probe, B+ research check) and docs/v028.

# v0.26.0 decentralization and guardian rotation research on dev

- Added the isolated profile `v26-decentralized`: successor selection is FIFO under a global admission-cohort seat cap (`cohort_rounds`, `cohort_seat_cap`, both pinned in the genesis fingerprint; the cap must stay below the minimum blocking seat count). Credentials admitted within D rounds hold at most cap·(⌈D/W⌉+1) seats; unfillable slots keep their incumbent and are reported as "cohort cap: no admissible successor". Older profiles replay byte-identically.
- For the new profile the conservative ESI uses the loss share V = 1 − max_non_quorum/n that follows from A1 alone (v0.25 used a bound that assumed no further seat gain during recycling). Reconciled the v0.25 long-term figures and documented the dilution of the coalition reserve by the rotating pool.
- Added GET /v1/decentralization and an explorer section "Decentralization / Dezentralisierung" in German and English, light and dark, desktop and mobile; every figure carries VERIFIED, MEASURED, SIMULATED, CONDITIONAL, UNKNOWN or INSUFFICIENT_DATA and operators stay UNKNOWN.
- Added research models (unbounded quorum geometry, exact committee probabilities, bounded trust capacity, rotation simulator for models A–F), studies up to 30 years and 1,000,000 synthetic credentials, process and browser checks and docs/v26.

# v0.25.0 economic security research on dev

- Added the isolated profile `v25-secure` with exclusive reserve obligations per signing epoch (`obligation_rounds`, `evidence_window`). Matured reserve is released only up to the unbound part; a conviction closes open obligations once. Older profiles replay byte-identically.
- Added the Economic Security Index with exact fractions and integer atoms, separate model, observed, conservative and guaranteed categories and an UNKNOWN status for missing inputs. Added exact one-sided Clopper-Pearson bounds with Bonferroni correction.
- Added an independent obligation accountant, quorum and concentration analysis, GET /v1/economics and an "Economic Security" explorer page in German and English, light and dark.
- Added pre-registered sanction trials (168 per series), a long-term reserve simulation to the last emission, a rotation concentration study, resource and process measurements and docs/v25.

# v0.23 cooperative research on dev

- Added quorum-reviewed admission, certified election cutoffs and staged guardian rotation in an isolated profile.
- Recover sealed Coin decisions on restart and persist the precommit certificate before releasing a Coin commit vote.
- Added CLI application signing, a local endorsement socket, and independent accounting of a verified handover.
- Added an offline checkpoint experiment with externally supplied digest and age checks.


# v0.22.0 · storage, DNS-free bootstrap and requirement audit
- Renamed the project from C³T Cash to Omunta: unit OMT, commands omunta/omuntad/omunta-wallet/omunta-explorer, package omunta (legacy research package omunta_legacy), protocol identifier OMUNTA/v0.19, address prefix omt, environment variables OMUNTA_*. This changes every signature domain and genesis fingerprint, so older networks and wallets are incompatible. Added the dark and light Omunta logos.
- Stored ledger rows in a lossless compact form (exact canonical bytes on read, legacy rows stay readable), bounded the WAL and pruned decided lock state from the signer journal while keeping every commit-once row.
- Added a storage guard that pauses new guardian signatures before the data medium is critically full (tested with a real ENOSPC on a bounded tmpfs), resumable fragment transfer for records larger than one page, an interruptible and reversible migration tool and experimental attested snapshots.
- Added signed endpoint announcements, a persistent address book with last-good fallback, bootstrap packages, IP-only invites, heartbeats, outbound-only operation and network status in German and English. Roles still come only from the certified registry.
- Added /v1/metrics (per-type traffic, duplicates, signature cost, loop lag, write timing) and /v1/rewards/diagnosis (reason per assigned round, German and English).
- Added an independent accountant across retirements, evictions, key lineages and snapshot starts.
- Added research models for beacon assignment, availability classes, censorship bounds, open participation, alias concentration and post-emission economics. None is activated.
- Added process labs for storage, joining (N01–N08) and scaling, a hardware benchmark package and docs/v22 with the full requirement audit. Consensus rules, quorums, emission and genesis data are unchanged.

# v0.21.0 · local research checkpoint
- Added optional weighted-cursor genesis accounting, offline single-claim signatures, operator resource counters and wallet language controls.
- Verified buyer-funded archive repair, evidence propagation and per-operator assignment coverage in separate process labs.

- Added v21-custody with per-operator byte ranges, direct quorum acknowledgments and replayable SQLite receipts.
- Added a loopback operator interface with German and English controls, signed policy import, manual payouts and local participation preferences.
- Persisted pending coin dependencies and bounded original vote observations. Made registry publication conditional on durable commit.
- Added an independent static-seat accountant, buyer-funded recovery prototype, election and freeze studies, demand and alias comparisons, real process and browser tests.
- Preserved the fixed Guardian set. See docs/v21/KNOWN_LIMITATIONS.md for open safety and deployment questions.

# v0.20.0a1 — stabilization and separate research profiles
- Peer-local snapshot reconciliation, exact-byte Registry and Coin pages, bounded transport queues and restart-safe Guardian service receipts.
- Verified evidence before relay, locally durable proof admission, stronger Wallet checks and a journal for scheduled claims.
- Conservative, accelerated and weighted genesis profiles. The weighted experiment supports 5× to 50× and fixed 70/30 control, a configurable Guardian floor and a bounded roster of approved Full Node deliveries.
- Read-only audit assignments, seeded comparison models and a two-wallet 32-node Compose laboratory.

# v0.19.0 — integrated private testnet

- New package `src/c3t/`: one monetary core (emission credits 54/46, claims into coins, fees, keyless recycling pool, supply invariant), serial registry chain plus independent one-shot coin histories, atomic multi-input payments by refund rule.
- HotStuff-style consensus with dual-floor quorums everywhere, exact conflict/blocking computation, rotating leaders, view sync, persistent sign-once/commit-once journal; fraud = same view+phase conflict or conflicting COMMITs; No Mercy bans lineage and confiscates locked reserve into the pool (no burn); safety halt on conflicting certificates.
- Time model with bounded catch-up; skipped slots are never minted later. Normative `testnet` profile and labelled `accelerated-test` profile.
- ML-DSA-65 / ML-KEM-768 via native OpenSSL (system libcrypto ≥ 3.5 or pyca ≥ 46) with self-test, no classical fallback; interop verified both ways.
- `c3td` node (TLS 1.3 + ML-DSA handshake, anti-Sybil/eclipse/SSRF limits, read API, admin socket), `c3t` CLI, `c3t-wallet` local UI with local certificate verification, `c3t-explorer` read-only UI.
- Hardened Docker image, compose for 4-guardian devnet, 16-guardian/4-region reference and multi-host nodes.
- Tests: 69 unit/simulation/property/fuzz/Sybil tests, 30-step E2E acceptance (30/30), TLA+/TLC model, measured 16-guardian Docker fault run, v0.18 baseline run.
- Historical CLIs renamed to `c3t-research-*`; v0.18 README/SECURITY moved to `docs/history/`.

# v0.18.0a1 — conserved earned accountability

- New isolated, incompatible v18 reward/discipline ledger: no penalty burn, deterministic per-seat recycling quotas, delayed bounded payouts for later eligible service, exact issued supply conservation. 46% withholding remains; default lock/probation/retirement tail 51,840 rounds, recycling 103,680 rounds.
- Stable operator lineage, permanently retained linked-key revocation, old/new certified active replacement, candidate service/earned-reserve gates, liability tail, historic eligibility proof checks. Fixed region geometry and original quorum thresholds; no automatic recovery below quorum.
- Persistent proof gossip across rotations, required local evidence pool for honest signing, omission veto, durable journal and conflict freeze. Unknown-alias and corrupt-quorum censorship counterexamples intentionally reproduced; no permissionless admission or autonomous BFT claim.
- 71 v18 tests, 348 targeted regressions, independent accounting models and seven localhost replica demo. Correct nominal regional/flat/dual-floor reserve exposure. Prior v17 snapshot and historical archives retained. Existing spendable currency unchanged.

# v0.17.0a1 — earned accountability and proof-carrying gossip

- New isolated PoEA state-machine branch: fixed authenticated dual-floor roster, certified reward credits, cumulative integer rounding, 46% rolling reserve (51,840 rounds), burn and permanent key revocation for verified same-parent COMMIT equivocation. No automatic threshold reduction; no forced seizure of released credit. Existing spendable currency unchanged.
- Persistent evidence/observation pool, bounded loopback TCP gossip, automatic polling, certified record synchronization and persistent conflict freeze. Durable local sign-once journal and conservative local proof-inclusion veto. No automatic global consensus, replacement, public-network or Sybil solution.
- 49 new tests, 299 targeted historical regressions, 3,888 exhaustive + 500 randomized accounting histories, seven-server local demo. Includes deliberate late-proof, stolen/cloned-key and fork counterexamples.
- Documentation, CI and reproducible commands. Previous v0.16 source preserved as a compact snapshot; existing historical archives retained verbatim without duplicating them recursively.

# v0.16.0a1 — practical capture resistance research

- Isolated native PQ dual-floor certificate domain, requiring both regional and flat supermajorities; constructive 33-key rejected and 73-key counterexample under 217-key policy. Explicit safety/availability tradeoff.
- Local overlapping attack-domain cost optimizer with concrete safety/blocking witnesses and independent exhaustive oracle; separate compromise and availability costs, advisory growth gate, bounded churn, accountability and nominal reward/size analyses.
- 61 new tests, 238 targeted regressions, 114 small standard shapes, 500 correlated scenarios and 26,773 exhaustive action-subset evaluations. No full historical rerun claimed.
- No production consensus, proof of operator independence, economic-security guarantee or permissionless admission. v12 monetary protocol and v15 research unchanged; storage reservation remains rejected.

# v0.15.0a1 — adaptive regional quorum research

- Reject mandatory reserved storage as a design direction; retain v0.14 as historical research.
- Exact two-level certificate safety/capacity theorem with explicit correlated fault envelopes and constructive conflicting-pair witness; native ML-DSA region policies, signed transitions and old/new certified expansion.
- Combine RIOC with regional fault budget using globally disjoint paths across all regions; no observer-root independence or admission claim.
- Durable sign-once research journal, local conflict-detecting history, explicit snapshot/cumulative-key compromise and diffuse-attack counterexamples.
- 67 new tests, 115 targeted old tests, exhaustive 228,170 fault masks, 50,000 random fault models, 30,000 cut-budget models. Full v12 regression run timed out; not counted.
- Monetary protocol unchanged. No public ARQ signing RPC, complete liveness, global fork choice, permissionless admission or mainnet claim.

# v0.14.0a1 — resource-bound election research

- Isolated fixed-inventory resource-ticket election, split-invariant rank, native PQ claims, exact committee risk and bounded multi-epoch/seed-choice calculator.
- Counterexamples: cheap Merkle recomputation, seed grinding, censored resource inventory, one controller with all resources.
- No capacity verifier or new monetary authority; no claim of permissionless admission, operator uniqueness or mainnet readiness. Candidate native resource anchor and open gates specified.
- 55 new tests, 101 relevant previous tests rerun; exact model and seeded experiment artifacts. Original v0.13 release preserved.

# v0.13.0a1 — Relative Independent Operator Credentials (research)

- Isolated native ML-DSA signed directed graph, context-bound possession and canonical snapshot commitment.
- Observer-chosen root policy and explicit fault assumptions; separate trusted policy/untrusted proposal CLI inputs.
- Simultaneous fixed-roster unit-capacity max-flow allocation, independently verified path certificates, cut bound, exact targeted min-cut and conditional cross-view overlap audit.
- New tests including 1,500 real PQ alias candidates, deliberate same-controller and conflicting-roster counterexamples; deterministic graph and quorum oracles.
- No change to monetary policy, v12 consensus, seat authorization or incentives. Absolute operator uniqueness, historical continuity and global admission remain open. No hardware prerequisite or new resource weighting.
- Preserves full v0.12 release, previous research and specifications. CI and reproducible commands added.

# v0.10.0a1 — Distributed State Continuity Engine (DSCE)

- Incompatible, opt-in DSCE wire/Genesis branch with ordinary durable keys and per-input write-once distributed finality; legacy v0.9 preserved.
- Distinct transaction witness and guard roles; 1–8 genesis-pinned guard groups, fixed 5-of-7 certificates, no global ordering.
- Complete archived proposals and signed votes, recovery without original coordinator, exact-decision resume, persistent compatible-history merge and fresh challenge-response.
- New loopback RPC and manual test lab, 42 new tests and exhaustive register checks; intentional 3-guard rollback/key-copy and 4:3 split counterexamples.
- No hardware prerequisite for DSCE; no claim of permissionless admission, lifetime-mobile fault tolerance, full consensus liveness or mainnet safety.

# Changelog

## 0.9.0a1 — Secure State Engine (research alpha)

- Opt-in persistent native Ed25519 key capsules, per-object XChaCha20-Poly1305 wrapping, separate identity and vault domain.
- Independently retained file state anchor, logical database hashing, two-store crash-reconciliation, poisoned-state handling, no silent fallback.
- Anchor prepare/commit/view-change locks and exact outbox; stage, retire and release in correct order. Retire restored live-vault key files for staged/released objects after verified recovery.
- `c3t init-durable`, `c3t continuity-check`, `c3t-lab init --anchor-root`; test all seven witnesses restarting after mint.
- Exhaustive bounded continuity model and real process crash/rollback tests, including deliberate negative counterexamples.
- Preserves v0.8 wire domain, money policy, all previous source/tests/archive. Hardware non-exportability and physical anti-rollback remain open.

## 0.8.0a1 — Research alpha

- Integrated single-input asset ledger, serial emission object and exact 20 C3T / 420420 rounds / 300 second monetary defaults.
- Native volatile seal keys with guarded allocation, mandatory memory locking, explicit zeroization and native target-buffer verification; signature domain restriction and final-value binding.
- Durable commit/receipt staging, idempotent seal replay and recovery of an interrupted coordinator's commit proof; actual abrupt-exit regression tests.
- Five-of-seven child commitments (instead of requiring all seven live); no automatic threshold downgrade. Invalid Byzantine replies cannot poison an honest collected quorum.
- Signed TAP and certified coin/mint single-slot handoff; mint handoff retains epoch and zero issuance. Cross-branch malicious key reuse becomes evidence rather than order-dependent rejection.
- Local bounded TCP RPC, proof relays, native-memory diagnostic, manual lab CLI, pending proposal journal and automated smoke tests.
- Preserved earlier prototypes/results; explicit research gates, sources, tests and counterexamples. No mainnet support.

## v0.12.0a1 — public capacity-constrained admission

- Preserve the available v11 PQ working tree and earlier research archives.
- New opt-in v12 genesis, fixed mint roster, one replacement per 288 finalized rounds, candidate/payout proofs, direct old-seat endorsements, mature sponsor threshold, and historical key reuse rejection.
- Admission proof included in independently verified ledger core; no private local policy bypass in v12. Successor readiness and old BFT finality retained.
- Older coin migration only to a newer certified registry, with owner consent and old/new quorums; registry dependency-aware merge.
- Bounded signed RPC delta ingestion, paged history and recovery evidence; no mandatory HSM/TPM.
- Offline candidate/application/endorsement/assembly tooling, deterministic attack model and new regression tests. No automatic identity claim or mainnet release.

## v0.12.0a1 — external eligibility research supplement

- Separate threshold ML-DSA operator credential experiment; 15 tests, including alias and conflicting-snapshot counterexamples. No ledger integration or claimed permissionless admission.
- Documented indistinguishability of common versus independent controllers and explicit alternatives to incumbent trust.
