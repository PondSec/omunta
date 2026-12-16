# Threat model – Omunta v0.19

Scope: the v0.19 private research testnet (`src/omunta/`). Test units have no
intended monetary value.

## 1. Assets

| Asset | Why it matters |
|---|---|
| Agreement on registry steps and coin decisions | double spends, forks |
| Supply integrity | no creation outside emission, no destruction |
| Guardian keys (guardian, payout, P2P) | voting, claiming credit, peer identity |
| Wallet master secret | spending users' coins |
| Signer journal | the only thing stopping an honest node from double-signing after a crash |
| Genesis pin | which network a node or wallet belongs to |

## 2. Assumptions

* **A1** In every registry version fewer than `min_conflict_keys` guardian
  keys are Byzantine (6 of 16 in the 4×4 reference).
* **A2** Across one reconfiguration the bound holds for the union of old and
  new keys (old COMMIT + new READY).
* **A3** Honest guardians never restore `signer.sqlite3` from a backup and
  never run one key on two machines.
* **A4** Honest clocks are within `max_clock_skew` (20 s) of UTC.
* **A5** Each operator checks the genesis fingerprint out of band.
* **A6** Region labels and dependency tags are declarations, not proofs.
* **A7** ML-DSA-65 and ML-KEM-768 are secure as standardised; SHA3 is
  collision resistant; OpenSSL implements them correctly.
* **A8** For liveness: at least one quorum of honest guardians can talk to
  each other with bounded delay.

## 3. Attackers and defences

| Attacker | Capability | Defence | Status |
|---|---|---|---|
| Network attacker (MITM, eavesdropper) | read/modify/drop traffic | TLS 1.3 (hybrid X25519MLKEM768 where available), ML-DSA handshake, every consensus message signed | defended; confidentiality is post-quantum only with hybrid key exchange |
| Spammer | floods of messages, connections, txs | frame limit 2 MiB, token buckets, bounded queues, inbound and per-IP limits, mempool caps, validation before relay | defended at the node level; no global fee market |
| Sybil (many identities) | 1500 keys, peer records | no voting power without a certified seat; seats are fixed by geometry; one admission per cooldown; address book ≤ 16 per network group; one dial per group | tested (`tests/v19/test_sybil.py`) |
| Eclipse | surround a node with attacker peers | group-diverse dialing, static guardian endpoints from genesis/registry, certificates verifiable from any peer | partially: a node with only attacker peers stalls but cannot be shown a false final state |
| SSRF via peer records | make nodes dial internal services | records must be signed, fresh, public addresses only (unless `allow_private`); metadata/loopback/link-local refused | tested |
| Minority of Byzantine guardians (< conflict bound) | equivocate, withhold, propose garbage | dual-floor certificates, sign-once/commit-once, fraud proofs, No Mercy | safety tested (sims, TLC); liveness needs a quorum of honest guardians |
| Byzantine guardians ≥ conflict bound | can create conflicting certificates | nodes detect two valid certificates and enter safety halt | detected, not prevented (out of A1) |
| Corrupt quorum | censor txs, claims or fraud proofs | none in protocol | **open** (KNOWN_LIMITATIONS) |
| Crashed honest guardian | restart after power loss | journal committed before signing; ledger replays verified records | tested (crash/restart sims, E2E steps 23–26) |
| Clock attacker | shift a guardian's clock | fresh rounds need slot and issued_at within skew; bounded catch-up; max 2 rounds per issued_at | tested |
| Malicious node towards a wallet | lie about balances or finality | wallet verifies registry and coin certificates from the pinned genesis; "unspent" labelled as node-reported | defended for origin and finality; a node can hide coins or spends (availability) |
| Malicious web page (browser) | CSRF / DNS rebinding against the wallet UI | session token (URL fragment), Host allow-list, Origin check, JSON-only POST, CSP, no CORS | defended |
| Local malware on the wallet machine | read memory or files | encrypted wallet file, idle lock | **not defended** once the wallet is unlocked |
| Thief of a guardian machine | steals keys and journal | none beyond file permissions; lineage ban if keys misused | open (historical key compromise) |
| Accuser | frames an honest guardian | proofs need two valid signatures by the victim's key that the journal never produces; accusations without proof do nothing | tested (`test_tamper_fuzz.py`, discipline tests) |

## 4. Explicitly out of scope

Operator independence (one person can run many seats), real-world
identity, economic profitability of attacks, side channels in OpenSSL,
supply-chain integrity of Python/OpenSSL/Docker base images, legal and
regulatory questions.

## 5. Trust boundaries

1. P2P port: untrusted input, everything validated and signature-checked.
2. Read API: untrusted callers may read and submit self-authenticating
   objects; no keys behind it.
3. Admin socket: trusted local user (file permission 0600).
4. Wallet process: trusted; the node it talks to is not.
5. Explorer: shows one node's view; not a source of truth.
