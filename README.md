<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/brand/omunta-logo-light.png">
    <img src="assets/brand/omunta-logo-dark.png" alt="Omunta" width="200">
  </picture>
</p>

<h1 align="center">Omunta</h1>

<p align="center">
  Research on digital cash with regional quorums, without mining and without staking.<br>
  <a href="site/whitepaper/omunta-whitepaper.pdf"><b>Whitepaper (PDF)</b></a> ·
  <a href="docs/whitepaper/omunta-whitepaper.md">Whitepaper (Markdown)</a> ·
  <a href="KNOWN_LIMITATIONS.md">Known limitations</a> ·
  <a href="TODO.md">Task list</a> ·
  <a href="https://omunta.org">omunta.org</a>
</p>

> **Research software.** There is no public network, no token sale, no premine and no
> trading. Test units have no intended monetary value. Do not use real funds, do not market
> it as a currency, and do not treat any number in this repository as proof of real-world
> security. Any coin offered under the name Omunta or OMT does not come from this project.

**Private testnet limitation.** An oversized handover can stop coin voting even
while register rounds continue. The wallet hides unavailable balances during
sync. An opt-in archive recovery profile references already certified proofs.
The marked service upgrade adds 48 hours of inactivity protection and a signed queue re-entry with the original keys. The private network completed the handover at record 341. A second WAN bootstrap replayed the register from genesis. Wallets recheck locally available transaction certificates without a network request per payment. It requires coordinated upgrades and full replay. See [measurements and recovery limits](research/v32/field/wan-03/README.md).

[Election 24 field report](research/v32/field/wan-07/README.md).
The archive profile now proposes complete zero-fee proofs in bounded batches.
Seal proposers can reuse matching proofs archived after a freeze report.
Local coin timers can catch up using distinct authenticated view reports.
Archive capacity and sustained WAN operation remain open issues.

## What is Omunta?

Omunta is an experimental digital cash system. Payments are finalised by certificates
from a known set of **equal voting seats** (guardians) instead of by proof of work or by
coin-weighted stake. A recipient checks the certificate and knows, under stated
assumptions, that a payment is final.

* **Every coin is its own consensus object.** Unrelated payments are never globally
  ordered.
* **Regional quorums.** Seats are grouped into seven regions. The *Adaptive Q7* rule
  guarantees that two valid certificates overlap in at least three regions (proved, and
  machine-checked with Z3).
* **Post-quantum by default.** ML-DSA-65 signatures and ML-KEM-768 memos via native
  OpenSSL ≥ 3.5. No home-made cryptography, no silent fallback.
* **Fixed monetary policy.** 20 OMT per 300 s round, halving every 420,420 rounds,
  hard cap 16,816,799.94534540 OMT, no premine, no founder share, nothing is ever burned.
  54 % of each reward is available at once, 46 % is locked for 180 days.
* **No Mercy.** A verifiable double-signing proof bans the operator and moves its locked
  reserve into a keyless recycling pool.
* **Rewards for verification.** Full nodes can earn a share of each round by delivering
  verifiable service, not only seat holders.
* **Self-healing.** Nodes that lose their ledger rebuild it from certified fragments.

The central open problem is stated plainly: a signature proves which key voted, not who
controls it. See the whitepaper, Section 3, and [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## Status

[Register stall at step 804 and recovery tests](research/v32/field/wan-06/README.md).
Nodes now schedule three coin timers by default and revalidate stored pending payments
after restart. Sustained WAN operation under load remains under investigation.

Omunta runs a **research testnet**. The Docker node runs in the background. [Check restart settings](https://omunta.org/testnet/en/#restart) or [set a payout address on a separate wallet device](https://omunta.org/testnet/en/#payouts). [Start a wallet or node with Docker or join on Debian 13](https://omunta.org/testnet/en/#install). [Genesis](https://explorer.omunta.org/#testnet/genesis) · [Explore testnet transactions](https://explorer.omunta.org/#testnet) or inspect the [installer](site/testnet/join.py). [Live counters](https://omunta.org/testnet/stats.json) come from one node. The counts describe seats and service accounts, not unique people. [Field log](tools/portal/README.md) · [Community forum](https://forum.omunta.org/) · [GitLab](https://gitlab.pondsec.com/PondSec/omunta) · [Citing source revisions](docs/whitepaper/README.md).

The [launch archive](research/v32/field/launch/README.md) covers genesis and the first certified payments. In the [first documented private WAN run](research/v32/field/wan-01/README.md),
an invited full node delivered service over the Internet and claimed test units.
A [second run](research/v32/field/wan-02/README.md) measured 100 sequential wallet payments and checked them against a remote replica.
All 28 guardians still shared one physical host. The single authoritative list of
open work, with status and evidence for every item, is [TODO.md](TODO.md).

| Achieved in the lab | Still open |
|---|---|
| Certified payments, wallet, explorer, node | Seat admission without endorsement by existing guardians |
| 28-guardian Q7 and AQ7 networks recovered from repeated failures and partitions | Networks above 64 seats |
| Ledger recovery from fragments | Four independent participants and operation after founder exit |
| Supply conservation verified to the atom | External security audit and legal review |
| Proofs of the quorum rule (Z3, TLA+) | Long runs of 7 and 30 days |
| PoCC in the protocol path (`v32-pocc`): plots verified by every replica, bandwidth attested by a majority of three assigned probers, unit-weighted guardian lottery seeded by a commit-reveal beacon | Trustless bandwidth proof, prober capacity above ~5,600 units, WAN measurement |

The opt-in [live AQ7 profile](docs/v32/aq7/RECONFIGURATION.en.md#live-registry-handover-q7-003a)
uses `v32-aq7-live` in a fresh genesis. In a loopback test, 56 daemons
replayed the same 28 → 56 handover and the following round after a guardian
crash. The 56 → 28 direction was tested at registry level. Existing AQ7 and
PoCC profiles keep their original layouts. The controller models up to 840
seats. Receipt limits currently prevent live growth to 196 or more.

Large Adaptive Q7 genesis files store declarations individually and retain the same
fingerprint. The node serves them in bounded API pages and the wallet verifies and caches
the complete genesis. The 84-seat tests and outstanding network checks are described in the
[scaling report](docs/v32/SKALIERUNG.en.md).

Sybil resistance in the research profile `v32-pocc`: every seat candidate must keep ticket-bound
chiapos plots and measured upload for 180 epochs, with a single global probe window. At 28 × 1 Gbit/s the model supports
at most 5,600 full-rate units with balanced assignments. This is a planning limit, not a
registry cap or a WAN measurement. Unequal streams can inflate bandwidth credits.
[Local PoCC tools](docs/v32/PROTOCOL.en.md#local-pocc-operations-pocc-002) prepare ticket keys, plots, registration, proof envelopes, signed probe reports and beacon commitments with `omunta pocc`.
On a trusted local PoCC node, GET `/v1/pocc?cred=ID` returns the public ticket, challenge, deadline, pending plots and assigned probers for one admitted credential.
For PoCC genesis use `omunta devnet init --dir lab --sizes 4,4,4,4,4,4,4 --profile v32-pocc-strict --pocc-probers 15 --full-nodes 0` with the v31-lab extra. The default remains three probers.
[Strict window planning](docs/v32/aq7/SYBIL_RESISTANCE.en.md#15-strict-window-planning-pocc-002b) accounts for the actual assigned receivers and their individual payload budgets.
The opt-in genesis profile `v32-pocc-strict` bounds credit under an honest prober majority
and disjoint simultaneous streams. Three balanced probers require 7.5 Mbit/s for one 5 Mbit/s unit.
Strict candidates must retain capacity through the latest closed epoch at cutoff and election.
Splitting across admission cohorts can help even with one seat rotated per election.
In the 28-seat simulation, 15 % of all capacity blocks liveness in about 3 % of seat configurations. A
committed guardian seat that withholds its beacon secret can still choose once between two lottery
seeds; it is visible and barred.
A [separate recovery experiment](docs/v32/aq7/SYBIL_RESISTANCE.en.md#16-pocc-002e--recovery-after-a-certified-cutoff) produced identical outputs with seven silent seats after certification. Four early omissions can prevent release in version 2. Version 3 covers seven static omissions if all honest groups are included on time. Its 13 receipt lists total about 10 MB at full capacity. No PoCC consensus profile uses this recovery experiment.
The [Sybil assessment](docs/v32/aq7/SYBIL_RESISTANCE.en.md#18-sybil-001--economic-limit) establishes a conditional minimum of 2.2125 GB per qualified unit over 180 epochs in the strict default model.
It guarantees no positive cash cost per identity. Keys, tickets, addresses and regions cannot establish independent operators. Public deployment remains unapproved.
The [strict registry audit](src/omunta/audit/sybil.py) checks static seat and probe bounds against externally verified control groups.
For unknown ownership use the [global unit election](docs/v32/PROTOCOL.en.md) in a **new isolated network**.
Each qualified single-plot ticket has one entry and requires its own guardian key.
Selection is global and permits several seats under common control. No operator labels are needed.
The profile fixes 15 probers and replaces the cohort cap with a limit of one change per region.
It does not establish an honest majority.

```sh
omunta devnet init --dir units-lab --sizes 4,4,4,4,4,4,4 --profile v32-pocc-units --full-nodes 0
omunta genesis verify units-lab/r0-g0/genesis.json
```

The [offline seat planner](tools/v32/plan_control_rotation.py) rotates 28 seats among at least 42 independently verified control groups. Each group can hold one seat. Missing nominees stop the plan. This experiment cannot change a live committee.
A [lab audit for fixed unit rotations](docs/v32/aq7/SYBIL_RESISTANCE.en.md#12-sybil-001a--fixed-unit-rotation-lab-only) checks coalition limits given externally established control groups.
Details, measurements and open problems: [Sybil resistance](docs/v32/aq7/SYBIL_RESISTANCE.en.md).

See [Docker TCP measurements](docs/v32/aq7/SYBIL_RESISTANCE.en.md#14-docker-tcp-measurements-and-registry-replay) for a separate three-receiver PoCC experiment and signed registry replay.

## Quick start: local devnet in Docker

```sh
docker compose up -d --build
docker compose logs wallet | grep "Open http"   # wallet URL with a one-time session token
```

* Wallet UI: <http://127.0.0.1:8650> (use the URL from the log): balance, send in three
  steps with a review page, receive by QR code, activity, vault and backup, in plain language.
  The running wallet follows the public registry even while locked. After unlock, addresses
  and up to 30 cached movements are available before network checks finish. Only fresh
  verified funds can be spent. Incoming times are local first observations, not settlement
  times. Sent messages are saved inside the encrypted wallet from this version onwards.
  A recovery code cannot reconstruct local copies or observation times.
* Explorer: <http://127.0.0.1:8660>: blocks with detail pages and one search for block
  numbers, transactions, `omt…` addresses, coins and operators
* Node API: <http://127.0.0.1:8645/v1/status>

This starts 4 guardians, 1 full node, the wallet and the explorer with the
*accelerated-test* profile (2 s rounds). An init container generates **insecure
development keys** inside a Docker volume. Stop with `docker compose down` (add `-v` to
delete the state). A 16-guardian / 4-region network is `docker/compose.16-guardians.yml`;
multi-host setups are described in [TESTNET_GUIDE.md](TESTNET_GUIDE.md).

Wallet, explorer and operator console share one flat design system with light and dark
mode and are complete in German and English (`tests/ux`).

For a disposable partition test run `make v19-image` then
`OMUNTA_API_PORT=0 python tools/v19/docker_partition.py`. The test creates a separate
Compose project, disconnects one and then two guardians, checks progress and
halt, reconnects both and requires matching heads on all five nodes. It removes
its temporary containers, networks and volume on exit. This uses accelerated-test.

## Quick start: without Docker

Requires Python ≥ 3.11 and either OpenSSL ≥ 3.5 as the system libcrypto or
`cryptography` 50.x built with ML-DSA and ML-KEM support.

```sh
pip install -e '.[test]'
omunta devnet init --dir ./devnet --sizes 4 --accelerated
for n in r0-g0 r0-g1 r0-g2 r0-g3 full0; do omuntad -c devnet/$n/node.toml & done
omunta net status --api http://127.0.0.1:18649
```

## Programs

| Program | Purpose |
|---|---|
| `omuntad` | the node: P2P, sync, consensus, emission, gossip, persistence, read API, admin socket |
| `omunta` | keys, genesis ceremony, devnet setup, node and guardian administration, wallet commands |
| `omunta-wallet` | local wallet web UI (127.0.0.1 only, session token, keys never leave the process) |
| `omunta-explorer` | read-only explorer for one node's verified state |
| `omunta-research-*` | historical v0.9–v0.18 research tools, **not** the current node |

In the Explorer, **Rewards** shows the connected Full Node’s service balance, locked reserve and local delivery history since startup. **Consensus** explains why PoCC seats cannot establish independent ownership.

## Repository layout

| Path | Content |
|---|---|
| `src/omunta/` | node, wallet, explorer, research profiles |
| `src/omunta_legacy/` | historical C³T Cash research code (v0.9–v0.18) |
| `tests/` | test suites per version (`tests/v19` … `tests/v32`) |
| `tools/` | reproduction scripts, models and release tools |
| `research/` | raw results, logs and measurements, pinned by checksums |
| `docs/` | protocol, reports and research notes; start at [docs/README.md](docs/README.md) |
| `docs/whitepaper/` | whitepaper source |
| `site/` | static website for omunta.org (no tracking, no cookies) |
| `docker/`, `docker-compose.yml` | devnet images and compose files |

## Documentation

| Document | Content |
|---|---|
| [Whitepaper](docs/whitepaper/omunta-whitepaper.md) | draft 2.0 · AQ7 proof, PoCC, payment and election measurements |
| [docs/README.md](docs/README.md) | index of all protocol documents and research reports |
| [ARCHITECTURE.md](ARCHITECTURE.md) | components, state machines, data flow |
| [docs/v19/PROTOCOL.md](docs/v19/PROTOCOL.md) | normative base protocol |
| [THREAT_MODEL.md](THREAT_MODEL.md) | assumptions, attackers, what is and is not defended |
| [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) | open problems, stated plainly |
| [TODO.md](TODO.md) | the single authoritative task list |
| [CHANGELOG.md](CHANGELOG.md) | version history |
| [SECURITY.md](SECURITY.md) | how to report vulnerabilities |
| [CONTRIBUTING.md](CONTRIBUTING.md) | project rules |

**Language.** Everything a newcomer needs is in English. Current research reports that were
written in German have an English version next to them (`NAME.en.md`), linked from
[docs/README.md](docs/README.md). Older version reports (v0.20–v0.26) are kept unchanged as
historical evidence. The task list [TODO.md](TODO.md) is written in German because its status
words are checked by a tool; the field names are explained in [CLAUDE.md](CLAUDE.md).

## How this project is built

Omunta is developed by Joshua Pond with substantial help from AI coding assistants. Their
standing instructions are part of the repository ([AGENTS.md](AGENTS.md),
[CLAUDE.md](CLAUDE.md)). Results are checked by tests, independent reference
implementations and scripts that recompute every published number; checksum manifests
(`SHA256SUMS`, `HEAL-SHA256SUMS`, `research/v32/SHA256SUMS`) pin the evidence.

Criticism is the most useful contribution right now, especially of the Sybil and
operator-independence assumptions. Please open an issue. Report security problems
privately as described in [SECURITY.md](SECURITY.md).

## Name

Omunta is the new name of the project formerly called C³T Cash. From v0.22 on, the
unit is **OMT** and the protocol identifier is `OMUNTA/v0.19`. Networks, wallets and
genesis files created with C³T Cash (up to v0.21) are not compatible. Older reports keep
the old name as historical evidence.

## License

Apache License 2.0 with its explicit patent grant; see [LICENSE](LICENSE), [NOTICE](NOTICE)
and [LICENSE-DECISION.md](LICENSE-DECISION.md). Vendored third-party code keeps its own
license (`src/omunta/wallet/static/vendor/README.md`, `site/assets/katex/LICENSE`,
`tools/whitepaper/vendor/KATEX-LICENSE`). The license grants no trademark rights to the
name Omunta.
