# Security policy – Omunta

Omunta is a **research private testnet**. Test units have no intended
monetary value. Never use it for real funds. The security policies of earlier
research versions are preserved in [docs/history/SECURITY-v0.18.md](docs/history/SECURITY-v0.18.md).

## Cooperative admission profile

The experimental v23-cooperative profile uses one vote per current seat and
a quorum-certified admission process. Reviewers assess organizational
independence. Credentials and transport addresses cannot prove that
independence. A stale historical quorum can sign a convincing alternative
history for an isolated client. Treat independently pinned, recent
checkpoint material and a full historical replay as different trust paths.

Payouts, reserves and recycled amounts confer no voting weight. Record and
report any case where a valid old vote counts toward a successor
configuration, a signer releases a new Coin vote after its durable freeze,
an invalid or missing transition is presented as completed, or independent
accounting detects a discrepancy. See the [v23 threat model](docs/v23/THREAT_MODEL.md)
and [release gates](docs/v23/KNOWN_LIMITATIONS.md).

## Reporting a vulnerability

Report privately to the repository owner (PondSec) through the repository
hosting platform's private vulnerability reporting, or by direct contact with
the owner. Do not open public issues for unfixed vulnerabilities. Include the
version (`omunta --version`), a description, reproduction steps and the impact.
There is no bug bounty.

Especially relevant: anything that lets fewer keys than `min_conflict_keys`
produce conflicting certificates, mint or destroy units, convict an honest
guardian, read private keys, or make a wallet show unverified funds as final.

## Rules for operators

1. **Keys.** Guardian, payout and P2P keys are separate ML-DSA-65 seeds in
   JSON files with mode `0600` (the node refuses group/world-readable key
   files). Generate them on the machine that uses them (`omunta keygen`). Never
   copy guardian keys between machines and never run two nodes with the same
   guardian key: the sign-once journal is per machine, and running a key twice
   is exactly what the fraud rules punish.
2. **Signer state.** Never restore `signer.sqlite3` from a backup. A restored
   journal can make an honest guardian sign twice and be banned. Back up the
   *keys*, not the journal.
3. **Genesis pin.** Verify the genesis fingerprint out of band (voice, signed
   message, in person) before putting it into `node.toml`. The node refuses to
   start without a pin or with a mismatch.
4. **Interfaces.** Only the P2P port (default 9645) belongs on the Internet.
   The read API (8645) binds to 127.0.0.1 by default. The admin interface is a
   Unix socket (`admin.sock`, mode 0600). The wallet UI refuses non-loopback
   binds unless `--unsafe-bind` is given (used inside Docker, where the port is
   published only on the host's 127.0.0.1).
5. **Development keys.** `omunta devnet init` and the Docker init container create
   insecure keys for a local test network. They are not independent operators
   and must never be reused elsewhere. Images contain no keys, wallets,
   databases or devnet state (`.dockerignore`, verified by inspection).
6. **Clocks.** Keep NTP running. Votes on fresh rounds require clocks within
   `max_clock_skew` (20 s in the testnet profile).

## What the software guarantees and what it does not

Guaranteed by construction and tested (see [TEST_REPORT.md](TEST_REPORT.md)):

* no unit is created outside certified emission steps; no unit is burned;
  issued supply is reconciled after every step;
* thresholds are fixed by the seat geometry and never lowered on timeouts,
  bans or vacancies;
* a fraud proof needs two signatures by the same key that no honest signer can
  produce; view changes and late votes are not fraud;
* private keys are never written to logs, API responses, images or Git.

**Not** guaranteed: operator independence, censorship resistance against a
corrupt quorum, safety after historical key compromise, economic deterrence.
See [THREAT_MODEL.md](THREAT_MODEL.md) and [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## Cryptography

* Signatures: ML-DSA-65 (FIPS 204). KEM: ML-KEM-768 (FIPS 203). Hashes:
  SHA3-256/512. Wallet encryption: scrypt (N=2^15, r=8, p=1) + AES-256-GCM.
  Memo encryption: ML-KEM-768 + HKDF-SHA3-256 + AES-256-GCM.
* All primitives come from OpenSSL (system libcrypto ≥ 3.5 via ctypes, or the
  OpenSSL bundled with pyca/cryptography ≥ 46). There is no fallback: if
  neither provider passes the startup self-test, the programs exit.
* The P2P transport is TLS 1.3 plus an ML-DSA-65 handshake. Confidentiality is
  post-quantum only when the TLS key exchange negotiates the hybrid
  X25519MLKEM768 group (OpenSSL ≥ 3.5 default). The TLS server certificate is
  Ed25519 (classical) and only used for channel binding; peer authentication
  relies on the ML-DSA handshake. Details: [docs/v19/PROTOCOL.md](docs/v19/PROTOCOL.md#7-transport).
