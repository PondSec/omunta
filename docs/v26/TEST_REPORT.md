# Testbericht v0.26

## 1. Regression

| Stand | Ergebnis | Datei |
|---|---|---|
| Baseline `cb94dba` (v0.25, sauberer Worktree) | **1116 passed** in 517 s | `research/v26/regression-baseline-cb94dba.txt` |
| v0.26 `1aff61b` (Code-Stand v0.26.0) | **1290 passed** in 728 s (1116 bestehende + 174 neue) | `research/v26/regression-v26-1aff61b.txt` |
| v0.26 `ca2184a` (finaler Stand) | **1294 passed** in 670 s (1116 bestehende + 178 neue) | `research/v26/regression-v26-final-ca2184a.txt` |

Befehl: `PYTHONPATH=src LD_LIBRARY_PATH=/opt/openssl35/lib python3 -m pytest -q -p no:cacheprovider tests`.
Kein bestehender Test wurde gelöscht, übersprungen oder abgeschwächt
(`git diff --stat cb94dba -- tests` zeigt nur Dateien unter
`tests/v26/`, 11 Dateien, nur Ergänzungen). Nach `1aff61b` wurden der Forschungssimulator
(`research/rotation26.py`: Queue-Kompaktierung, lazy Heap, Modell D),
die Werkzeuge unter `tools/v26`, die Explorer-Beschriftungen (`app.js`),
Dokumentation, Forschungsdaten und `econ/data/decentralization-research.json`
geändert; dazu kamen 4 Tests. Die Gesamtregression wurde deshalb auf dem
finalen Stand `ca2184a` wiederholt (1294 passed). Die Konsensregeln des
Registers sind seit `1aff61b` unverändert.

Umgebung: `omunta_legacy` braucht OpenSSL 3.5.x; das System-OpenSSL 3.0
lässt einen Legacy-Test scheitern. OpenSSL 3.5.4 wurde für die Läufe aus
dem Quellcode gebaut.

## 2. Neue Tests (tests/v26, 178)

| Datei | Art | Inhalt |
|---|---|---|
| `test_selection.py` | Unit, Property (Hypothesis), vollständige Enumeration (3^7 × 4) | Kohortenregel, Cap nie überschritten, über dem Cap nur schrumpfen, K1 und Umkehrung, empfohlener Cap |
| `test_profile.py` | Unit, Integration (CLI) | Defaults, Wire-Format, Bereiche, Genesis-Fingerabdruck, Cap < mb, kein Gründer-Feld, CLI-Genesis |
| `test_rotation_registry.py` | Integration auf echter Registry, Mehrgenerationen | Block v25 4 Sitze gegen v26 1 Sitz, Invariante nach jeder Übergabe, Genesis-Kohorte schrumpft, drei Generationen mit unabhängigem Reserve-Prüfer, sichtbarer Cap-Halt, Kohorte am Credential, Replay byte-identisch, manipulierte Pläne abgelehnt, Reserve ändert den Plan nicht, v25-Pläne unverändert, Schlüsselwechsel sitzender Guardians abgelehnt, Halt ohne Schwellensenkung |
| `test_v26_compat.py` | Replay-Kompatibilität | v25-secure-Historie (99 Datensätze, 3 Übergaben, 1 Verurteilung, mit Baseline-Code aufgezeichnet) byte-identisch |
| `test_v26_persistence.py` | Persistenz | SimNet mit NodeLogic/SQLite, Neustart, gleicher Zustand |
| `test_v26_view.py` | Unit | jede Kennzahl mit Status und Quelle, Betreiber UNKNOWN, INSUFFICIENT_DATA bei kurzer Historie, V-Schranken, Endpunkt, Explorer-Allowlist, beide Sprachen, kein grünes Abzeichen |
| `test_fairness.py` | Integration (NodeLogic) | F5: ein Dienstkonto stützt ein Credential |
| `test_research.py` | Mathematische Referenz, Enumeration | geom26 = Konsensgeometrie (70 Geometrien), Werte über 64 Sitze, V-Schranken, historische Werte, exakte Brüche, gemeinsame Ereignisse = Vollenumeration, Regel der Drei, Trust-Capacity-Referenz, VouchBook, K1, ESI-Rekursion |
| `test_simulator.py` | Deterministische Simulation, statistischer Vergleich | schneller Index = Referenz (24 Szenarien), Simulator F = Konsensfunktion (10 Szenarien), FIFO geschlossene Form, Cap-Invariante, F1 und Gegenbeispiel, Metriken |

Abdeckung der Prüfpunkte aus Abschnitt 14 des Auftrags:

| Prüfpunkt | Test |
|---|---|
| Erhaltung der Anzahl zulässiger Stimmen | `test_insufficient_participants_…`, `test_unfilled_slot_…` (Sitzzahl, Schwellen gleich) |
| keine Mehrfachverwendung von Berechtigungen | `test_one_service_record_backs_one_credential_in_v26`, Invariante "ein Sitz je Credential" in der Ansicht |
| keine unberechtigte Verlängerung von Mandaten | `test_key_rotation_of_a_sitting_guardian_is_refused_and_term_ends`, Übergangsmandate nur sichtbar |
| keine permanente Benachteiligung | `test_f1_finite_wait_with_enough_cohorts`, Gegenbeispiel dokumentiert |
| keine implizite Vermögensgewichtung | `test_reserve_size_never_changes_the_v26_plan` |
| Geldmenge durch Rotation unverändert | Konsensprüfung jedes Schritts + unabhängiger Prüfer in `test_three_generations_…`; Prozesslabor `supply_conserved` |
| keine verlorenen / doppelten Reserveverpflichtungen | `ReserveAccounts`-Vergleich nach jedem Schritt in `test_three_generations_…` |
| keine inkonsistenten Nachfolgekonfigurationen | `test_plan_with_modified_selection_is_rejected`, `test_cap_invariant_holds_after_every_handover` |
| gleiche Ergebnisse auf unabhängigen Instanzen | Prozesslabor: alle Knoten gleiche Konfiguration; `test_full_replay_from_genesis_is_byte_identical` |
| deterministische Rekonstruktion aus dem Ledger | `test_v26_network_certifies_restarts_and_replays_identically` |

## 3. Browserprüfung

`node tools/v26/browser_check.js <url> research/v26/gui` (über
`tools/v26/process_lab.py --shots`), echte Prozesse, Chromium:

* 8 Kombinationen DE/EN × hell/dunkel × Desktop (1280 px)/Mobil (390 px).
* Überall: Titel und Navigation in der richtigen Sprache, alle sechs
  Statusarten sichtbar, 49 Herkunftsabzeichen, **0 grüne Abzeichen**, kein
  "garantiert/guaranteed" ohne Verneinung, **0 Prozentzeichen**, keine
  JavaScript-Fehler.
* Desktop: kein horizontaler Überlauf (nach Korrektur; die erste Fassung
  lief über und wurde mit umbrechenden Tabellen behoben).
* Mobil: Tabellenzeilen werden gestapelt. Ein horizontaler Überlauf
  von ≈ 440–480 px bleibt; er besteht gleich auf dem vorhandenen
  Dashboard (`dashboard_horizontal_overflow: true`) und stammt aus der
  gemeinsamen Kopfzeile, nicht aus dem neuen Bereich.
* Screenshots: `research/v26/gui/decentralization-*.png`.

## 4. Simulationen und Analysen

| Werkzeug | Ausgabe | Laufzeit |
|---|---|---|
| `tools/v26/geometry_study.py` | `research/v26/geometry.json` | Sekunden |
| `tools/v26/committee_probabilities.py` | `research/v26/committee-probabilities.json/.csv` | Sekunden |
| `tools/v26/esi_reconcile.py` | `research/v26/esi-reconciliation.json` | ≈ 25 s |
| `tools/v26/rotation_study.py --jobs 3` | `research/v26/rotation-study.json` | siehe THIRTY_YEAR_MODEL |
| `tools/v26/resource_probe.py` | `research/v26/resources.json` | ≈ 25 min |
| `tools/v26/process_lab.py` | `research/v26/process-v25.json`, `process-v26.json`, `gui/` | je ≈ 3 min |
