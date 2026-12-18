# Size limits before any scaling (SCALE-001)

*English version of [SKALIERUNG.md](SKALIERUNG.md). If the two differ, the German file is the reference.*

State: 2026-12-18, branch `dev`. Current working state: [TODO.md](../../TODO.md), IDs SCALE-001a–i. All numbers
are measured with real ML-DSA-65 or derived from the code; reproduction at the end.

## 1. Result in brief

1. **Geometry.** Classic Q7 requires 7 × 4 seats. Adaptive Q7 accepts larger geometries at creation.
   Release requires a successful end-to-end run for each geometry (SCALE-001g).
2. **Delivery acknowledgments:** the previous calculation (5, 2, 1, 1, 0, 0 tasks at 28, 56, 84, 140, 196, 308 seats)
   is confirmed, also with real, canonically encoded and signed messages. The default `full_task_limit = 4` is only
   allowed up to 28 seats; the genesis rejects it from 56 seats.
3. **Heavier than expected:** already **a single signature list** over all seats takes 2,042,965 bytes at 308 seats,
   i.e. 97.4 % of the whole 2 MiB frame. From about 316 seats a complete certificate no longer fits into one message.
   A delivery receipt with only the minimum number T = 206 acknowledgments needs 1,373,201 bytes, more than the half
   frame the genesis reserves for receipts. Larger geometries therefore need a transport format for
   **certificates**, not only for receipts.
4. **Heal planner:** full enumeration is replaced by an exact method (section 4). 7 × 44 takes milliseconds instead
   of 45^7 = 373,669,453,125 steps.

## 2. Measurement with real messages (SCALE-001b)

Tool: [tools/v32/scale_limits.py](../../tools/v32/scale_limits.py), result:
[research/v32/scale_limits.json](../../research/v32/scale_limits.json). Fresh disposable keys per size; the receipt
has exactly the fields that `core.rewards.delivery` checks (`op`, `content`, `signature`,
`acknowledgments = [[seat, sig], …]`). T = N − ⌊(N−1)/3⌋.

| Seats N | T | Receipt with T acknowledgments (bytes) | Receipt with N acknowledgments (bytes) | Receipts per half frame (T / N) | `delivery_task_bound` | Signature list with N entries (bytes) |
|---:|---:|---:|---:|---:|---:|---:|
| 28 | 19 | 132,830 | 192,527 | 7 / 5 | 5 | 185,725 |
| 56 | 38 | 258,857 | 378,251 | 4 / 2 | 2 | 371,449 |
| 84 | 57 | 384,884 | 563,975 | 2 / 1 | 1 | 557,173 |
| 140 | 94 | 630,305 | 935,423 | 1 / 1 | 1 | 928,621 |
| 196 | 131 | 875,726 | 1,306,871 | 1 / 0 | 0 | 1,300,069 |
| 308 | 206 | 1,373,201 | 2,049,767 | 0 / 0 | 0 | 2,042,965 |

The analytic bound `(N+1)·(2·3309+144)+256` lies above the measured value in all cases
(`analytic_is_upper_bound_of_measurement = true`), so it is safe. One entry `[seat, sig]` costs about 6,633 bytes,
of which 6,618 bytes are the hex signature. Compact seat references (bitmap instead of seat name) therefore save at
most about 0.2 % and do not solve the problem.

## 3. Further fixed limits (SCALE-001d)

| Constant | Location | Value | Conflict with large geometries |
|---|---|---:|---|
| `MAX_SEATS`, `MAX_REGIONS` | `core/quorum.py` | 64, 16 | The 64-seat limit applies to the other rules. Adaptive Q7 checks its own geometry. |
| `Q7_SHAPE`, `REGIONS`, `MAX_N` | `core/quorum.py`, `core/aq7.py` | Q7: 7 × 4; AQ7: 7 × n for n = 4, 8, …, 804 | Geometry validation allows up to 5,628 seats. Operation and reconfiguration require separate verification (SCALE-001g, Q7-003a). |
| `MAX_WIRE`, `MAX_FRAME`, `MAX_BODY` | `core/codec.py`, `node/transport.py`, `http.py` | 2 MiB | complete certificate too large from ≈ 316 seats |
| Genesis in the message codec | `core/genesis.py` | 2 MiB | The canonical fingerprint input with signed declarations measures 1,782,539 bytes at 56, 2,673,093 at 84, 3,563,711 at 112 and 4,454,335 at 140 seats. AQ7 hashes the same bytes per declaration, stores large genesis files as individual records and serves up to 16 declarations per API page. |
| `DECLARATIONS_PER_PAGE` | `core/genesis.py` | 16 | The wallet verifies the full pinned fingerprint before replacing the cache. |
| `MAX_ITEMS` | `core/codec.py` | 16,384 | not critical for signature lists, but a limit for registry lists |
| `MAX_TASKS`, `MAX_ROSTER` | `core/rewards.py` | 8, 64 | genesis roster list at most 64 |
| `delivery_task_bound` | `core/rewards.py`, check in `core/genesis.py` | see table | default 4 not allowed from 56 seats |
| `MAX_SNAPSHOT` / `LIMIT` | `heal/manifest.py`, `heal/service.py` | 64 MiB | Every issued coin is in the snapshot with its own commit certificate (`ledger.coin_record`). The signature list with T entries alone measures 126,028 bytes at 28 seats and 1,366,399 bytes at 308 seats; so at most 532 or 49 coin decisions fit into 64 MiB before checkpoints are refused (HEAL-001b, HEAL-001d) |
| `MAX_INDEXED_SNAPSHOT` | `heal/manifest.py` | 256 MiB | Versioned Merkle layout in the file-backed experiment. Live fetching uses the 64 MiB layout (HEAL-001b). |
| `GEOMETRY`, `require_geometry` | `heal/manifest.py` | fixed 7 × 4 (19/5/3) | Heal manifests only for 28 seats (HEAL-001e) |
| Snapshot key table | `snapshot.py` | 16,384 keys, 256 rows per configuration | check with many configurations |
| `MAX_BUFFER_PER_INSTANCE`, `MAX_BUFFER` | `consensus/engine.py` | 64, 8,192 | The general future buffer holds 64 messages per instance. Early signature-checked AQ7 registry COMMITs also get one slot per seat. Both paths share the 8,192-message limit (SCALE-001i). |
| `service_pool_max` | `core/params.py` | 1,024 (max. 65,536) | PAY-001c: qualification only reachable up to 2,073 members |
| `VERIFY_CACHE_MAX` | `core/pq.py` | 65,536 | sufficient |
| `MAX_PENDING_COIN_BYTES` | `node/logic.py` | 4 MiB | check as soon as certificates get larger |
| `SEEN_MAX`, `BOOK_MAX` | `node/p2p.py` | 100,000, 2,000 | address book too small for > 2,000 peers |

Wallet, explorer and operator UI have no hard seat limit, but show lists without pagination (UX-001).

The wallet builds large genesis documents from the API response and declaration pages. It verifies
signatures and the pinned fingerprint before replacing its local file atomically. A local daemon
served an 84-seat genesis without a running guardian quorum. The single download and verification
took 1.244 s and the local file occupied 2,681,011 bytes.

## 4. Efficient Heal planner (SCALE-001c)

`heal/geometry.py::plan_counts` determines, for an assignment (copies `c_r`, at most `b_r` withheld per region), the
worst number of readable regions over all online vectors that the rule accepts. Previously all `∏(n_r+1)` vectors
were enumerated.

**Theorem.** If the rule is monotone (additional signers never turn acceptance into rejection), it suffices to
consider the two values `o_r ∈ {min(n_r, u_r), n_r}` per region, with `u_r = n_r − c_r + b_r`.

*Proof.* Region r is readable exactly when `o_r > u_r`. The readability bit is a monotonically increasing step
function of `o_r`. If in an accepted vector `o_r` is replaced by the largest value with the same bit, the target value
stays the same, and acceptance is preserved by monotonicity. So the minimum is attained on the grid of the two values.
For the witness (lexicographically smallest accepted vector with this minimum) the smallest value is chosen position
by position for which an accepted continuation with at most the minimum exists; the same argument checks this
existence exactly on the remaining regions. □

Effort: at most `2^m` acceptance checks for the minimum and `Σ(n_r+1)·2^(m−r−1)` for the witness (7 × 44: about
5,700). Monotonicity of the shipped rules `dual` and `q7` is checked exhaustively in
`tests/v32/test_heal_planner_scale.py`; result and witness are identical to the reference `plan_counts_reference` for
7 × 4 (q7, dual) and further dual geometries. For 7 × 44 and 7 × 120 with a test-internal model of the adaptive rule
(not the consensus rule; that belongs to Q7-003) a plan takes 2 and 9 ms respectively. A future rule must be
monotone, otherwise the method does not apply; the test `test_shipped_rules_are_monotone` is to be extended for it.

## 5. Draft: bounded format for large receipts (SCALE-001e)

Constraints: remove no check, no blanket higher limits, all signatures needed for the decision must be present and
checked, the compensation semantics stay ("only a delivery confirmed by a double quorum is paid, at most once per
round and member"). ML-DSA-65 has no standardized signature aggregation; home-made aggregation would be a new
primitive and is excluded.

| Variant | Size per round at 308 seats, 4 tasks | Assessment |
|---|---:|---|
| A status quo: every receipt carries its own acknowledgment quorum | ≥ 4 × 1.37 MB | does not fit |
| B common signed batch: guardians acknowledge the Merkle root of all deliveries of the round once | 4 × 6.8 KB + 1.37 MB | saves a factor of 4, but does not fit into the half frame |
| C compact seat references (bitmap) | −0.2 % | ineffective |
| D separately transmitted, verifiable receipts: the round only carries the digest of the acknowledgment set; receipts are distributed as separate, bounded objects and fully checked before voting | round: 4 × 6.8 KB + 32 B; receipts separate | fits; needs an availability rule |
| E bounded partial messages for certificates (chunking with index and total digest) | ≤ 1 MiB per part | needed for every certificate from ≈ 316 seats |

**Recommendation:** D for delivery acknowledgments combined with B (one acknowledgment per round instead of per
receipt) and E as a general transport for certificates. Rules for the research profile (SCALE-001f):

1. A guardian only votes for a round if it fully holds the acknowledgment set for the digest and has checked every
   signature (no decision on incomplete receipts).
2. Parts carry `(total_digest, index, count)`; `count` is bounded above by the geometry, duplicates and foreign
   indices are discarded, the order of reconstruction is fixed by the seat order (deterministic).
3. Memory limit: at most one open reconstruction per round and source; discarded after the round expires; restart via
   a renewed request by digest.
4. Binding to the genesis profile and configuration digest as with Q7; old profiles keep their bytes.

Open questions the implementation must answer: availability when a minority withholds receipts (liveness, not
safety), and measurement of the additional round latency.

## 6. Reproduction

```sh
PYTHONPATH=src python tools/v32/scale_limits.py --out research/v32/scale_limits.json
python -m pytest -q tests/v32/test_scale_limits.py tests/v32/test_heal_planner_scale.py
```

## 7. SCALE-001f · Separate delivery receipts in the AQ7 lab

`python -m pytest -q tests/v32/test_delivery_batch.py tests/v32/test_cert_parts.py`

The local allocation from certified state and the operator list are trusted inputs. Every operator still signs the
original custody message. The guardians check all receipts and jointly confirm the sorted list including signatures,
chain, epoch view and allocation. The count is bounded by MAX_TASKS. The lab checks the complete certificate with the
transport from SCALE-001h. Only confirmed operators are returned. Removing an entry requires a new confirmation.

The list alone does not guarantee inclusion of all receipts delivered in time. Open are the choice between competing
subsets, data retrieval on failure and the registration of a dedicated genesis profile. A lab test uses the
allocation from certified registry state and compares individual receipts with the common AQ7 certificate for full
and partial delivery. The verified operators flow through a test adapter into the same registry settlement.
Accounts, budget and state match byte for byte. Skipped receipts receive no payment.

The domain prepared for the registry, `OMUNTA/v32/registry/custody-batch/1`, binds the genesis fingerprint, the
digest of the current AQ7 configuration, the digest of the certified allocation, and the count and digest of the
custody receipts in canonical order. Verification expects the genesis fingerprint and the configuration from local
state. The previous epoch view stays a separate lab domain. Only `v32-aq7-delivery-batch` accepts the new format in
certified registry rounds. It uses the AQ7 parameter set and can still process rounds with conventional individual
receipts. The independent reserve checker replays compensation from both receipt forms. Received finished batches can
use the existing `full_delivery` path. Per slot at most one checked candidate is held, for the current and the
immediately next slot. SQLite stores it until the next certified registry step. The proposer can use a batch if it
covers all locally known individual receipts of the slot. In the
[process run with 28 guardians and two full nodes](../../research/v32/scaling/process-delivery-batch.json)
the two fragments and their common confirmation were produced from the certified allocation with the probe's
disposable keys. The probe submits the finished receipt to a full node. Both deliveries were certified and paid in
step 1. All processes agreed over the checked history, and the money supply was preserved. The batch measures 199,270
bytes compared with 384,945 bytes for two individual receipts with the same 28 signers each. Reproduce the pre-signed test with
`python tools/v32/process_delivery_batch.py`.

The collector processes at most one signature per seat and emits a sorted
batch when it reaches the first quorum. Each valid signature increments one
of seven regional counters before evaluating the AQ7 predicate.

For automatic collection, the view-zero leader offers the deliveries it
observed in sorted order. Other guardians acknowledge only fragments they
observed and verified. A 30-process run certified both deliveries through
this path in step 1. A timely initial delivery uses batch acknowledgments.
After three seconds, or close to the round deadline, the full node can
request individual acknowledgments if its batch is still missing. Fallback
traffic was checked in a [two-run comparison](../../research/v32/scaling/process-delivery-batch-fallback.json).
At the sample after step 1, guardians had sent zero individual acknowledgments
with the coordinator online and 54 with it offline. Both runs paid both
deliveries and conserved supply. Partial messages for larger certificates
remain to be integrated.

Run `python tools/v32/process_delivery_batch.py --automatic` to reproduce the
[automatic run](../../research/v32/scaling/process-delivery-batch-automatic.json).
Its batch contained 19 signatures and measured 139,591 bytes. All processes
agreed on the certified history and preserved the monetary supply to the atom.

## 8. HEAL-001b · File-based encoding

`omunta.heal.stream.encode_file` encodes a stable snapshot file into a new fragment directory. The function processes
up to 4 KiB per row at a time and produces the same MSR or RS layout including digests as the previous in-memory
codec. `restore_file` checks five files against a previously authenticated manifest. The reconstructed snapshot only
replaces the target by renaming after the whole digest has been checked. On error the previous target is preserved.
Existing fragments can be reused on a repeated call.

`python -m pytest -q tests/heal/test_stream.py` compares the fragment bytes of both codecs, reconstructs more than
64 MiB with two missing regions and checks aborts and damaged fragments. On receipt the node checks the fragment file
against the attested layout before the exchange. When sending an MSR helper piece it reads at most one chunk.

On recovery the node downloads five regions into files and computes the snapshot file from them in stripes. On a
retry it checks every existing piece against the chosen layout and downloads only missing or damaged pieces again.
The reconstructed file is handed to the staging import after the total digest has been checked. On `17d7e4f` eight
guardians each restored five fragments after deleting their ledgers in the 29-process run. Participation was released
49.74 s after the restart. The common ledger state was reached after 80.72 s.

The proposer now serializes into a file, encodes the fragments in stripes and sends them chunk by chunk. A byte
comparison checks the snapshot file, the seven fragments and the signed layout against the existing format. Snapshot
state and JSON decoding still need memory proportional to the state. The 64 MiB limit still applies to the existing
peer format.

## 9. SCALE-001i · Early commit votes

The status API outputs `future_buffer_peak` as the highest measured occupancy in messages and
`future_buffer_dropped` as the cumulative discards since process start. The process probe summarizes the values of
the running guardians per phase. A full buffer creates no instances for discarded messages. The upper limits of 64
and 8,192 messages still apply. The process probe plans separate P2P and API port ranges even for networks with more
than 95 guardians. The planning test covers 112 guardians and two full nodes.
A [run with 84 guardians and one full node](../../research/v32/scaling/process-aq7-84-startup.json)
started all 85 daemons in a shared four-core environment. Control API samples
were missing after the startup deadline. At the final inspection none of the
85 local ledgers held a certified step. The probe now fails explicitly at
the startup deadline and stops the daemons with a shared shutdown grace period.

A [56-seat probe](../../research/v32/scaling/process-aq7-56-startup.json)
at `586f797` had one certified step in all 57 ledgers at the sample. It did
not reach the three-step startup criterion within 600 seconds. Both trials
ran on a shared lab host.

The wallet rebuilds the genesis from the API header and declaration pages,
verifies signatures and the pinned fingerprint, and installs the local file
atomically. In one run a real local daemon served an 84-seat genesis while the
guardian processes were offline. Download and verification took 1.244 s and
the wallet cache measured 2,681,011 bytes.

In the test the AQ7 collector receives all validly signed commit votes before its local context for the instance
becomes available. At 56 seats all votes go into the buffer and the certificate arises when the buffer is flushed. At
84 seats only 64 votes stayed in the old buffer, but in the measured arrival sequence they sufficed. At 112 seats 64 votes
stayed, below the flat threshold of 75. A certificate required additional
votes to be delivered again.

The collector now holds at most one authenticated early registry COMMIT
vote per eligible seat of the current AQ7 configuration. Identical retries
reuse the same entry. Once the simulated host makes the context available,
the collector certifies at 56, 84 and 112 seats without redelivery. The
global budget of 8,192 messages and the regular quorum remain in force.
Once the ledger advances past an instance, the next tick releases its entries.

`python -m pytest -q tests/v32/test_future_votes.py` runs these cases with the real consensus machine and a simulated
host. End-to-end latency additionally depends on delivery between peers.

The repeat run on `173bbfd` used indexed assignment. It processed
20 real acknowledgments in a 146,222-byte batch. The registry paid
for two deliveries.
[Raw output](../../research/v32/scaling/process-delivery-batch-indexed-assignment.json)
