# Documentation index

Omunta grew through many research versions. Reports of each version are kept unchanged as
historical evidence; later versions refine or overturn earlier results. When two documents
disagree, the newer version wins, and [TODO.md](../TODO.md) is the only authoritative
statement of what is open. Some newer reports are in German.

## Start here

| Document | Content |
|---|---|
| [Whitepaper](whitepaper/omunta-whitepaper.md) | the whole design in one paper, with proofs and limits ([PDF](../site/whitepaper/omunta-whitepaper.pdf)) |
| [../ARCHITECTURE.md](../ARCHITECTURE.md) | components, state machines, data flow |
| [v19/PROTOCOL.md](v19/PROTOCOL.md) | normative base protocol (objects, messages, rules, parameters) |
| [../THREAT_MODEL.md](../THREAT_MODEL.md) | assumptions and attackers |
| [../KNOWN_LIMITATIONS.md](../KNOWN_LIMITATIONS.md) | open problems of the base node |
| [../TESTNET_GUIDE.md](../TESTNET_GUIDE.md) | devnet, Docker, genesis ceremony |

## Current research (v0.32)

| Topic | Documents |
|---|---|
| Adaptive Q7 quorum rule | [v32/aq7/README.md](v32/aq7/README.md), [ADAPTIVE_Q7](v32/aq7/ADAPTIVE_Q7.md), [MATHEMATICAL_PROOFS](v32/aq7/MATHEMATICAL_PROOFS.md), [FORMAL_VERIFICATION](v32/aq7/FORMAL_VERIFICATION.md) |
| Proof of Continuous Capacity | [v32/aq7/POCC.md](v32/aq7/POCC.md), [RESOURCE_MODEL](v32/aq7/RESOURCE_MODEL.md), [v31/SYBIL_UND_SPEICHER.md](v31/SYBIL_UND_SPEICHER.md) |
| Rotation and admission | [v32/aq7/ROTATION.md](v32/aq7/ROTATION.md), [RECONFIGURATION](v32/aq7/RECONFIGURATION.md), [v32/ROTATION_HORIZONT.md](v32/ROTATION_HORIZONT.md) |
| Economics | [v32/aq7/ECONOMIC_SECURITY.md](v32/aq7/ECONOMIC_SECURITY.md), [THIRTY_YEAR_MODEL](v32/aq7/THIRTY_YEAR_MODEL.md), [v32/VERGUETUNG.md](v32/VERGUETUNG.md) |
| Scaling | [v32/SKALIERUNG.md](v32/SKALIERUNG.md), [v32/aq7/SCALING.md](v32/aq7/SCALING.md) |
| Recovery and vault | [v32/HEAL_BATCH.md](v32/HEAL_BATCH.md), [heal/STATUS.md](heal/STATUS.md), [v32/TRESOR_DIENST.md](v32/TRESOR_DIENST.md) |
| Protocol changes of v0.32 | [v32/PROTOCOL.md](v32/PROTOCOL.md) |
| Release criteria | [v32/FREIGABE.md](v32/FREIGABE.md) |
| Summary report | [v32/ABSCHLUSSBERICHT.md](v32/ABSCHLUSSBERICHT.md) |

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
