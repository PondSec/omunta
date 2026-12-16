# Architecture – Omunta v0.19

This document describes how the v0.19 code is organised and how data flows
through it. The normative rules are in [docs/v19/PROTOCOL.md](docs/v19/PROTOCOL.md);
why they look the way they do is in
[docs/v19/INTEGRATION_REPORT.md](docs/v19/INTEGRATION_REPORT.md).

## 1. Repository layout

```
src/omunta/                 v0.19 (this document)
  core/                  pure, deterministic protocol logic (no I/O)
    codec.py             canonical JSON (ASCII, integers only, no duplicate keys), SHA3
    pq.py                ML-DSA-65 / ML-KEM-768 providers (libcrypto ctypes, pyca), self-test
    params.py            monetary policy and parameter profiles, exact integer arithmetic
    quorum.py            seat geometry, dual-floor predicate, exact conflict/blocking DP
    genesis.py           declarations with proofs of possession, genesis validation, fingerprint
    messages.py          every signed message domain (votes, claims, membership, peer records…)
    certs.py             configuration views, quorum certificates, READY sets
    evidence.py          self-verifying fraud proofs
    coins.py             coin objects, transactions, refund coins, commit/completion checks
    memo.py              ML-KEM-768 + HKDF + AES-GCM encrypted memos
    registry.py          the registry state machine (emission, PoEA, fees, pool, membership, discipline)
  consensus/
    signer.py            persistent sign-once / commit-once journal (SQLite, fsync)
    engine.py            HotStuff-style multi-instance engine, view sync, fraud detection
  ledger.py              verified host: applies certified registry steps and coin decisions,
                         mempools, supply invariant, safety halt, SQLite persistence
  node/
    logic.py             node behaviour independent of transport (duties, sync, gossip)
    transport.py         TLS 1.3 + ML-DSA handshake, framing, rate limits
    p2p.py               connections, flooding, peer records, anti-eclipse dialing
    netaddr.py           address classification (SSRF / private / loopback rules)
    api.py               read API + submission of self-authenticating objects
    daemon.py            omuntad: configuration, startup checks, admin socket
  wallet/                store (encrypted), verify (local certificate checks), service,
                         cli, server (local UI) + static/ UI
  explorer/              read-only proxy + static/ UI
  cli.py                 omunta command
  devnet.py              development-network key/genesis generation
  sim.py                 deterministic in-process network simulator for tests
src/omunta_legacy/            historical v0.9–v0.18 research code (unchanged; omunta-research-* commands)
tests/v19/               v0.19 tests        tests/       historical tests
research/v19/            measured evidence of v0.19 (Docker runs, E2E, TLA+, baseline)
docker/, docker-compose.yml   images and compose files       tools/v19/   generators and runners
```

`core/` never performs I/O and never reads the clock; everything that depends
on time or the network lives in `ledger.py` and `node/`. This keeps the state
machines deterministic and testable without sockets.

## 2. Consensus objects

There are two kinds of objects. Each is decided by the same engine.

| Object | Id | Steps | Decides |
|---|---|---|---|
| Registry chain | constant `REGISTRY` | 0, 1, 2, … (serial) | one registry body per step |
| Coin | coin id (SHA3 of origin) | exactly one (`COIN_STEP`) | which transaction spends it |

A *registry body* contains, in this order of application: fraud proofs, an
emission round (slot, issued_at, service signatures, probation receipts), fee
absorptions (completion proofs of finished payments), guardian claims, and at
most one membership change. A coin decision names the transaction that spends
the coin.

## 3. Engine (consensus/engine.py)

For every object step the engine runs views with phases
`new-view → prepare → precommit → commit`:

1. On entering view *v* every guardian sends a signed NEW-VIEW with its
   highest prepare certificate. Messages are broadcast, so all nodes can
   assemble certificates.
2. The leader `H(object, step, v) mod |eligible|` waits for a NEW-VIEW
   quorum, picks the highest certified value (or proposes a fresh one) and
   broadcasts PREPARE.
3. Guardians validate (`Ledger.validate`): structure, signatures, the registry
   rules, and for *fresh* values also local time and anti-censorship checks.
   Then they vote. Prepare → precommit → commit each need a dual-floor quorum
   certificate of the previous phase.
4. A COMMIT certificate decides the step. Every node (including full nodes)
   verifies it and applies the body.

Timeouts grow as `base · 2^min(v, 4)`. A node that sees `n − F + 1` seats in a
higher view jumps there (view synchronisation). Every vote passes through the
`Signer`, which refuses a second signature for the same (object, step, view,
phase) and a COMMIT for a second value of the same (object, step) in any view.
The journal is committed (SQLite WAL, `synchronous=FULL`) before a signature leaves the process.

The engine also checks every received vote against those it has seen. Two
conflicting votes by one key in the same view and phase, or two different
COMMITs by one key, form a fraud proof that is handed to the ledger and
gossiped.

## 4. Ledger (ledger.py)

The ledger is the verified host for the engine.

* It holds the `Registry` state machine and the coin table, and validates
  proposals (`validate`) and decisions (`decided`).
* Every decided registry step is re-checked against its COMMIT certificate
  and the registry rules. If two valid certificates for different values of
  the same step appear, the node enters **safety halt**: it stops signing and
  reports the conflict. It never picks one history silently.
* Coin decisions mark coins spent. When all inputs of a transaction committed
  to it, the outputs appear; if any input committed elsewhere, every input that
  committed to the failed transaction becomes a refund coin (`_settle`).
* The supply invariant (`supply()`) is recomputed on demand:
  `issued = available credits + locked reserves + recycling pool + unspent
  coins + in-flight inputs + unabsorbed fees + fee backlog`.
* Persistence: SQLite (`ledger.sqlite3`) with tables for registry records,
  coin decisions, evidence and conflicts. A restart replays verified records.

## 5. Registry state machine (core/registry.py)

The registry applies a body atomically or rejects it. Highlights:

* **Emission.** A round names `slot` and `issued_at`. The reward is
  `reward(slot)`; it is split equally among seats whose service is proven by
  signatures on the previous step's COMMIT (or the genesis acceptance). Shares
  of seats without proof stay unissued. Each credit is split 54/46 with
  cumulative rounding (`reserve_part`).
* **Reserves.** Locked parts mature in buckets after `lock_rounds` certified
  rounds and become claimable.
* **Fees.** Absorbed from completion proofs (once per transaction) into a
  per-seat fee backlog, paid to serving seats in later rounds, again 54/46.
* **Recycling pool.** Receives confiscated reserves. Pays per-seat quotas over
  `recycle_rounds`, at most `recycle_cap` (20 OMT) per round, only to serving
  active seats, 54/46.
* **Claims.** Signed by the guardian's payout key with a strictly increasing
  nonce; atomically debit available credit and create coins.
* **Membership.** `nominate` (vacant seat, unused keys, pacing, declared-tag
  limit), probation receipts, `activate` (probation served, reserve matured,
  old COMMIT + new READY certificates), `rotate` (new key, READY), `retire`,
  `evict` (inactivity). At most one change per step and one per cooldown.
* **Discipline.** A verified fraud proof bans the operator lineage (all its
  keys), confiscates its locked reserve into the pool, forfeits future
  rewards and vacates the seat. Thresholds stay as they are.

## 6. Node (node/)

`NodeLogic` connects engine and ledger to messages: it performs guardian duties
(genesis acceptance, probation receipts, READY signatures), answers sync
requests (`get_registry`, `get_coins`), and gossips transactions, claims and
evidence. `omuntad` wires it to the TLS P2P layer, the read API and the admin
socket, and runs a 0.25 s ticker.

Transport: TLS 1.3 server with a self-signed Ed25519 certificate; clients do
not present certificates. Immediately after TLS both sides exchange an
ML-DSA-65 handshake over (chain, role, server certificate fingerprint, both
nonces). Frames are length-prefixed canonical JSON, at most 2 MiB, with token
bucket rate limits and bounded queues. Peer records are signed, fresh and
address-filtered; outbound dialing takes at most one peer per network group.

## 7. Wallet and explorer

The wallet is a separate local process. `Verifier` keeps its own copy of the
registry chain, verified certificate by certificate from the pinned genesis.
A coin is *spendable* only if its origin is verified locally (claim in a
verified registry step, or outputs/refunds of a transaction whose input
certificates the wallet checked). "Unspent" is labelled as reported by the
node, because absence of a spend cannot be proven by one server. Payments are
*final* only after the wallet verified COMMIT certificates of every input.

The explorer forwards an allow-list of read endpoints of one node and shows
everything as "verified by the connected node".

## 8. Processes and ports

| Process | Port / socket | Exposure |
|---|---|---|
| omuntad P2P | 9645/tcp (TLS) | public |
| omuntad read API | 8645/tcp (HTTP) | 127.0.0.1 or internal network |
| omuntad admin | `<data>/admin.sock` (0600) | local user only |
| omunta-wallet | 8650/tcp | 127.0.0.1 only, session token |
| omunta-explorer | 8660/tcp | 127.0.0.1 by default |
