# Abnahmematrix v0.26

Zustände: **IMPLEMENTED** · **TESTED** · **MEASURED** · **SIMULATED** ·
**PROVEN_UNDER_EXPLICIT_ASSUMPTIONS** · **PARTIALLY_SOLVED** · **OPEN** ·
**DISPROVEN** · **BLOCKED**. Mehrere Zustände bedeuten: alle zutreffend.
Ausgangsstand `cb94dba` (v0.25, 1116 Tests). Code-Stand v0.26.0: `1aff61b`,
1290 Tests grün; finaler Stand `ca2184a`: 1294 Tests grün.

| # | Anforderung (Abschnitt) | Zustand | Evidenz | Offen / Grenze |
|---|---|---|---|---|
| 1 | Verfahren ohne PoW, PoS, Kapitalgewichtung, käufliche Mandate, Gründerrechte, Biometrie, zentrale Datenbank (1) | IMPLEMENTED, TESTED | PROTOCOL_CHANGES; `test_reserve_size_never_changes_the_v26_plan`, `test_no_founder_flag_and_genesis_cohort_is_ordinary` | Aufnahme bleibt Quorum-Review (keine *permanente* Instanz, aber eine wechselnde) |
| 2 | fünf Ziele getrennt (1) | IMPLEMENTED (Dokumentation) | DECENTRALIZATION §3, MATHEMATICAL_MODEL §2 | Ziel 1 OPEN |
| 3 | Bestandsaufnahme, Baseline, v0.25-Angaben geprüft (2) | MEASURED | `regression-baseline-cb94dba.txt`, DECENTRALIZATION §2, ESI_RECONCILIATION §1 | 168/168 und "78 neue Tests" nicht neu ausgeführt |
| 4 | Problem A (Block unter FIFO) (3) | PROVEN_UNDER_EXPLICIT_ASSUMPTIONS, TESTED, SIMULATED | K1; `test_block_group_capped_in_v26_but_takes_every_seat_in_v25`; FIFO_ANALYSIS | nur zeitlich konzentrierte Gruppen |
| 5 | Problem B (lokal vs. global) (3) | IMPLEMENTED (globaler Cap), MEASURED (exakt) | CONCENTRATION_ANALYSIS §3–4 | regionale Blockade bleibt stärker als flach |
| 6 | Problem C (Schlüssel ≠ Betreiber) (3) | OPEN; Anzeige IMPLEMENTED | Betreiber UNKNOWN, `test_operators_are_unknown_and_keys_are_not_operators` | – |
| 7 | Abhängigkeit von A1 reduzieren (3) | PARTIALLY_SOLVED | TRUST_ASSUMPTIONS §4, `V_dynamic` | verteilte Gruppen |
| 8 | Literatur verifiziert (4) | IMPLEMENTED | DECENTRALIZATION §4 | ein Titel nicht verifizierbar, so dokumentiert |
| 9 | ≥ 6 Rotationsmodelle (5) | IMPLEMENTED, SIMULATED | ROTATION_CANDIDATES, `research/rotation26.py`, `trustcap26.py` | C experimentell |
| 10 | Modell E Referenz und Formeln (5) | PROVEN (Arithmetik), TESTED | `test_trust_capacity_reference` | Zielkonflikt Kern dokumentiert |
| 11 | Konzentrationsanalyse, Kennzahlen, fünf Ebenen (6) | IMPLEMENTED, MEASURED | CONCENTRATION_ANALYSIS, `/v1/decentralization` | Betreiber UNKNOWN |
| 12 | F1–F10 (7) | siehe FAIRNESS_PROOFS | F2 streng DISPROVEN (Gegenbeispiel), Rest bewiesen/getestet | – |
| 13 | 30-Jahres-Modelle, Größen 4–256, Populationen 28–1 000 000 (8) | SIMULATED, exakte Analyse | THIRTY_YEAR_MODEL, `committee-probabilities.json` | Boole-Schranken grob |
| 14 | historische Werte reproduziert und Übertragbarkeit geprüft (9) | TESTED | `test_historical_figures_reproduce`, MATHEMATICAL_MODEL §8 | nicht übertragbar (regional) |
| 15 | Zielwerte Blockade < 1 %, Kontrolle < 10⁻⁸ über 30 J. (9) | PARTIALLY_SOLVED | CONCENTRATION_ANALYSIS §4 | nur große Geometrien/kleine Anteile, nicht bei ≤ 64 Sitzen und 15 % |
| 16 | ESI_CONSERVATIVE ≥ 10 im begründeten Bereich (9) | PARTIALLY_SOLVED | ESI_RECONCILIATION §3 (Labor 74,60; Jahr 1, 16 Sitze, M = 16: 80,56) | bei großem Pool < 10 |
| 17 | Generationswechsel (10) | IMPLEMENTED (bestehend), TESTED | GENERATION_TRANSITION §5 | vorwärtssichere Signaturen OPEN |
| 18 | ESI erhalten, V-Prüfung, Langzeitrechnung abgeglichen (11) | TESTED | ESI_RECONCILIATION, `test_v_bounds_and_v26_conservative_uses_dynamic_bound` | V nicht verbesserbar ohne stärkere Annahme |
| 19 | Entscheidungsmatrix, Profil v26-decentralized genesis-gebunden, v25 reproduzierbar (12) | IMPLEMENTED, TESTED | ROTATION_DECISION, `test_parameters_are_bound_into_the_genesis_fingerprint`, `test_v25_secure_history_replays_byte_identically` | nicht produktiv aktiviert |
| 20 | Explorer Dezentralisierung, sechs Stati, DE/EN, hell/dunkel, Desktop/Mobil (13) | IMPLEMENTED, TESTED | `test_v26_view.py`, Browserprüfung (TEST_REPORT §3) | Mobil-Überlauf der gemeinsamen Kopfzeile (bestand vorher) |
| 21 | Tests aller Arten, Regression (14) | TESTED | TEST_REPORT | – |
| 22 | Performance 4/7/16/32/64 (15) | MEASURED (Prozess: 4; Registry: 4/16/64) | SCALING | Prozesse 7–64 nicht gemessen; keine Hardwaremessung |
| 23 | Dokumentation 18 Dateien, Experimente mit allen Pflichtangaben (16) | IMPLEMENTED | docs/v26, THIRTY_YEAR_MODEL §1, FIFO_ANALYSIS §1 | – |
| 24 | 20 Fragen und drei Zielbewertungen (17) | IMPLEMENTED | DECENTRALIZATION §6–7 | – |
| 25 | lokale Commits, kein Push, Bundle (18) | IMPLEMENTED | Abschlussbericht | – |
