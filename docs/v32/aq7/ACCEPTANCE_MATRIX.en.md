# Acceptance matrix (main assignment v0.32)

*English version of [ACCEPTANCE_MATRIX.md](ACCEPTANCE_MATRIX.md). If the two differ, the German file is the reference. Historical snapshot; the current state is in [TODO.md](../../../TODO.md).*

| § | Requirement | State | Evidence | TODO |
|---|---|---|---|---|
| 2 | Branch, baseline | met (1,700 passed, 1,462 s) | research/v32/baseline/ | BASE-001a |
| 3 | AQ7 rule, production and reference | met | core/aq7.py, tests/v32/aq7_reference.py | Q7-001 |
| 3 | Proofs (monotonicity … Q7 compatibility) | met, paper proofs and checking | [MATHEMATICAL_PROOFS.en.md](MATHEMATICAL_PROOFS.en.md) | Q7-001 |
| 3 | Maximality | partial (odd d proven, even d open) | [MAXIMALITY.en.md](MAXIMALITY.en.md) | Q7-001, Q7-001a |
| 3 | formal model | open at the time (later: [FORMAL_VERIFICATION.en.md](FORMAL_VERIFICATION.en.md)) | – | Q7-001a |
| 4 | Risk-based sizing, factor 20 rejected | met, second review open | [THIRTY_YEAR_MODEL.en.md](THIRTY_YEAR_MODEL.en.md) | Q7-002 |
| 5 | Adaptive reconfiguration | met in the lab, open in the node | [RECONFIGURATION.en.md](RECONFIGURATION.en.md) | Q7-003, Q7-003a |
| 5 | Resumption after halt | Passed with 28 guardians after three restarts and one 14/14 partition per profile, for Q7 and AQ7 on loopback | [TEST_REPORT.en.md](TEST_REPORT.en.md) | Q7-003b |
| 6 | PoCC research profile | met in the lab; 64 GiB incompatible with k = 32 | [POCC.en.md](POCC.en.md) | POCC-001 |
| 7 | Selection comparison A–F | met (simulation) | [ROTATION.en.md](ROTATION.en.md) | POCC-001 / ROT-001b |
| 8 | Economic model, lower bound €0 | met | [ECONOMIC_SECURITY.en.md](ECONOMIC_SECURITY.en.md) | POCC-001 |
| 9 | Scaling 28 … 5,628 | measurement and model met; real network only 28 | [SCALING.en.md](SCALING.en.md) | Q7-003, SCALE-001 |
| 10 | Heal/vault without destroying money | met | [HEAL_INTEGRATION.en.md](HEAL_INTEGRATION.en.md), [VAULT_INTEGRATION.en.md](VAULT_INTEGRATION.en.md) | – |
| 11 | UI "Consensus & decentralization" DE/EN, light/dark | met (explorer, operator, API) | tests/v32/test_consensus_view.py | – |
| 12 | Documentation | met (docs/v32/aq7) | [README.en.md](README.en.md) | – |
| 12 | LaTeX paper | open at the time (later: [whitepaper](../../whitepaper/omunta-whitepaper.tex)) | – | Q7-004 |
| 13 | Reproducibility | met | research/v32/TABLES.md, SHA256SUMS | – |
| 14 | Final regression | see TEST_REPORT | [TEST_REPORT.en.md](TEST_REPORT.en.md) | BASE-001d |
