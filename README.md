<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/brand/omunta-logo-light.png">
    <img src="assets/brand/omunta-logo-dark.png" alt="Omunta" width="240">
  </picture>
</p>

# Omunta research private testnet

> **Arbeitsstand und offene Aufgaben: [TODO.md](TODO.md)** – die einzige maßgebliche Aufgabenliste (Regeln in [CONTRIBUTING.md](CONTRIBUTING.md)).

Omunta is the new name of the project formerly called C³T Cash. From v0.22
on, the unit is **OMT**, the commands are `omunta`, `omuntad`, `omunta-wallet`
and `omunta-explorer`, the Python package is `omunta` and the protocol
identifier is `OMUNTA/v0.19`. Because the protocol identifier is part of every
signature, address and genesis fingerprint, networks, wallets and genesis files
created with C³T Cash (up to v0.21) are **not compatible**; create a new
genesis. Reports and raw data of v0.19 to v0.21 keep the old name as
historical evidence.

## v0.25.0 economic security research on dev

The isolated `v25-secure` profile adds exclusive reserve obligations: the
46 % guardian reserve is bound per signing epoch and is only released after
the lock period *and* every proof deadline. A conviction confiscates it once.
The reserve gives no vote, seat or selection weight. The explorer has an
"Economic Security" page with the Economic Security Index in four separate
categories (model, observed, conservative, guaranteed). The guaranteed value
is 0; lab measurements never mark a network as measured. Start with
[docs/v25/ECONOMIC_SECURITY.md](docs/v25/ECONOMIC_SECURITY.md) (German) and
the [acceptance matrix](docs/v25/ACCEPTANCE_MATRIX.md). Not released for a
public testnet or a mainnet.

## Cooperative admission research on dev

The `v23-cooperative` profile is an isolated lab experiment. It supports
publicly verifiable applications and a staged guardian handover. Developer
fixtures use disposable keys and explicit qualification overrides. See the
[operator guide](docs/v23/ADMISSION_AND_ROTATION.md) and
[release gates](docs/v23/KNOWN_LIMITATIONS.md).

## v0.22.0 research checkpoint

v0.22 reduces ledger storage without changing a signed byte, lets a new node
join from an IP-only invite without DNS or an open port, and audits every
requirement as runtime, tool, experiment or model. Start with the
[progress log](docs/v22/PROGRESS.md), the [bootstrap guide](docs/v22/BOOTSTRAP.md),
the [storage report](docs/v22/STORAGE.md), the [test report](docs/v22/TEST_REPORT.md)
and the [requirement audit](docs/v22/REQUIREMENT_AUDIT.md). Guardian admissions
and live resizing remain disabled.

## v0.21.0 research checkpoint

Start the [private 32-node lab](docs/v21/PROXMOX.md) or the
[native operator interface](docs/v21/OPERATOR_GUIDE.md). The separate
`v21-custody` genesis adds disjoint signed fragment deliveries, quorum
receipts and certified credits. It assumes a controlled roster and lab demand.
Guardian admissions and live resizing remain disabled. Review the
[test report](docs/v21/TEST_REPORT.md), [acceptance matrix](docs/v21/ACCEPTANCE_MATRIX.md)
and [limitations](docs/v21/KNOWN_LIMITATIONS.md) before running long tests.

## Earlier profiles

The v0.20 alpha keeps the v0.19 reference profiles and adds genesis-pinned
research profiles. The separate weighted laboratory compares 20× Guardian
weight with fixed 70/30 and alternative weights. See the [v0.20 protocols](docs/v20/PROTOCOL.md),
[reward accounting](docs/v20/SERVICE_REWARDS.md) and [laboratory commands](docs/v20/LAB.md).

**Research software. Test units have no intended monetary value.** Do not use
real funds, do not market it as a currency, and do not treat any number in
this repository as proof of real-world security.

Omunta is an experimental digital cash system without Proof of Work, without
Proof of Stake and without mandatory special hardware. v0.19 integrates the
research results of v0.9–v0.18 into one installable, autonomous network:

* **Independent coin histories.** Every coin is a one-shot consensus object.
  Unrelated payments are never globally ordered.
* **One serial registry chain** for emission, guardian accounting (PoEA),
  fees, the recycling pool, membership and discipline.
* **Guardian consensus** with dual-floor quorums (flat supermajority *and*
  enough regions), HotStuff-style views, rotating leaders and a persistent
  sign-once / commit-once journal. Thresholds never drop on timeouts.
* **Post-quantum signatures and memos:** ML-DSA-65 and ML-KEM-768 from native
  OpenSSL (system libcrypto ≥ 3.5 or a capable pyca/cryptography 50.x build).
  Startup self-test; no silent fallback to Ed25519 or other classical schemes.
* **Fixed monetary policy:** 20 OMT per 300 s round, halving every 420,420
  rounds, 8 decimals, maximum 16,816,799.94534540 OMT, no premine, no founder
  share. 54 % of each guardian credit is claimable at once and 46 % is locked
  for 51,840 rounds.
* **No Mercy:** a verifiable double-signing proof bans the identity and all
  its keys and moves its locked reserve into the keyless recycling pool. Coins
  are never burned.

```
             TLS 1.3 + ML-DSA handshake (P2P, public)
   ┌───────────┐   ┌───────────┐   ┌───────────┐   ┌───────────┐
   │ guardian  │───│ guardian  │───│ guardian  │───│ full node │
   │  omuntad     │   │  omuntad     │   │  omuntad     │   │  omuntad     │
   └───────────┘   └───────────┘   └───────────┘   └─────┬─────┘
                                       read API (127.0.0.1) │
                                       ┌──────────────┬─────┴────────┐
                                       │ omunta-wallet   │ omunta-explorer │
                                       │ (keys local) │ (read-only)  │
                                       └──────────────┴──────────────┘
```

## Quick start: local devnet in Docker

```sh
docker compose up -d --build
docker compose logs wallet | grep "Open http"   # wallet URL with a one-time session token
```

* Wallet UI: <http://127.0.0.1:8650> (use the URL from the log)
* Explorer: <http://127.0.0.1:8660>
* Node API: <http://127.0.0.1:8645/v1/status>

This starts 4 guardians, 1 full node, the wallet and the explorer with the
*accelerated-test* profile (2 s rounds, short horizons). An init container
generates **insecure development keys** inside a Docker volume; each node
container sees only its own keys. To claim guardian credit into your wallet:

```sh
docker compose exec r0-g0 omunta guardian claim --keys /var/lib/omunta/keys \
    --api http://127.0.0.1:8645 --to <your omt… address>
```

Stop with `docker compose down` (add `-v` to delete the devnet state). The
16-guardian / 4-region reference network is `docker/compose.16-guardians.yml`.
A multi-host setup with one node per machine is described in
[TESTNET_GUIDE.md](TESTNET_GUIDE.md).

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
| `omunta` | keys, genesis ceremony, devnet setup, node/guardian administration, `omunta wallet …` |
| `omunta-wallet` | local wallet web UI (127.0.0.1 only, session token, keys never leave the process) |
| `omunta-explorer` | read-only explorer for one node's verified state |
| `omunta-research-*` | historical v0.9–v0.18 research tools, **not** the v0.19 node |

## Documentation

| Document | Content |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | components, state machines, data flow |
| [docs/v19/PROTOCOL.md](docs/v19/PROTOCOL.md) | normative protocol: objects, messages, rules, parameters |
| [THREAT_MODEL.md](THREAT_MODEL.md) | assumptions, attackers, what is and is not defended |
| [SECURITY.md](SECURITY.md) | reporting, key handling, deployment rules |
| [TESTNET_GUIDE.md](TESTNET_GUIDE.md) | devnet, Docker, multi-host genesis ceremony, operations |
| [TEST_REPORT.md](TEST_REPORT.md) | what was executed and measured, with results |
| [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) | open problems, stated plainly |
| [ROADMAP.md](ROADMAP.md) | gates before any wider testnet |
| [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) | release procedure |
| [docs/v19/INTEGRATION_REPORT.md](docs/v19/INTEGRATION_REPORT.md) | how v0.18 research was integrated, contradictions resolved |
| [CHANGELOG.md](CHANGELOG.md) | version history |
| [docs/history/](docs/history/) | v0.18 README and security policy; `docs/V*` hold the per-version research notes |

## Status

v0.19 is a **private research testnet**. Guardians in a devnet are keys
generated on one machine, not independent operators. Open problems include
operator independence, trustless admission, censorship by a corrupt quorum,
historical key compromise and economic attack costs; see
[KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## License

No license has been granted yet. The project owner has to choose one (Apache-2.0
is proposed in [LICENSE-DECISION.md](LICENSE-DECISION.md)). Until then all
rights are reserved by the owner. Vendored third-party code keeps its own
license (`src/omunta/wallet/static/vendor/README.md`).
