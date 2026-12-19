# Documentation index

Omunta grew through many research versions. Reports of each version are kept unchanged as
historical evidence; later versions refine or overturn earlier results. When two documents
disagree, the newer version wins, and [TODO.md](../TODO.md) is the only authoritative
statement of what is open.

**Languages.** New documents are written in English. Current German documents (v0.28, v0.31,
heal, v0.32 and research/v32) have an English version next to them, named `NAME.en.md`; the
links below point to it. If the two differ, the German original is the reference. The
historical reports v0.20–v0.26 and the early flat files stay in German or English as they were
written. The generated snapshot `v32/ABNAHMEMATRIX.md` and the generated tables in
`research/v32/TABLES.md` are not translated; their source is [TODO.md](../TODO.md) and the raw
data.

## Start here

| Document | Content |
|---|---|
| [Private launch archive](../research/v32/field/launch/README.md) | Genesis parameters, first claims and transactions, replay checks |
| [Private WAN run 02](../research/v32/field/wan-02/README.md) | Wallet payments, remote visibility, VM load and missed service receipts |
| [Private WAN run 01](../research/v32/field/wan-01/README.md) | External full node, service delivery, claim and replica measurements |
| [Whitepaper](whitepaper/omunta-whitepaper.md) | the whole design in one paper, with proofs and limits ([PDF](../site/whitepaper/omunta-whitepaper.pdf)) |
| [../ARCHITECTURE.md](../ARCHITECTURE.md) | components, state machines, data flow |
| [v19/PROTOCOL.md](v19/PROTOCOL.md) | normative base protocol (objects, messages, rules, parameters) |
| [../THREAT_MODEL.md](../THREAT_MODEL.md) | assumptions and attackers |
| [../KNOWN_LIMITATIONS.md](../KNOWN_LIMITATIONS.md) | open problems of the base node |
| [../TESTNET_GUIDE.md](../TESTNET_GUIDE.md) | devnet, Docker, genesis ceremony |

## Current research (v0.32)

| Topic | Documents |
|---|---|
| Adaptive Q7 quorum rule | [v32/aq7/README](v32/aq7/README.en.md), [ADAPTIVE_Q7](v32/aq7/ADAPTIVE_Q7.en.md), [MATHEMATICAL_PROOFS](v32/aq7/MATHEMATICAL_PROOFS.en.md), [MAXIMALITY](v32/aq7/MAXIMALITY.en.md), [FORMAL_VERIFICATION](v32/aq7/FORMAL_VERIFICATION.en.md) |
| Risk and sizing | [THIRTY_YEAR_MODEL](v32/aq7/THIRTY_YEAR_MODEL.en.md), [CORRELATED_RISK](v32/aq7/CORRELATED_RISK.en.md), [TRUST_ASSUMPTIONS](v32/aq7/TRUST_ASSUMPTIONS.en.md) |
| Proof of Continuous Capacity | [POCC](v32/aq7/POCC.en.md), [Sybil resistance](v32/aq7/SYBIL_RESISTANCE.en.md), [RESOURCE_MODEL](v32/aq7/RESOURCE_MODEL.en.md), [v31 Sybil and storage](v31/SYBIL_UND_SPEICHER.en.md) |
| Rotation and admission | [ROTATION](v32/aq7/ROTATION.en.md), [RECONFIGURATION](v32/aq7/RECONFIGURATION.en.md), [diversity horizon](v32/ROTATION_HORIZONT.en.md) |
| Economics and compensation | [ECONOMIC_SECURITY](v32/aq7/ECONOMIC_SECURITY.en.md), [full-node compensation](v32/VERGUETUNG.en.md), [service rotation profile](v32/PROTOCOL.en.md) |
| Scaling | [size limits](v32/SKALIERUNG.en.md), [SCALING](v32/aq7/SCALING.en.md) |
| Recovery and vault | [decision batch](v32/HEAL_BATCH.en.md), [Heal and vault inventory](v32/HEAL_UND_TRESOR_BESTAND.en.md), [vault service](v32/TRESOR_DIENST.en.md), [vault variants](v32/TRESOR_VARIANTEN.en.md), [HEAL_INTEGRATION](v32/aq7/HEAL_INTEGRATION.en.md), [VAULT_INTEGRATION](v32/aq7/VAULT_INTEGRATION.en.md) |
| Heal (shared recovery) | [status and measurements](heal/STATUS.en.md), [daemon integration](heal/INTEGRATION.en.md), [operating guide](heal/BETRIEB.en.md) |
| Q7 for 28 seats (v0.28) | [Q7 rule](v028/Q7.en.md), [test network](v028/TESTNETZ.en.md), [recovery integration](v028/RECOVERY-INTEGRATION.en.md), [final report](v028/ABSCHLUSSBERICHT.en.md) |
| Release criteria | [release criteria](v32/FREIGABE.en.md), [eCash interfaces](v32/ECASH_SCHNITTSTELLEN.en.md) |
| Tests | [AQ7 test report](v32/aq7/TEST_REPORT.en.md), [dev regression](../research/v32/DEV_REGRESSION.en.md), [v0.32 test report](../research/v32/TEST_REPORT_V32.en.md), [baseline](../research/v32/BASELINE.en.md) |
| Summary reports | [work list report](v32/ABSCHLUSSBERICHT.en.md), [AQ7 final report](v32/aq7/ABSCHLUSSBERICHT.en.md), [known limitations](v32/aq7/KNOWN_LIMITATIONS.en.md), [next steps](v32/aq7/NEXT_STEPS.en.md) |

## Research history

| Version | Folder | Focus |
|---|---|---|
| v0.6–v0.18 | `docs/*.md` (flat files such as `V12_ADMISSION.md`, `DSCE_PROTOCOL.md`), [HISTORY.md](HISTORY.md), [history/](history/) | early C³T Cash research: topology, admission, resource election, PoEA |
| v0.19 | [v19/](v19/) | integrated node, base protocol |
| v0.20 | [v20/](v20/) | research profiles, service rewards |
| v0.21 | [v21/](v21/) | 32-node lab, custody credits |
| v0.22 | [v22/](v22/) | storage, bootstrap, requirement audit |
| v0.23 | [v23/](v23/) | cooperative admission |
| v0.24 | [v24/](v24/) | open participation, rotation |
| v0.25 | [v25/](v25/) | economic security, exclusive reserve |
| v0.26 | [v26/](v26/) | decentralisation, 30-year model |
| v0.28 | [v028/](v028/) | Q7 rule for 28 seats, recovery |
| v0.31 | [v31/](v31/) | Sybil resistance and storage |
| heal | [heal/](heal/) | shared recovery |
| v0.32 | [v32/](v32/) | Adaptive Q7, PoCC, rotation, vault |

Raw data and logs for every version live under [../research/](../research/), the
reproduction scripts under [../tools/](../tools/).
