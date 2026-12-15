# C3T-001 — hardware acceptance gate (OPEN)

## What v0.9 changes, and what it does not

The integrated software reference solves normal process restarts and detects an independent rollback of the logical witness database. It explicitly does not prevent arbitrary root code from obtaining software keys or from copying/restoring all state domains together. Both counterexamples have executable regression tests. No physical HSM, TPM-backed monotonic state, remote attestation, physical key erasure or power-cut experiment was available in this environment. No hardware provider is claimed. Do not mark the original issue closed on the strength of the file-backed implementation.

## Required hardware provider contract

Implement a dedicated per-witness protected signer with non-exportable native handles and a separately protected state-continuity primitive. The signer must enforce the full object/phase/chain decision policy internally, not expose arbitrary `sign(bytes)` to the untrusted host. The hardware trust boundary must include consensus locks as well as seal key material, or an adversary with identity keys can equivocate. An authentic hardware identity alone is not evidence that the underlying operator is independent. A valid proof remains independent of the vendor in the verifier; deployment eligibility and threat assumptions are separate.

Expected operations (logical interface, not currently implemented hardware code):

1. `generate(scope, object) -> opaque_handle, public_key, proof_of_possession` — generate on device; handle bound to witness identity, object and chain. Refuse reinitialization of previously published object bindings. Keep the existing Ed25519 wire contract for a compatible provider; otherwise make an explicit new signed protocol domain and migration plan.
2. `stage_transition(expected_head, new_head, request_digest, decision)` — compare against protected state, durably record exact pending transition; do not let the host supply arbitrary state without validation.
3. `commit_transition(expected_pending)` — atomic monotonic protected state advancement; support exact safe request replay after crash. No counter-only scheme that cannot reconcile a crash between counter increment and journal commit. Hardware must protect a digest/identifier of the specific transition, not just a naked number.
4. `sign_permitted(handle, phase, certified_request)` — validated and bound to the committed state. Enrollment/status only while live; one final decision per object. A sign response must not escape before its required state record is durable.
5. `stage_receipt`, `retire(handle)`, `confirm_absent(handle)`, `release_receipt` — preserve the exact public signature before irreversible destruction. If the device supports an internal transaction combining state+retirement, prefer that. Retrying deletion or re-delivering a staged receipt must not regenerate an old private key. A device disappearance is not an attested erasure.
6. `recover()` — validate protected head and pending state; complete or replay only the recorded request; reject missing, stale or divergent state. Provide a quarantine status and enable certified handoff with the remaining old quorum if the damaged device cannot recover.

## Candidate implementation tracks

- PKCS#11-capable device with real Ed25519/EdDSA mechanism, persistent private token objects, sensitive/non-extractable policy, strict key authorization and authenticated session. Verify actual vendor capabilities, including privileged backup, wrapping, replication, cloning, resets and firmware downgrade. `CKA_SENSITIVE`, `CKA_EXTRACTABLE=false`, `CKA_NEVER_EXTRACTABLE` and `C_DestroyObject` are relevant API properties, not physical proofs. A software PKCS#11 emulator may test API compatibility but cannot validate hardware security.
- A separate device or protected signer with measured/verified firmware and rollback-resistant NVRAM. A TPM NV counter alone is insufficient to identify the accepted transition. TPMs vary in signature mechanisms, NV write endurance and policies; do not assume Ed25519 is supported. Consider using a TPM only for a protected state digest/anchor while an independent device provides signing; the cross-device crash protocol must then be explicit and tested.
- If no affordable device meets the contract, keep the software reference as explicitly trusted/federated research. Investigate forward-secure key schedules and distributed protected signers as separate research, with their own threat models. Do not weaken five-of-seven finality or claim that arbitrary software can prove irreversible deletion.

The `FileAnchor`, `SoftwareVault` and `Witness` transaction boundaries in `src/c3t_cash/continuity.py` and `witness.py` are executable references for the storage/recovery semantics. They are NOT a hardware abstraction that can be swapped blindly: a real provider must move key usage and state-policy validation into its actual protected boundary, including the permanent identity signer. Separate `NativeWrap` and `SealKey` APIs must not be used to export hardware secrets into host RAM.

## Required acceptance tests on physical devices

| Test | Pass criterion |
|---|---|
| Fresh provision and reboot of all seven witnesses | Active keys and public identities unchanged; payment and mint work without old-key regeneration |
| Power cut at each hardware/journal boundary | Same decision recovered or fail closed; no alternate signature |
| Host DB restore before prepare, commit, seal, release | Protected state rejects stale locks; no conflicting vote or seal |
| Host VM snapshot/restore and cloned client process | No cloned signing authority and no rollback of protected state |
| Retired handle, stale key object or backup | Cannot sign after retirement; verify vendor backup policy and attack assumptions |
| Privileged export/wrapping and firmware reset/downgrade | Document actual security boundary; no hidden recoverable retired key within claimed model |
| Corrupt/missing proof, interrupted secure-device write | Quarantine; recover only exact allowed pending transition |
| Device loss while other five seats available | Certified handoff of affected coin/mint with unchanged owner/amount/epoch |
| Three affected seats or complete state-domain compromise | Reproduce and explicitly document expected loss of guarantee; never silently lower quorum |
| Performance and wear | Measure NV endurance, signing latency, durable commits, sustained load; no unsupported scaling claim |

Require two independent reviewers, recorded physical test evidence, and explicit hardware trust assumptions before claiming this issue complete. C3T-002 formal consensus verification, C3T-003 data availability, C3T-004 enrollment exhaustion and C3T-006/015 admission/trustless participation are unchanged release blockers.

## Background sources

- Libsodium memory management: https://doc.libsodium.org/doc/memory_management (guarded memory is defense in depth, not proof of no copies).
- Libsodium XChaCha20-Poly1305: https://doc.libsodium.org/doc/secret-key_cryptography/aead/chacha20-poly1305/xchacha20-poly1305_construction
- SQLite atomic commit: https://www.sqlite.org/atomiccommit.html and WAL/FULL durability: https://www.sqlite.org/pragma.html#pragma_synchronous
- Parno et al., *Memoir: Practical State Continuity for Protected Modules* (IEEE S&P 2011): https://www.microsoft.com/en-us/research/publication/memoir-practical-state-continuity-for-protected-modules/ — inspiration for protected history and safe replay; C³T SSE is not Memoir, not an implementation of its proof, and not formally verified.
