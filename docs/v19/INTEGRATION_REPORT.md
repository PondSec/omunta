# C³T Cash v0.19 — Integration Report

Status: written **before** the v0.19 implementation started, then amended where
implementation work revealed new facts (amendments are marked *[amended]*).

## 1. Input and verification

* Input: `C3T_Cash_Research_v0.18_Repository.zip` (45,068,625 bytes).
* Extracted into an empty scratch directory; all **258/258** entries of the
  included `SHA256SUMS` verified `OK` (`sha256sum -c SHA256SUMS`).
* The GitHub repository `PondSec/C3T_Cash` contained only v0.8 (`cd41876`).
  The v0.18 tree was imported on branch `dev` in 16 commits without rewriting
  existing history. All research archives (`research/archive/*.zip`),
  executed evidence (`research/v09`…`research/v18`) and specifications were
  preserved byte-for-byte.

## 2. What v0.18 actually contains

| Module | Lines | Classification | Notes for integration |
|---|---:|---|---|
| `codec.py` | 57 | **implementation** | Strict canonical JSON (ASCII, no floats, no duplicate keys, bounded). Reused in spirit; v19 has its own codec with v19 domains. Still contains Ed25519 helpers for the v08 branch. |
| `policy.py` | 19 | **implementation** | Exact integer halving; `cap()` = 1,681,679,994,534,540 atoms (verified). Reused. `allocation()` is a 7-seat v08 artefact. |
| `pq.py` | 127 | **implementation** | ctypes binding to system `libcrypto` ≥ 3.5 for ML-DSA-65 / ML-KEM-768, no fallback. Rejects OpenSSL 4.x (`< 0x40000000`). Reused as one backend. |
| `v11_ledger.py` | 197 | **implementation (research)** | Spendable per-object coin DAG; serial mint object; deterministic emission to *all* authorized seats; equal fee split (fee must be divisible by n). No PoEA, no reserve. Coins bound to the roster that created them; migration needs owner + old quorum + new readiness. |
| `v11_bft.py` | 336 | **implementation (research), driver is a lab** | Per-object Basic-HotStuff-style prepare/precommit/commit + signed new-view, persistent sign-once per (obj, view, phase). The driver (`run_view`, `progress`) is a *synchronous coordinator loop*, not an autonomous pacemaker. Flat `2f+1` quorum only. |
| `v12_admission.py` | 154 | **implementation (research)** | Endorsement-based single-seat replacement with cooldown 288 rounds, key-reuse tags. Integrated into `v11_ledger` (opt-in network). |
| `regional_quorum.py` (ARQ) | 327 | **implementation (isolated)** | Regions with local thresholds; exact intersection criterion for regional-only model. Not wired to money. |
| `hybrid_quorum.py` | 100 | **implementation (isolated)** | Dual-floor = flat `n − ⌊(n−1)/3⌋` AND regional quorums. Single-phase COMMIT votes; equivocation = two COMMITs under the same parent. |
| `resilience.py` | 308 | analysis tool | Cost-of-capture model (hypothetical inputs). MILP via SciPy for AND-policies. |
| `admission_pacing.py` | 60 | advisory model | Churn budget; not an authorization method. |
| `rioc.py` | 252 | analysis tool | Signed-graph disjoint path audit, observer-relative. Not a consensus rule. |
| `poea_v18.py` | 384 | **accounting model + certificate-gated ledger** | `Book`: exact atoms, 46 % rolling withholding, maturities, recycling tranches per seat, probation/maturity, lineage, ban. Credits are **not spendable**. Consensus = single-phase dual-floor COMMIT on a serialized history. |
| `poea_v18_network.py`, `poea_gossip.py` | 76+213 | lab networking | Local TCP polling of evidence and records, signer gates. |
| `v11_mesh.py`, `v11_rpc.py` | 214+119 | lab networking | Plain TCP, signed frames, **no transport encryption**, loopback/LAN only. |

Not present at all in v0.18: a long-running daemon, autonomous pacemaker,
encrypted transport, peer discovery, wallet UI, explorer, Docker deployment,
spendable PoEA rewards, fee accounting under PoEA.

## 3. Contradictions and integration hazards found

1. **Two money systems.** v12 mints spendable coins to all seats each round;
   v18 credits non-spendable PoEA balances to participants only. Running both
   would double-issue. → v19 has exactly one issuance path (Section 5).
2. **Single-phase COMMIT (v18) vs. three-phase BFT (v11).** v18 calls two
   COMMITs under one parent "equivocation". In v11's multi-phase protocol an
   honest node may legitimately vote PREPARE/PRECOMMIT for different values in
   different views. Naively combining them would convict honest nodes after a
   view change. Worse: in v11 the commit-phase lock check
   (`current > locked.view`) allows an honest node, *when the fault bound is
   exceeded*, to COMMIT two different values in two views. → v19 adds an
   explicit, persistent **commit-once per instance rule** across all views and
   defines fraud only as (a) two different votes in the same
   (instance, view, phase) or (b) two different COMMIT votes in the same
   instance in any views. Neither can be produced by an honest signer
   (model-checked in `research/v19/tla/` and tested).
3. **Flat quorum (v11) vs dual-floor (v16/v18).** v11 certificates count
   `2f+1` keys. v19 uses one predicate everywhere (new-view, prepare,
   precommit, commit, ready): dual-floor. The safety threshold of the
   combined model is computed exactly (dynamic programme over regions,
   `c3t.core.quorum.min_conflict_keys`) — never borrowed from the flat or
   regional model. For the 16-guardian / 4-region reference:
   flat-only overlap `2q−n = 6`, regional-only 4, **combined exact 6**.
4. **Reward to offline seats (v12) vs. earned rewards (v18).** v12 pays all
   authorized seats. v18 pays only receipts. → v19 follows v18: unearned
   seat shares remain **unissued**.
5. **Fee divisibility (v12)** forces fees to be multiples of n and pays
   fees to non-participants. → v19: fees are absorbed by the serialized
   registry into a per-seat fee backlog, paid only on proven service, with
   54/46 accountability.
6. **Catch-up (v11/v12/v18).** Due check `now ≥ start + epoch·300` allows
   unbounded catch-up after an outage. → v19 time model (Section 6).
7. **Coins bound to historical rosters (v12).** Old committees stay
   responsible forever; liveness depends on retired operators. → v19 coin
   certificates name a registry version; signers vote only under their current
   version, commit-once spans versions, and certificates are validated against
   the eligibility set of the named version (later bans never invalidate
   history). Limits are documented (historical key compromise).
8. **Transport.** v11 mesh is unencrypted. → TLS 1.3 + ML-DSA channel
   binding.
9. **OpenSSL availability.** The development container ships OpenSSL 3.0
   (no ML-DSA). `pq.py` refuses OpenSSL 4.x. Docker base (Debian trixie)
   ships OpenSSL 3.5.9. → v19 provider supports (a) system libcrypto 3.5–4.x
   via ctypes and (b) the OpenSSL bundled in `pyca/cryptography` ≥ 46
   (`mldsa`/`mlkem` APIs). Both are native OpenSSL; startup self-test and
   known-answer cross checks; no classical fallback.
10. **Historical CLIs** (`c3t`, `c3t-lab`, …) could be mistaken for a node.
    → renamed to `c3t-research-*`; `c3t` is the v19 tool and `c3td` the node.

## 4. Security assumptions carried into v0.19

* A1: per registry version, the number of Byzantine guardian keys is below
  the exact dual-floor conflict threshold of that version.
* A2: across a reconfiguration from v to v+1 (one seat at a time), the bound
  holds for the union of keys in both versions (old commit + new ready).
* A3: honest guardians never restore signer state from backup (sign-once DB).
* A4: honest clocks are within ±`MAX_CLOCK_SKEW` (default 20 s) of UTC.
* A5: the genesis fingerprint is authenticated out-of-band by each operator.
* A6: region labels / dependency tags are *declared*, not proven.
* A7: ML-DSA-65 is EUF-CMA secure; SHA3-256/512 collision resistant.
* Not assumed (open problems, Section 9 of THREAT_MODEL): operator
  independence, trustless admission, censorship resistance against a corrupt
  quorum, economic unprofitability of attacks, historical key compromise.

## 5. Architecture decisions

**D1 – Objects.** Two classes of consensus objects:
(a) the **registry chain** (serialized): emission, PoEA, fees, reserves,
recycling, membership, discipline, claims; (b) **coins** (independent
UTXOs). Unrelated payments are never globally ordered.

**D2 – One issuance path.** New money only appears in registry emission
steps as *credits* (54 % available, 46 % locked). A **claim** step atomically
debits available credit and creates coin objects. Supply invariant:

```
issued = Σ unspent coins + Σ in-flight multi-input value + Σ unabsorbed fees
       + Σ available credits + Σ locked reserves + recycling pool + fee backlog
```

registry-side: `registry_balance = issued − claimed + absorbed_fees`.

**D3 – Coins are one-shot instances.** Each coin is decided exactly once.
Multi-input transactions: every input's instance decides independently; the
outputs exist iff **all** inputs committed to the same tx; if any input
committed to a different tx, every input that committed to the failed tx
becomes a deterministic **refund coin** (same owner, same value). Outputs and
refunds are mutually exclusive by per-instance safety. No coin is lost or
duplicated, and no cross-instance atomic commit protocol is required.

**D4 – Fees** are absorbed by the registry from completed transactions
(proof = all input commit certificates); absorbed tx ids are a replay set.

**D5 – Consensus.** One generic HotStuff-style engine (new-view → prepare →
precommit → commit), dual-floor quorum everywhere, rotating leader
`H(object, step, view) mod n`, exponential view timeouts, any node can relay,
commit-once across views, signatures bound to protocol version, chain id,
object, parent state, registry version + config digest, view, phase, value.

**D6 – Fraud** = two conflicting votes in the same (instance, view, phase) or
two conflicting COMMIT votes in one instance. Proofs are self-verifying,
gossiped, persisted. Certified discipline bans the operator lineage,
confiscates *locked* reserve into the recycling pool (no burn), forfeits future
rewards, vacates the seat. Local quarantine never changes thresholds.

**D7 – Time model.** Slot `s = ⌊(t − genesis_start)/round_seconds⌋`. An
emission step names `slot` and `issued_at` (proposer slot). Honest voters
require `slot ≤ local_slot + skew`, `issued_at` within skew of local time,
`slot > previous slot`, and `issued_at − slot ≤ CATCHUP_WINDOW`. At most
`MAX_ROUNDS_PER_SLOT = 2` emission steps per `issued_at` slot. Missed slots
older than the window stay unissued. Reward amount follows the slot index
(halving every 420,420 slots); reserve, probation and recycling horizons
count **certified emission rounds**.

**D8 – Transport.** TLS 1.3 (Python `ssl`/OpenSSL; X25519MLKEM768 hybrid key
exchange where the OpenSSL default offers it, i.e. 3.5+), followed by a mutual
ML-DSA-65 handshake that signs both TLS certificate fingerprints and fresh
nonces (channel binding). Separate P2P identity keys.

**D9 – Roles.** relay/full node (anyone), candidate, guardian, wallet,
explorer/observer. Guardian power only via certified registry state.

**D10 – Interfaces.** Public: P2P (TLS). Local: read API (HTTP, 127.0.0.1 or
internal Docker network), admin (Unix socket 0600). Wallet: separate process,
127.0.0.1 only, keys never leave it. Explorer: read-only.

**D11 – Packages.** `src/c3t/` (v0.19), `src/c3t_cash/` (historical research,
unchanged code, renamed entry points).

## 6. Explicit non-goals of v0.19

No smart contracts, tokens, NFTs, PoW, PoS, stake, mandatory hardware,
admin keys, founder privileges, ZK privacy. No mainnet. No real value.

## 7. Amendments after implementation

* **D8 transport:** implemented as TLS 1.3 with a server-only Ed25519
  certificate; clients present none. The ML-DSA handshake binds the *server*
  certificate fingerprint and both nonces; the client is authenticated by its
  ML-DSA signature over that binding. See `docs/v19/PROTOCOL.md` §7.
* **D7 time model:** skipped slots are counted (`skipped_slots`) and never
  scheduled or minted; `unissued` holds only shares of certified rounds whose
  seats proved no service.
* **View timeouts** are capped at 8 s independent of round length (found while
  running the multi-host ceremony with 300 s rounds).
* **Anti-eclipse:** address book limited to 16 entries per network group and
  one outbound dial per group (found by the 1500-identity Sybil test).
* **Replay:** resubmitting a final or refunded transaction is rejected (found
  by the E2E acceptance run).
* Evidence for every decision is listed in `TEST_REPORT.md`.
