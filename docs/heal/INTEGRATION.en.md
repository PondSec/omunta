# Omunta Heal · Integration into the daemon (branch dev-quorum)

*English version of [INTEGRATION.md](INTEGRATION.md). If the two differ, the German file is the reference.*

State 17 December 2026 · base Omunta 0.24.0 (dev `cc9536c`, identical with the patch starting point `8f34976`) ·
protocol name `OMUNTA/v0.19` unchanged · private test network, no real balances

This document describes what was implemented in the regular daemon compared with the imported research patch
(`omunta-integration.patch`, commit `b2a6618`), which assumptions apply and where the limits are. Measurements and the
status table are in [STATUS.en.md](STATUS.en.md), operation in [BETRIEB.en.md](BETRIEB.en.md).

## 1 · Protocol boundaries

**Profile.** Everything runs in the `[heal]` section of `node.toml` and is off by default (`enabled = false`). Without
the profile the daemon does not even create the directory `heal/`, and the hello packet is byte-identical to the
previous state.

**Capability negotiation.** The existing authenticated hello (`node/transport.py`, ML-DSA-65 bound to the TLS
certificate) carries an optional field `info.caps`, for example `["heal/2", "snapshot-keytable-v1"]`. Old peers only
check `info` for type and size (at most 4096 bytes) and ignore the field. `P2P.peer_caps` reads at most 16 entries of
at most 32 characters each. Heal messages are only sent to sessions that announced `heal/2`, and only accepted from
them. A peer without the capability never receives a heal message. If it sends one anyway, it ends up in
`NodeLogic.handle` and is discarded like any unknown type. The compact snapshot format (`snapshot-keytable-v1`) is only
announced with `compact = true`. In the first integration state the operating mode distributes only the format
`omunta-snapshot-v1`.

**Unchanged.** `MAX_WIRE` (2 MiB), the canonical encoding (`core/codec.py`), all check paths for register and coin
records, the consensus protocol and the thresholds. Fragments travel in pieces of 256 KiB (hex-encoded at most 512 KiB
per message).

**Messages.** `heal_propose`, `heal_sign`, `heal_store`, `heal_ack`, `heal_stored`, `heal_release`, `heal_get_latest`,
`heal_latest`, `heal_get`, `heal_part`. Every acceptance checks field types, lengths and hashes. Signatures are always
checked against the registry configuration, and responses are assigned to the session whose P2P key belongs to the
seat according to the registry.

## 2 · Signature roles and canonicalization

The guardian key stays exclusively in the `Signer` (`consensus/signer.py`). There is still no method for arbitrary
bytes there. New are three narrowly typed, domain-separated methods (domain `OMUNTA/HEAL/2`):

| Method | Signed message | Permanent rule |
|---|---|---|
| `sign_checkpoint(body, local)` | `[DOMAIN, "manifest", chain, pin]` and the existing state attestation `[OMUNTA/v0.19, "state-attestation", …]` | `body` must match the locally computed facts field by field. At most one pin per (configuration, step), stored in `heal_manifests` before the signature leaves the module |
| `sign_storage_receipt(…)` | `[DOMAIN, "stored", chain, pin, seat, region, layout, fragment hash, nonce, expiry]` | only called after durable writing (fsync, atomic rename) and complete read-back with hash check |
| `sign_links(…)` | `[DOMAIN, "links", chain, configuration, seat, sequence, time, links]` | sequence stored in `meta` and strictly increasing |

The lab callbacks of the patch (`Holder(sign=lambda m: pq.sign(seed, m))`) stay limited to `heal/service.py`, the
labs and the tests. The daemon does not call them. The replacement lab aborts as soon as it does not run under
`accelerated-test` (`manifest.replacement_path`).

**What the manifest body binds.** Network, configuration digest and version, step, certified head, root of the
register state, digest of the coins created by the register, digest of the complete configuration rows, predecessor
pin, budget `b` and the geometry `7x4:19/5/3`. These are quantities that every honest node computes identically from
its own certified ledger at step `N` (`manifest.local_facts`).

**What it does not bind.** The snapshot bytes. Coin decisions travel as individually certified records. Their order
and the concretely chosen signature subsets of the QCs differ between nodes. Each of these encodings restores the same
register state, and every coin record is checked again on import. The fragment assignment (layout) is a second,
separately checked object. Competing proposals therefore lead to **identical** manifest bodies and do not split the
vote. They can only offer different layouts of the same pin, and the release certificate chooses exactly one. The
predecessor is the pin of the newest **released** checkpoint below `N` that the node holds checked. A co-signer only
accepts a different predecessor if it holds this bundle checked itself and all state fields match exactly; removing a
predecessor is not possible. An earlier version derived the predecessor from facts held only in memory. In the
21-pair run this led, after several restarts, to permanently different lineages and no manifest quorum any more (log
under `research/heal/process/all-pairs-attempt1-failed/`). Fixed, with a regression test. The digests of the
configurations are now always formed over the written-out rows. So a snapshot in table format has the same
attestation as in the standard format. Nothing changes for `omunta-snapshot-v1`.

Tested: the same pins with reversed coin order and another valid signature subset, different layouts with the same
pin, canonical bytes independent of the local coin history, rejection of a second pin for the same step also after a
restart (`tests/heal/test_operational.py`).

## 3 · Storage, replication and freshness

**Flow of a release.** At every step `N` with `N mod interval = 0` every guardian computes the facts. The proposer is
the first seat in the order `H(DOMAIN, "proposer", chain, N, seat)`, after `3 × round_seconds` without release the
second. It exports the snapshot in the same tick (memory copy under `ledger.mu`, no input or output). Encoding and
layout are produced in the worker thread. It then collects manifest and attestation signatures. A guardian that has
not reached step `N` yet remembers the proposal (at most 8) and responds as soon as it has certified the state itself.
With 19 votes in 5 regions the seven fragments are distributed piece by piece to all four seats of their region. Every
holder checks the manifest quorum, the layout and every piece, writes, syncs, renames atomically, reads back and
acknowledges. Only when the assignment rule is met does the release bundle come into being (manifest, signatures,
attestations, layout, receipts, anchor record). Incompletely stored checkpoints are held back, and there is no bundle.

**Replication instead of a single index.** Every node with the profile, including a full node, fetches the bundle once
(announcement `heal_release {pin, step}`, then retrieval) and stores it under `heal/bundles/<pin>.json`. These files
are the source. `heal/index.db` is only a cache. If it is missing or damaged, it is rebuilt from the bundles at start,
and a damaged file moves to `heal/quarantine/`. This is tested, and in the process run the index of a holder was
deleted.

**Freshness.** A node that is recovering asks all heal sessions for their newest pin. It requires answers from a
double majority of **other** seats (19 votes, 5 regions with 3, from the registry) over authenticated sessions. The
chosen pin must be valid and reach at least the tenth-highest reported step number, because with at most nine faulty
seats an honest reporter then lies on or above it. An isolated valid old pin is not enough. Without a fresh quorum the
node waits as an observer.

**Configuration change.** In the first integration state the fixed geometry 7×4 applies (`manifest.require_geometry`).
A bundle is only valid under exactly the current configuration. If the configuration changes, a new chain with
`previous = null` is started. The proof of the change is the certified register records of the ledger itself. A
configuration chain across bundles is open.

**Assignment rule.** `c_i ≥ 2 + b` in every region and the exhaustive check `geometry.plan` over all reachable double
quorums. With `b = 0` two copies per region suffice, with `b = 1` three and with `b = 2` four. The daemon always
distributes to all four seats. The thresholds are never lowered on failures. Five of seven fragment types suffice for
reconstruction. With fewer than five the node refuses the release from this set.

**Retention.** `Store.gc` keeps at least the two newest released bundles including fragments and only deletes older
ones after a newer bundle has been checked and stored. Unreferenced remains of aborted attempts are removed, but only
after 15 minutes, because a fresh directory can belong to a release still in transit (releases can arrive in a
different order). The ledger itself deletes no history in Omunta. Register, coin and handover data since the last
checkpoint stay in the ledger of all nodes.

**Receipts.** They are time-bound (`RECEIPT_TTL` = 1 hour, expiry in the signed message). Every `audit_seconds` the
audit reads the node's own fragment of the newest bundle completely and checks the hash. Before that it reads a random
piece at another holder of the region and checks it against the piece hash in the layout (remote read probe instead of
self-report). If the own fragment is damaged or missing, the node repairs in this order: a complete copy from its own
region, otherwise partial-block repair with one half each from six helpers in the other regions (`msr-halves`, 40 %
less data than five full fragments), otherwise five full fragments (`rs-five`). Method and fetched bytes are in
`/v1/heal` under `last_repair`. In the process run (case 7) this was measured for real.

## 4 · Fetching, payments during repair

- **No lock, no event loop blocking.** Network waits run as asynchronous tasks. File work, hashing, encoding and the
  staging import run in `asyncio.to_thread`. Only the memory copy of the snapshot in the tick of the checkpoint step is
  under `ledger.mu`.
- **Priority.** Heal frames have the lowest priority 2 in `Conn.enqueue` and their own budget (at most 1 MiB and 64
  entries per connection). Votes (priority 0) and payments (priority 1) are unaffected. Repair bytes have their own
  token bucket (`repair_rate_mib`). With a full queue the sender waits (backpressure) instead of discarding.
- **Network transfer instead of directories.** `fetch_fragment` fetches piece by piece with a time limit, checks every
  piece and then the fragment. `fetch_five` starts one task per region, sorts the holders of a region by locally
  measured response time, switches to the next source on errors, timeouts or connection loss and stops as soon as five
  checked regions are available. A timeout only counts as a failure of one source. It proves nothing about keys.
- **Never distributed:** a private key, a signature journal or wallet data. A test checks that no seed appears in the
  snapshot.
- **Link reports.** `routes.Map` with signed, short-lived reports and Dijkstra stays in the lab as a comparison
  (`tools/heal/discovery.py`, 6,300 synthetic scenarios). The daemon uses direct parallelism with locally measured
  response times. Route data change neither region nor weight nor admission. No OSPF or BFD packets are sent.

## 5 · Start path of daemon and signer

Trust assumptions implemented in the code (`heal/resume.py`):

1. **First initialization is explicit.** `keys.write_key(…, "guardian")` creates `signer.init` next to the key. Only
   with this marker, and only if the key has never signed in the local certified history, is a new journal created.
   The marker is then deleted.
2. **A missing, empty, reset (without identity row) or damaged journal** never silently creates a voting signer
   (`Signer(create=False)` raises `SignerLocked`). The node runs as an observer.
3. **An existing journal starts locked.** Every signature except the repetition of an identical vote already in the
   journal is technically blocked until the gate opens. A locked signer has no duties.
4. **Gate.** Status responses from a double majority of other seats over authenticated sessions (at most 30 seconds
   old). The ledger must reach the tenth-highest reported step. Then the journal is checked against the certified
   history: every certified commit vote of this seat must be present as a row, and no journal row may contradict a
   certified value. With gaps or contradictions the node stays an observer. Where the geometry allows no quorum without
   the node's own seat (mini devnets), only the local check applies.
5. **After ledger loss** (the ledger file is missing, or a recovery job has not finished yet, also after a crash in the
   middle) `signer.fence` is additionally required, a declaration by the operator that the old instance is permanently
   stopped. After opening, a floor for register votes (no vote up to the fresh step) and a quarantine for coin votes
   apply.

What this does not achieve: a journal restored from an old backup whose missing votes were never certified cannot be
recognized locally. The floor and the quarantine only limit this window. That is why rule A3 stays: never restore
journals from backups; when in doubt admit a new key regularly. The system cannot technically exclude a second running
instance with the same key on another machine. The fence declaration covers that.

## 6 · Recovery (case 2)

1. Start without a ledger, with the journal preserved and a fence file. The signer stays locked, register sync pauses,
   a job is created in `heal/job.json`.
2. A fresh quorum is queried, the bundle fetched and checked, and five regions are fetched in parallel.
3. In the worker thread the data are decoded, checked against the manifest and imported into a new path
   `heal/staging/<pin>/…`. Then the ledger is closed, reopened (complete replay and re-check) and compared: head,
   register root, issued coins with transaction IDs, UTXOs, open and failed multi-input transactions, fees, reserves
   and money supply (`ledger_view`). Only then does the job become `staged`.
4. A real process restart follows (`os.execv`). Before the ledger is opened, `Store.apply_staged` swaps in the checked
   staging ledger atomically and puts the previous one into quarantine. The swap is idempotent.
5. The ledger fetches the rest via the existing P2P sync from any peers. A central full node is not needed. The gate
   opens after the check, the job becomes `done`. The audit restores the node's own fragment.

A crash in any state is repeated or continued at the next start (case 4, checked for real).

## 7 · Permanent loss

A seat without a valid journal stays locked (case 3, checked for real). It only comes back via the replacement path
of the **profile actually in use** (`manifest.replacement_path`). Under `accelerated-test` that is the lab driver
(`replace_lab.py`, one machine holds the test keys). Under `v24-open` and `v24-objective` service qualification,
application with a service proof, election, handover and READY certificates apply. The lab driver is refused there.
Keys, votes or mandates never arise from fragments. Old keys are no longer in the configuration after the successor is
activated. A real multi-process replacement under a v24 profile was not carried out.

## 8 · Sybil limits

The existing checks in `ocgp/state.py`, `ocgp/security.py` and `core/quorum.py` are unchanged. Newly tested
(`tests/field/test_sybil_bounds.py`):

| Statement | Limit |
|---|---|
| Smallest quorum | 19 seats in 5 regions |
| Smallest conflict set (two quorums) | 10 seats |
| Smallest blocking set | 6 seats (2+2+2 in three regions) |
| Two complete regions (8 seats) | can neither certify alone nor block |
| Three complete regions | can block |
| Time to blocking, conflict and sole certification with B assumed admissions per election without removal | ⌈6/B⌉, ⌈10/B⌉ and ⌈19/B⌉ elections (upper bound in the worst case) |
| One service proof | at most one open application or membership, no use without a key |
| Separate proofs of the same operator | are accepted; this is not detectable |

Free keys, IPs, locations or self-reports do not prove different persons. The system is **not** Sybil-resistant. The
numbers are seats and elections, not persons.

## 9 · Comparison

`tools/heal/compare.py` computes in bytes, with the same fault budget (every reachable double quorum must be able to
read, `c = 2 + b`) and the same hardware:

- **Full replication:** storage `7·c·L`. Three regions also suffice for the same guarantee (`3·c·L`), because at most
  two regions are without a local majority. Read `L`, single repair `L`.
- **5+2 full reconstruction:** storage `7·c·128w ≈ 1.4·c·L`. Read and single repair `640w` each.
- **Partial-block repair (MSR):** same storage, single repair `384w`, i.e. 40 % less helper data.

Audits (local read of the own copy, remote samples) and catching up on register records after the checkpoint are added
equally in all three methods. The table is in STATUS. Measured values from the process runs are shown separately
there.

For context, separated by fault model and without a speed comparison:

- **GeoBFT** (Gupta et al., VLDB 2020): Byzantine faults within each cluster, clusters themselves stay available. The
  goal is throughput through local voting. Failure of whole regions is not the model studied.
- **ORION** (arXiv 2504.21410): explicitly treats the failure of whole clusters. This is closest to Omunta's question,
  but with a different protocol and different assumptions.
- **DispersedLedger** (Yang et al., NSDI 2022): asynchronous BFT with data dispersal through erasure coding to even out
  bandwidth fluctuations. Running blocks are encoded, not checkpoints with a regional assignment rule.

Whether coupling quorum-dependent storage release with safe restart brings measurable advantages is open. No claim of
novelty or superiority is made.
