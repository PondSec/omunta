# Abnahmematrix (Hauptauftrag v0.32)

| § | Anforderung | Stand | Beleg | TODO |
|---|---|---|---|---|
| 2 | Branch, Baseline | erfüllt (1 700 bestanden, 1 462 s) | research/v32/baseline/ | BASE-001a |
| 3 | AQ7-Regel, Produktion und Referenz | erfüllt | core/aq7.py, tests/v32/aq7_reference.py | Q7-001 |
| 3 | Beweise (Monotonie … Q7-Kompatibilität) | erfüllt, Papierbeweise und Prüfung | MATHEMATICAL_PROOFS.md | Q7-001 |
| 3 | Maximalität | teilweise (d ungerade bewiesen, d gerade offen) | MAXIMALITY.md | Q7-001, Q7-001a |
| 3 | formales Modell | offen | – | Q7-001a |
| 4 | Risikobasierte Dimensionierung, Faktor 20 verworfen | erfüllt, Zweitprüfung offen | THIRTY_YEAR_MODEL.md | Q7-002 |
| 5 | Adaptive Rekonfiguration | im Labor erfüllt, im Node offen | RECONFIGURATION.md | Q7-003, Q7-003a |
| 5 | Wiederaufnahme nach Halt | Mit 28 Guardians für Q7 und AQ7 nach drei Neustarts je Profil sowie je einer 14/14-Partition im Loopback-Labor bestätigt | TEST_REPORT.md | Q7-003b |
| 6 | PoCC-Forschungsprofil | im Labor erfüllt; 64 GiB unvereinbar mit k = 32 | POCC.md | POCC-001 |
| 7 | Auswahlvergleich A–F | erfüllt (Simulation) | ROTATION.md | POCC-001 / ROT-001b |
| 8 | Ökonomisches Modell, Untergrenze 0 € | erfüllt | ECONOMIC_SECURITY.md | POCC-001 |
| 9 | Skalierung 28 … 5 628 | Messung und Modell erfüllt; echtes Netz nur 28 | SCALING.md | Q7-003, SCALE-001 |
| 10 | Heal/Vault ohne Geldvernichtung | erfüllt | HEAL_INTEGRATION.md, VAULT_INTEGRATION.md | – |
| 11 | UI „Konsens & Dezentralisierung“ DE/EN, hell/dunkel | erfüllt (Explorer, Operator, API) | tests/v32/test_consensus_view.py | – |
| 12 | Dokumentation | erfüllt (docs/v32/aq7) | README.md | – |
| 12 | LaTeX-Paper | **offen** (aus Zeitgründen nicht erstellt) | – | Q7-004 |
| 13 | Reproduzierbarkeit | erfüllt | research/v32/TABLES.md, SHA256SUMS | – |
| 14 | Abschlussregression | siehe TEST_REPORT.md | TEST_REPORT.md | BASE-001d |
