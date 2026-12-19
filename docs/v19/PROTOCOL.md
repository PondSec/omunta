# C³T Cash protocol v0.19 (`C3T/v0.19`)

Status: normative description of the code in `src/c3t/` at version 0.19.0.
Where this text and the code differ, the code is authoritative and the
difference is a documentation bug. Test units have no intended monetary value.

## 1. Encoding and identifiers

* **Canonical encoding** (`core/codec.py`): JSON, ASCII only, keys sorted,
  no whitespace, integers only (|x| ≤ 2^63−1), no floats, no duplicate keys,
  nesting ≤ 32, bounded sizes. Decoding rejects anything that does not
  re-encode to the same bytes.
* **Hash** `H(x) = SHA3-256(encode(x))`, hex. Every hashed or signed structure
  starts with the protocol tag `"C3T/v0.19"` and a domain string.
* **Chain id** = genesis fingerprint `H(["C3T/v0.19", "genesis", genesis])`.
  Every signed message contains it.
* **Key id** of a public key: `SHA3-256(public key bytes)`. Coin owners are
  key ids. Human-readable addresses: `"c3t" + key_id + checksum(4 bytes)`.
* Amounts are integer atoms; 1 C3T = 10^8 atoms.

## 2. Cryptography

| Use | Algorithm |
|---|---|
| all signatures (guardian, payout, P2P, owners, peer records) | ML-DSA-65, keys stored as 32-byte seeds |
| memos | ML-KEM-768 (64-byte seed) + HKDF-SHA3-256 + AES-256-GCM |
| hashing | SHA3-256, SHA3-512 |
| wallet file | scrypt N=2^15 r=8 p=1 → AES-256-GCM, AAD binds format and network |

Providers: system libcrypto ≥ 3.5 (ctypes, keys from seeds via `OSSL_PARAM
"seed"`) or pyca/cryptography ≥ 46. Startup self-test: sign/verify,
tamper rejection, KEM round trip and known-answer public keys for fixed
seeds. If no provider passes, the program exits. There is no classical
fallback. Both providers produce interoperable keys and signatures
(`tools/v19/pq_interop.py`).

## 3. Signed messages (`core/messages.py`)

| Message | Content after `["C3T/v0.19", tag, chain, …]` |
|---|---|
| `vote` | obj, step, parent, version, config digest, view, phase, value |
| `new-view` | obj, step, parent, version, config, view, highest prepare QC |
| `ready` | step, parent, value, new version, new config digest |
| `genesis-accept` | – |
| `probation-receipt` | step, value of the decided step |
| `claim` | operator id, nonce, outputs |
| `membership` | kind, operator id, H(body) |
| `application` | declaration body |
| `tx-owner` | txid |
| `peer-record` | {key, host, port, ts, role} |
| `p2p-handshake` | role, own cert fp, peer cert fp, own nonce, peer nonce |

Signers only ever sign these structures, never caller-supplied bytes.

## 4. Genesis

A genesis contains: `protocol`, `network`, `notice`, `params`, `geometry`
(regions → seats), `operators` (one declaration per seat), `start_unix`,
`nonce` (32 random bytes), `premine = 0`, `founder_allocation = 0`.

A declaration carries guardian, payout and P2P public keys, each with a
proof of possession (a signature over the declaration by that key), seat,
region, label, optional endpoint and declared dependency tags. Validation
requires: every seat filled exactly once, distinct keys, valid proofs,
premine and founder allocation 0, and a geometry whose exact
`min_conflict_keys ≥ 2`. Operators must compare the fingerprint out of band.

## 5. Parameters (`core/params.py`)

Fixed in every profile: initial reward 20 C3T, halving interval 420,420
slots, 8 decimals, reserve 46 % (available 54 %), recycling cap 20 C3T per
round, at most 2 rounds per `issued_at` slot, maximum supply
1,681,679,994,534,540 atoms (= 420,420 × Σ_{k=0}^{30} ⌊2·10^9 / 2^k⌋).
Emission ends after slot 13,033,019.

| Parameter | `testnet` (normative) | `accelerated-test` (bounds) |
|---|---|---|
| round_seconds | 300 | 1…300 (default 2) |
| lock_rounds (reserve period) | 51,840 | 1…51,840 (default 6) |
| probation_rounds | 51,840 | default 4 |
| recycle_rounds | 103,680 | default 12 |
| rotation_cooldown | 288 | default 2 |
| catchup_window | 288 | default 4 |
| max_clock_skew (s) | 20 | default 1 |
| inactivity_rounds | 8,640 | default 20 |
| min_reserve | 1 C3T | default 1 atom |

The profile is part of genesis and therefore of the chain id; nodes and
wallets show it.

## 6. Quorums (`core/quorum.py`)

For a geometry with n seats in m regions of sizes n_r:

* flat floor `F = n − ⌊(n−1)/3⌋`
* regional floor `R = m − ⌊(m−1)/3⌋`
* local floor per region `q_r = n_r − ⌊(n_r−1)/3⌋`

A signer set S is a **quorum** iff `|S| ≥ F` and at least R regions contain
at least `q_r` members of S. Thresholds derive from the fixed geometry:
vacant, retired or banned seats still count, so a smaller live set never
lowers what is required. `min_conflict_keys` (exact dynamic programme,
cross-checked by brute force) is the smallest number of keys that must sign
two different values for two quorums to exist; `min_blocking_keys` is the
smallest set whose absence prevents any quorum. Reference values: 16 seats
in 4 regions → F=11, R=3, q_r=3, conflict 6, blocking 4.

**v0.28, profile `v28-q7` only** (`docs/v028/Q7.md`): for exactly 7 regions
of 4 seats the genesis profile selects the rule Q7 instead of the dual
floor. With `s_i` the distinct eligible signing seats of region i, S is a
quorum iff `Σ s_i ≥ 19` and `Σ_{i≤5} max(0, s_(i) − 1) ≥ 8` over the five
smallest `s_(i)`. The rule is part of the geometry digest
(`["OMUNTA/v0.28/geometry", "q7", wire]`) and of the configuration wire
(`"quorum": "q7"`), hence of every config digest that votes, new-views,
READY, freeze reports and attestations sign. Dual configurations keep
their historical bytes. There is no "dual or q7" and no lowering after a
timeout. Reference values for 7 × 4 seats: Q7 conflict 10, blocking 8;
dual floor conflict 10, blocking 6.

A certificate (`certs.py`) is a list of `[seat, key_index, signature]` over
one message; it is valid iff the signers are distinct seats eligible in the
named registry version, signatures verify under the seat keys of that
version, and the seats form a quorum.

## 7. Transport

TLS 1.3 only. The server uses a self-signed Ed25519 certificate generated per
node; clients send no certificate. TLS key exchange uses the OpenSSL default
groups, which include the hybrid X25519MLKEM768 on OpenSSL ≥ 3.5. After TLS,
each side sends a fresh 32-byte nonce, then an ML-DSA-65 signature by its P2P
key over `p2p-handshake(chain, role, server_cert_fp, "", own_nonce,
peer_nonce)`; the server certificate fingerprint binds the handshake to this
TLS session. A peer that fails the handshake is dropped.

**How post-quantum is this?** Authentication of peers is post-quantum (ML-DSA).
Confidentiality and integrity of the channel are post-quantum only if the
hybrid group was negotiated; with an older OpenSSL the channel falls back to
classical X25519 (the protocol messages are still individually ML-DSA
signed, so integrity of consensus data does not depend on TLS). The
Ed25519 certificate is never trusted for identity.

Frames: 4-byte length + canonical JSON, ≤ 2 MiB, token-bucket rate limits per
connection, bounded send queues (drop on overflow), at most 64 inbound and 8
per IP by default. Peer records must be signed, fresh (≤ 24 h, ≤ 5 min in the
future) and dialable (no loopback, link-local, metadata or private addresses
unless `allow_private`). The address book holds at most 16 entries per
network group (/16 IPv4, /32 IPv6); outbound dialing picks at most one peer
per group.

## 8. Consensus

Objects: the registry chain (`obj = REGISTRY`, steps 0, 1, …) and coins
(`obj = coin id`, step 0). Votes bind protocol, chain, object, step, parent
(registry head or coin digest), registry version, config digest, view, phase
and value.

Per (object, step) and view v:

1. NEW-VIEW: every guardian signs its highest prepare certificate.
2. Leader `H(["C3T/v0.19", "leader", obj, step, v]) mod |eligible|` proposes
   after a NEW-VIEW quorum: the value of the highest prepare certificate, or a
   fresh value.
3. PREPARE, PRECOMMIT, COMMIT votes, each justified by a quorum certificate of
   the previous phase. A guardian locks on precommit and only prepares a
   different value with a higher certificate.
4. A COMMIT certificate decides. Decisions are final.

**Signer rules** (persistent journal, checked before every signature):

* at most one signature per (object, step, view, phase);
* at most one COMMIT value per (object, step), across all views and
  registry versions.

**Liveness:** timeouts `base·2^min(v,4)`; view synchronisation when
`n − F + 1` seats are seen in a higher view. Below a quorum of live guardians
there is no progress; no timeout lowers any threshold.

An intact signer restart on `v28-q7` or `v32-adaptive-q7` can include its
own eligible seat when testing the startup quorum. Without it, that check
would require an external quorum even when the network needs exactly this
guardian to resume. The freshness target still uses only authenticated
peer steps at rank `n − flat + 1` from the highest (rank 10 at 28 seats).
The signer remains locked until the certified ledger has reached that target
and its signing journal agrees with certified history. A lost-ledger restore
still requires the independent peer quorum, fence, registry floor and coin
quarantine. Voting and finalization continue to use the configured quorum.

The future-message buffer creates an instance bucket only when a message
fits both the global and per-instance limits. The node status reports its
peak message count and cumulative number of messages dropped at either limit.
For AQ7, a future registry instance can also hold one early, authenticated
COMMIT vote per eligible seat of the current configuration. Identical
retransmissions share that entry. These votes use the same global message
budget and still go through normal consensus verification when the registry
instance becomes available.
If the ledger advances beyond a buffered instance without consuming its
messages, the engine frees that instance's entries on the next tick.

**Fresh-value checks** (only for values without a prepare certificate):
local slot window and clock skew for rounds, and no censorship of pending
valid evidence/claims the guardian knows about. Certified values are
re-proposed without these local checks so a view change can always finish.

## 9. Registry steps

A body is `{chain, step, parent, version, round, evidence[], fees[],
claims[], change}`; `value = H(["C3T/v0.19", "registry-step", body])`, new head
`H(["C3T/v0.19", "registry-head", chain, step, parent, value])`.
Application order: evidence → round → fees → claims → change. Any failing rule
rejects the whole body.

The opt-in `v32-aq7-delivery-batch` profile also accepts a `full_service`
object with `receipts` and `acknowledgments` in a round. Each receipt carries
the assigned operator's custody signature. The AQ7 acknowledgments sign a
single digest of the sorted receipts, bound to the genesis fingerprint and
the current configuration and assignment. The normal reward path credits
only the operators whose receipts the batch proves. A round can carry the
historical receipt list or one batch. The existing `full_delivery` message
can deliver an already signed `{slot, batch}` envelope on the opt-in profile.
The node keeps at most one candidate for each of the two intake slots. It
rechecks persisted candidates at startup and removes them when the registry
head changes. The proposer uses a batch when it covers all individual
receipts it would otherwise include for that slot.

In this profile the view-zero registry leader offers the sorted set of
delivery receipts it observed. A guardian rechecks the proposal against the
locally certified assignment and signs only if it observed each fragment.
The leader emits a batch after AQ7 and can offer a larger set as more
deliveries arrive. A timely initial fragment delivery requests the batch
path. A retry or a delivery close to the round deadline can request
individual acknowledgments, so the existing receipt path can still pay
when the batch coordinator is unavailable.

### 9.1 Emission round and time model

`slot = ⌊(t − start_unix) / round_seconds⌋`. A round names `slot` and
`issued_at` and must satisfy: `slot > last_slot`;
`issued_at ≥ last_issued_at`; `issued_at ≥ slot`;
`issued_at − slot ≤ catchup_window`; at most 2 rounds with the same
`issued_at`. Slots that are never certified are counted in `skipped_slots` and
are never paid later. Fresh rounds additionally need `slot ≤ local slot` and
`issued_at` within `max_clock_skew` of the voter's clock.

Service: the round carries signatures of eligible seats on the previous
step's COMMIT vote (or `genesis-accept` for the first round). Reward
`reward(slot) = 2·10^9 >> ⌊slot / 420,420⌋` (0 after 31 halvings) is split with
`shares(amount, slot, n)` (equal shares, remainder atoms rotate by slot). A
seat's share is credited to its earner (active occupant, or a candidate on
probation with a receipt) if it proved service; otherwise it stays
**unissued**. Every credit is split by cumulative rounding:
`locked += ⌊(earned_before + x)·46/100⌋ − ⌊earned_before·46/100⌋`. Locked
amounts mature after `lock_rounds` certified rounds (bucketed by
`max(1, lock_rounds // 180)` rounds).

### 9.2 Fees

A completion proof (the transaction plus a COMMIT certificate for every
input naming it) lets the registry absorb the fee once (absorbed txids are a
replay set). Fees are divided into per-seat fee backlogs and paid only to
active occupants that proved service in later rounds (54/46 again).

### 9.3 Recycling pool

The pool has no key. A conviction adds the confiscated locked reserve as a
tranche; each tranche vests per seat linearly over `recycle_rounds`
(`shares(total, start, n)`), and each round pays a serving active occupant at
most its share of the 20 C3T per-round cap. Unpaid quotas stay in the pool for
that seat.

### 9.4 Claims

`{op, nonce, outputs[≤16], sig}` signed by the operator's payout key with
`nonce = claim_nonce`. The sum must not exceed available credit. Claims
create coins with ids `H(["C3T/v0.19","coin-id","claim",op,nonce,index])`.

### 9.5 Membership

At most one change per step and at most one per `rotation_cooldown` rounds.

* `nominate`: application for a vacant seat in its region, all three keys
  never used before (lineage), declared tags below
  `min(min_conflict_keys − 1, min_blocking_keys − 1)` holders.
* probation receipts in rounds (liveness, not voting power).
* `activate`: probation served (≥ 90 % of `probation_rounds`), earned
  reserve ≥ 80 % of the nominal target, accepted with the old configuration's
  COMMIT and READY signatures of the new configuration.
* `rotate`: new guardian key for an active operator, old key consent, READY.
* `retire`: operator consent; reserve stays locked for a liability tail.
* `evict`: no service for `inactivity_rounds`.

Every change creates a new registry version and config digest. Certificates
are always checked against the version they name; later changes never
invalidate history.

### 9.6 Discipline (No Mercy)

A fraud proof `{key, a: {vote, sig}, b: {vote, sig}}` is valid iff both
signatures by `key` verify and the votes are for the same chain, object and
step with different values, and either (same view and same phase) or (both
COMMIT). It is gossiped, quarantines the key locally, and when included in a
certified step: bans the operator lineage (all its keys), moves its locked
reserve into the pool, zeroes future credits, frees the seat. Available
(already earned, unlocked) credit stays with the operator. Nothing is
burned. Thresholds do not change. Proofs against keys of other networks or
unknown keys are rejected.

## 10. Coins and payments

A coin is `{id, owner, amount, origin}` with origin `claim`, `tx` or
`refund`. A transaction `{chain, inputs[1..8], outputs[1..16], fee, nonce,
sigs}` must conserve value (`Σ inputs = Σ outputs + fee`); inputs are sorted
unique coins; each input carries `{pub, sig}` with `key_id(pub) = owner` and
an ML-DSA signature over `tx-owner(chain, txid)`, where
`txid = H(["C3T/v0.19","tx", unsigned tx])`.

Each input coin is decided independently (value = txid). Outcomes:

* all inputs committed to the transaction → outputs
  `H(["C3T/v0.19","coin-id","tx",txid,i])` exist;
* any input committed to a different transaction → every input that did
  commit to this one becomes a refund coin
  `H(["C3T/v0.19","coin-id","refund",txid,coin])` with the same owner and
  amount.

Outputs and refunds of one transaction are mutually exclusive by per-coin
safety. A node rejects resubmission of final or refunded transactions.

## 11. Safety halt

If a node holds two valid COMMIT certificates for different values of the
same (object, step), it records the conflict, stops signing, reports
`halted` in its status and refuses to continue on either branch. Recovery
requires operators.

## 12. Interfaces

Read API (`/v1/…`): status, genesis, supply, quorum, registry steps and
records, guardians, coins, addresses, transactions, evidence, events, peers,
emissions; `POST /v1/submit` accepts only self-authenticating objects (tx,
claim, evidence, change) and validates them like gossip. The API never holds
keys and cannot make a guardian sign. Admin: Unix socket with `status`,
`peers`, `add_peer`, `submit`, `shutdown`.
