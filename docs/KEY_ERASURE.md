# Key lifecycle and irreversible seal — implemented software layer, open hardware layer

## Purpose

An ordinary Ed25519 private key can be copied. Calling a signature "one-time" does not make copying impossible. The research goal is to bind a finalized transition to a key that correct witnesses subsequently cannot use. Historical integrity depends on fewer than three exposed positions before effective retirement and on actual destruction of enough copies. Neither a hash nor an erase receipt proves that a malicious operator never retained a copy.

## v0.9 update

The optional Secure State Engine implements durable software key capsules and independently anchored consensus state. See [SSE](SECURE_STATE_ENGINE.md) for executable lifecycle, [hardware gate](HARDWARE_GATE.md) for remaining non-exportability/physical retirement requirements. Everything below describing RAM-only restart behavior is the preserved v0.8 comparison mode, not the new optional backend.

## v0.8 implementation (`secure.py`, `witness.py`)

1. Generate a separate native Ed25519 keypair for an individual object with libsodium `crypto_sign_keypair`, directly into `sodium_malloc(64)`. No Python private-key byte buffer, serialization API, deterministic master seed or disk representation exists for this seal backend. The public key, identity attestation and proof of possession are persisted.
2. Require `sodium_mlock` success. Use guarded allocation, no-access pages while idle, read-only pages only while signing. `sodium_stackzero(4096)` is defense in depth, not a proof of all stack/register copies. The API denies pickling, copying, wrong object IDs and wrong sign domains. A key refuses another final seal value after its first final-seal request; status requests are then denied. A repeated same message can return the cached public signature before erasure.
3. A witness validates the pinned genesis, supplied history, exact proposed transition and commit quorum. The SQLite database runs WAL and `synchronous=FULL` with serialized transactions. One OS process lock per witness directory; one in-process mutex around state and key operations.
4. Persist the exact seal value, public seal signature and full commit QC in an atomic transaction (`released=0`). No seal is returned to the caller yet.
5. Unlock page access for the wipe, use `sodium_memzero`, verify target buffer zero with `sodium_is_zero`, then `sodium_free`. Clear the pointer and mark the in-process wipe successful.
6. Persist `released=1`, return the public signature. Retries for the same value use the durable outbox, never a new key. Different value rejected.

The HTTP server calls `harden_process` in a dedicated process, sets core dump limit zero and on Linux disables process dumpability. Diagnostics: `c3t doctor`. This is a local native-memory test only. Python/ctypes is a reference implementation, not a hardened HSM.

## Crash windows and actual experiments

| Interruption | Durable state | Restart behavior | Consequence |
|---|---|---|---|
| Before receipt staging | no public seal staged | old RAM key not recreated | that seat may be unable to complete |
| After staging, before explicit wipe | exact seal + commit proof | re-deliver under assumption old volatile memory no longer accessible | cannot claim verified wipe across crash |
| After explicit wipe, before release flag | exact seal + commit proof | re-deliver existing signature | idempotent |
| After release flag, before network delivery | exact seal + commit proof | re-deliver existing signature | idempotent |

Tests exercise four injected exceptions and four abrupt real subprocess exits (`os._exit`, no Python cleanup). A restarted process cannot recreate a previously enrolled key. In the before-stage crash test other six witnesses can complete. The startup transition from staged to releasable assumes that the terminated process did not leave an accessible memory image. It is not a remote erasure attestation. If that assumption is unacceptable, such receipts must not be trusted without a verified hardware lifecycle.

## Conditional historical proof

n=7, q=5, f<=2 for the relevant key lifetime (cumulative exposures, not just concurrently compromised hosts). A five-signature seal has at least three correct signers. If their private keys are irrecoverably unavailable and they never issued a conflicting seal, at most four historical keys remain. Even an attacker who later steals all four cannot create another five-signature seal. The model enumerates all possible five-signer sets and fault sets of size 0–2. The proof fails if one of those three honest keys survives in a backup. The negative experiment signs an alternative quorum with a retained key copy.

## Legacy backend limitation: volatile availability

A witness's live seal keys are **RAM only**. Process restart, power failure, lost host or clean shutdown destroys all its active keys. This may leave fewer than five usable keys for some unspent objects. It is intentional fail-closed behavior, not an acceptable production availability model. The lab permits five of seven new enrollment commitments and a certified handoff; if no five-seat old quorum remains, neither mechanism can restore a coin. No timeout lowers the threshold, and an operator must not delete state or regenerate a historical key. The 256-live-key limit also bounds a session. Outstanding speculative keys and large coin sets require a safe admission/garbage-collection design.

## Deployment research: hardware-backed durable active keys

Implement a dedicated signing service and backend interface with opaque handles: generate, attest public binding, sign permitted object/phase, durable stage, destroy, validate retirement evidence, recover receipt. Prototype against a PKCS#11 HSM that actually supports the selected signature mechanism, non-extractable sensitive objects, controlled deletion and suitable firmware security. Evaluate `CKA_SENSITIVE`, `CKA_EXTRACTABLE=false`, object destruction, trusted key generation, backup/replication policy, monotonic/anti-rollback state and attestation of service code. API flags or `C_DestroyObject` alone do not prove physical erasure. Some products permit privileged export, clones or restoration; test those explicitly. HSM access is not available in this repository's execution environment; no hardware backend is claimed.

Proposed acceptance: power-cycle before seal while retaining live object; crash after stage and before destroy; destroy object then verify it cannot sign; restore disk backup and ensure old handles are unusable; attempt hardware snapshot/clone, alternate firmware and privileged export under explicit allowed threat model; compare two independent implementations. Separate active-key durability from retired-key irreversibility. Forward-secure signatures and proactive recovery may reduce exposure windows, but need their own proof and PQ migration; do not invent a hash-based signing primitive without review.

## Host requirements and residual risks

Disable core dumps, hibernation and unencrypted swap; prefer dedicated bare-metal hosts with separate admin domains. Avoid VM snapshots, live migrations, memory backups, process forks, debugger access and crash collectors. Use locked memory limits appropriate to actual key counts; fail closed if lock fails. Encrypt storage and restrict file permissions, but understand that the lab's permanent identity and wallet key files are plaintext development secrets. SQLite and OS must actually honor durability; DB restore, admin compromise, malicious kernel, side channels, physical RAM capture, compromised firmware, and shared hypervisors remain outside the software guarantee. Keep a retired-key inventory and never restore old signer state from an unverified backup. No claim of NIST-certified sanitization.
