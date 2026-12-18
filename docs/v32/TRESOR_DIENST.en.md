# Vault service with separate holder processes (VAULT-001b)

*English version of [TRESOR_DIENST.md](TRESOR_DIENST.md). If the two differ, the German file is the reference.*

State: 2026-12-18. Working state: [TODO.md](../../TODO.md), VAULT-001b. Code
[src/omunta/v32/vault_service.py](../../src/omunta/v32/vault_service.py), tests
[tests/v32/test_vault_service.py](../../tests/v32/test_vault_service.py). Only synthetic data and disposable keys,
only `127.0.0.1`.

Reproduction: `PYTHONPATH=src python -m pytest -q tests/v32/test_vault_service.py` (6 tests, ≈ 6 s, each test starts
seven holder processes).

## Structure

* **Holder process** (`python -m omunta.v32.vault_service holder --dir D --region R`): its own process and its own
  directory per holder. It stores encrypted fragments atomically (temporary file, `fsync`, rename) and only accepts
  a fragment if it matches the Merkle root named by the client. It answers retrieval, inventory list and storage
  probes. It sees neither plaintext nor keys and only logs the anchor prefix (12 characters), index and size.
* **Client (wallet side):** encrypts with ML-KEM-768 and AES-256-GCM, splits k of n with Reed-Solomon and signs the
  anchor with ML-DSA-65 (all from the v0.31 lab). Before the first send it writes a catalogue with an upload journal
  and keeps the ciphertext until full confirmation.
* **Wire:** TCP, one request per connection, length + canonical JSON header (`core.codec`) + length + payload, limits
  of 64 KiB header and 64 MiB payload. Placement: one holder per self-declared region (`storage_market.assign`).

## Acceptance points covered

| Acceptance | Test | Result |
|---|---|---|
| Upload, storage in separate processes | `test_upload_list_retrieve_audit_across_processes` | seven processes hold exactly one fragment each |
| Listing (only own, signed anchors) | same, second client instance and a foreign owner | own anchor found, foreign owner sees nothing |
| Retrieval from any k fragments | `test_two_holders_down_still_readable_third_fails_cleanly` | two holders down: readable, status "degraded" |
| Error display | same, third holder down | `VaultError: only 4 of 5 required fragments …`, status "unavailable" |
| Integrity | `test_corrupted_fragment_on_disk_is_detected_and_skipped`, `test_holder_rejects_fragment_that_misses_the_root` | damaged fragment detected and skipped, storage probe fails; wrong fragment rejected |
| Resumption | `test_interrupted_upload_resumes_after_restart` | two holders down during upload; completed after restarting wallet and holders without re-encryption |
| No plaintext and no key in logs | `test_no_plaintext_or_key_material_in_holder_files_or_logs` | plaintext marker, file name, master, KEM and DSA seed, paper code neither in holder files nor in logs nor in the catalogue |

## Limits

* **No service in `omuntad`.** The holders run next to the node. Ledger, consensus, beacon and compensation are not
  connected. Integration into `omuntad` is a joint change and needs coordination (VAULT-001f).
* Repair by changing holders, a time limit for repairs and settlement still only run in the in-memory lab
  (`research/vault.py`, VAULT-001d).
* No transport encryption and no holder authentication. The fragments are end-to-end encrypted, but a network
  observer sees anchor identifiers and access patterns.
* The client trusts its local placement list. Without a ledger a holder cannot prove that it was assigned.
* One machine, loopback. No WAN and no hardware measurement.
