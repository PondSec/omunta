# Abnahmematrix v0.25

Zustände: **IMPLEMENTED** · **TESTED** · **MEASURED** · **SIMULATED** ·
**MATHEMATICALLY_PROVEN_UNDER_ASSUMPTIONS** · **OPEN** · **BLOCKED** ·
**FAILED**. Mehrere Zustände bedeuten: alle zutreffend.

Ausgangsstand `cc9536c` (v0.24.0, 1038 Tests grün). Code-Stand der
Abnahme: siehe [TEST_REPORT.md](TEST_REPORT.md).

| # | Anforderung (Abschnitt) | Zustand | Evidenz | Offen / Grenze |
|---|---|---|---|---|
| 1 | Ziel: wirtschaftliche Abschreckung ohne PoW/PoS, keine Einzahlung, keine Stimmen durch Vermögen (1) | IMPLEMENTED, TESTED | ECONOMIC_SECURITY §6, `test_reserve_size_never_changes_seats_quorum_or_rotation_order` | Sybil-Resistenz OPEN |
| 2 | Bestandsaufnahme v0.24 (2) | IMPLEMENTED | ECONOMIC_SECURITY §1, `research/v25/regression-baseline-cc9536c.txt` | – |
| 3 | Geldpolitik geprüft und erhalten (3) | TESTED | `test_full_emission_reaches_the_cap_exactly`, Supply-Invariante | – |
| 4 | Ganzzahl-Atome, keine Floats im Konsens (3) | IMPLEMENTED, TESTED | `core/reserve.py`; `econ` lehnt Floats ab (`test_probabilities_reject_floats_and_out_of_range`) | Gebührenszenarien des Simulationswerkzeugs in Gleitkomma erzeugt (kein Konsens) |
| 5 | ESI-Funktionen (4) | IMPLEMENTED, TESTED | `econ/esi.py`, `tests/v25/test_esi.py` (20 Tests) | – |
| 6 | konservative Rundung (4) | TESTED | `test_required_reserve_is_the_smallest_sufficient_amount`, `test_covered_gain_rounds_down`, `test_display_rounds_down` | – |
| 7 | Sonderfälle, UNKNOWN statt Standardwert (4) | TESTED | `test_unknown_input_stays_unknown`, `test_zero_gain_is_undefined_not_infinite_security`, `test_amounts_reject_contradictions_and_overflow` | – |
| 8 | getrennte Kategorien MODEL/OBSERVED/CONSERVATIVE/GUARANTEED (4) | TESTED | `test_categories_cannot_be_mixed`, `test_guaranteed_value_needs_assumptions` | – |
| 9 | exklusive persistente Reservebindung, Bilanzklassen (5) | IMPLEMENTED, TESTED | `core/reserve.py`, `tests/v25/test_reserve.py` (12 Testfunktionen inkl. Hypothesis) | – |
| 10 | Zustandsautomat mit allen Feldern (5) | IMPLEMENTED, TESTED | DYNAMIC_RESERVE §3–4, `ReserveBook.check` | – |
| 11 | atomar, Neustart, Replay (5) | TESTED, MEASURED | `test_persistence.py`, Gruppe B 42/42, Replay gleicher Root (resources.json) | – |
| 12 | erhalten bei Guardian-, Schlüsselwechsel, Austritt (5) | TESTED (Wechsel), IMPLEMENTED (Schlüssel, Austritt) | `test_handover_*`, `test_evidence_after_handover_*`, Gruppe C 42/42 | Schlüsselwechsel nicht eigens getestet |
| 13 | Freigabe erst nach Sperrfrist und allen Fristen; keine doppelte Freigabe/Beschlagnahme (5) | TESTED, MATHEMATICALLY_PROVEN_UNDER_ASSUMPTIONS | `test_matured_reserve_waits_for_the_proof_deadline`, `test_no_release_before_deadline_per_operator`, `test_conviction_confiscates_bound_reserve_once`, Satz 1 | A1–A4 unbelegt |
| 14 | unabhängig durch Full Nodes prüfbar (5) | IMPLEMENTED, TESTED | `audit/reserve.py`, `test_random_histories_conserve_money_and_match_the_auditor` | – |
| 15 | historische Ansprüche unverändert (5) | TESTED | `test_compat.py` (v24-Historie byte-identisch) | – |
| 16 | Verpflichtungen nur bei objektivem Beweis; Abgrenzung Ausfall/Verdacht (6) | IMPLEMENTED | DYNAMIC_RESERVE §6 | Beweisformate für weitere Fehlverhalten OPEN |
| 17 | Auswirkungen auf Durchsatz, Liquidität, Fortschritt (6) | MEASURED, SIMULATED | gleiche Nachrichten/Signaturen; `deferred_releases = 0` normativ | – |
| 18 | Testumgebung Sanktionierung, 4 Gruppen × 42 (7) | IMPLEMENTED, MEASURED | `tools/v25/sanction_trials.py`, Serie 2 168/168 | nur Labor, Geometrie [4] |
| 19 | 8 Erfolgskriterien, Fehlschläge dokumentiert (7) | MEASURED | Serie 1 156/168 (12 Harness-Fehlschläge) berichtet | – |
| 20 | Clopper-Pearson, Bonferroni, allgemeiner Fall (8) | IMPLEMENTED, TESTED | `econ/stats.py`, `tests/v25/test_stats.py` (7 Tests, gegen Beta-Quantile) | – |
| 21 | Abhängigkeit, Seeds, systematische Fehler, Labor vs. Produktion (8) | IMPLEMENTED | STATISTICAL_METHODS §2, Replikation 168/168 identisch | systematische Fehler nicht quantifiziert |
| 22 | Referenzfälle A–D (9) | TESTED | `test_case_a…d` | – |
| 23 | 16 historische Szenarien (9) | TESTED | `test_historical_sixteen_scenarios_reproduce` – exakt reproduziert | – |
| 24 | 999 OMT nicht universell (9) | TESTED | `test_historical_999_omt_is_not_a_universal_minimum` | – |
| 25 | 30 Jahre + alle Halvings, 7 Netzgrößen, 6 Populationen, 6 Gebührenszenarien, Sensitivität, Break-even (10) | SIMULATED, TESTED | `research/v25/longterm.json`, `test_longterm.py` | 100/202 analytisch; Gebühren angenommen |
| 26 | Quorumüberschneidung, Verfügbarkeit, regionale Ausfälle (11) | IMPLEMENTED, TESTED | `econ/concentration.py`, `test_max_non_quorum_matches_brute_force` | – |
| 27 | Konzentration durch Rotation mit tatsächlicher Strategie (11) | SIMULATED | `research/v25/rotation-concentration.json` | **Befund:** Block-Eintritt erreicht min_conflict; Gegenmaßnahme OPEN |
| 28 | organisatorische Abhängigkeiten, Betreiberunabhängigkeit (11) | OPEN | nur selbstdeklarierte Tags | nicht beweisbar |
| 29 | Reserve nie als Unabhängigkeitsnachweis; ESI ersetzt keine Konsensgarantie (11) | IMPLEMENTED | Explorer-Hinweise, API `note` | – |
| 30 | kein verstecktes PoS (12) | TESTED | Satz 3, Test (Nr. 1) | kein formaler Beweis über alle Codepfade |
| 31 | PoS-Vergleich, Konzentration durch lange Bindung (12) | IMPLEMENTED (Dokumentation) | ECONOMIC_SECURITY §6 | Effekt nicht gemessen |
| 32 | Performanz vor/nach (13) | MEASURED | `research/v25/resources.json`, `process-v24.json`, `process-v25.json` | keine schwache Hardware |
| 33 | keine unbeschränkten Listen, inkrementell (13) | IMPLEMENTED, TESTED | `MAX_RECENT = 64`, Historie 512, Invariante | – |
| 34 | Explorer „Economic Security“, DE/EN, hell/dunkel, Status, nie Grün bei Unbekanntem (14) | IMPLEMENTED, TESTED, MEASURED | Browserprüfung in `process-v25.json` (4 Kombinationen, Badge `warn`), Screenshots `research/v25/gui/`, `test_unknown_gain_or_missing_report_is_never_green` | Betreiberoberfläche (Wallet) nicht erweitert |
| 35 | Testarten (15) | TESTED | 78 Tests in `tests/v25`, volle Suite grün | Browser-Test als Werkzeug, nicht in pytest |
| 36 | volle bestehende Suite (15) | TESTED | TEST_REPORT | – |
| 37 | Dokumentation, Daten, Werkzeuge (16) | IMPLEMENTED | `docs/v25/` (11 Dateien), `research/v25/`, `tools/v25/` | – |
| 38 | Quellen geprüft (16) | IMPLEMENTED | ECONOMIC_SECURITY §7 | Autorenliste arXiv:2301.12813 nicht vollständig verifiziert |
| 39 | ESI ≥ 10 garantiert | FAILED (als Garantie) | ESI_GUARANTEED = 0 (Satz 0) | nur bedingt unter A1–A4 und für G ≤ G_max |
| 40 | Freigabe öffentliches Testnet / Mainnet | OPEN | ECONOMIC_SECURITY §5 | Fragen 14/15 |
| 41 | Messung auf mehreren Hosts / echter Hardware | BLOCKED | Umgebung: ein Container, keine Fremdhardware | analytische Projektion aus v0.24 gilt weiter |

## Freigabestufen

| Stufe | Status |
|---|---|
| Lokales Entwicklungslabor | freigegeben |
| Privates Mehrpersonen-Testnet (wertlose Coins, bekannte Teilnehmer) | bedingt freigegeben |
| Öffentliches Testnet | nicht freigegeben |
| Mainnet | nicht freigegeben |
