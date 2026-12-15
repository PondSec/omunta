# Secure State Engine (SSE) — v0.9.0a1

**Status: executable, opt-in software reference. Not an HSM, not a proof of physical key erasure. Research coins only.**

C3T-001 had two distinct requirements: (1) live seals survive normal restart without regeneration; (2) spent keys and consensus locks cannot be restored by a later attacker. v0.9 implements (1) and a conditional software solution for (2). The hardware acceptance gate remains open. This design does not alter C³T's five-of-seven finality rule, coin/mint validity, topology rule, monetary policy, or public message encoding. Existing v0.8 public proofs can still be checked. There is deliberately no in-place conversion of a published volatile key.

## Design decision: independent state continuity

Each witness has its own three local responsibilities. No network-wide key service, administrator, or founder is introduced.

```mermaid
flowchart LR
  C[Untrusted lab coordinator] -->|bounded protocol RPC| W[Witness validates entire transition]
  W --> D[Witness SQLite DB: encrypted active capsules, votes, commit, receipt, tombstone]
  W --> A[Independently retained anchor: identity, sequence, state digest, pending transition]
  W --> V[Vault: one random wrapping key per active seal]
  D --> M[Native libsodium guarded memory]
  V --> M
  M --> W
```

The local-file reference assumes the anchor and vault are on **independently protected storage that is not rolled back with the witness database**. The process, OS, filesystem, and anchor/vault operator remain trusted while the witness is correct. Two directories on the same laptop do not establish independent failure domains. Root compromise, copies of the wrap key plus ciphertext, or a full system/VM rollback defeat this backend. The reference does not remotely attest which backend a witness actually runs. A malicious witness may use arbitrary code.

### Files and binding

Database domain (mode 0700): `state.sqlite3`, `durable.config.json`, `genesis.pin`, RPC token and local process lock. The private long-term witness identity is generated directly in the separate anchor domain, not in this DB directory. All generated test keys are secrets; do not commit them.

Anchor domain (mode 0700): `anchor.json`, `anchor.lock`, `identity.key`, `vault/<public-key>.wrap`. The state anchor stores a random per-witness identifier, expected public identity, monotonically increasing sequence, committed SHA3-256 logical DB digest, and at most one pending next digest. File/directory checks reject group/world permissions, wrong owners, symlinks and hardlinked secret files. Lifetime locks are required on both database and anchor directories. The local-file anchor is not physically monotonic; the trusted-storage assumption is explicit. Never copy, restore or clone the anchor/vault to recover a published identity. Never put it in a VM snapshot, disk image or backup job.

The canonical DB digest covers the exact schema plus ordered rows of `meta`, `enrolled`, `instances`, `durable_keys`. It includes identities, genesis pin (bound at first verified state operation), prepare votes, view-change locks, commit certificates, staged/released receipts and encrypted capsules. It is not a hash of the raw SQLite file, so an exact current logical backup or WAL checkpoint is not a false rollback. Full-state hashing is O(total rows/bytes); this is a bounded reference, not a production Merkle journal.

### Key lifecycle

- Generate native random Ed25519 seal keys into locked guarded libsodium memory. Generate an independent random 256-bit wrapping key in native memory; no recoverable deterministic master seed exists for seals.
- Wrap the 64-byte private seal key with XChaCha20-Poly1305 (24-byte random nonce, 16-byte tag); bind AAD to `C3T/SSE/capsule/v1`, anchor ID, scope, object ID and public key. Persist only nonce+ciphertext in SQLite. The wrapping key file lives in the vault, written with exclusive creation, restrictive permissions, fsync and directory fsync. Normal API never returns plaintext seal key or wrap key. Native wrap buffers are explicitly wiped. This is **logical API isolation**, not hardware non-exportability: privileged software can still read key files and memory.
- Enrollment response, including proof of possession, may leave the witness only once the capsule, enrolled public key and instance have been anchored. Crash before enrollment commit leaves an unacknowledged orphan; remove it only after verifying the anchor and checking references. Crash after durable enrollment recovers the *same* public key. No regeneration of published handles. Missing/corrupt wrapping file is an availability failure.
- Load a capsule only for a still-active object with a matching row. Authenticate the AAD and public key; keep private material in guarded memory. Refuse all unauthorized message domains. An exact repeated enrollment response is idempotent. Persisted vote locks must be anchored before releasing identity signatures.
- After a valid commit QC, calculate exact seal signature, stage it and commit QC with `released=0`, delete the encrypted capsule from the live logical table and anchor this transition. No seal response yet. The prior encrypted capsule may still exist in SQLite WAL, storage snapshots, or old DB backups; this is intentional separation of key and ciphertext, not a claim that SQLite physically erased the pages.
- Explicitly zero and free the in-memory key; overwrite the per-object wrapping file, fsync, unlink, fsync directory. Then anchor the `released=1` tombstone. Only then return the stored signature. A retry or restart must finish logical retirement before re-delivering the same signature. If a staged/released key reappears in the live vault, remove it before using the stored receipt; do not re-enable signing. A missing file can complete a previously anchored retirement, but is never evidence to authorize a new seal.

### Atomicity and crash reconciliation

SQLite uses WAL and `synchronous=FULL`. Anchor updates use a new private file, fsync file, atomic replacement, fsync directory. The two stores are not magically atomic together; the following protocol defines safe release:

```
1. compare actual DB digest to committed anchor (reject mismatch)
2. BEGIN IMMEDIATE; compute old digest; apply candidate mutation; compute new digest
3. durable anchor.pending = (seq+1, new_digest) alongside old head
4. COMMIT SQLite
5. durable anchor.head = new_digest, seq++, pending = null
6. only now acknowledge the mutation / release the relevant response
```

If no logical state changes, the sequence is not incremented. Any ambiguous write/error in steps 3–5 poisons the in-process witness; it must stop serving safety-relevant operations until restarted. On startup, compare actual DB digest with both permitted digests. If pending exists and DB matches old head, discard the unacknowledged pending mutation. If it matches pending, finish anchor commit. A third digest is a rollback/corruption failure. With no pending, only current head is accepted. No automatic anchor reset, no counter decrement, no lower quorum, no trust in file mtime. A lost anchor or an older DB with a newer committed anchor stops the witness; it does not authorize creation of a new identity for the old seat. Use the existing quorum-certified handoff from other live seats, if available.

| Crash boundary | Recoverable action |
|---|---|
| Before enrollment DB commit | Reconcile old DB, remove unreferenced orphan; only unpublished key may be newly generated |
| Enrollment DB committed / pending anchor | Finish anchor; return exact original enrollment |
| Before seal staging or uncommitted pending stage | Active capsule still available; re-validate and retry |
| Staged DB committed / pending anchor | Finish anchor, retire wrapping key; return stored seal only after release anchor |
| During overwrite or unlink | Complete logical retirement, no new signing |
| Release DB committed / pending anchor | Finish release anchor, replay exact stored signature |
| DB rolled back after acknowledged mutation | Reject; do not rewrite anchor or delete evidence |
| Entire DB+anchor+vault rolled back | **Outside model; conflicting receipts reproduced** |

## Running it

Linux/POSIX research setup, no public RPC exposure:

```bash
c3t init-durable --dir ./witness-db --anchor-dir ./witness-security
c3t continuity-check --dir ./witness-db  # offline; opens and reconciles durable state
c3t-lab --dir ./lab-v09 init --anchor-root ./separate-anchors
```

The `init-durable` command creates a new witness identity and outputs the public identity. It requires a fresh directory, a new disjoint anchor directory, and an existing parent directory for the latter. It does not import an old private identity. For a full lab, the `--anchor-root` flag provisions seven independent logical anchors. Those seven directories are not physically independent in the local test. Legacy `c3t-lab init` without that flag still uses the original RAM-only backend for regression/research comparison. There is no silent fallback of an existing durable identity. On an incomplete provision, discard the unpublished identity and use fresh directories, rather than resetting a potentially published anchor.

Execute the tests: `pytest -q tests/test_continuity.py`, `python tools/continuity_model.py`, `python tools/lab_smoke.py --durable`. The last starts seven witness and three relay processes, abruptly kills and relaunches all seven witnesses after initial mint, then pays and verifies. All remain local loopback research processes. Test evidence is in `research/v09/`.

## The remaining hard blocker

Software zeroization, AEAD wrapping and fsync cannot prove absence of forbidden copies or rollback-resistant hardware. A copied wrapping key and copied old ciphertext can be used outside the signer to produce an alternative seal, even if the genuine anchor remains current. The regression suite intentionally demonstrates that fact. Three jointly rolled-back seats can also create two complete conflicting receipts. C3T-001 stays open at hardware gate; the ordinary restart bug is resolved under the software reference assumptions. See [Hardware integration gate](HARDWARE_GATE.md).
