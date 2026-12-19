# Omunta v0.32 – Adaptive Q7 and Proof of Continuous Capacity

*English version of [README.md](README.md). If the two differ, the German file is the reference.*

**Status:** research state, originally on branch `dev-adaptive-q7`. No mainnet, no public
release. The profile `v32-adaptive-q7` is a lab profile. `v32-pocc-lab` is not a genesis
profile but an isolated computational model.

Task status: [TODO.md](../../../TODO.md) is authoritative, entries Q7-001, Q7-001a, Q7-002,
Q7-003, Q7-003a, Q7-003b and POCC-001.

## What is new

| Building block | Location | State |
|---|---|---|
| AQ7 rule 7 × n (n = 4 … 804, multiple of 4) | `src/omunta/core/aq7.py`, rule `aq7` in `core/quorum.py` | exhaustively checked up to n = 20 |
| Independent 21-group reference (exact fractions) | `tests/v32/aq7_reference.py` | 0 deviations |
| Profile `v32-adaptive-q7` | `core/params.py`, geometry domain `OMUNTA/v0.32/geometry` | lab, genesis-bound |
| Risk-based sizing (30 years) | `tools/v32/sizing.py` | factor 20 rejected |
| Deterministic controller | `src/omunta/v32/controller.py` | tested |
| Epoch and reconfiguration engine | `src/omunta/v32/epochs.py` | lab, not in omuntad |
| PoCC lab profile | `src/omunta/v32/pocc.py` | computational model with chiapos |
| Profile `v32-pocc` (PoCC in the protocol path) | `src/omunta/ocgp/pocc.py`, `core/params.py` | lab, genesis-bound, registry and multi-process tests |
| Heal/Vault | `heal/geometry.py` (`plan_monotone`), `heal/rejoin.py`, `src/omunta/v32/heal32.py` | tested |
| UI "Consensus & Decentralization" | explorer `#/consensus`, operator UI, `GET /v1/consensus` | DE/EN, light/dark |
| Tools and raw data | `tools/v32/`, `research/v32/` | reproducible |

## Documents

| File | Content |
|---|---|
| [ADAPTIVE_Q7](ADAPTIVE_Q7.en.md) | rule, parameters, implementations |
| [MATHEMATICAL_PROOFS](MATHEMATICAL_PROOFS.en.md) | proofs and refuted conjectures |
| [MAXIMALITY](MAXIMALITY.en.md) | maximality of Q7 and AQ7 |
| [FORMAL_VERIFICATION](FORMAL_VERIFICATION.en.md) | Z3 proofs for all n, fault budget per geometry, TLA+ models; proven / checked within bounds / open |
| [THIRTY_YEAR_MODEL](THIRTY_YEAR_MODEL.en.md) | risk model, sizing |
| [CORRELATED_RISK](CORRELATED_RISK.en.md) | correlated failures by zone, region, provider, operator |
| [RECONFIGURATION](RECONFIGURATION.en.md) | transitions, certificates, controller |
| [ROTATION](ROTATION.en.md) | selection procedures A–F |
| [POCC](POCC.en.md) | Proof of Continuous Capacity |
| [SYBIL_RESISTANCE](SYBIL_RESISTANCE.en.md) | PoCC in the protocol, attack simulations, Douceur bound |
| [RESOURCE_MODEL](RESOURCE_MODEL.en.md) | capacity function, non-amplification |
| [ECONOMIC_SECURITY](ECONOMIC_SECURITY.en.md) | economics, labels PROVEN … UNKNOWN |
| [SCALING](SCALING.en.md) | measurements 28 … 5628 seats |
| [HEAL_INTEGRATION](HEAL_INTEGRATION.en.md) | heal with AQ7 |
| [VAULT_INTEGRATION](VAULT_INTEGRATION.en.md) | vault without destroying money |
| [TRUST_ASSUMPTIONS](TRUST_ASSUMPTIONS.en.md) | trust assumptions |
| [KNOWN_LIMITATIONS](KNOWN_LIMITATIONS.en.md) | limitations |
| [TEST_REPORT](TEST_REPORT.en.md) | tests and regression |
| [ACCEPTANCE_MATRIX](ACCEPTANCE_MATRIX.md) | acceptance per requirement (English) |
| [NEXT_STEPS](NEXT_STEPS.en.md) | pointer to TODO.md |
| [ABSCHLUSSBERICHT](ABSCHLUSSBERICHT.en.md) | final report |
| Paper | see the [whitepaper](../../whitepaper/omunta-whitepaper.md); dedicated research paper open (TODO Q7-004) |

All numbers come from [research/v32/TABLES.md](../../../research/v32/TABLES.md), which
`tools/v32/report.py` generates from the raw data.

The documents live under `docs/v32/aq7/` because the parallel overall assignment had already
created `docs/v32/ABSCHLUSSBERICHT.md` and other files.

## Reproduction

```sh
python3 -m venv --system-site-packages /tmp/v32venv
/tmp/v32venv/bin/pip install hypothesis networkx scipy chiapos mpmath
export PYTHONPATH=src
/tmp/v32venv/bin/python -m pytest -q tests/v32
python3 tools/v32/aq7_math.py        # ~70 s
python3 tools/v32/sizing.py          # sizing
python3 tools/v32/economics.py
python3 tools/v32/selection.py       # seed 3207
python3 tools/v32/scaling.py
LD_LIBRARY_PATH=/tmp/openssl35/lib python3 tools/v32/process_aq7.py --n 4 --out research/v32/scaling/process-aq7-28.json
python3 tools/v32/build_ui_data.py
python3 tools/v32/report.py          # TABLES.md and SHA256SUMS
```
