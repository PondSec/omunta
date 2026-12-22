# Omunta – TODO (maßgebliche Gesamtübersicht)

Diese Datei ist die **einzige** maßgebliche Aufgabenliste des Repositorys.
Versionsordner (`docs/v*/NEXT_STEPS.md`, `KNOWN_LIMITATIONS.md`, Abschlussberichte)
sind historische Berichte; ihr offener Inhalt ist hier übernommen und wird nur
hier fortgeschrieben. Regeln: [CONTRIBUTING.md](CONTRIBUTING.md#todomd-pflicht-für-jede-änderung),
Prüfer: [tools/todo/todo_check.py](tools/todo/todo_check.py) (`make todo-check`,
`make todo-update`, `make todo-diff BASE=dev`).

## Gesamtstand

Omunta ist ein **privates Forschungstestnetz** (Python, ML-DSA-65/ML-KEM-768).
Es gibt keine produktive Freigabe, keine öffentlichen Nodes und keine echten
Guthaben. Eine prozentuale Produktreife wird bewusst nicht angegeben.
Zahlen unten werden aus den Einträgen erzeugt (`make todo-update`).

<!-- BEGIN GENERATED: todo-summary (make todo-update) -->

| Priorität | OFFEN | IN_ARBEIT | IN_PRUEFUNG | BLOCKIERT | EXTERN | ERLEDIGT | VERSCHOBEN | VERWORFEN | Summe |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P0 | 2 | 14 | 9 | 0 | 0 | 21 | 0 | 0 | 46 |
| P1 | 8 | 6 | 14 | 0 | 6 | 11 | 0 | 0 | 45 |
| P2 | 3 | 1 | 5 | 0 | 1 | 3 | 0 | 0 | 13 |
| P3 | 0 | 0 | 1 | 0 | 0 | 1 | 1 | 0 | 3 |
| **Summe** | **13** | **21** | **29** | **0** | **7** | **36** | **1** | **0** | **107** |

Offene P0-Einträge (25): [TODO-001](#todo-001--verbindliche-gesamtübersicht-und-ihre-durchsetzung), [BASE-001](#base-001--regression-und-ci-abdeckung), [BASE-001d](#base-001d--abschlussregression-auf-dem-endstand), [SCALE-001](#scale-001--größenlimits-vor-jeder-skalierung-auflösen), [SCALE-001e](#scale-001e--begrenztes-format-für-umfangreiche-signierte-belege-entwerfen), [SCALE-001f](#scale-001f--belegformat-als-forschungsprofil-implementieren), [SCALE-001g](#scale-001g--freigabe-neuer-geometrien), [SCALE-001h](#scale-001h--zertifikatstransport-ab-etwa-316-sitzen), [PAY-001](#pay-001--faire-tatsächlich-abrufbare-full-node-vergütung), [PAY-001d](#pay-001d--skalierbare-faire-dienstplanung), [PAY-001f](#pay-001f--skalentests-100-bis-1000000-teilnehmer), [PAY-001h](#pay-001h--fehlende-aufnahme-vollständiger-service-quittungen-untersuchen), [Q7-001](#q7-001--adaptive-q7-mathematisch-unabhängig-prüfen), [Q7-002](#q7-002--risikomodell-und-dimensionierung), [Q7-003](#q7-003--aktivierung-rekonfiguration-und-mandate), [Q7-003a](#q7-003a--live-rekonfiguration-in-omuntad), [POCC-001](#pocc-001--proof-of-continuous-capacity-ressourcenmodell), [POCC-002](#pocc-002--pocc-im-protokollpfad-profil-v32-pocc), [ROT-001](#rot-001--faire-zulassung-und-ablösung-der-gründer), [HEAL-001](#heal-001--gemeinsame-wiederherstellung), [HEAL-001b](#heal-001b--snapshots-über-64-mib), [HEAL-001d](#heal-001d--snapshot-wachstum-durch-ein-zertifikat-je-ausgegebenem-coin), [HEAL-001e](#heal-001e--heal-manifeste-für-andere-geometrien-als-7--4), [ECON-001](#econ-001--vergütung-geldmenge-und-wirtschaftliche-tragfähigkeit), [WAN-003](#wan-003--blockierte-sitzübergabe-und-ausfälle-im-privaten-testnetz)

Offene externe Abnahmen (7): [TODO-001e](#todo-001e--branchschutz-mit-verpflichtendem-statuscheck-aktivieren), [BASE-001e](#base-001e--gitlab-ci-und-arm64-images), [PERF-001b](#perf-001b--hardwaremessungen-pi-zero-2-w-pi-5-dell-i5-9500-proxmox), [PERF-001c](#perf-001c--privater-lauf-mit-zwei-dann-vier-unabhängigen-teilnehmern), [PERF-001d](#perf-001d--dauerläufe-7-und-30-tage), [RELEASE-001d](#release-001d--unabhängige-externe-sicherheitsprüfung), [RELEASE-001e](#release-001e--rechtliche-beurteilung-deutschlandeu-und-datenschutz)

Blockiert (0): keine

<!-- END GENERATED: todo-summary -->

### P0-Blocker in Worten

- **SCALE-001:** Adaptive Q7 kann größere Geometrien anlegen. Das Einzelquittungsformat reserviert ab 196 Sitzen keinen Platz mehr je Runde. Ab ≈ 316 Signaturen passt eine vollständige Signaturliste nicht in einen 2-MiB-Rahmen (SCALE-001h). Das experimentelle Stapelprofil läuft mit 28 Guardians (SCALE-001f).
- **HEAL-001d:** Jeder ausgegebene Coin steht mit eigenem Zertifikat im Snapshot; nach höchstens 532 (28 Sitze) bzw. 49 (308 Sitze) Coin-Entscheidungen verweigert der Proposer Checkpoints. Heal ist zudem fest auf 7 × 4 (HEAL-001e).
- **PAY-001:** Qualifikation nur bis 2.073 (W = 4) bzw. 4.147 (W = 8) aktive Mitglieder erreichbar; bei vollem Pool unbeschränkte Wartezeit für Neue (PAY-001g). Rotationsprototyp belegt die Lösung im Modell; die Grenze bleibt das Arbeitsvolumen.
- **Q7-001 … Q7-003, POCC-001:** in dev integriert, siehe [AQ7-Bericht](docs/v32/aq7/ABSCHLUSSBERICHT.md). Q7-002 in Prüfung; neu offen: Q7-001a (formales Modell), Q7-003a (Live-Rekonfiguration), Q7-003b (keine Wiederaufnahme nach Halt im 28er-Netz).
- **ECON-001, ROT-001:** Teilbelege vorhanden, Abnahmen offen.

### Nächste fünf konkret ausführbaren Aufgaben

Wiederaufnahme ab dev nach 12a4527. Im vorhandenen Checkout `git fetch origin dev`,
`git status -sb` und `git log -1 FETCH_HEAD` prüfen. Arbeitsbranch nur per Fast-Forward
mit dev abgleichen. `source /workspace/venv/bin/activate`, dann die Prüfungen im
[Regressionsbericht](research/v32/DEV_REGRESSION.md). Pro Schritt neue Tests, Eintrag
und Protokollzeile, `make todo-update`, `make todo-check`, `python tools/heal/heal_sums.py write`, `python tools/v20/manifest.py write`,
Indexprüfung mit `python tools/todo/todo_check.py diff --base HEAD --staged`.
Im laufenden Auftrag jeden geprüften Commit mit `git push origin HEAD:dev` sichern.
Kein Force-Push, kein Merge, main unberührt lassen.

1. **Q7-003b** – Wiederaufnahme im 28-Guardian-Netz mit `v28-q7` und `v32-adaptive-q7` vergleichen. Peer-Erreichbarkeit, persistierte Views und Finalitätsjournal messen.
2. **SCALE-001f / SCALE-001h** – [Labor](docs/v32/SKALIERUNG.md) an Genesis, Registry und Peer-Nachrichten anbinden. Belegverfügbarkeit bei Ausfall und Wiederanlauf über Prozesse prüfen.
3. **PAY-001d** – [Aufgabenbasierte Rotation](docs/v32/VERGUETUNG.md) mit Neustart und verspäteter Zustellung prüfen.
4. **HEAL-001b** – [dateibasierten Snapshot-Pfad](docs/v32/SKALIERUNG.md) auf größere Snapshots mit einem versionierten Peer-Format erweitern.
5. **ECON-001c** – [30-Jahre-Kostenmodell](docs/v32/aq7/ECONOMIC_SECURITY.md) fachlich gegen Preisannahmen und Grenzen der Durchsetzbarkeit prüfen.

### Freigaben je Stufe

| Stufe | Status | Begründung / fehlende Belege |
|---|---|---|
| Lokales Labor | **freigegeben für Forschung** | Tests und Labore laufen lokal mit Wegwerfschlüsseln; siehe BASE-001 für offene Fehler |
| Privates Testnetz (eigene Rechner) | **nicht freigegeben** | RELEASE-001a, PERF-001c/d, BASE-001 grün in CI auf dem Endstand |
| Öffentliches Testnetz | **nicht freigegeben** | SCALE-001, PAY-001, SYBIL-001, SYBIL-002, RELEASE-001d/e/f (externe Prüfung, Recht, Lizenz) |
| Mainnet | **nicht freigegeben** | alle P0, externe Prüfung, Rechtsklärung, unabhängige Betreiber (RELEASE-001), ECON-001 |

## Wiederaufnahme

- **Stand 2026-12-17:** Branch `dev-todo` (Basis `dev` = `c8bac69`), nur lokal, kein Push (Vorgabe Masterprompt). Sicherung als Git-Bundle in den Projektdateien (`omunta/v32-todo/dev-todo.bundle`). Abschlussbericht: [docs/v32/ABSCHLUSSBERICHT.md](docs/v32/ABSCHLUSSBERICHT.md).
- **Parallel:** Thread „Build v0.32 Adaptive Q7 und PoCC“ auf `dev-adaptive-q7` (Q7-001, Q7-002, Q7-003, POCC-001). Nicht anfassen; beim Zusammenführen dessen Ergebnisse in diese Einträge übernehmen. Konfliktgefahr: `core/params.py` (Profile), `core/quorum.py`, `heal/manifest.py` (HEAL-001e), Monotonietest der neuen Regel in `tests/v32/test_heal_planner_scale.py` ergänzen (SCALE-001c).
- **Umgebung:** `python3 -m venv /tmp/ov && /tmp/ov/bin/pip install -e '.[test,research]' pytest-xdist`. Für das Legacy-Paket OpenSSL ≥ 3.5 als System-libcrypto: OpenSSL 3.5.4 aus https://github.com/openssl/openssl/releases (SHA-256 `967311f84955316969bdb1d8d4b983718ef42338639c621ec4c34fddef355e99`) nach `/tmp/openssl35` bauen und `LD_LIBRARY_PATH=/tmp/openssl35/lib` setzen.
- **Letztes belegtes Ergebnis:** [Integrationsregression auf dev](research/v32/DEV_REGRESSION.md).
- **Nächster Befehl:** `make todo-check && LD_LIBRARY_PATH=/tmp/openssl35/lib /tmp/ov/bin/python -m pytest -q -n 4 tests`, danach Punkt 1 der nächsten fünf Aufgaben.

## Aufgaben

### TODO-001 – Verbindliche Gesamtübersicht und ihre Durchsetzung
- Status: IN_ARBEIT
- Priorität: P0
- Bereich: Projektprozess
- Abhängigkeiten: keine
- Abnahme: TODO.md existiert als einzige Liste; Prüfer, Makefile-Ziele, CI-Job, Pre-Commit-Check und Regeln in CLAUDE.md, AGENTS.md, CONTRIBUTING.md sind vorhanden und mit Positiv- und Negativtests belegt; Branchschutz als externe Aufgabe geführt.
- Stand: Übersicht, Prüfer, Hook, CI-Workflow und Regeln vorhanden; 30 Tests grün. Die Prüfung greift derzeit **nur lokal** (Make-Ziele, optionaler Hook). Der CI-Job läuft erst nach einem Push und ist ohne Branchschutz nicht verpflichtend.
- Beleg: [tools/todo/todo_check.py](tools/todo/todo_check.py)
- Restarbeit: TODO-001b auf GitHub verifizieren, TODO-001e durch Eigentümer.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### TODO-001a – Prüfer und Makefile-Ziele
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Projektprozess
- Abhängigkeiten: keine
- Abnahme: `make todo-check`, `make todo-update` (idempotent, Handeinträge unverändert) und `make todo-diff` prüfen IDs, Pflichtfelder, Status, Abhängigkeiten, Zyklen, Belegpfade, Unterpunkte, Zähler und ERLEDIGT-Nachweise; Änderungsvergleich verlangt substanzielle Eintrags- und Protokollpflege, meldet verlorene IDs.
- Stand: Prüfer mit Unterbefehlen check, generate, diff, ci; Makefile-Ziele todo-check, todo-update, todo-diff, todo-hook, todo-test.
- Beleg: [tests/todo/test_todo_check.py](tests/todo/test_todo_check.py), [tools/todo/todo_check.py](tools/todo/todo_check.py)
- Restarbeit: keine
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17
- Abnahmenachweis: `python -m pytest -q tests/todo`: 30 bestanden (2026-12-17), darunter Codeänderung ohne TODO scheitert, dokumentierte Änderung besteht, unbelegtes ERLEDIGT scheitert, Wiedereröffnung nach Regression besteht, verlorene ID scheitert, Datum/Leerzeichen allein scheitern, Umbenennung, Einführung, flacher Klon, neuer Branch, fehlende Basis.

### TODO-001b – CI-Job für Pull Requests und Pushes
- Status: ERLEDIGT
- Priorität: P0
- Bereich: CI
- Abhängigkeiten: TODO-001a
- Abnahme: Eigener Workflow-Job vergleicht bei PRs gegen die Merge-Base, bei Pushes gegen den Vorher-Stand, bei neuen Branches gegen die Merge-Base mit `origin/dev`; ohne Basis sichtbare Warnung statt Vollprüfung. Lauf auf GitHub belegt.
- Stand: GitHub-Änderungsprüfung und Selbsttests in PR #8 und beim Push von b47f7d4 erfolgreich. Lokale Tests prüfen außerdem die Merge-Base- und Vorher-SHA-Auswahl sowie die sichtbare Warnung ohne belastbare Basis.
- Beleg: [GitHub-Abnahmen](research/v32/DEV_REGRESSION.md), [Workflow](.github/workflows/todo.yml), [Tests](tests/todo/test_todo_check.py)
- Restarbeit: Keine. Verpflichtender Branchschutz bleibt TODO-001e.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: GitHub-Läufe 50160090130 und 50271693526, beide mit erfolgreicher Änderungsprüfung und Selbsttests.

### TODO-001c – Optionaler Pre-Commit-Check auf dem Index
- Status: ERLEDIGT
- Priorität: P1
- Bereich: Projektprozess
- Abhängigkeiten: TODO-001a
- Abnahme: Versionierter Hook prüft den vorgemerkten Stand, ungestagte TODO-Änderungen genügen nicht; Installation überschreibt keine privaten Hooks.
- Stand: Hook `tools/todo/pre-commit` prüft den Index (`git show :TODO.md`, `git diff --cached`); `make todo-hook` installiert nur, wenn kein Hook existiert, sonst Hinweis.
- Beleg: [tools/todo/pre-commit](tools/todo/pre-commit), [tools/todo/install_hook.sh](tools/todo/install_hook.sh), [tests/todo/test_todo_check.py](tests/todo/test_todo_check.py)
- Restarbeit: keine
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17
- Abnahmenachweis: Tests `test_staged_mode_ignores_unstaged_todo` und `test_pre_commit_hook_blocks_undocumented_commit` grün (2026-12-17).

### TODO-001d – Regeln in CLAUDE.md, AGENTS.md, CONTRIBUTING.md und Verlinkung
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Dokumentation
- Abhängigkeiten: keine
- Abnahme: Regeln sinngleich in allen drei Dateien; TODO.md verlinkt in README, ROADMAP, RELEASE_CHECKLIST und PR-Vorlage.
- Stand: Regeln sinngleich in CLAUDE.md, AGENTS.md (neu) und CONTRIBUTING.md (ergänzt, nicht überschrieben); TODO.md verlinkt in README, ROADMAP, RELEASE_CHECKLIST und neuer PR-Vorlage.
- Beleg: [CLAUDE.md](CLAUDE.md), [AGENTS.md](AGENTS.md), [CONTRIBUTING.md](CONTRIBUTING.md), [.github/pull_request_template.md](.github/pull_request_template.md)
- Restarbeit: keine
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17
- Abnahmenachweis: Dateien im Stand vorhanden; Links von `make todo-check` als existierend geprüft.

### TODO-001e – Branchschutz mit verpflichtendem Statuscheck aktivieren
- Status: EXTERN
- Priorität: P1
- Bereich: Repository-Administration
- Abhängigkeiten: TODO-001b
- Abnahme: In GitHub ist für `dev` und `main` der Statuscheck `todo / todo-check` als „required“ eingetragen; Screenshot oder API-Ausgabe der Branch-Protection liegt vor.
- Stand: Nicht aktiviert. Bis dahin greift die Prüfung nur lokal und in CI, nicht verpflichtend.
- Beleg: ausstehend
- Restarbeit: Administrationsschritt durch Eigentümer.
- Verantwortlich: Eigentümer (Repository-Admin)
- Aktualisiert: 2026-12-17
- Rolle: Repository-Administrator von `pondsec/omunta`
- Verfahren: Settings → Branches → Branch protection rule für `dev` und `main` → „Require status checks to pass“ → `todo-check` auswählen (erscheint nach dem ersten Lauf des Workflows `todo`).
- Erwarteter Beleg: `gh api repos/pondsec/omunta/branches/dev/protection` zeigt `todo-check` unter `required_status_checks.contexts`.

### BASE-001 – Regression und CI-Abdeckung
- Status: IN_ARBEIT
- Priorität: P0
- Bereich: Tests und CI
- Abhängigkeiten: keine
- Abnahme: Alle aktuellen Suiten (v19 … v31, heal, field, Legacy, todo) laufen; Ergebnisse getrennt nach bestanden, fehlgeschlagen, übersprungen, abgebrochen, nicht gestartet; CI deckt alle Suiten in schnellen und ausführlichen Jobs ab; TLA+-Gegenbeispiele und PQ-Interop in beiden Richtungen bleiben.
- Stand: Abschlussregression auf `32e839b`: 1.775 bestanden, 0 fehlgeschlagen, 1 übersprungen; e2e 30/30. CI-Erweiterung geschrieben, Lauf auf GitHub fehlt.
- Beleg: [research/v32/TEST_REPORT_V32.md](research/v32/TEST_REPORT_V32.md)
- Restarbeit: BASE-001b (GitHub-Lauf), BASE-001e (extern), BASE-001f.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### BASE-001a – Baseline auf dem Ausgangsstand
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Tests
- Abhängigkeiten: keine
- Abnahme: Testlauf aller Suiten auf `c8bac69` mit Plattform, Python, OpenSSL und Backend dokumentiert.
- Stand: 1.237 bestanden, 165 fehlgeschlagen, 266 Fehler, 1 übersprungen, 2 Module nicht gesammelt; 15 min auf 4 CPU.
- Beleg: [research/v32/BASELINE.md](research/v32/BASELINE.md)
- Restarbeit: keine
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17
- Abnahmenachweis: Lauf auf `c8bac69` mit Umgebungsangaben dokumentiert; Ursachen je Fehlerklasse aus JUnit-XML ausgezählt.

### BASE-001b – CI deckt alle aktuellen Suiten ab
- Status: ERLEDIGT
- Priorität: P0
- Bereich: CI
- Abhängigkeiten: BASE-001a
- Abnahme: `.github/workflows/v19.yml` bzw. ein neuer Workflow führt v22–v31, heal, field und todo aus; Lauf auf GitHub grün oder Fehler als Einträge geführt.
- Stand: Der korrigierte GitHub-Lauf auf 07b4a61 ist in sämtlichen vier Jobs grün. Der schnelle und ausführliche Job decken gemeinsam alle Suite-Verzeichnisse und Legacy-Tests ab. Die fehlenden v31-Laborabhängigkeiten und der Füllblatttest sind im ursprünglichen Reparaturcommit korrigiert.
- Beleg: [GitHub-Abnahme und Suite-Zuordnung](research/v32/DEV_REGRESSION.md), [Workflow](.github/workflows/v19.yml)
- Restarbeit: Keine für die CI-Abdeckung. Regression des späteren Endstands bleibt BASE-001d.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: GitHub-Lauf 50266627477 auf 07b4a61 mit erfolgreichen Jobs `test`, `full`, `tla` und `image`.

### BASE-001c – Fehlschläge der Gesamtsuite klären
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Tests
- Abhängigkeiten: BASE-001a
- Abnahme: Jeder Fehlschlag ist als Umgebungsproblem (mit Nachweis) oder Code-Regression (eigene ID) eingeordnet.
- Stand: Nachlauf der 11 betroffenen Suiten mit OpenSSL 3.5.4 (libcrypto-Backend) und numpy/scipy/networkx: 700 bestanden, 1 fehlgeschlagen, 1 übersprungen (chiapos). Alle 431 Baseline-Ausfälle waren Umgebung. Der eine Fehlschlag `tests/v31/test_storage_market.py::test_checks_pass_and_forged_leaf_fails` ist nicht reproduzierbar (3 Wiederholungen und 280 Versuche mit eigenem Skript grün) und als BASE-001f geführt.
- Beleg: [research/v32/BASELINE.md](research/v32/BASELINE.md), [research/v32/TEST_REPORT_V32.md](research/v32/TEST_REPORT_V32.md), [research/v32/flaky_storage_market.log](research/v32/flaky_storage_market.log)
- Restarbeit: keine
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17
- Abnahmenachweis: Abschlussregression mit OpenSSL 3.5.4 und Forschungsabhängigkeiten ohne Fehlschlag; damit sind alle 431 Baseline-Ausfälle als Umgebung belegt. Der Einzelfall ist als BASE-001f getrennt geführt.

### BASE-001d – Abschlussregression auf dem Endstand
- Status: IN_PRUEFUNG
- Priorität: P0
- Bereich: Tests
- Abhängigkeiten: BASE-001a
- Abnahme: Vollständige Regression, `make v19-e2e`, Manifestprüfung, TODO-Prüfung und `git diff --check` auf dem letzten Commit; Testzahlen beziehen sich genau auf diesen Stand.
- Stand: Auf 1e00f7c alle 2.028 Fälle gesammelt: 2.027 bestanden, ein tmpfs-Skip, keine Fehler. E2E 30/30, beide Manifeste, TODO-Prüfung und Git-Whitespace-Prüfung bestanden. Auf c3c2c11 bestanden 2.061 von 2.063 Fällen. Ein tmpfs-Skip und eine PoCC-Abweichung (BASE-001i). E2E 30/30 und alle Prüfsummen bestanden. Auf 50ed506 folgten 2.079 bestandene Tests, erneut ein tmpfs-Skip und eine PoCC-Abweichung in der Variante inflate-sybil. E2E 30/30. Die Endabnahme bleibt ausstehend. Auf ceaee13 liefen 1.052 ausgewählte Tests erfolgreich, ein tmpfs-Test entfiel. Separater E2E-Lauf 30/30.
- Beleg: [Ausgangslauf, Nachlauf, Endlauf und Reproduktion](research/v32/DEV_REGRESSION.md) [WAN-Lauf 02](research/v32/field/wan-02/README.md)
- Restarbeit: ENOSPC auf isoliertem Linux mit tmpfs-Mount-Rechten nachholen, bei Codeänderungen wiederholen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-19

### BASE-001e – GitLab-CI und arm64-Images
- Status: EXTERN
- Priorität: P2
- Bereich: CI
- Abhängigkeiten: keine
- Abnahme: `.gitlab-ci.yml` lief einmal grün auf einer GitLab-Instanz; arm64-Image wurde auf arm64-Hardware gestartet und hat die Selbsttests bestanden.
- Stand: Beides nie ausgeführt (KNOWN_LIMITATIONS Nr. 15 und 17).
- Beleg: ausstehend
- Restarbeit: Instanz bzw. Hardware bereitstellen.
- Verantwortlich: Eigentümer
- Aktualisiert: 2026-12-17
- Rolle: Eigentümer mit GitLab-Zugang bzw. Pi-5-Hardware
- Verfahren: Repository nach GitLab spiegeln und Pipeline starten; auf einem Pi 5 `docker run --rm --entrypoint python omunta:0.19 -c "from omunta.core import pq; print(pq.info())"`.
- Erwarteter Beleg: Pipeline-Link bzw. Konsolenausgabe mit Architektur `aarch64`.

### BASE-001f – Sporadischer Fehlschlag im Speichermarkt-Test
- Status: ERLEDIGT
- Priorität: P2
- Bereich: Tests
- Abhängigkeiten: keine
- Abnahme: Ursache des sporadischen Fehlschlags von `test_checks_pass_and_forged_leaf_fails` nachweisen und sicherstellen, dass der Test das geprüfte Blatt bei jedem Lauf tatsächlich verändert.
- Stand: Der frische CI-Nachbau reproduzierte den Fehlschlag. Das getestete Füllblatt bestand bereits aus Nullbytes, die der Test durch dieselben Nullbytes ersetzte. Der Test kippt nun ein Bit und prüft zusätzlich einen deterministischen Füllblatt-Fall.
- Beleg: [v31-Regressionstest](tests/v31/test_storage_market.py), [historischer Fehlschlag](research/v32/flaky_storage_market.log)
- Restarbeit: keine
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: `python -m pytest -q tests/v31/test_storage_market.py` prüft die Annahme eines intakten Füllblatts und die Ablehnung nach Bitänderung.

### BASE-001g – Profiltest kennt das AQ7-Stapelprofil nicht
- Status: ERLEDIGT
- Priorität: P1
- Bereich: Regression
- Abhängigkeiten: SCALE-001f
- Abnahme: `tests/v28/test_q7_profile.py::test_cooperative_genesis_rules_by_profile` grün auf dev, ohne die Prüfung abzuschwächen.
- Stand: Seit dem Profil `v32-aq7-delivery-batch` (SCALE-001f) steht in `COOP_PROFILES` ein zweites AQ7-Profil. Der Test kannte nur `v32-adaptive-q7` und baute für das Stapelprofil eine 3 × 4-Welt, die die Genesis korrekt mit „aq7 needs exactly 7 regions“ ablehnt. Erstmals sichtbar im GitHub-Job `test` auf PR #11 (vorher lief keine CI). Der Test leitet die AQ7-Profile jetzt aus `P.AQ7_PROFILES` ab und prüft für jedes die Regel AQ7 in der 7 × 4-Geometrie.
- Beleg: [Geometrie je Profil](tests/v28/test_q7_profile.py) und [Regel je registriertem AQ7-Profil](tests/v32/test_aq7_profile.py). Der AQ7-Test akzeptiert nach der Synchronisation auch `v32-pocc` und prüft dessen Regel mit.
- Abnahmenachweis: `PYTHONPATH=src python3 -m pytest -q tests/v28/test_q7_profile.py` → 18 bestanden (vorher 1 fehlgeschlagen, auch auf sauberem dev 576a9bb).
- Restarbeit: keine.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### BASE-001h – Legacy-Polling und Neustart unabhängig von Nachrichtenreihenfolge prüfen
- Status: ERLEDIGT
- Priorität: P1
- Bereich: Regression
- Abhängigkeiten: BASE-001b
- Abnahme: Quarantäne und erster zertifizierter Schritt vor und nach Neustart geprüft. Beide Ereignisse müssen innerhalb der bestehenden Frist eintreten.
- Stand: GitHub-Lauf 50340377970 zeigte Quarantäne bei Ledgerhöhe 0. Beleg und zertifizierter Datensatz können in dieser Reihenfolge eintreffen. Der Legacy-Test wartet vor dem Neustart auf beide Ereignisse.
- Beleg: [CI-Auswertung](research/v32/DEV_REGRESSION.md), [Polling-Test](tests/test_poea.py)
- Restarbeit: CI-Gesamtlauf des aktuellen Stands unter BASE-001d.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: Gezielter Polling- und Neustarttest zwölfmal in getrennten pytest-Prozessen bestanden.

### BASE-001i – Mehrprozessmessung für gemeinsame PoCC-Bandbreite nachprüfen
- Status: IN_PRUEFUNG
- Priorität: P1
- Bereich: Regression, PoCC
- Abhängigkeiten: BASE-001d, POCC-002a
- Abnahme: Wiederholte vollständige Läufe protokollieren die tatsächlich zugeteilten Einheiten und den erfassten aggregierten Durchsatz. Ursachen für Abweichungen zwischen Einzel- und Gesamtläufen sind belegt.
- Stand: Auf c3c2c11 erhielt eine von vier Identitäten im gemeinsam gemessenen Fenster eine Einheit, während der Test null erwartete. Der folgende Test der aggregierten Rate wurde dadurch nicht erreicht. Auf 3a730f5 waren fünf isolierte Fälle grün. Im Gesamtlauf mit POCC-002a auf 50ed506 meldete die Variante inflate-sybil dieselbe Abweichung. Gemeinsamer Zeitursprung und FIFO-Reservierung. Lastlauf inflate-sybil mit drei Meldungen, Median, Abstand und Aggregat in [Messdaten](research/v32/sybil/inflate-sybil.json): C erhielt 0 Einheiten, 8,002 Mbit/s empfangen. Die Prozessprobe trennt Bytes vor, im und nach dem Fenster sowie verworfene Nutzdaten. Der Test bilanziert jeden einzelnen Strom. Der JSON-Export speichert die Bytebilanz für gemeinsame und getrennte Fenster. Ein deterministischer Empfangstest prüft beide inklusiven Fenstergrenzen und die Zuordnung unmittelbar benachbarter Blöcke. Verbindungsende und Timeout ohne Nutzdaten ergeben jetzt content_ok=false und null Messbytes. Bei ausbleibendem Messergebnis räumt der Treiber Prüfer, Relays, Sender und Warteschlangen auch im Fehlerpfad auf. Fehlt die Startbestätigung eines Prüfers, Relays oder Senders, bricht der Versuch mit Angabe der Rolle ab. Alle drei Fälle sind getestet. Die Wiederholung mit 50ed506 reproduziert die C3-Zuteilung. Registry-Test mit gemessenen 1941504, 1781760 und 3919872 bit/s ergibt null Einheiten, mit erster Meldung mal 20 eine Einheit. 24 Loopback-Messungen in [Rohdaten](research/v32/sybil/relay-skew.json). Schwelle mit überhöhter Meldung auf 50ed506 zweimal erreicht, mit FIFO in zwölf Versuchen nie. Der Registry-Test liest die archivierten C3-Werte direkt. Mit derselben Überhöhung erhält v32-pocc-strict null Einheiten. Drei v32-Läufe und isolierter Prozesslauf mit [Einheiten und Durchsatz](research/v32/sybil/registry-runs.json). Letzter v32-Lauf 395 bestanden. In allen zwölf Varianten A, B1 und B2 je eine Einheit, C und D null.
- Beleg: [Festgehaltener Regressionslauf](research/v32/DEV_REGRESSION.md), [PoCC-Prozessfälle](tests/v32/test_pocc_multiprocess.py)
- Restarbeit: Wiederholte repositoryweite Gesamtläufe und WAN-Prüfung. Ungleichverteilung reproduziert, Anteil weiterer Timing-Effekte offen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-19

### SCALE-001 – Größenlimits vor jeder Skalierung auflösen
- Status: IN_ARBEIT
- Priorität: P0
- Bereich: Serialisierung, Vergütung, Heal
- Abhängigkeiten: BASE-001a
- Abnahme: Alle festen Grenzen inventarisiert und mit echten Nachrichten vermessen; begrenztes, prüfbares Belegformat implementiert und getestet; Heal-Planer für große Geometrien effizient und gegen die Referenz geprüft; neue Geometrien erst freigegeben, wenn ihre ganze Verarbeitung funktioniert.
- Stand: a–c belegt, d und e als Bericht, f–h offen. Neuer Befund: ab ≈ 316 Sitzen passt kein vollständiges Zertifikat in einen Rahmen (SCALE-001h).
- Beleg: [docs/v32/SKALIERUNG.md](docs/v32/SKALIERUNG.md)
- Restarbeit: Unterpunkte a–h.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### SCALE-001a – Geometriegrenzen MAX_SEATS und Q7-Form prüfen
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Konsens
- Abhängigkeiten: keine
- Abnahme: Grenzen im aktuellen Checkout mit Test belegt.
- Stand: MAX_SEATS = 64, MAX_REGIONS = 16, Q7 nur 7 × 4, MAX_WIRE = 2 MiB im aktuellen Checkout bestätigt.
- Beleg: [tests/v32/test_scale_limits.py](tests/v32/test_scale_limits.py)
- Restarbeit: keine (Aufhebung ist SCALE-001f/g bzw. Q7-003)
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17
- Abnahmenachweis: `test_max_seats_is_64`, `test_frame_limit_is_2_mib` grün (2026-12-17).

### SCALE-001b – Lieferbestätigungen: Rechnung und echte Nachrichten
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Full-Node-Vergütung
- Abhängigkeiten: keine
- Abnahme: Zulässige Aufgabenanzahl für 28, 56, 84, 140, 196, 308 Sitze rechnerisch reproduziert und mit echten serialisierten, signierten Nachrichten gemessen.
- Stand: 5, 2, 1, 1, 0, 0 zulässige Aufgaben rechnerisch und mit echten signierten Quittungen bestätigt; analytische Schranke liegt stets über dem Messwert. Standard 4 nur bis 28 Sitze zulässig.
- Beleg: [tools/v32/scale_limits.py](tools/v32/scale_limits.py), [research/v32/scale_limits.json](research/v32/scale_limits.json), [tests/v32/test_scale_limits.py](tests/v32/test_scale_limits.py)
- Restarbeit: keine
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17
- Abnahmenachweis: Messung mit ML-DSA-65 (pyca/OpenSSL 4.0.3) für alle sechs Größen; Test `test_real_signed_receipts_respect_the_analytic_bound` grün.

### SCALE-001c – Effizienter Heal-Planer für große Geometrien
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Heal
- Abhängigkeiten: keine
- Abnahme: Vollständige Aufzählung durch exakt begründeten Algorithmus ersetzt; für kleine Fälle identisch zur Referenz; große Geometrien in Sekunden.
- Stand: `plan_counts` nutzt die Zwei-Werte-Reduktion (Beweis in SKALIERUNG.md §4); Referenz als `plan_counts_reference` erhalten. 7 × 44 in 2 ms, 7 × 120 in 9 ms.
- Beleg: [tests/v32/test_heal_planner_scale.py](tests/v32/test_heal_planner_scale.py), [docs/v32/SKALIERUNG.md](docs/v32/SKALIERUNG.md)
- Restarbeit: keine für `aq7` (Monotonie 7 × 4 erschöpfend und Gleichheit von `plan_monotone` und `plan_counts` für 7 × 4, 8, 12, 44 in tests/v32/test_heal_planner_scale.py ergänzt); weitere neue Regeln ebenso.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17
- Abnahmenachweis: Monotonie von dual und q7 erschöpfend geprüft; Ergebnis und Zeuge identisch zur Referenz für 7 × 4 (q7, dual) und drei weitere Geometrien; bestehende Heal- und Q7×Heal-Tests (288) grün.

### SCALE-001d – Weitere feste Grenzen inventarisieren
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Serialisierung, Registry, Snapshots, APIs, UI
- Abhängigkeiten: keine
- Abnahme: Tabelle aller Konstanten mit Fundstelle, Wirkung und Konflikt mit Zielgeometrien.
- Stand: Das Inventar in SKALIERUNG.md §3 benennt Geometrie, Codec, Genesis-Seiten, Registry, Transport, Snapshots, Konsenspuffer und APIs mit ihren jeweiligen Grenzen. Die 84-Sitze-Genesis überschreitet als Ganzes 2 MiB. Dateiformat und API teilen die Deklarationen auf und erhalten den Fingerprint.
- Beleg: [docs/v32/SKALIERUNG.md](docs/v32/SKALIERUNG.md)
- Restarbeit: Mehrprozess-Freigabe unter SCALE-001g, Konsenspuffer unter SCALE-001i und die Anzeige großer Listen unter UX-001.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: Beide Sprachfassungen führen die Konstanten mit Wirkung und Folgetickets auf. Lokaler 84-Sitze-Genesis-Abruf mit echtem Daemon und geprüftem Fingerprint ist in §3 belegt.

### SCALE-001e – Begrenztes Format für umfangreiche signierte Belege entwerfen
- Status: IN_PRUEFUNG
- Priorität: P0
- Bereich: Protokoll
- Abhängigkeiten: SCALE-001b
- Abnahme: Varianten (gemeinsame Stapel, getrennte Belege, kompakte Sitzreferenzen, Teilnachrichten) mit Größen verglichen; Entscheidung mit Begründung.
- Stand: Varianten A–E mit gemessenen Größen verglichen; Empfehlung D + B + E (getrennte Belege, eine Bestätigung je Runde, Teilnachrichten für Zertifikate) mit Regeln für das Profil.
- Beleg: [docs/v32/SKALIERUNG.md](docs/v32/SKALIERUNG.md)
- Restarbeit: Entwurf durch Implementierung (SCALE-001f) und Review bestätigen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### SCALE-001f – Belegformat als Forschungsprofil implementieren
- Status: IN_ARBEIT
- Priorität: P0
- Bereich: Protokoll
- Abhängigkeiten: SCALE-001e
- Abnahme: Opt-in-Profil, genesis-gebunden; Tests zu Vollständigkeit, deterministischer Rekonstruktion, Duplikaten, Reihenfolge, Wiederanlauf und Speichergrenzen; Vergütungssemantik unverändert.
- Stand: Separater AQ7-Laborstapel mit ursprünglichen Custody-Signaturen und gemeinsamer Bestätigung. Für dieselbe zertifizierte Zuteilung ergibt die Laboreinspeisung in die Registry bei voller und teilweiser Lieferung denselben Zahlungszustand wie Einzelquittungen. Für die spätere Profilintegration gibt es eine eigene Signaturdomäne für die an Genesis und Registry-Konfiguration gebundene Stapelbestätigung. Der Prüfer nutzt die native Konfigurationssicht und verlangt AQ7.
- Beleg: [Versuch](docs/v32/SKALIERUNG.md), [Test](tests/v32/test_delivery_batch.py)
- Restarbeit: 30 Prozesse zertifizierten zwei tatsächlich übertragene Fragmente mit 19 automatisch gesammelten Bestätigungen. [Messlauf](research/v32/scaling/process-delivery-batch-automatic.json), reproduzierbar mit `tools/v32/process_delivery_batch.py --automatic`. Ein [zweiter Lauf](research/v32/scaling/process-delivery-batch-fallback.json) bestätigte den Ersatzpfad bei ausgefallenem Koordinator. Ein dritter Lauf mit indizierter Zuweisung bestätigte erneut zwei automatische Lieferungen auf 30 Prozessen. Neustart vor Zertifizierung und Teilnachrichten weiter prüfen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### SCALE-001g – Freigabe neuer Geometrien
- Status: OFFEN
- Priorität: P0
- Bereich: Konsens
- Abhängigkeiten: SCALE-001f, Q7-003
- Abnahme: Für jede neue Geometrie laufen Genesis, Zertifikate, Vergütung, Snapshot, Heal, API und UI Ende-zu-Ende.
- Stand: nicht begonnen
- Beleg: ausstehend
- Restarbeit: nach SCALE-001f und Q7-003.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### SCALE-001h – Zertifikatstransport ab etwa 316 Sitzen
- Status: IN_ARBEIT
- Priorität: P0
- Bereich: Protokoll, Transport
- Abhängigkeiten: SCALE-001e
- Abnahme: Zertifikate mit mehr Signaturen als ein Rahmen fasst werden in begrenzten Teilnachrichten übertragen, vollständig rekonstruiert und geprüft; Tests zu Duplikaten, fremden Teilen, Reihenfolge, Abbruch und Speichergrenze.
- Stand: Ab ca. 316 Signaturen reicht ein Rahmen nicht. Der Rahmenversuch rekonstruiert 336 Signaturen aus elf Teilen für Laborzertifikate und native Registry-COMMIT-Zertifikate. Die Domänen binden Quelle, Runde und Konfiguration getrennt. Abbruch und erneuter Abruf über Loopback geprüft.
- Beleg: [Transportversuch](docs/v32/HEAL_BATCH.md), [Test](tests/v32/test_cert_parts.py), [Ausgangswerte](research/v32/scale_limits.json)
- Restarbeit: Der native Registry-Abruf schreibt zwischengespeicherte Stücke einmalig an ihre Dateiposition. Neustart prüft die gespeicherten Stücke erneut. Beim Quellenwechsel kontrolliert der Empfänger das ursprüngliche Teilmanifest. Höchstens zwei gleichzeitige Downloads pro Aussage und Runde belegen Speicher. Der native Rahmenversuch setzt den Teilabruf nach Verbindungsabbruch beim ersten fehlenden Stück fort. Diesen Pfad an authentifizierte omuntad-Peers anbinden und Verhalten über mehrere Prozesse prüfen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### SCALE-001i – Nachrichtenpuffer der Konsensmaschine bei mehr als 64 Sitzen
- Status: IN_ARBEIT
- Priorität: P1
- Bereich: Konsens
- Abhängigkeiten: SCALE-001a
- Abnahme: Messung, ob `MAX_BUFFER_PER_INSTANCE = 64` bei mehr Sitzen früh eintreffende Stimmen verwirft und den Fortschritt verzögert; ggf. Grenze an die Geometrie binden.
- Stand: Der alte Puffer verwarf im Collectortest 20 frühe Stimmen bei 84 Sitzen und 48 bei 112. Authentifizierte frühe AQ7-Registry-COMMIT-Stimmen belegen jetzt je Instanz höchstens einen Eintrag pro Sitz. Der Collector zertifiziert bei 56, 84 und 112 Sitzen nach Leeren des Puffers ohne erneute Zustellung. Andere Nachrichten bleiben im allgemeinen Puffer; Gesamtgrenze und Quorum bleiben wirksam.
- Beleg: [Collectortest](tests/v32/test_future_votes.py), [Messumfang](docs/v32/SKALIERUNG.md)
- Restarbeit: Registry-Abruf verwirft veraltete Fragmentpuffer bei neuen Schritten und vor dem Laden beim Neustart. Metadaten, Nutzdaten und Anzahl konkurrierender Abrufe bleiben beim Neustart begrenzt. Die Vier-CPU-Probe mit 56 Guardians und einem Full Node zertifizierte auf allen 57 Ledgern einen Schritt, erreichte aber nicht das Kriterium von drei Schritten innerhalb der Startfrist. Die 84-Sitze-Probe zertifizierte keinen Schritt. Beide Pufferbereiche geben den Speicher überholter Instanzen frei. Weitere Messungen mit kontrollierter Last durchführen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### PAY-001 – Faire, tatsächlich abrufbare Full-Node-Vergütung
- Status: IN_ARBEIT
- Priorität: P0
- Bereich: Full-Node-Vergütung
- Abhängigkeiten: SCALE-001b
- Abnahme: Rollen und Anspruchsgründe exakt beschrieben; Pfad Registrierung → Aufgabe → Lieferung → Quorum → Wallet → Reservefreigabe gemessen; skalierbare faire Dienstplanung getestet für 100 … 1.000.000 Teilnehmer; UI zeigt die geforderten Felder.
- Stand: Rollen und Qualifikationsgrenze analysiert; Befund: bei vollem Pool unbeschränkte Wartezeit für Neue (PAY-001g).
- Beleg: [docs/v32/VERGUETUNG.md](docs/v32/VERGUETUNG.md)
- Restarbeit: Unterpunkte a–f.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### PAY-001a – Rollen und Anspruchsgründe
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Full-Node-Vergütung
- Abhängigkeiten: keine
- Abnahme: Dokument trennt Full Node, registrierten Dienstanbieter, Bewerber, aktiven Dienstanbieter und Guardian, mit Codeverweisen; Doppelrollen und Doppelzahlung geprüft.
- Stand: Fünf Rollen mit Anspruchsgrund und Codeverweisen beschrieben; doppelte Bezahlung derselben Lieferung ist durch eindeutige sortierte Empfänger je Runde ausgeschlossen; Doppelrollen mit getrennten Schlüsseln sind möglich und nicht verhinderbar.
- Beleg: [Rollen und Ansprüche](docs/v32/VERGUETUNG.md), [Doppelrollen-Test](tests/v32/test_pool_rotation.py)
- Restarbeit: keine für Rollen und Doppelzahlung.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: Labortest führt zwei getrennte Konten mit derselben Wallet-Adresse. Die Registry weist die doppelte Lieferung und den wiederholten Claim ab. Ein zugewiesenes Dienstkonto ohne Leistung erhält keine Vergütung.

### PAY-001b – Pfad bis zur Wallet-Gutschrift messen
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Full-Node-Vergütung
- Abhängigkeiten: PAY-001a
- Abnahme: Ein Test oder Labor zeigt jede Station mit Runde und Betrag bis zur Gutschrift und Reservefreigabe.
- Stand: Zertifizierter Laborpfad im Profil v32-service-rotation. Eine Lieferung zahlt 800.000.000 Atome in Slot 2. Die Wallet verifiziert 432.000.000 Atome aus Eintrag 6 und 368.000.000 Atome nach Reservefreigabe aus Eintrag 9.
- Beleg: [Bericht und Beträge](docs/v32/VERGUETUNG.md), [Wallet-Replay](tests/v32/test_pool_rotation.py)
- Restarbeit: Mehrrechner- und Dauerläufe werden in den Feldtests nachgewiesen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: Wallet prüft beide Claims über die zertifizierte Registry. Auszahlung vor Freigabe wird abgelehnt. Die Geldmengenbilanz bleibt in Node und Wallet identisch.

### PAY-001c – Erreichbarkeit der Qualifikation
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Full-Node-Vergütung
- Abhängigkeiten: keine
- Abnahme: Für Poolgrößen bis 65.536 berechnet, ob 100 Aufgaben bei 95 % in 51.840 Runden mit vier bzw. acht Aufgaben pro Runde erreichbar sind; fehlende Zuweisung von Verweigerung getrennt.
- Stand: Exaktes Round-Robin-Modell: Qualifikation in 51.840 Runden nur bis 2.073 (W = 4) bzw. 4.147 (W = 8) aktive Mitglieder erreichbar; Standard 1.024: 88,9 Tage; 65.536: 15,6 Jahre (W = 4). Fehlende Zuweisung zählt nicht als Verweigerung (misses nur für zugewiesene Runden).
- Beleg: [tools/v32/pay_qualification.py](tools/v32/pay_qualification.py), [research/v32/pay_qualification.json](research/v32/pay_qualification.json), [tests/v32/test_pay_qualification.py](tests/v32/test_pay_qualification.py), [docs/v32/VERGUETUNG.md](docs/v32/VERGUETUNG.md)
- Restarbeit: keine (Konsequenz in PAY-001d)
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17
- Abnahmenachweis: Geschlossene Formel gleich `assignment_ids` für 8 Poolgrößen, Schranken umschließen den simulierten schlechtesten Fall; 13 Tests grün (2026-12-17).

### PAY-001d – Skalierbare faire Dienstplanung
- Status: IN_PRUEFUNG
- Priorität: P0
- Bereich: Full-Node-Vergütung
- Abhängigkeiten: PAY-001c
- Abnahme: Prototyp mit fairer Warteschlange, beweisbarer Maximalwartezeit unter Annahmen, atomgenauer Verteilung, Rundungsresten, begrenztem Nachrichtenaufwand; Tests zu fehlender Nachfrage, Verspätung, Austritt, Wiederaufnahme, Neustart; keine Emission für Online-Sein.
- Stand: Forschungsprototyp mit FIFO, Rotation nach `term_tasks` und atomgenauer Aufteilung. Im 48-Runden-Vergleich mit gleicher Aufgabenzahl und drei ausgefallenen Lieferungen sinkt die Spanne der Zuteilung von 8–16 auf 11–13. Wartezeitschranke für vollständige Lieferungen hergeleitet.
- Beleg: [src/omunta/research/service_rotation.py](src/omunta/research/service_rotation.py), [tests/v32/test_service_rotation.py](tests/v32/test_service_rotation.py), [SQLite-Neustart](tests/v32/test_pool_rotation.py), [docs/v32/VERGUETUNG.md](docs/v32/VERGUETUNG.md)
- Restarbeit: Im Genesis-Profil mit FIFO übersteht eine signierte Quittung den Neustart. Späte Wiederholung wird abgewiesen, eine Runde ohne Lieferung zahlt nicht. Der Test prüft 54/46, Poolfortschritt und Geldmenge nach zweitem Neustart. Ausfallverteilung und aufgabenbasierte Amtsdauer im Node weiter prüfen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### PAY-001e – Vergütungsanzeige im UI
- Status: ERLEDIGT
- Priorität: P1
- Bereich: Operator-UI, Wallet
- Abhängigkeiten: PAY-001d
- Abnahme: UI zeigt letzte Aufgabe, nächsten erwartbaren Einsatz (falls berechenbar, sonst „unbekannt“), Status, bestätigte Arbeit, abrufbaren Betrag, gesperrte Reserve, Ablehnungsgrund; Browsertest.
- Stand: Explorer zeigt Status, letzte beobachtete Aufgabe, geplanten Slot, bestätigte Arbeit, abrufbares Guthaben, Reserve und lokale Diagnose. Fehlende Beobachtungen bleiben unbekannt. Chromium prüft den echten Explorer-Proxy mit synthetischen Knotenantworten und fehlender Historie.
- Beleg: [Explorer](src/omunta/explorer/static/app.js) [Browsertest](tests/v32/test_explorer_operator.py)
- Restarbeit: keine
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-22
- Abnahmenachweis: Mit Playwright und Chromium: `python -m pytest -q tests/v32/test_explorer_operator.py` bestanden, einschließlich 1 Atom Reserve und unbekanntem Folgeslot.

### PAY-001f – Skalentests 100 bis 1.000.000 Teilnehmer
- Status: IN_PRUEFUNG
- Priorität: P0
- Bereich: Full-Node-Vergütung
- Abhängigkeiten: PAY-001d
- Abnahme: Echte Laufzeitgrenzen getrennt von synthetischen Modellen; Nachweis bzw. dokumentierte Grenze, ob jede aktive Einheit regelmäßig an die Reihe kommt.
- Stand: Prototyp gemessen bei 100 … 1.000.000 Teilnehmern (≤ 0,006 ms je Runde, Registrierung 1 Mio. in 0,7 s); Modell: ab etwa 10.000 aktiven Einheiten kein regelmäßiger Einsatz, weil das Arbeitsvolumen (4 Aufgaben je Runde) nicht reicht. Messung und Modell getrennt ausgewiesen. Native Zuweisung bis 65.536 Einträge zweimal mit gleicher Genesis gemessen. Rotationsprototyp separat bis eine Million simulierte Teilnehmer geprüft.
- Beleg: [tools/v32/pay_rotation_scale.py](tools/v32/pay_rotation_scale.py), [research/v32/pay_rotation_scale.json](research/v32/pay_rotation_scale.json), [Native Zuweisungsmessung](research/v32/pay_registry_assignment.json) [WAN-Lauf 02](research/v32/field/wan-02/README.md)
- Restarbeit: Die Registry berechnet die Zuweisung einmal je zertifizierter Runde und nutzt sie für alle Lieferbelege. Die dynamische Registry liest nur die ausgewählten Dienstkonten aus der sortierten Liste. Die native Auswahl wurde mit synthetischen Dienstpools bis 65.536 gemessen. Ein 30-Prozess-Lauf bestätigt Vergütung und Geldmenge nach der Änderung. Registrierung und Netzbetrieb großer Pools sowie zusätzliche Arbeitsarten nach VAULT-001 weiter prüfen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-19

### PAY-001g – Wartezeit Neuer bei vollem Service-Pool begrenzen
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Full-Node-Vergütung
- Abhängigkeiten: PAY-001c
- Abnahme: Neues, genesis-gebundenes Profil mit Rotation im Service-Pool; Test zeigt beschränkte Wartezeit eines Neuankömmlings bei vollem Pool ohne Fluktuation; Altprofile byte-identisch.
- Stand: Genesis-Profil v32-service-rotation mit FIFO bei vollem Pool. Nach zwei bzw. vier Runden aufgenommen. Bei ungeradem Intervall auch mit neun übersprungenen Slots und drei Lieferausfällen nach drei bzw. sechs zertifizierten Runden aufgenommen. Drei Parametersätze der sieben Altprofile bytegenau mit 5b70f2c verglichen.
- Beleg: [Protokoll](docs/v32/PROTOCOL.md), [Tests](tests/v32/test_pool_rotation.py)
- Restarbeit: Keine für die Aufnahmefrist. Aufgabengerechtigkeit ist unter PAY-001d offen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: `python -m pytest -q tests/v32/test_pool_rotation.py` prüft die Aufnahmefrist im gesättigten Pool bei mehreren Takten, übersprungenen Slots, Lieferausfällen und unveränderten historischen Parameterbytes.

### PAY-001h – Fehlende Aufnahme vollständiger Service-Quittungen untersuchen
- Status: IN_PRUEFUNG
- Priorität: P0
- Bereich: Full-Node-Vergütung
- Abhängigkeiten: PAY-001b
- Abnahme: Ankunftszeit vollständiger Quittungen gegenüber dem Vorschlag messen, Auslassungen mit und ohne parallele Zahlungen vergleichen und einen reproduzierbaren Test dokumentieren.
- Stand: In Slot 36 drei von drei Lieferungen bezahlt. In Slots 37–39 bei 17, 43 und 42 Registerschritten zwischen den Runden null von neun bezahlt, drei Fehlversuche je Operator. In Slot 40 nach Lastende wurden beide Online-Teilnehmer wieder bezahlt. Im Labor bleiben bei Zahlung in der Runde alle drei Lieferungen gültig. Nach separatem Gebühren- oder Claim-Schritt zählen nur rechtzeitig erneuerte Quittungen. SQLite, Fehlzähler und Guthaben geprüft. Zehn Laborfälle mit 30 Annahmezeiten dokumentiert.
- Beleg: [Zeitmessung](research/v32/service-receipts.md), [Registeranalyse mit Messdaten](research/v32/field/wan-02/fairness.md), [Regressionstests zum Registerwechsel](tests/v32/test_service_head_change.py)
- Restarbeit: Die konkrete Ursache in WAN-Slots 37–39 anhand von Empfang und Vorschlagszeit pro Registerstand prüfen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-22

### Q7-001 – Adaptive Q7 mathematisch unabhängig prüfen
- Status: IN_PRUEFUNG
- Priorität: P0
- Bereich: Konsens
- Abhängigkeiten: keine
- Abnahme: Wie im Gesamtauftrag §4 Q7-001 (Referenz- und effiziente Variante, Monotonie, Symmetrie, Quorumsgröße, Schnittgarantien, n = 4 gegen bestehende Konsensfunktion, Maximalität, formales Modell).
- Stand: Regel `aq7` (7 × n, n Vielfaches von 4, 4 … 804) in [src/omunta/core/aq7.py](src/omunta/core/aq7.py) und unabhängige 21-Gruppen-Referenz mit Bruchrechnung in [tests/v32/aq7_reference.py](tests/v32/aq7_reference.py). Erschöpfend geprüft für n = 4 … 20 (alle Zählvektoren) und geordnet für n = 4 und 8 (4.782.969 Vektoren): 0 Abweichungen, 0 Monotonie- und 0 Permutationsverletzungen; n = 4 identisch zur v0.28-Q7-Regel (78.125 Vektoren). Bewiesen und geprüft: Toleranz = h ≥ F für n ≥ 8 (bei n = 4 nur 7 < F = 8), globale Überlappung genau 2T − N, regionale Überlappung ≥ r = n − d + 1 in mindestens 3 Regionen (scharf), zwei ganze Regionen toleriert. Maximalität: AQ7 ist genau dann eindeutig maximal, wenn d ungerade ist; bei geradem d (z. B. n = 16, 28, 80, 804) gibt es größere kompatible Familien (n = 16: 1.537 Profile). Q7-Maximalität per Brute Force bestätigt. **Fehlerbudget der geplanten Geometrien (28 … 840):** b byzantinische und c ausgefallene Sitze sind für jede Verteilung sicher und lebendig, wenn b ≤ 2T − N − 1 und b + c ≤ τ (Z3 für alle n). Mit k ganzen ausgefallenen Regionen bleiben g_k = min(N − T − kn, h − kd) weitere beliebige Ausfälle tragbar, exakt (Z3 je Geometrie, Aufzählung für n = 4, 8): bei 840 Sitzen g₁ = 151, g₂ = 39. Byzantinisch kontrollierte ganze Regionen: außerhalb von k vollständig byzantinischen Regionen reichen B_k = 2T − N − kn weitere byzantinische Sitze für widersprüchliche Zertifikate (840 Sitze: B₁ = 162, B₂ = 42). Regionale Bündelung bringt also über die globale Schranke hinaus nur dann Sicherheit, wenn außerhalb der zwei Regionen kein byzantinischer Sitz liegt.
- Beleg: [docs/v32/aq7/MATHEMATICAL_PROOFS.md](docs/v32/aq7/MATHEMATICAL_PROOFS.md), [docs/v32/aq7/MAXIMALITY.md](docs/v32/aq7/MAXIMALITY.md), [tests/v32/test_aq7_math.py](tests/v32/test_aq7_math.py), [tools/v32/aq7_math.py](tools/v32/aq7_math.py), [research/v32/math/aq7_math.json](research/v32/math/aq7_math.json), [research/v32/TABLES.md](research/v32/TABLES.md), [tools/v32/aq7_budget.py](tools/v32/aq7_budget.py), [research/v32/formal/aq7_budget.json](research/v32/formal/aq7_budget.json), [tests/v32/test_aq7_budget.py](tests/v32/test_aq7_budget.py)
- Restarbeit: Prüfung der Beweise und der Z3-Kodierung durch eine zweite Person; offen, ob es bei geradem d eine größere nicht budgetförmige paarweise zulässige Familie gibt; Schärfe von Satz 5/6 für allgemeines n (für alle geplanten Geometrien gezeigt). Statusmatrix bewiesen/geprüft/offen: [FORMAL_VERIFICATION.md](docs/v32/aq7/FORMAL_VERIFICATION.md).
- Verantwortlich: Thread „Prüfe Adaptive Q7 formal und mathematisch“
- Aktualisiert: 2026-12-18
- Abnahmenachweis: `python3 tools/v32/aq7_smt.py`, `python3 tools/v32/aq7_budget.py`, `python3 -m pytest -q tests/v32/test_aq7_math.py tests/v32/test_aq7_smt.py tests/v32/test_aq7_budget.py`.

### Q7-001a – Formales Modell der AQ7-Regel
- Status: IN_PRUEFUNG
- Priorität: P1
- Bereich: Konsens, formale Verifikation
- Abhängigkeiten: Q7-001
- Abnahme: Maschinengeprüfter Beweis (z. B. Lean oder TLA+/Apalache) für Monotonie, globale Überlappung 2T − N und regionale Überlappung in ≥ 3 Regionen für allgemeines n. Zusätzlich Modellprüfung (TLA+/TLC) des Finalisierungsprotokolls: keine widersprüchlichen Finalisierungen, sicherer Stillstand ohne Quorum, regionale Ausfälle, Wiedervereinigung und gleichzeitige Guardian-Wechsel.
- Stand: Werkzeuge: Z3 (SMT, lineare Ganzzahlarithmetik mit Division durch Konstanten, entscheidbar) für Aussagen über alle n und TLA+/TLC 1.8.0 für das Protokollmodell. **Z3-Teil fertig:** Für n = 4 und für alle n ≥ 8 mit n ≡ 0 (mod 4) ohne obere Schranke maschinell bewiesen: Parameterlage (d ≤ n, r ≥ 1, 5d ≥ h + 1, h ≥ 2d, N − T ≥ 2n), h ≤ N − T, h ≥ F (n ≥ 8; bei n = 4 Gegenbeispiel h = 7, F = 8 wie dokumentiert), Monotonie, Gleichwertigkeit Produktion/21 Gruppen, globale Überlappung ≥ 2T − N, regionale Überlappung ≥ r in ≥ 3 Regionen, Toleranz τ und ihre Schärfe, zwei ganze Regionen, Sicherheit bei ≤ 2T − N − 1 byzantinischen Sitzen und bei byzantinischen Sitzen in höchstens zwei Regionen. Fünf Mutationen (2T − N + 1, vier Regionen, r + 1, byzantinisch in drei Regionen, keine zwei Quoren) werden widerlegt, auch einzeln für jede geplante Geometrie 28 … 840. Laufzeit ≈ 2 s. **TLA+-Teil fertig:** [AQ7Protocol.tla](research/v32/formal/tla/AQ7Protocol.tla) (Finalisierung, Epochenwechsel mit zwei konkurrierenden Nachfolgekonfigurationen, Partitionen, Regionsausfälle, Wiedervereinigung) mit induktiver Invariante in Apalache 0.63.0: Init und Induktionsschritt halten für 28 → 56, 56 → 28 und 560 → 840 bei jeder Byzantinerverteilung ≤ 2T − N − 1 je Konfiguration, Induktionsschritt auch für beliebig viele byzantinische Sitze in zwei Regionen (28 → 56, 560 → 840): keine widersprüchliche Finalisierung, keine Finalität nach COMMIT, höchstens ein COMMIT und ein Übergangszertifikat, für alle erreichbaren Zustände. Gegenproben (2T − N byzantinisch, drei byzantinische Regionen) finden Konflikte. [AQ7Liveness.tla](research/v32/formal/tla/AQ7Liveness.tla) mit TLC, 28 Sitze: sicherer Stillstand ohne Quorum (3 Läufe), Fortsetzung nach Wiedervereinigung mit Quorum (4 Läufe), bis 2,1 Mio. Zustände.
- Beleg: [docs/v32/aq7/FORMAL_VERIFICATION.md](docs/v32/aq7/FORMAL_VERIFICATION.md), [tools/v32/aq7_smt.py](tools/v32/aq7_smt.py), [research/v32/formal/aq7_smt.json](research/v32/formal/aq7_smt.json), [tests/v32/test_aq7_smt.py](tests/v32/test_aq7_smt.py), [tools/v32/aq7_tla.py](tools/v32/aq7_tla.py), [research/v32/formal/aq7_tla.json](research/v32/formal/aq7_tla.json), [research/v32/formal/aq7_tlc.json](research/v32/formal/aq7_tlc.json)
- Restarbeit: Zweitprüfung von Kodierung und Abstraktion; Induktionsschritte für die übrigen Geometriepaare (56 → 84 … 420 → 560, 840 → 560); Gegenprobe in der Nachfolgekonfiguration (Tiefe 8, abgebrochen); Erweiterungen als Q7-001b.
- Verantwortlich: Thread „Prüfe Adaptive Q7 formal und mathematisch“
- Aktualisiert: 2026-12-18
- Abnahmenachweis: `python3 tools/v32/aq7_smt.py` (alle Aussagen „proved“, Mutationen widerlegt), `python3 -m pytest -q tests/v32/test_aq7_smt.py`, `python3 tools/v32/aq7_tla.py check --only 'init_.*|step_bound_28_56|step_bound_56_28|step_bound_560_840|step_two_regions_(28_56|560_840)|bmc_(over_old|three_regions)_28_56'` und `python3 tools/v32/aq7_tla.py tlc` mit den Ergebnissen in research/v32/formal/.

### Q7-002 – Risikomodell und Dimensionierung
- Status: IN_PRUEFUNG
- Priorität: P0
- Bereich: Konsens, Risiko
- Abhängigkeiten: Q7-001
- Abnahme: Wie im Gesamtauftrag §4 Q7-002 (30 Jahre, Zielwerte, p-Reihe, Kandidaten, Schranke, exakte und stabile Numerik, Sensitivität).
- Stand: Faktor 20 verworfen. 157.788 Wahlen, Union-Bound je Wahl (gilt bei beliebiger Abhängigkeit zwischen Wahlen), Schranken 1 % … 0,001 %, f = 1 … 33 %. Binomial, hypergeometrisch, Beta-Binomial, Betreiberblöcke, gewichtete Auswahl (Monte Carlo), Regionsausfall, Sensitivität. Hypothesentabelle bei ε = 1 %: 10 % → 84, 15 % → 140, 20 % → 308 exakt minimal; 25 % → 812 minimal (840 reicht), 30 % → 5.404 (5.628 reicht). 30 % bei ε = 0,1 % braucht ≈ 6.216 Sitze; 33 % ist praktisch unerreichbar. Korrelation ρ = 0,01 bei 25 % ist mit keiner Größe erreichbar. Numerik: exakt, scipy, Log-Raum und mpmath stimmen auf 6e−13 (log10) überein. **Korrelierte Ausfälle (2026-12-18):** hierarchisches Modell aus Zonen (3/2/2 Regionen), Regionen, sechs Infrastrukturanbietern, Betreiberblöcken und Sitzen für alle Geometrien 28 … 840, Monte Carlo (200.000 je Punkt, gegen exakte Aufzählung geprüft) und exakte Sicherheitsschranke. Ergebnis: Verfügbarkeit je Beobachtung liegt bei der Basis um 10⁻³ und wird vom größten Anbieter bestimmt, sobald dessen Anteil die Grenze für gleichmäßigen Verlust übersteigt (25 % bis 84 Sitze, 32,5 % bei 840); drei ganze Regionen blockieren immer, eine Dreierzone setzt q_zone als Untergrenze. Mehr Sitze helfen gegen unabhängige Fehler, kaum gegen korrelierte. Sicherheit: kompromittierte Infrastruktur über dem Überlappungsanteil macht das Risiko gleich p_provider, unabhängig von N; Betreiberblöcke der Größe k wirken wie eine k-fach kleinere Geometrie.
- Beleg: [tools/v32/sizing.py](tools/v32/sizing.py), [research/v32/sizing/sizing.json](research/v32/sizing/sizing.json), [research/v32/TABLES.md](research/v32/TABLES.md), [docs/v32/aq7/CORRELATED_RISK.md](docs/v32/aq7/CORRELATED_RISK.md), [tools/v32/correlated_risk.py](tools/v32/correlated_risk.py), [research/v32/risk/correlated.json](research/v32/risk/correlated.json), [tests/v32/test_correlated_risk.py](tests/v32/test_correlated_risk.py)
- Restarbeit: Prüfung durch eine zweite Person (THIRTY_YEAR_MODEL.md, CORRELATED_RISK.md); Parameter durch Messungen oder begründete Quellen ersetzen; Anbieter- und Zonenobergrenzen im Protokoll durchsetzen oder als Betriebsannahme festschreiben (neue Aufgabe nötig).
- Verantwortlich: Thread „Prüfe Adaptive Q7 formal und mathematisch“
- Aktualisiert: 2026-12-18

### Q7-003 – Aktivierung, Rekonfiguration und Mandate
- Status: IN_ARBEIT
- Priorität: P0
- Bereich: Konsens
- Abhängigkeiten: Q7-001
- Abnahme: Wie im Gesamtauftrag §4 Q7-003 (Profil `v32-adaptive-q7`, Genesis-Bindung, Übergänge 28 → … → 840, kontrolliertes Warten, Alt-Commit-Befund).
- Stand: Profil `v32-adaptive-q7` mit eigener Geometrie-Domäne `OMUNTA/v0.32/geometry` (bindet Regel und Sitze je Region); alte Profile unverändert. Laborengine [src/omunta/v32/epochs.py](src/omunta/v32/epochs.py): COMMIT durch altes Quorum, READY durch neues, Übergangszertifikate als Linie, Sign-once-Journal, SafetyHalt mit Doppelsignatur-Beleg, offene Transaktionen werden übertragen, Reserve 54/46 ohne Burn. Deterministischer Regler [src/omunta/v32/controller.py](src/omunta/v32/controller.py) mit Hysterese und Warten mit Begründung. Echtes Mehrprozess-Netz 28 Sitze (omuntad): Fortschritt bei h = 7 Ausfällen, Halt bei 8, aber **keine Wiederaufnahme** nach Neustart eines Sitzes binnen 360 s (Q7-003b). omuntad selbst kann die Größe noch nicht live ändern (Q7-003a). Auf vier CPU-Kernen erreichten alle 57 Prozesse innerhalb von 600 Sekunden nur einen statt drei Schritten. Der Knoten speichert jetzt bis zu 1.024 geprüfte öffentliche Schlüssel-IDs für die wiederholte Einordnung der Peers. Die zweite Messung zeigte wiederholte Verarbeitung von Endpunktmeldungen im dichten Netz. Weiterleitung unter v24 auf den konfigurierten Fächer begrenzt, Ursprung sendet weiter an alle direkten Peers. Alt-Commit aus v028 §8 mit beiden Profilen wiederholt. v32-aq7-live hält vor der Buchung eines gültig signierten Widerspruchs zur versiegelten Bindung, auch nach SQLite-Neustart. Das bisherige Profil bleibt unverändert.
- Beleg: [docs/v32/aq7/RECONFIGURATION.md](docs/v32/aq7/RECONFIGURATION.md), [tests/v32/test_reconfig.py](tests/v32/test_reconfig.py), [tests/v32/test_aq7_profile.py](tests/v32/test_aq7_profile.py), [tools/v32/process_aq7.py](tools/v32/process_aq7.py), [research/v32/scaling/process-aq7-28.json](research/v32/scaling/process-aq7-28.json) [Mesh-Tests](tests/v32/test_aq7_mesh.py) [P2P](src/omunta/node/p2p.py) [Alt-Commit-Test](tests/v28/test_q7_handover_signed.py)
- Restarbeit: Q7-003a und Ausfallmatrix mit 56 Sitzen. Zweiter statischer Lauf blieb ebenfalls unter drei Schritten in 600 Sekunden.
- Verantwortlich: Thread „Build v0.32 Adaptive Q7 und PoCC“
- Aktualisiert: 2026-12-22

### Q7-003a – Live-Rekonfiguration in omuntad
- Status: IN_ARBEIT
- Priorität: P0
- Bereich: Konsens, Node
- Abhängigkeiten: Q7-003, SCALE-001f
- Abnahme: omuntad führt den in der Laborengine geprüften Übergang (COMMIT/READY, Linie, Journal) Ende-zu-Ende im Mehrprozess-Netz aus, inklusive Absturz während des Übergangs.
- Stand: Kanonische Geometrien und benachbarte Größen für die Live-Übergabe geprüft. Alle acht Stufenwechsel in beiden Richtungen getestet. Das explizite Forschungsprofil v32-aq7-live bindet die Regel an die Genesis und prüft Kohortengrenze und Lieferlimit an der kleinsten Stufe. SQLite bindet die READY-Erklärung an den Schritt. Nach Neustart liefert der Unterzeichner dieselbe Signatur und lehnt widersprüchliche Erklärungen ab. Der Controller bewertet aufeinanderfolgende Wahlstichtage und plant nur vollständige Nachfolgebesetzungen mit globaler Kohortengrenze. Registertest 28 → 56 mit synthetischem Zulassungspool bestanden. Altes READY-Teilquorum abgelehnt, alte Konfiguration erhalten und nächste Runde geprüft. 56 → 28 nach sechs bestätigten Engpässen geprüft. Die erste Runde prüft die alte Sitzliste und vergütet fortgeführte Mandate auch nach Sitzwechsel. Die Zielstufe muss den genesisgebundenen Belegrahmen tragen. Die CLI begrenzt den Standard für Live-Netze auf eine Aufgabe. Ab 196 Sitzen fehlt weiterhin der skalierte Belegtransport. Der Knoten hält Frei- und Übergabeschritte getrennt von Emission und Zahlungen und wartet auf READY der neuen Konfiguration. Ausstehende Belege bleiben vorgemerkt. 84 signierte Anträge im Labor, versiegelte Übergabe, 28 gespeicherte READY-Stimmen, Neustart eines Nachfolgers und erneutes Replay bis zur identischen Zustandswurzel bestanden. Der Snapshot-Test bestätigt die Wiederherstellung von 56 Sitzen nach erneutem Öffnen. Fremde Nachfolger und Größenänderungen ohne Live-Profil werden abgelehnt. Lokale Checkpoints verwenden das Heal-Limit, Netzrahmen bleiben unverändert. Konsens-API und Explorer zeigen die Übergabephase des Live-Profils. Fünf Ansichts- und Browsertests bestanden. Ein signierter Snapshot nach dem Versiegeln rekonstruiert auch ohne lokalen Vorschlag die READY-Anfrage. Der geprüfte Nachfolger wird bis zum nächsten Schritt zwischengespeichert. 56 Daemons auf Loopback bestätigten Freeze, Seal, Übergabe 28 → 56 und Folgerunde. r0-g0 wurde nach Freeze beendet und neu gestartet. Alle 56 Ledger stimmten bei der Wiedergabe überein. Neulauf auf cbbb67a einschließlich Wiedergabe 68,2 Sekunden ab Prozessstart. Verkleinerung im Register geprüft. Grenzen und Versuchsparameter zweisprachig dokumentiert. Gleiche Ausgangs- und Zielgröße werden auf jeder Stufe abgelehnt. Alle Sprünge über Zwischenstufen sind in beiden Richtungen negativ getestet. Freeze mit gleichzeitiger Emission abgelehnt. Seal mit gleichzeitiger Emission abgelehnt. Übergabe mit gleichzeitiger Emission abgelehnt. Nach der Übergabe ist die Phasensperre aufgehoben.
- Beleg: [Geometrietest](tests/v32/test_live_aq7.py) [Genesis](src/omunta/core/genesis.py) [Journaltest](tests/v32/test_resize_journal.py) [Planer](src/omunta/v32/live.py) [Register](src/omunta/core/registry.py) [Knoten](src/omunta/node/logic.py) [SQLite-Test](tests/v32/test_resize_replay.py) [Snapshot-Prüfung](src/omunta/snapshot.py) [Konsensansicht](tests/v32/test_consensus_view.py) [Prozessprobe](tools/v32/process_resize.py) [Laufdaten](research/v32/scaling/live-aq7-28-56.json) [Anleitung](docs/v32/aq7/RECONFIGURATION.md)
- Restarbeit: Negativtests für gesperrte Zwischenphasen abschließen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-22

### Q7-003b – Wiederaufnahme nach Halt im 28er-Netz
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Konsens, Lebendigkeit
- Abhängigkeiten: keine
- Abnahme: Nach Halt durch h + 1 Ausfälle und Neustart eines Sitzes läuft das Netz in reproduzierbar begrenzter Zeit weiter; Ursache dokumentiert und getestet.
- Stand: Im AQ7-Mehrprozesslauf hatte der zurückgekehrte Sitz dieselbe View und 20 frische Sitzmeldungen, blieb aber durch das unabhängige Startquorum gesperrt. Die 20 anderen Sitze scheitern am regionalen Quorum, das mit dem zurückgekehrten Sitz wieder erreichbar ist. Q7/AQ7 dürfen den eigenen berechtigten Sitz beim Start mit intaktem Ledger mitzählen. Die Aufholhöhe kommt weiter von authentifizierten Peers. Signaturjournalprüfung, Restore-Sperren und Konsensquorum bleiben wirksam.
- Beleg: [Prozessmessungen für Q7 und AQ7](docs/v32/aq7/TEST_REPORT.md#q7-003b--wiederanlauf-und-partition-mit-28-guardians), [Regressionstest für beide Profile](tests/heal/test_operational.py), [Startfreigabe](docs/v19/PROTOCOL.md#8-consensus)
- Restarbeit: keine für das geprüfte 28er-Szenario. Größere Netze und Live-Rekonfiguration bleiben in Q7-003a und SCALE-001g.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: [Sechs Neustarts und zwei 14/14-Partitionen im 29-Prozess-Netz](research/v32/scaling/q7-recovery-repeats.json) auf 9c70f94. Bei acht fehlenden Guardians sicherer Halt, nach Neustart eines Guardians 19,3 bis 293,9 s bis zu neuer Finalisierung auf allen erreichbaren Knoten. Beide Wiedervereinigungen erfolgreich. Kein abweichender zertifizierter Verlauf in den geprüften Historien.

### POCC-001 – Proof of Continuous Capacity (Ressourcenmodell)
- Status: IN_ARBEIT
- Priorität: P0
- Bereich: Zulassung, Ressourcen
- Abhängigkeiten: keine
- Abnahme: Wie im Gesamtauftrag §5 POCC-001 (Forschungsprofil, Mindestgrößen, k=32-Widerspruch, Superadditivität von C, Prototypen für Speicher- und Bandbreitenbelege, 1,75-MiB-Probe, Auswahl ohne Identitätsannahme).
- Stand: Der TCP-Probetest importiert das Messmodul für Spawn-Prozesse auf macOS regulär. Der dynamische Import scheiterte beim Start der Prover. Isoliertes Laborprofil `v32-pocc-lab` (kein Genesis-Profil) in [src/omunta/v32/pocc.py](src/omunta/v32/pocc.py): C(S,B) = min(⌊S/S0⌋, ⌊B/B0⌋), Superadditivität (Aufteilen bringt nie mehr Einheiten) per Hypothesis geprüft; chiapos-Plots an v0.31-Ticketschlüssel gebunden, exklusive Plotbindung, gleichzeitige Bandbreitenproben je Gruppe, Probezeit 180 Epochen, 98 % Verfügbarkeit, Ablauf, kein OMT-Pfand; Tresorspeicher zählt nicht. Befund: k=32-Plot ≈ 97,5 GiB > S0 = 64 GiB, also ist 64 GiB mit echtem Proof-of-Space k ≥ 32 nicht vereinbar. Auswahlvergleich A–F simuliert. Register bindet Plot-IDs an den registrierten Ticket-Schlüssel: fremde Plot-IDs zählen nicht und können nicht mehr durch frühere Meldung blockiert werden. Ohne chiapos überspringt die Testdatei nur noch den Plot-Test statt aller Tests. 1,75-MiB-Probe über TCP mit emuliertem gemeinsamem Uplink gemessen: gleichzeitig nie mehr Bestehende als `⌊U·T/(8·Bytes)⌋`, nacheinander alle. Genau an der Grenze scheitern ehrliche Prover (6 von 10), daher ist eine Toleranz nötig. 1,75 MiB in 5 s belegen nur 2,94 Mbit/s statt B0 = 5 Mbit/s. Für B0 braucht die Probe 12,5 MB je Einheit und Tag. Auf Wunsch des Eigentümers wurde die beste Probe gesucht und gewählt: 4 s Vorlauf, 20 s Messfenster, nur dort ankommende Bytes zählen, 30 ‰ Toleranz auf die Gruppensumme, 15 MB je Einheit. Überanspruch höchstens 3,1 % statt 17 % mit Frist ab Nonce. Ehrliche Gruppen erreichten mindestens 97,9 %, Sybil- und Wechselgruppen bekamen keine Einheit.
- Beleg: [docs/v32/aq7/POCC.md](docs/v32/aq7/POCC.md), [docs/v32/aq7/ECONOMIC_SECURITY.md](docs/v32/aq7/ECONOMIC_SECURITY.md), [tests/v32/test_pocc.py](tests/v32/test_pocc.py), [Probenmessung](tools/v32/pocc_probe.py), [Probendaten](research/v32/pocc_probe.json), [Probentests](tests/v32/test_pocc_probe.py), [Fristmessung](research/v32/pocc_probe_tolerance.json), [Fenstermessung](research/v32/pocc_probe_window.json), [Fensterwerkzeug](tools/v32/pocc_probe_window.py), [tools/v32/selection.py](tools/v32/selection.py), [research/v32/selection/selection.json](research/v32/selection/selection.json), [research/v32/economics/economics.json](research/v32/economics/economics.json)
- Restarbeit: WAN-Messung der gewählten Probe mit echter Staukontrolle; Bandbreitenbeweis ohne vertrauenswürdige Prüfer bleibt offenes Forschungsproblem. S0-Entscheidung getroffen (2026-12-18): ein k32-Plot je Einheit, umgesetzt im Profil v32-pocc (POCC-002).
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-20

### POCC-002 – PoCC im Protokollpfad (Profil `v32-pocc`)
- Status: IN_PRUEFUNG
- Priorität: P0
- Bereich: Zulassung, Konsens, Sybil
- Abhängigkeiten: POCC-001, ROT-001e
- Abnahme: Genesis-gebundenes Forschungsprofil, in dem jede Replik Ticket- und Plotbindung, chiapos-Beweise und Antwortfrist prüft, Bandbreitenproben nur vom per Beacon zugewiesenen Sitz mit vollständiger Gruppe und Gruppentoleranz annimmt, Einheiten mit Haushaltsdeckel bildet, Qualifikation an fortlaufende PoCC-Einheiten bindet, Sitze per einheitengewichteter Verlosung unter Kohorten-Cap vergibt und die Genesis-Kohorte trennt; Registry-Tests für jede Regel und Replay; Mehrprozesslauf; ehrliche Sybil-Auswertung.
- Stand: Profil `v32-pocc` (aq7-Regel, Kohorten-Cap) mit 15 genesis-gebundenen Feldern in [core/params.py](src/omunta/core/params.py) und Zustand `s["ocgp"]["pocc"]` in [ocgp/pocc.py](src/omunta/ocgp/pocc.py). S0 vorläufig ein k32-Plot (Entscheidung des Eigentümers angefragt), Haushaltsdeckel 10 Einheiten. Änderungen `pocc_ticket` und `pocc_epoch`; Beweise werden in `Registry.apply` mit chiapos geprüft. 18 Registry-Tests mit echten ML-DSA-Signaturen und k18-Plots grün. Mehrprozesslauf ([tools/v32/pocc_multiprocess.py](tools/v32/pocc_multiprocess.py)): Prober, je Uplink ein Relay-Prozess mit Token-Bucket und je Mitglied ein Prover-Prozess (15 Prozesse) messen ein globales Fenster; die Bescheinigungen laufen mit chiapos-Beweisen durch die echte Registry. Ehrlich: 3 von 3 Mitgliedern je eine Einheit; Sybil mit vier Gruppen hinter einem 2·B0-Uplink und mit drei Mitgliedern in einer Gruppe: 0 Einheiten. Getrennte Fenster nacheinander ließen alle vier Sybil-Mitglieder bestehen. Die Registry kann die Gleichzeitigkeit nicht selbst prüfen (Annahme ehrlicher Prober). Angriffssimulationen ([tools/v32/sybil_attacks.py](tools/v32/sybil_attacks.py)): Aufteilen auf 4, 8 oder 40 Identitäten ergab in dieser Stichprobe ähnliche Sitzanteile (gemessen mit `order()`), Sitzanteil/Einheitenanteil 0,98–1,02 bei 1.000 bis 100.000 Haushalten, Blockade bei 28 Sitzen mit 15 % Kapazität 3,2 %, mit 25 % 31,3 % (56 Sitze 8,0 %, 112 Sitze 2,1 %); Ansturm durch Kohorten-Cap auf einen Sitz begrenzt, geduldiger Angreifer erreicht seinen Anteil; Eigenhandel 0 Einheiten; Wechselgruppen qualifizieren nicht (+1,7 % Spielraum); GPU ersetzt in der Frist etwa 7 k32-Plots je Epoche; ein globales Fenster misst bei 28 × 1 Gbit/s höchstens 5.600 Einheiten. Auswertung [SYBIL_RESISTANCE.md](docs/v32/aq7/SYBIL_RESISTANCE.md) mit englischer Fassung. S0 am 18.12.2026 vom Eigentümer bestätigt: eine Einheit = ein k32-Plot (≈ 97,5 GiB); Standardwert `pocc_s0_bytes` bleibt. Prover verwirft fremde Plots auch mit python -O (test_pocc_deadline.py). CLI --pocc-probers für Genesis und Devnet. 28 lokale Genesis-Dateien mit gleicher Prüfsumme und 15 Prüfern verifiziert. GET /v1/pocc?cred=ID liefert öffentliche Aufgaben je Zulassung, einschließlich Frist und Prüferzuweisung. Registry-Test und E2E 30/30 bestanden. omunta pocc keygen/plot/register/prove mit lokalem k18-Plot und Registry verifiziert. report/combine signieren lokal gemessene Bytezahlen und prüfen Sitz, Mehrheit, Signatur und Mitglieder vor der Einreichung. Registry-Test mit manipulierten Raten. Commit/Reveal mit privatem Journal, Wiederaufnahme und Fristprüfung auf Basis lokaler Node-Daten. Strikter omuntad nahm das Commitment in den Mempool auf. Registry-Test prüft die Öffnung. Im v32-Lauf scheiterte test_operator_envelopes an zwei chiapos-Lesezugriffen über das k18-Dateiende. Bei genau diesem 9998-Byte-Lesefehler überspringt der Laborprover die betroffene Herausforderung mit Warnung. Auf demselben Plot prüfte die Registry 15 von 15 gelieferten Beweisen bei geforderten vier. Fünf Operator-Tests bestanden. Andere Fehler und k32 bleiben unverändert.
- Beleg: [tests/v32/test_pocc_protocol.py](tests/v32/test_pocc_protocol.py) , [tests/v32/test_pocc_multiprocess.py](tests/v32/test_pocc_multiprocess.py) , [tests/v32/test_sybil_attacks.py](tests/v32/test_sybil_attacks.py), [research/v32/sybil/sybil.json](research/v32/sybil/sybil.json), [research/v32/sybil/multiprocess.json](research/v32/sybil/multiprocess.json), [docs/v32/aq7/SYBIL_RESISTANCE.md](docs/v32/aq7/SYBIL_RESISTANCE.md)
- Restarbeit: Folgeaufgaben POCC-002a bis POCC-002e; automatische Messung und Übermittlung im Node fehlen, lokale Werkzeuge verfügbar; Profil ist ein Labor-Profil, kein Sicherheitsnachweis für ein öffentliches Netz.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-19

### POCC-002a – Bandbreite von mehreren Prüfern je Gruppe
- Status: IN_PRUEFUNG
- Priorität: P1
- Bereich: Zulassung, Sybil
- Abhängigkeiten: POCC-002
- Abnahme: Mehrere per Beacon gewählte Prüfer-Sitze je Gruppe, Median- oder Mehrheitsregel in der Registry, Test mit einem bösartigen Prüfer.
- Stand: Umgesetzt im Profil v32-pocc: Genesis-Feld pocc_probers (3, ungerade, 1–15); prober_seats wählt k verschiedene Sitze per H(Domäne, Chain, Beacon, Gruppe, j); Eintrag {group, members, reports}, jeder Bericht von einem zugewiesenen Sitz, höchstens einmal; mindestens m = ⌊k/2⌋+1 Berichte; gezählt wird der m-größte Wert (majority_total). Bei gleichen ehrlichen Meldungen ändert ein Lügner oder Schweiger von drei nichts (Registry-Tests zu hoch/zu niedrig/fehlend, Mehrprozesslauf mit 3 Prüferprozessen, 17 Prozesse, ein Prüfer bläht Sybil-Gruppen ×20 auf oder meldet ehrliche mit 0: Einheiten unverändert). Bei ungleichen Meldungen kann ein Sitz die Zuteilung ändern (BASE-001i, C3). Zwei von drei Lügnern setzen sich durch; je Gruppe bei Sitzanteil q etwa 3q²−2q³ (25 %: 15,6 %). Konservative Untergrenze für ungleiche Ströme im Labor geprüft (tests/v32/test_pocc_accounting.py). Drei ehrliche gleichmäßige Ströme erfordern 7,275 Mbit/s. Kein Konsenswechsel. strict_window_plan berechnet die nötige Nutzlast bei schweigenden Empfängern. Bytegenaue Schwellentests für 1 bis 15 Sitze und jede zulässige Ausfallzahl bestanden. Vier Lastfälle des strikten Profils geprüft. Bei gleichmäßiger Übertragung und maximal zulässigem Schweigen steigt der Bedarf je Einheit von 7,5 auf 15 Mbit/s für drei Sitze und von 9,375 auf 75 Mbit/s für 15 Sitze. Abschnitt 11 dokumentiert Meldeausfälle und Nutzlast über 180 Epochen einschließlich Vorlauf. Unterhalb der Mehrheit genügt keine Senderate.
- Beleg: [tests/v32/test_pocc_protocol.py](tests/v32/test_pocc_protocol.py) (test_one_dishonest_prober_of_three_changes_nothing, test_two_dishonest_probers_of_three_win, test_majority_total_and_prober_assignment, test_pocc_probers_parameter_is_odd_and_bounded), [tests/v32/test_pocc_multiprocess.py](tests/v32/test_pocc_multiprocess.py), [research/v32/sybil/multiprocess.json](research/v32/sybil/multiprocess.json), [docs/v32/aq7/SYBIL_RESISTANCE.md](docs/v32/aq7/SYBIL_RESISTANCE.md) §4 und §5.2; Reproduktion: python -m pytest -q tests/v32/test_pocc_protocol.py tests/v32/test_pocc_multiprocess.py
- Restarbeit: BASE-001i bleibt offen. Verweigerungsrisiko, Kosten, gleichzeitige disjunkte Übertragung und verteilte WAN-Prüfer bewerten.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-19

### POCC-002b – Prüferkapazität des globalen Messfensters
- Status: ERLEDIGT
- Priorität: P1
- Bereich: Zulassung, Sybil
- Abhängigkeiten: POCC-002
- Abnahme: Verfahren, das mehr als Σ Prüfer-Download / B0 Einheiten misst, ohne Wechselgruppen zu ermöglichen, oder dokumentierte Netzobergrenze.
- Stand: Im ursprünglichen Modell misst ein globales Fenster bei 28 × 1 Gbit/s höchstens 5.600 Einheiten (≈ 2.700 Haushalte); mehrere Fenster vervielfachen einen Uplink (Mehrprozess-Kontrolllauf). Planungsgrenze je Prüfer und Gegenbeispiel zur Gleichverteilung dokumentiert (600 statt 5.600 bei einem Trio). Striktes Profil bei gleichmäßigen Strömen: 3.733 bzw. 2.986 Einheiten mit 3 bzw. 15 Prüfern.
- Beleg: [docs/v32/aq7/SYBIL_RESISTANCE.md](docs/v32/aq7/SYBIL_RESISTANCE.md)
- Restarbeit: Keine für die dokumentierte Obergrenze. Reale Lastverteilung und asymmetrische Ströme im WAN unter POCC-001 und POCC-002a prüfen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: [§15](docs/v32/aq7/SYBIL_RESISTANCE.md), [Fensterplanung](src/omunta/v32/pocc_accounting.py), `python -m pytest -q tests/v32/test_pocc_accounting.py` 9/9 einschließlich Bytegrenze, Konzentration und verkürzter Zuweisung.

### POCC-002c – Antwortfrist unterhalb der Runde und komprimierte Plots
- Status: IN_ARBEIT
- Priorität: P1
- Bereich: Zulassung, Sybil
- Abhängigkeiten: POCC-002
- Abnahme: Herausforderungen mit Frist im Sekundenbereich (z. B. an die Probe gekoppelt) und Messung komprimierter chiapos-Plots gegen die Frist.
- Stand: Frist heute 1 Runde (300–600 s); eine GPU (80–90 s je k32-Plot, chia.net) ersetzt etwa 7 Plots je Epoche; komprimierte Plots nicht gemessen. Lokale 20-s-Messung mit Registry-Verifikation, 20/20 unkomprimierte k18-Läufe bestanden ([Daten](research/v32/sybil/deadline-k18.json)). Jede lokale Messung weist die verbleibende Zeit nach Verifikation in Nanosekunden aus. Grenztests bei −1, 0 und +1 ns prüfen die Frist und die unabhängige Mindestbeweiszahl.
- Beleg: [docs/v32/aq7/SYBIL_RESISTANCE.md](docs/v32/aq7/SYBIL_RESISTANCE.md)
- Restarbeit: Komprimierte ticketgebundene k32-Plots auf geeigneter Hardware messen. Gemeinsame späte Herausforderung und Zeitbelege prüfen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-19

### POCC-002d – Beacon ohne Leiter-Einfluss
- Status: IN_PRUEFUNG
- Priorität: P2
- Bereich: Zulassung, Sybil
- Abhängigkeiten: POCC-002
- Abnahme: Commit-Reveal oder VDF-Beacon für PoCC-Herausforderungen und Verlosung mit Test gegen Grinding.
- Stand: Umgesetzt im Profil v32-pocc: Änderungen pocc_commit (Sitz legt sich in Epoche e−2 signiert fest) und pocc_reveal (erste Hälfte von e−1, selbstprüfend); R_e = H(Geheimnisse) ab pocc_beacon_min_reveals (1), sonst sichtbarer Fallback aus R_{e−1}; kein Blockinhalt in R. Verlosung und Prüferzuweisung nutzen R_e, Herausforderungen H(R_e, Elternkopf) für Unvorhersagbarkeit. Verlosung mit einem Schlüssel je Kandidat (exaktes Efraimidis–Spirakis in Ganzzahlen). Tickets zählen ab e+2, damit Gruppen vor dem Aufdecken feststehen. Zurückhaltende Sitze werden gezählt und pocc_probation_epochs gesperrt. Gemessen (sybil.json, beacon): Best-of-N-Seeds bei 15 % Einheiten 0,61→0,96/1,29/1,94/2,47 Sitze von 4 für N=2/4/16/64 (vorher großes N für den Vorschlagenden); Teilmengen-Grinding alt 0,66→1,60, neu 0,58=0,58.
- Beleg: [tests/v32/test_pocc_beacon.py](tests/v32/test_pocc_beacon.py), [tools/v32/sybil_attacks.py](tools/v32/sybil_attacks.py) Abschnitt beacon, [research/v32/sybil/sybil.json](research/v32/sybil/sybil.json), [docs/v32/aq7/SYBIL_RESISTANCE.md](docs/v32/aq7/SYBIL_RESISTANCE.md) §5.5, [docs/v32/PROTOCOL.md](docs/v32/PROTOCOL.md); Reproduktion: python -m pytest -q tests/v32/test_pocc_beacon.py; python tools/v32/sybil_attacks.py
- Restarbeit: Zurückhalten bleibt ein Vorteil (2^t Werte für t verbündete Sitze), siehe POCC-002e; Herausforderungen bleiben über den Elternkopf begrenzt wählbar; externe Prüfung.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18


### POCC-002e – Zurückhalte-Vorteil im Commit-Reveal-Beacon beseitigen
- Status: IN_PRUEFUNG
- Priorität: P2
- Bereich: Zulassung, Sybil
- Abhängigkeiten: POCC-002d
- Abnahme: Beacon, bei dem ein festgelegter Sitz durch Zurückhalten keinen zweiten Wert wählen kann (z. B. VDF oder Schwellensignatur aus einer geprüften Post-Quanten-Bibliothek), mit Test und Messung gegen sybil.json-Abschnitt beacon.
- Stand: Beide bestehenden Profile lassen die Wahl durch Zurückhalten weiter zu. Der getrennte Laboransatz POCC-002f liefert nach zertifizierter Fixierung nur einen möglichen Wert. Sieben späte Ausfälle ändern ihn nicht. Vier fehlende Quittungszeilen in verschiedenen Paaren können die Fixierung verhindern. Version 3 (POCC-002g) deckt sieben frühe Ausfälle bei vollständiger ehrlicher Zustellung und Aufnahme ab. Keine Konsensaktivierung.
- Beleg: [Sicherheitsargumente und Grenzen §§8,16,17](docs/v32/aq7/SYBIL_RESISTANCE.md), [Referenz](research/v32/sybil/sybil.json), [Paarvergleich](research/v32/sybil/beacon-recovery.json)
- Restarbeit: Unabhängige Prüfung, vertraulicher Transport, dauerhafte Speicherung und Signiersperren, abgesicherter Stichtag, Einigung bei geteilten Stimmen, Neustart mit Verwahrungsdaten, Rekonfiguration und genesisgebundene Integration.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### POCC-002f – Replizierte Beacon-Beiträge im isolierten Modell
- Status: ERLEDIGT
- Priorität: P2
- Bereich: Zulassung, Sybil
- Abhängigkeiten: POCC-002d
- Abnahme: Eindeutigkeit und Wiederherstellung nach festem Stichtag bei sieben Ausfällen im Modell prüfen, frühe Grenzen benennen und Vergleich mit sybil.json ausführen.
- Stand: Erster Versuch mit 136 Gruppen anfällig für eine frühe Auslassung. Version 2 mit 1.001 Gruppen, signierten Speicherquittungen, AQ7-Fixierung und öffentlicher Abdeckungsprüfung. Alle 1.184.040 Siebenermengen und Z3 geprüft.
- Beleg: [Modell](src/omunta/v32/beacon_lab.py), [Tests](tests/v32/test_beacon_lab.py), [Messung](tools/v32/pocc_recovery_check.py)
- Restarbeit: Keine im isolierten Modell. Sicherheitsprüfung und Protokoll bleiben POCC-002e.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: 15/15 Beacon-Tests einschließlich bestehender Profile. 500/500 identische Wertepaare, 0,576 Sitze mit und ohne sieben schweigende Verwahrer, Referenz 0,608 bzw. 0,956. Befehle in §16.

### POCC-002g – Frühzeitige Ausfälle im Beacon-Labor
- Status: ERLEDIGT
- Priorität: P2
- Bereich: Zulassung, Sybil
- Abhängigkeiten: POCC-002f
- Abnahme: Sieben frühe Ausfälle bei vollständiger Zustellung zwischen ehrlichen Sitzen tolerieren, Abdeckung für jede Siebenerkoalition prüfen, signierten Stichtag und Wiederherstellung mit Nachrichtengrößen messen.
- Stand: 13 gleichzeitige Paarungen in zwei Hälften. Jede Auswahl von 14 Sitzen enthält vier vollständige Paare einer Paarung. Zählargument und Bitmengentest über 40.116.600 Auswahlen. Ein gemeinsames AQ7-Zertifikat bindet alle 13 Listen. Im Versuch mit sieben frühen Ausfällen: 5.617.016 Bytes Quittungen, größte Liste 469.894 Bytes. Bei Vollbesetzung 10.000.731 Bytes Quittungen, maximal 769.287 je Liste. Ohne die Sitze 6 bis 13 reicht AQ7, die Abdeckungsprüfung verweigert jedoch die Freigabe. Lokaler Stichtagswähler prüft die Abdeckung vor der Signatur. Die SQLite-Sperre pro Kette, Epoche und Schlüssel übersteht das Wiederöffnen. 19 Beacon-Tests bestanden. Abdeckung, Eindeutigkeit, Kosten und Grenzen in §17 dokumentiert.
- Beleg: [Modell](src/omunta/v32/beacon_pairs.py), [Tests](tests/v32/test_beacon_pairs.py)
- Restarbeit: Keine im isolierten Modell. Netzbetrieb und Integration bleiben POCC-002e.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: [§17](docs/v32/aq7/SYBIL_RESISTANCE.md), `python -m pytest -qs tests/v32/test_beacon_pairs.py` prüft alle 40.116.600 Auswahlen, signierte Freigabe und Ablehnung sowie Nachrichtengrößen.

### Q7-004 – Forschungspapier Adaptive Regional Byzantine Quorums
- Status: OFFEN
- Priorität: P2
- Bereich: Dokumentation, Forschung
- Abhängigkeiten: Q7-001, Q7-002
- Abnahme: Englisches LaTeX-Papier mit PDF („Adaptive Regional Byzantine Quorums with Deterministic Intersection Guarantees and Resource-Based Participation“, Joshua Dean Pond, ORCID 0009-0006-3743-8622), nur geprüfte Quellen, Neuheit nur als Forschungsfrage.
- Stand: nicht begonnen; Inhalte liegen in docs/v32/aq7 vor. Auf Wunsch des Eigentümers zugunsten des Merges zurückgestellt.
- Beleg: ausstehend
- Restarbeit: Papier schreiben, Quellen prüfen, PDF bauen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### Q7-005 – Obergrenzen für Infrastrukturanbieter und Zonen
- Status: OFFEN
- Priorität: P1
- Bereich: Konsens, Risiko, Betrieb
- Abhängigkeiten: Q7-002
- Abnahme: Entscheidung, ob Anbieter- und Zonenobergrenzen im Protokoll (Registrierung, Sitzvergabe) durchgesetzt oder als Betriebsannahme festgeschrieben werden; bei Durchsetzung Test, dass kein Anbieter über der Grenze für gleichmäßigen Verlust (25 % bis 84 Sitze, 30 % ab 140) und keine Zone mit drei Regionen zugelassen wird.
- Stand: Befund aus Q7-002 ([CORRELATED_RISK.md](docs/v32/aq7/CORRELATED_RISK.md)): Ein Anbieter mit größerem Anteil ist ein einzelner Ausfallpunkt unabhängig von der Sitzzahl; eine Zone mit drei Regionen setzt q_zone als Untergrenze der Nichtverfügbarkeit; kompromittierte Infrastruktur über dem Überlappungsanteil macht das Sicherheitsrisiko gleich p_provider. Anbieter werden heute nicht erfasst.
- Beleg: [research/v32/risk/correlated.json](research/v32/risk/correlated.json)
- Restarbeit: Erfassung des Anbieters (Selbstauskunft reicht nicht), Grenze wählen, Durchsetzung oder Annahme dokumentieren.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### Q7-001b – Protokollmodell erweitern
- Status: OFFEN
- Priorität: P2
- Bereich: Konsens, formale Verifikation
- Abhängigkeiten: Q7-001a
- Abnahme: TLA+-Modell mit mehreren Höhen, zwei aufeinanderfolgenden Epochenwechseln, View-Wechsel mit wechselnden Leitern und Lebendigkeit für mindestens 56 Sitze, geprüft mit TLC oder Apalache; Abgleich mit omuntad statt nur mit der Laborengine.
- Stand: Q7-001a deckt eine Höhe, einen Epochenwechsel mit zwei konkurrierenden Nachfolgern, Partitionen und Regionsausfälle (Sicherheit) sowie Lebendigkeit mit korrektem Leiter bei 28 Sitzen ab ([FORMAL_VERIFICATION.md](docs/v32/aq7/FORMAL_VERIFICATION.md) §4).
- Beleg: ausstehend
- Restarbeit: Modell erweitern, Zustandsraum begrenzen (Zählabstraktion), Läufe dokumentieren.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### ROT-001 – Faire Zulassung und Ablösung der Gründer
- Status: IN_ARBEIT
- Priorität: P0
- Bereich: Rotation
- Abhängigkeiten: keine
- Abnahme: FIFO, Kohorten-Cap, Auslosung, Kapazitätsgewichtung und Kombinationen mit identischen Kriterien verglichen (Gini, Amtszeiten, längste Wartezeit, ersetzte Gründersitze, Folgegenerationen); Mandatsarten getrennt getestet; frischer Node verifiziert Stand unabhängig.
- Stand: v0.26 liefert FIFO + Kohorten-Cap mit Satz K1 ([docs/v26/DECENTRALIZATION.md](docs/v26/DECENTRALIZATION.md)); Der gepaarte Vergleich von acht Regeln, die 308-Sitze-Simulation und die getrennten Mandatstests sind abgeschlossen.
- Beleg: [Regelvergleich](docs/v32/aq7/ROTATION.md#gepaarter-vergleich-rot-001b) und [Mandatstests](tests/v26/test_rotation_registry.py)
- Restarbeit: ROT-001d (vorwärtssichere Signaturen) und ROT-001e (Genesis-Kohorte); Prüfung, dass ein frischer Node den Stand unabhängig verifiziert.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### ROT-001a – Diversitätshorizont nachrechnen (307 Wochen bei 308 Sitzen)
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Rotation
- Abhängigkeiten: keine
- Abnahme: Rechnung 2.016 Runden × 300 s × 307 Kohorten reproduziert, Alternativen (Cap > 1, kürzere Kohorten) mit Wirkung auf Wartezeit und Konzentration tabelliert.
- Stand: 307 Wochen bei 308 Sitzen (cap 1, 7-Tage-Kohorte) bestätigt, 63 Wochen bei 64; Alternativen mit Cap 1–8 und Kohorten 1–7 Tage samt K1-Schranke tabelliert. AQ7-Blockadegrenze für 7 × 44 beträgt 93 Sitze, die vollständige Gründerablösung nach 308 neuen Kohorten setzt eine reine Gründerkohorte voraus.
- Beleg: [docs/v32/ROTATION_HORIZONT.md](docs/v32/ROTATION_HORIZONT.md), [tools/v32/rot_horizon.py](tools/v32/rot_horizon.py), [research/v32/rot_horizon.json](research/v32/rot_horizon.json)
- Restarbeit: keine. Im Referenzlauf erreicht das Basis-Cap nach 307,34 Wochen den ersten global cap-konformen Sitzstand. Fünf Cap-Fenster-Paare und beobachtete Wartezeiten sind tabelliert.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: `python tools/v32/rot_compare.py` reproduziert die [Referenzdaten](research/v32/rotation_comparison.json). `python -m pytest -q tests/v32/test_rotation_comparison.py` prüft Horizont und Vergleichsmetriken.

### ROT-001b – Regelvergleich mit identischen Kriterien
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Rotation
- Abhängigkeiten: ROT-001a
- Abnahme: Simulator vergleicht alle Regeln mit gleicher Ankunftsfolge und Seeds; keine neue aktive Regel ohne Vergleich.
- Stand: Simulator bietet gewichtete Auslosung sowie gleichverteilte und gewichtete Auslosung mit festem globalem Kohorten-Cap. Das Vergleichswerkzeug speist acht Regeln pro Seed mit derselben Bewerbungsfolge. Es misst Wartezeit ab Bewerbung und weist offene Wartezeiten gesondert aus.
- Beleg: [Simulator](tests/v26/test_simulator.py), [Vergleich](tools/v32/rot_compare.py) und [Metriktests](tests/v32/test_rotation_comparison.py)
- Restarbeit: keine. Die acht Regeln sind je Seed nach Amtszeit-Gini, Mandaten, längster Wartezeit, Gründerablösung und Folgegenerationen verglichen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: `python tools/v32/rot_compare.py` reproduziert die [Referenzdaten](research/v32/rotation_comparison.json). `python -m pytest -q tests/v32/test_rotation_comparison.py` prüft Horizont und Vergleichsmetriken.

### ROT-001c – Mandatsarten und Sonderfälle getrennt testen
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Rotation
- Abhängigkeiten: keine
- Abnahme: Tests für Gründungsrechte, Übergangsmandate, reguläre Amtszeiten, Sperrfristen, leere Warteschlange, verspätete Bewerbung und fehlenden Nachfolger; keine dauerhafte Privilegierung.
- Stand: Registry-Tests bestätigen Gründerablösung und fehlendes Dauerprivileg, Überbrückung bei leerer oder durch das Cap blockierter Warteschlange, exakt vier Wahlintervalle im regulären Vier-Sitze-Fall, Sperrwahl und Aufnahme nach verpasstem Snapshot.
- Beleg: [Mandatstests im Registry-Labor](tests/v26/test_rotation_registry.py) und [Genesis-Kohorte ohne Gründerflag](tests/v26/test_profile.py)
- Restarbeit: keine.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: `python -m pytest -q tests/v26/test_rotation_registry.py tests/v26/test_profile.py` prüft die Mandatsarten und Sonderfälle des v26-Profils.

### ROT-001d – Langfristige Vertrauensanker und vorwärtssichere Signaturen
- Status: OFFEN
- Priorität: P1
- Bereich: Kryptografie-Integration (Forschung)
- Abhängigkeiten: keine
- Abnahme: Bewertung XMSS/LMS-basierter Konstruktionen für ausgeschiedene Guardian-Schlüssel über Bibliotheken (keine eigenen Primitive), Long-Range-Schutz für frisch startende Nodes beschrieben.
- Stand: offen seit v0.19 (ROADMAP G5, v26 KNOWN_LIMITATIONS Nr. 11).
- Beleg: ausstehend
- Restarbeit: Forschung.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### ROT-001e – Bewerber der Genesis-Kohorte bei Übergangsmandaten
- Status: IN_PRUEFUNG
- Priorität: P1
- Bereich: Rotation
- Abhängigkeiten: ROT-001b
- Abnahme: Regelvorschlag (eigene Kohorte für Bewerber vor Ablauf der Genesis-Kohorte oder Gründer nach dem Übergang nicht mitzählen) mit identischen Kriterien gegen F verglichen; Wartezeit früher Bewerber beschränkt oder Grenze dokumentiert; Entscheidung des Eigentümers; nur in einem neuen, an die Genesis gebundenen Profil.
- Stand: Befund mit Test belegt: Unter F mit Cap 1 bekommt ein in Runde 0 aufgenommener Bewerber kein Mandat, solange ein Gründer in einer anderen Region mangels Nachfolger im Übergangsmandat bleibt (399 Wahlen ohne Mandat im Test). Regelvorschlag „eigene Genesis-Kohorte“ umgesetzt: im Simulator als `genesis_cohort` und im neuen Genesis-Profil `v32-pocc` als `pocc_genesis_cohort = 1` (POCC-002). Vergleich mit identischen Ankünften und Kriterien wie ROT-001b ([Werkzeug](tools/v32/rot_genesis_cohort.py), [Daten](research/v32/rot_genesis_cohort.json)): früher Bewerber wartet 0 statt unbeschränkt viele Wahlen (F und gewichtete Verlosung); 308 Sitze, 320 Wochen: längste offene Wartezeit 503 statt 32.255 Wahlen, bedient 2.847 statt 2.840, Gini 0,726 statt 0,730, Gründer-Horizont unverändert (erste Konfiguration ohne Gründer Wahl 31.062 statt 30.981). 7 × 4, 52 Wochen, zwei Seeds: längste abgeschlossene Wartezeit unter F 2.731/2.751 statt 2.903/2.886, Kohorten-Cap außerhalb der Gründerkohorte nie überschritten. Andere Profile unverändert.
- Beleg: [Test](tests/v32/test_rot_genesis_cohort.py), [Horizontmessung](docs/v32/ROTATION_HORIZONT.md), [Vergleich](research/v32/rot_genesis_cohort.json)
- Restarbeit: Entscheidung des Eigentümers, ob die Regel in einem künftigen Netzprofil gilt.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### HEAL-001 – Gemeinsame Wiederherstellung
- Status: IN_ARBEIT
- Priorität: P0
- Bereich: Heal, Snapshots
- Abhängigkeiten: keine
- Abnahme: Vorhandene Tests und R-Punkte einzeln bewertet; Manifestbindung, Konfigurationen, Quorum, Zeitstand, Wiederanlauf, fehlende Fragmente, alte Sicherung, Mehrfachinstanz, Rücksetzschutz und Rückkehr getestet; Snapshots > 64 MiB begrenzt und verifizierbar übertragbar mit atomarer Übernahme; 21-Paar-Matrix auf dem Endstand.
- Stand: Bestandsaufnahme abgeschlossen: 12 Prüfpunkte mit Tests grün, Lücken: alte Sicherung lokal nicht erkennbar, Zweitinstanz nicht ausschließbar, > 64 MiB nicht unterstützt, 21-Paar-Matrix nicht wiederholt.
- Beleg: [docs/v32/HEAL_UND_TRESOR_BESTAND.md](docs/v32/HEAL_UND_TRESOR_BESTAND.md)
- Restarbeit: Unterpunkte a–c.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### HEAL-001a – Bestandsaufnahme der Heal-Tests und offenen Punkte
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Heal
- Abhängigkeiten: BASE-001a
- Abnahme: Tabelle: Prüfpunkt → Test → Ergebnis auf dem aktuellen Stand → verbleibende Lücke.
- Stand: Tabelle Prüfpunkt → Test → Ergebnis → Lücke für alle im Auftrag genannten Punkte.
- Beleg: [docs/v32/HEAL_UND_TRESOR_BESTAND.md](docs/v32/HEAL_UND_TRESOR_BESTAND.md), [research/v32/BASELINE.md](research/v32/BASELINE.md)
- Restarbeit: keine (Lücken in HEAL-001b, HEAL-001c, ECON-001b)
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17
- Abnahmenachweis: Zuordnung zu 49 Heal-Tests; alle grün im Baseline-Lauf vom 2026-12-17.

### HEAL-001b – Snapshots über 64 MiB
- Status: IN_ARBEIT
- Priorität: P0
- Bereich: Snapshots
- Abhängigkeiten: HEAL-001a
- Abnahme: Begrenzte, verifizierbare Stückelung mit atomarer Übernahme; Tests zu Abbruch, Wiederaufnahme, falschen Stücken und Rückwärtskompatibilität.
- Stand: Der Node erzeugt die bisherige Snapshot-Datei und die sieben Fragmente byte-identisch mit dateibasiertem Codec. Er versendet einzelne Chunks und verwendet geprüfte Stücke bei einem Neuversuch wieder. Acht Guardians übernahmen im 29-Prozess-Lauf auf 17d7e4f einen rekonstruierten Ledger und erreichten denselben Zustand. Die Prüfsumme von `tests/heal/test_operational.py` in `HEAL-SHA256SUMS` war nach c66b3a3 veraltet und ist korrigiert; `test_heal_manifest_matches_release` und `sha256sum -c HEAL-SHA256SUMS` sind wieder grün. Weil 33cbeb5 `src/omunta/ledger.py` erneut ohne Prüfsumme änderte, aktualisiert `tools/heal/heal_sums.py write` jetzt alle gelisteten Prüfsummen; der Schritt steht in der Commit-Reihenfolge unter „Nächste fünf“.
- Beleg: [docs/v32/SKALIERUNG.md](docs/v32/SKALIERUNG.md), [Dateicodec-Tests](tests/heal/test_stream.py), [Abruf und Import](tests/heal/test_operational.py)
- Restarbeit: Versionierter Stück-Merkle-Index und eigener Layout-Digest geprüft. Die Layout-Erzeugung vergleicht Stücke und Codec-Digest auf demselben Datenstrom. Recovery verwendet einen wiederverwendbaren SQLite-Kandidaten und räumt abgebrochene Importe auf. Der Abrufpfad belegt vor Prüfung des Limits keinen neuen Fragmentplatz. Nach 15 Minuten ohne Aktivität räumt die Integritätsprüfung unvollständige Fragmentdateien und ihre Plätze auf. Beim Neustart werden die verwaisten Uploads entfernt, während Recovery-Downloads für den Neuversuch erhalten bleiben. Die Integritätsprüfung lokal gehaltener Fragmente liest Dateien mit begrenztem Puffer. Reparaturen aus derselben Region laden auch nach einem Quellenwechsel in dieselbe vorläufige Datei. Die Fünf-Fragmente-Reparatur rekonstruiert das Zielfragment dateibasiert und streifenweise. 42 gezielte Tests und 30 v19-Abnahmeschritte sind bestanden. Auch die schnelle MSR-Reparatur lädt Hilfsstücke dateibasiert und baut das Ziel streifenweise. Halter synchronisieren Fragment und Zielverzeichnisse vor der Speicherquittung. Annahme der neuen Layouts und Teilnachweise in der Node-Übertragung, begrenzte JSON-Dekodierung und Prozessabnahme stehen aus.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### HEAL-001c – 21-Paar-Prozessmatrix auf dem Endstand wiederholen
- Status: IN_ARBEIT
- Priorität: P1
- Bereich: Heal
- Abhängigkeiten: HEAL-001b
- Abnahme: `python tools/heal/process_probe.py --all-pairs --cases 1,2,3,4,5,6,7 --first-only 3,4,6` auf dem finalen Code, alle Paare PASS oder Fehler als Einträge.
- Stand: Lauf A lief vor `82ce450`, nur drei Paare danach wiederholt. Die Probe wertet eine unbeobachtete Unterbrechung und einen fortschreitenden Minderheitslauf jetzt als Fehler.
- Beleg: [Prozessprobe](tools/heal/process_probe.py), [Rohdaten für Paar 0–1](research/v32/heal_recovery_quorum_1ebadf8.jsonl), [Diagnose](research/v32/heal_recovery_supply_b48e95a.jsonl), [Nachlauf](research/v32/heal_recovery_supply_630917e.jsonl), [Störprobe mit beiden Importpfaden](research/v32/heal_recovery_supply_6b0a41d.jsonl), [Fragmentreparatur](research/v32/heal_fragment_repair_1190b32.jsonl), [Datei-MSR](research/v32/heal_fragment_msr_036c7e6.jsonl), [Fünf-Fragmente-Pfad](research/v32/heal_fragment_five_977c45f.jsonl)
- Restarbeit: vollständige Matrix auf dem Endstand. Die Probe erfasst für neue Abweichungen Knoten, Summanden und Differenz in Atomen. Alle acht restaurierten Ledger meldeten vorübergehend 30.000 Atome über dem ausgegebenen Bestand. Der Registry-Abruf übernimmt eingebettete Coin-Zertifikate für absorbierte Gebühren. Fehlt der Eltern-Datensatz, bleibt der verifizierte Beleg im begrenzten Abhängigkeitspuffer. In der Prozessprobe auf 630917e meldete ein Guardian kurzzeitig eine verbleibende Differenz von 60.000 Atomen. Auch der fragmentierte Registry-Abruf verarbeitet nun dieselben Zertifikate. In einem Nachlauf auf 6b0a41d waren beide Stichproben nach Wiederaufnahme auf allen 29 Knoten ausgeglichen. Fall 7 auf 1190b32 reparierte alle fünf beschädigten Halter. Zwei nutzten die dateibasierte Regionskopie, drei die MSR-Halbstücke. Die Probe erzwingt im optionalen Fünf-Fragmente-Fall einen zusätzlichen Helferausfall und verlangt, dass alle beschädigten Halter reparieren. Die Probe mit Dateicodec bestätigte Regional- und MSR-Reparaturen in 8,29 s sowie den Fünf-Fragmente-Pfad in 16,66 s bei Ausfall einer Helferregion. Beide Läufe reparierten alle fünf Halter und endeten mit übereinstimmenden Ledgern. Auf weitere Regionspaare ausweiten.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### HEAL-001d – Snapshot-Wachstum durch ein Zertifikat je ausgegebenem Coin
- Status: IN_ARBEIT
- Priorität: P0
- Bereich: Snapshots, Skalierung
- Abhängigkeiten: SCALE-001e
- Abnahme: Snapshotgröße wächst nicht mehr um ein vollständiges Commit-Zertifikat je Coin-Entscheidung (z. B. Zertifikate über Stapel von Entscheidungen oder Verweis auf zertifizierte Registry-Schritte); weiterhin jede Entscheidung beim Import prüfbar; Größenmessung vorher/nachher.
- Stand: Bisher höchstens 532 bzw. 49 Entscheidungen in 64 MiB. Im AQ7-Labor benötigen acht gemeinsam signierte Entscheidungen bei 308 Sitzen 2.043.679 statt 16.341.816 Byte. Der signierte Laborcheckpoint wird atomar in SQLite installiert und beim Neustart erneut geprüft. Aus dem geprüften Zahlungspräfix und späteren Blöcken entsteht derselbe Folge-Checkpoint wie beim Replay der gesamten Historie.
- Beleg: [Messung und Grenzen](docs/v32/HEAL_BATCH.md), [Manifesttest](tests/v32/test_decision_batch.py), [Ausgangswerte](research/v32/scale_limits.json), [Replay-Messung](research/v32/heal_replay_memory.json), [Snapshot-Import-RAM](research/v32/heal_snapshot_import_memory.json)
- Restarbeit: SQLite-Replay sortiert nur Zeilen-IDs, dekodiert Datensätze einzeln und puffert nur noch nicht anwendbare Entscheidungen. Heal gibt den ersten Ledger und Snapshot vor dem Replay frei. Netzwerkweiterleitung vollständiger AQ7-Checkpoint-Belege und Import in `omuntad` anbinden. Snapshotgröße einschließlich aller Belege messen. Der lokale Replay-Vergleich mit 1.024 echt signierten Zahlungen ist in den Einzelmessungen dokumentiert.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### HEAL-001e – Heal-Manifeste für andere Geometrien als 7 × 4
- Status: OFFEN
- Priorität: P0
- Bereich: Heal
- Abhängigkeiten: Q7-003
- Abnahme: `require_geometry` und `GEOMETRY` sind an die zertifizierte Geometrie gebunden statt fest 7 × 4 (19/5/3); Tests für mindestens zwei weitere zulässige Geometrien.
- Stand: Heal lehnt jede Geometrie außer 7 × 4 ab (`heal/manifest.py`).
- Beleg: [docs/v32/SKALIERUNG.md](docs/v32/SKALIERUNG.md)
- Restarbeit: nach Q7-003 (paralleler Thread) umsetzen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### ECON-001 – Vergütung, Geldmenge und wirtschaftliche Tragfähigkeit
- Status: IN_PRUEFUNG
- Priorität: P0
- Bereich: Geldmodell
- Abhängigkeiten: keine
- Abnahme: Standardwerte am Code geprüft; atomgenaue Geldmengenerhaltung über Wechsel, Halvings, Neustarts und Wiederherstellung; Szenarien 100 … 1.000.000 Teilnehmer über 30 Jahre mit getrennten Kostenarten; ESI_GUARANTEED konservativ.
- Stand: Unterpunkte a–c erledigt. Neu: alle 31 Halbierungsgrenzen und das Emissionsende exakt geprüft. Nach 30 Jahren sind 99,42 % der Obergrenze geplant. Die 46-%-Reserve mit kumulativer Rundung bleibt über alle Ären bis zu 1-Atom-Belohnungen atomgenau. Das zertifizierte Register hält Emission, Geldmengenidentität und `burned = 0` über die zweite Halbierung und das Emissionsende, und ein Replay stellt denselben Zustand her. `ESI_GUARANTEED` wird nur mit verifizierten Annahmen grün.
- Beleg: [Halving- und Reservetests](tests/v32/test_econ_halving_reserve.py), [Erhaltungstest](tests/v32/test_econ_conservation.py), [Standardwerte und Kostenmodell](tests/v32/test_econ_defaults.py), [ESI-Statusregeln](tests/v25/test_esi.py), [Bericht](docs/v32/aq7/ECONOMIC_SECURITY.md)
- Restarbeit: Fachreview der Gesamtabnahme. Gemessene Tarife und ein realisierter durchsetzbarer Reserveverlust bleiben offene Feldeingaben. Der gemeinsame Auszahlungspfad liegt bei PAY.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### ECON-001a – Standardwerte am Code prüfen
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Geldmodell
- Abhängigkeiten: keine
- Abnahme: 20 OMT, 300 s, Halving 420.420, 60/40, 54/46, 51.840 Runden Bindung per Test gegen die Profile belegt.
- Stand: 20 OMT, 300 s, Halving 420.420 (Grenze exakt), Obergrenze 1.681.679.994.534.540 Atome, 46 % Reserve (54/46), 51.840 Runden = 180 Tage, 60/40 in v24-Profilen, Pool 1.024/256/8, Qualifikation 100/95 %/51.840, 4 Aufgaben je Runde.
- Beleg: [tests/v32/test_econ_defaults.py](tests/v32/test_econ_defaults.py)
- Restarbeit: keine
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17
- Abnahmenachweis: 5 Tests grün (2026-12-17) gegen `core/params.py` und das Profil `v24-open`.

### ECON-001b – Atomgenaue Geldmengenerhaltung über Zustandswechsel
- Status: ERLEDIGT
- Priorität: P0
- Bereich: Geldmodell
- Abhängigkeiten: ECON-001a
- Abnahme: Test summiert verfügbare, gesperrte, abrufbare, ausgezahlte, nicht emittierte und recycelte Beträge über Wechsel, Halving, Neustart und Wiederherstellung; kein Burn, kein zusätzlicher Mint.
- Stand: Zertifizierter Test über Halving, verpassten Dienst, Auszahlung, Guardian-Austausch, Konfiskation und Recycling. Registry-Identität und Ledger-Summe stimmen bei jedem Schritt auf den Atom genau. Neustart aus Replay und aus attestiertem Checkpoint reproduziert Zustand, UTXOs und Geldmenge.
- Beleg: [tests/v32/test_econ_conservation.py](tests/v32/test_econ_conservation.py)
- Restarbeit: keine
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: `python -m pytest -q tests/v32/test_econ_conservation.py` prüft den vollständigen zertifizierten Verlauf und beide SQLite-Neustarts.

### ECON-001c – Szenarien und Kostenmodell über 30 Jahre
- Status: ERLEDIGT
- Priorität: P1
- Bereich: Geldmodell
- Abhängigkeiten: ECON-001a
- Abnahme: Tabellen für 100 … 1.000.000 Teilnehmer; Kostenarten getrennt; kein erfundener OMT-Kurs; nominelle Reserve vs. durchsetzbarer Verlust.
- Stand: Fachreview trennt atomgenaue Planemission von der modellierten 60/40-Zuteilung und nominellen Reserve. 81 Betriebskostenszenarien mit drei getrennten Kostenarten, fester Last und undiskontierten Tarifen. PoCC-Plotgrenze und unbekannter durchsetzbarer Verlust sind ausgewiesen.
- Beleg: [Modell und Tabellen](docs/v32/aq7/ECONOMIC_SECURITY.md), [Rohdaten](research/v32/economics/economics.json), [Test](tests/v32/test_econ_defaults.py)
- Restarbeit: keine für diese Modellprüfung. Gemessene Tarife, PoCC-Plotkompatibilität und ein realisierter Reserveverlust bleiben offene Eingaben für Feld- und Protokollaufgaben.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: `python -m pytest -q tests/v32/test_econ_defaults.py` und `python tools/v32/economics.py` prüfen und reproduzieren Planemission, Kostenkategorien, vollständige Szenarien und die getrennten Reservenaussagen.

### SYBIL-001 – Wirtschaftlich belastbare Sybil-Resistenz
- Status: ERLEDIGT
- Priorität: P1
- Bereich: Zulassung (Forschung)
- Abhängigkeiten: POCC-001
- Abnahme: Kosten pro Identität ohne Kapital belegt oder Grenze dokumentiert; Schlüssel, Regionen, IPs oder Tickets nie als unabhängige Menschen gezählt.
- Stand: Das optionale Genesis-Profil `v32-pocc-strict` begrenzt die Gutschrift bei ehrlicher Prüfermehrheit und disjunkten gleichzeitigen Strömen (9,9-Mbit/s-Gegenbeispiel: null statt drei Einheiten). Die letzte abgeschlossene Epoche begrenzt das Gewicht an Stichtag und Wahl. Im strikten Standard mindestens 2,2125 GB beobachtete Nutzdaten je qualifizierter Einheit unter diesen Annahmen, 4,05 GB im gleichmäßigen Modelllauf. Keine positiven Geldgrenzkosten garantiert. Schlüssel, Regionen, IPs und Tickets belegen keine unabhängigen Menschen. Keine allgemeine Sitzproportionalität: Bei zwei freien Sitzen können zwei Kohorten die Aufteilung begünstigen (7.002 statt 6.000 Sitze bei Gewicht 2 gegen 2). Auch bei einem Wechsel pro Wahl hielten sie im Modell 430 von 2.000 Mal gleichzeitig zwei Sitze. §10 belegt den grundlegenden Zielkonflikt. Registry-Test mit 15 zugewiesenen Prüfern: sieben Übertreibungen begrenzt, sieben Auslassungen reduzieren 4,8 auf 0,6 Mbit/s, acht Lügner können eine Einheit vortäuschen. Konfigurationsgebundene Prüfung in src/omunta/audit/sybil.py trennt statische Verfügbarkeit, Quorenschnittmenge und Prüfermehrheit (§13). Vier Tests bestanden. Docker-TCP-Messung (§14) zweimal durchgeführt. Beide Registry-Profile mit k18 geprüft. 3,3 Mbit/s ungleich verteilt ergibt strikt null, ursprünglich eine Einheit. Separater Docker-Test tools/v19/docker_partition.py (accelerated-test): 3→10 mit einem getrennten Guardian, 14 s Stillstand mit zwei, gemeinsamer Stand 23 nach Wiederverbindung. Gleicher Registry-Digest, zwei externe Kontrollannahmen. Ein Betreiber kontrolliert je nach Annahme einen oder alle 28 Sitze. Alle drei statischen Grenzen wechseln im Test. Die strikte Qualifikationsfunktion bestätigt 177 von 180 Epochen für eine, zwei und vier Einheiten. Je Einheit mindestens 2.212.500.000 Nutzbytes im Modell. Fehlende letzte Epoche ergibt trotz gleicher Gesamtmenge null Gewicht. §18 belegt die wirtschaftliche Grenze durch zwei Tarife bei identischen Nachweisen. Gleitende Zeitfenster dürfen nicht addiert werden.
- Beleg: [Wirtschaftliche Grenze §18](docs/v32/aq7/SYBIL_RESISTANCE.md), [Kontrollszenarien](tests/v32/test_sybil_audit.py), [Analyse §§9–11](docs/v32/aq7/SYBIL_RESISTANCE.md), [Simulation](research/v32/sybil/sybil.json), [Rotation und Vollbesetzung](tests/v32/test_sybil_attacks.py), [Registry und Replay](tests/v32/test_pocc_protocol.py), [Bandbreitenbudget](tests/v32/test_pocc_accounting.py)
- Restarbeit: Keine zur dokumentierten wirtschaftlichen Grenze. Sitzentscheidung, WAN-Kosten, unabhängige Prüfung und öffentliche Freigabe bleiben unter SYBIL-002 offen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-19
- Abnahmenachweis: [§18](docs/v32/aq7/SYBIL_RESISTANCE.md) belegt die Grenze über identische Nachweise mit unterschiedlichen Grenzausgaben. 75 Tests bestanden mit `python -m pytest -q -rs tests/v32/test_sybil_attacks.py tests/v32/test_sybil_audit.py tests/v32/test_unit_rotation.py tests/v32/test_pocc_accounting.py tests/v32/test_pocc_protocol.py`. Keine Identitäts- oder Netzsicherheitsgarantie.

### SYBIL-001a – Aufteilungsneutrale Rotation im Labor
- Status: ERLEDIGT
- Priorität: P1
- Bereich: Zulassung (Forschung)
- Abhängigkeiten: SYBIL-001
- Abnahme: Gleiche Sitzbelegung je Betreiber bei beliebiger Aufteilung fester Einheiten, je Region ein Wechsel und eine Wahl Pause. Risiken für AQ7 und Prüfermehrheiten beziffern.
- Stand: Feste Permutation eindeutiger Einheiten, Schlüsselzuordnung erst nach der Platzvergabe. 256 Zuordnungen von vier Einheiten über sechs Wahlen geprüft. Mehrere Sitze je Betreiber möglich. Kein Konsensprofil. 78.125 regionale Ausfallvektoren mit AQ7 ausgewertet. Exakte Einzelwahlrisiken und Vereinigungsgrenze für einen festen Zyklus. Zyklusprüfung ermittelt die stärkste Koalition je Wahl aus vorausgesetzten Kontrollgruppen und meldet das erste Maximum. Grenze sieben von 28. Prüfbefehl tools/v32/audit_unit_rotation.py mit Exitcodes für Grenze, Überschreitung und Eingabefehler (§12).
- Beleg: [Modell](src/omunta/v32/unit_rotation.py), [Tests](tests/v32/test_unit_rotation.py)
- Restarbeit: Keine im festen Labormodell. Protokoll und unabhängige Prüfung bleiben bei SYBIL-002.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18
- Abnahmenachweis: [§12](docs/v32/aq7/SYBIL_RESISTANCE.md), `python -m pytest -q tests/v32/test_unit_rotation.py` 12/12 einschließlich Grenzwerten 41, 31, 23 und 18 von 700 für vier Beispielbudgets.

### SYBIL-002 – Sybil-Annahmen vor öffentlichem Netzbetrieb prüfen
- Status: IN_ARBEIT
- Priorität: P1
- Bereich: Zulassung und öffentliche Freigabe
- Abhängigkeiten: SYBIL-001, POCC-001, POCC-002
- Abnahme: Dokumentierte Entscheidung über Vollbesetzung, Mehrfachmandate und Grenzen bei unbekannter gemeinsamer Kontrolle. Unabhängige Prüfung der Annahmen und WAN-Messungen zu ungleichen Strömen, Ausfällen, Prüfermehrheiten und tatsächlichen Kosten. Grenzen in der UI sichtbar (Ö4).
- Stand: Gegenbeispiele und bedingte Laborgrenzen liegen vor. Kein Nachweis unabhängiger Betreiber, keine Freigabe für öffentliche Netze. Isolierter Planer für 7 × 4 feste Sitzpositionen mit höchstens einem Sitz je belegter Kontrollgruppe. Sechs volle Zyklen für 42 bis 97 Gruppen einschließlich Übergang zum Zyklusanfang geprüft. Jeder geplante Sitz ist an Kontrollgruppe, Einheit und Schlüssel gebunden. Falsche Vorbelegung, doppelte Nominierung und fehlende erneute Qualifikation stoppen den Übergang. Der Plan bindet auch die Warteliste und die absolute Wahlzahl an den Vorgänger. Umordnung unbesetzter Plätze und Sprünge über ganze Perioden werden abgelehnt. CLI prüft das gemeinsame Fehlerbudget vor der Ausgabe. Mit 15 Prüfern höchstens sieben Fehler, mit drei höchstens einer. Ungültige Eingaben liefern keinen Plan. Whitepaper, README und beide Statusseiten benennen die zusätzliche Vertrauensannahme und die Beschränkung auf isolierte Planung. PDF und Webfassung neu gebaut. Entscheidung im isolierten Modell (§19): ein gleichzeitiges Mandat je extern belegter Kontrollgruppe. Bei fehlender Zulassung keine Neubesetzung. 89 Tests bestanden. Das Beispiel mit 43 Gruppen ergibt 172 Wahlen je Zyklus. Neue Genesis v32-pocc-units wählt global je qualifizierter Plot-Einheit mit eigenem Sitzschlüssel, ohne Betreiberlabels, Regionsvorteil bei der Ziehung oder Kohortendeckel. Zwei Registry-Instanzen erreichen nach Freeze, Seal und READY denselben Zustand. Der ältere Kontrollgruppenplaner bleibt ein getrennter Vergleich. CLI weist Kohortenparameter, abweichende Prüferzahl und mehrere Plots im Einheitenprofil zurück. Genesis mit 28 Sitzen erstellt und verifiziert, 75 Regressionstests und drei CLI-Tests bestanden. Negativtests im neuen Profil prüfen geänderte Ticketbindung, abgelaufene Leistung, Sperrfrist und mehrere Plots. Weder Reihenfolge des Snapshots noch Anmelderegion verändert die Ziehung. Umkämpfte Wahl mit acht qualifizierten Einheiten aus derselben Anmelderegion. Sieben Gewinner übernehmen je eine andere Sitzregion, Platz acht bleibt Mitglied, alle 28 Sitze bleiben stimmberechtigt. Protokoll beschreibt Stichtagsbindung, globale Rangfolge, Sitzpriorität, Übergabe und Ausfallgrenzen der Einheitenwahl in beiden Sprachen. README enthält den geprüften Genesis-Aufruf. Website und neu gebautes Whitepaper unterscheiden das Konsensprofil ohne Eigentümerdaten vom externen Offline-Vergleich. §20 trennt feste Gewinner-IDs von unbekannten Betreiberanteilen. Unter gleichverteilter Rangfolge beträgt der Erwartungswert für A von N zugelassenen Einheiten bei k Neuvergaben kA/N. Keine Aussage über unabhängige Betreiber. Die Konsensansicht kennzeichnet gemeinsame Kontrolle für alle PoCC-Profile als unbekannt und warnt vor Mehrfachmandaten. Chromium prüft den deutschen und englischen Hinweis mit der Konsensansicht des Einheitenprofils.
- Beleg: [Konsenstest](tests/v32/test_unit_consensus.py), [Planer](tools/v32/plan_control_rotation.py), [Zyklustests](tests/v32/test_control_rotation.py), [Grenzen §§9–14 und 18](docs/v32/aq7/SYBIL_RESISTANCE.md), [Ö4](docs/v32/FREIGABE.md) [Explorer](src/omunta/explorer/static/app.js) [Browsertest](tests/v32/test_explorer_operator.py)
- Restarbeit: Ausfallannahmen und Wechsel unter Last prüfen, unabhängige Prüfung und WAN-Messungen zu Strömen, Prüfermehrheiten, Ausfällen und Kosten einholen.
- Verantwortlich: Projektleitung und unabhängige Prüfung
- Aktualisiert: 2026-12-22

### VAULT-001 – Vom lokalen Modell zum privaten Mehrprozess-Testnetz
- Status: IN_ARBEIT
- Priorität: P1
- Bereich: Tresor
- Abhängigkeiten: keine
- Abnahme: Vorhandene Funktionen mit Tests bestätigt; Node-Dienst mit Upload, verschlüsselter Speicherung in getrennten Prozessen, Auflistung, Abruf, Integritätsprüfung, Fehleranzeige und Wiederaufnahme; Wallet-Integration; Fragmentvarianten verglichen; Vergütung ohne Burn mit Testledger.
- Stand: Vorhandene Funktionen mit Tests bestätigt. Mehrprozess-Labordienst mit Wallet-seitigem Speichern und Abrufen (VAULT-001b) und Variantenvergleich (VAULT-001c) liegen vor. Einbindung in `omuntad` (VAULT-001f) und Vergütung mit Testledger (VAULT-001d) fehlen.
- Beleg: [docs/v32/HEAL_UND_TRESOR_BESTAND.md](docs/v32/HEAL_UND_TRESOR_BESTAND.md)
- Restarbeit: Unterpunkte b–d und f.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### VAULT-001a – Vorhandene Tresorfunktionen verifizieren
- Status: ERLEDIGT
- Priorität: P1
- Bereich: Tresor
- Abhängigkeiten: BASE-001a
- Abnahme: Schlüsselverwaltung, Papiercode, Shamir, verschlüsselte Fragmente, Reparatur und burnfreie Abrechnung je mit grünem Test belegt.
- Stand: Schlüsselverwaltung, Papiercode, Shamir, verschlüsselte Fragmente, Reparatur, burnfreie Abrechnung, Wallet-Seite und CLI je einem grünen Test zugeordnet; Heal-Checkpoint-Speicher und Dokumententresor sind getrennte Module.
- Beleg: [docs/v32/HEAL_UND_TRESOR_BESTAND.md](docs/v32/HEAL_UND_TRESOR_BESTAND.md), [tests/v31/test_vault.py](tests/v31/test_vault.py), [tests/v31/test_wallet_vault.py](tests/v31/test_wallet_vault.py)
- Restarbeit: keine
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17
- Abnahmenachweis: Nachlauf 2026-12-17 mit OpenSSL 3.5.4 und numpy: tests/v31/test_vault.py 16/16 und test_wallet_vault.py 2/2 grün.

### VAULT-001b – Tresordienst im Node (Mehrprozess)
- Status: IN_PRUEFUNG
- Priorität: P1
- Bereich: Tresor
- Abhängigkeiten: VAULT-001a
- Abnahme: Upload, Speicherung auf getrennten Prozessen, Liste, Abruf, Integrität, Wiederaufnahme; kein Klartext oder Schlüssel in Logs.
- Stand: Labordienst mit sieben Halterprozessen auf Loopback. Halter speichern atomar und prüfen jedes Fragment gegen die Merkle-Wurzel. Der Client führt Katalog, Upload-Journal und Chiffretext-Staging. Upload, Liste, Abruf aus k Fragmenten, Fehleranzeige, Erkennung beschädigter Fragmente, Speicherproben und Wiederaufnahme nach Neustart sind getestet. Klartext, Dateiname, Schlüssel und Papiercode erscheinen weder in Halterdateien noch in Logs. Der Dienst läuft neben `omuntad`, nicht darin.
- Beleg: [Bericht](docs/v32/TRESOR_DIENST.md), [Dienst](src/omunta/v32/vault_service.py), [Mehrprozesstests](tests/v32/test_vault_service.py)
- Restarbeit: Einbindung in `omuntad` mit Ledger-Anker und Beacon (VAULT-001f, nach Abstimmung); Review.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### VAULT-001c – Fragmentvarianten 5/7, 8/14, 20/50, 34/85
- Status: IN_PRUEFUNG
- Priorität: P1
- Bereich: Tresor
- Abhängigkeiten: keine
- Abnahme: Speicherfaktor, Nichterreichbarkeit, Datenverlust, Reparaturdauer und -bandbreite, Regionszuordnung bei mehr Fragmenten als Regionen mit gemeinsamem Ausfallrisiko.
- Stand: Modell und lokaler Codec-Lauf für alle vier Varianten. Speicherfaktor 1,4/1,75/2,5/2,5. Bei sieben Regionen überstehen 20/50 und 34/85 nur vier ganze Regionen. Ab 20/50 dominieren Regions- und Betreiberausfälle (≈ 10⁻⁸ statt < 10⁻³⁹ unabhängig). Jede Reparatur lädt unabhängig von der Variante die ganze Datei. Der Codec rekonstruiert nach genau n−k Verlusten byte-identisch.
- Beleg: [Bericht](docs/v32/TRESOR_VARIANTEN.md), [Modell](src/omunta/research/vault_variants.py), [Werkzeug](tools/v32/vault_variants.py), [Daten](research/v32/vault_variants.json), [Tests](tests/v32/test_vault_variants.py)
- Restarbeit: Fachreview der Annahmen (Abgangsrate, Regions- und Betreiberanteil); Prüfkosten je Fragment und Epoche bewerten; Wahl der Standardvariante durch den Eigentümer.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### VAULT-001d – Tresorvergütung mit privatem Testledger
- Status: OFFEN
- Priorität: P1
- Bereich: Tresor, Geldmodell
- Abhängigkeiten: VAULT-001b
- Abnahme: Finanzierung, Laufzeit, Verlängerung, Erstattung, Rundung, unverdiente Anteile, einmalige Auszahlung, Ablauf, Geldmengenerhaltung; kein Burn; keine Probeabrechnung als echte Zahlung bezeichnet.
- Stand: Abrechnungsmodell ohne Burn im Labor (`8893af4`).
- Beleg: ausstehend
- Restarbeit: Integration.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### VAULT-001f – Tresordienst in omuntad einbinden
- Status: OFFEN
- Priorität: P1
- Bereich: Tresor, Node
- Abhängigkeiten: VAULT-001b
- Abnahme: `omuntad` startet den Halterdienst, Anker liegen im privaten Testledger, Platzierung über den Konsens-Beacon, Halter authentisieren sich; Mehrprozesstest mit synthetischen Dateien über Neustart; `make v19-e2e` grün.
- Stand: Labordienst aus VAULT-001b läuft neben dem Node. Gemeinsame Änderungen an `omuntad` sind mit den parallelen Arbeiten abzustimmen.
- Beleg: ausstehend
- Restarbeit: Schnittstelle abstimmen, implementieren, testen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### VAULT-001e – Namenskollision `Vault` auflösen
- Status: ERLEDIGT
- Priorität: P3
- Bereich: Tresor, Heal
- Abhängigkeiten: keine
- Abnahme: Checkpoint-Ablage (`heal/service.py::Vault`) und Dokumententresor tragen unterscheidbare Namen; Tests und Doku angepasst; keine Verhaltensänderung.
- Stand: Die Heal-Ablage heißt CheckpointStore. Der bisherige Import bleibt ein Alias. Laborwerkzeuge und Tests nutzen den neuen Namen. Deutsche und englische Bestandsaufnahme und Recovery-Dokumentation aktualisiert.
- Beleg: [docs/v32/HEAL_UND_TRESOR_BESTAND.md](docs/v32/HEAL_UND_TRESOR_BESTAND.md) [CheckpointStore](src/omunta/heal/service.py) [Recovery](docs/v028/RECOVERY-INTEGRATION.md)
- Restarbeit: keine
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-22
- Abnahmenachweis: 327 bestanden mit `python -m pytest -q tests/heal tests/v28/test_q7_heal_integration.py tests/v32/test_heal_vault.py`.

### VAULT-002 – Löschen und Wiederherstellung
- Status: OFFEN
- Priorität: P1
- Bereich: Tresor
- Abhängigkeiten: VAULT-001a
- Abnahme: Semantik für Vertragsende, signierte Löschung, Reparaturende, Rückkehr alter Replikate; Prüfung mit synthetischen Dateien; Unterscheidung Verweisentfernung / Löschbestätigung / kryptografische Löschung; sichere kryptografische Löschung bleibt offen, solange Rekonstruktion möglich ist.
- Stand: nicht begonnen
- Beleg: ausstehend
- Restarbeit: Semantik und Tests.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### UX-001 – Wallet, Explorer und Operator
- Status: IN_PRUEFUNG
- Priorität: P1
- Bereich: UI
- Abhängigkeiten: keine
- Abnahme: Grafische Abläufe für Ersteinrichtung, Testnet-Beitritt, Wallet-Verknüpfung, Service-Pool, Bewerbung, Auszahlung, Backup, Wiederherstellung und Tresor; DE/EN, Dark/Light, mobil, Tastatur; Netztrennung; Anzeige von Geometrie, Mindeststimmen, Wartegründen, Beträgen; unbekannte Zahlen als unbekannt; automatisierte Browsertests.
- Stand: Explorer, Operator-UI und Tresorseite vorhanden. Die Wallet zeigt beim Entsperren den verschlüsselten letzten Stand mit Erfassungszeit und Registerschritt. Die Wallet prüft das öffentliche Register im Hintergrund und zeigt Empfangsadressen sowie bis zu 30 verschlüsselt gespeicherte Vorgänge nach dem Entsperren. Eingänge zeigen die erste lokale Prüfung. Filter trennen Ausgänge, Eingänge, Nachrichten und Betreiber-Auszahlungen. Die Zahlungsplanung verwendet ausschließlich frisch geprüfte Coins.
- Beleg: [Vorschaudaten](tests/ux/test_balance_preview.py), [Anzeige](tests/ux/wan_balance.cjs), [Verlauf](tests/ux/test_wallet_activity.py), [Browsertest](tests/ux/wallet_browser.py)
- Restarbeit: Ersten Abruf bei leerem Cache und Netzverzögerungen im Feld messen. Übrige Bedienabläufe prüfen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-22

### UX-001a – Web-Apps neu gestaltet: Designsystem, einfache Sprache, DE/EN
- Status: IN_PRUEFUNG
- Priorität: P1
- Bereich: UI
- Abhängigkeiten: UX-001
- Abnahme: Gemeinsames flaches Designsystem (`ui.css`, `ui.js`, identisch in Wallet, Explorer und Betreiberkonsole) mit Hell- und Dunkelmodus, Seitenleiste, Statusleiste und mobiler Navigation; Standardansichten der Wallet in einfacher Sprache ohne Fachbegriffe, Technik nur aufklappbar; jede Beschriftung in Deutsch und Englisch (statisch geprüft); strenge CSP ohne Inline-Stile; die von den Browserlaboren genutzten Element-IDs bleiben erhalten; Senden, Empfangen per QR und Verlauf im lokalen Devnet im Browser durchgespielt.
- Stand: Wallet umgestellt (Übersicht mit Guthaben und letzter Aktivität, Senden in drei Schritten mit Prüfseite, Empfangen mit QR, Verlauf mit Detailansicht, Tresor in drei Schritten, Sicherung und Darstellung). Fehler behoben: Die Wallet-Oberfläche verlangte Adressen mit dem Präfix `omunta`, echte Adressen beginnen mit `omt` (wallet/address.py); Senden an echte Adressen war dadurch im Browser unmöglich. Explorer umgestellt: Übersicht mit zentraler Suche, Blockliste und Blockdetail (Registerschritte als Blöcke), Zahlungs-, Adress- und Coin-Seiten, alle Ansichten DE/EN; Explorer-Suche nimmt echte `omt…`-Adressen an; Diagramm ohne Inline-Stile (CSP); Dezentralisierungsseite meldet fehlende Kennzahlen verständlich statt mit Skriptfehler. Betreiberkonsole umgestellt: Kennzahlen in Gruppen (Auf einen Blick, Wahl und Übergabe, Guthaben, Qualifikation, Ressourcen), Seitenleiste zu Auszahlung, Teilnahme, Wahl und Konsens, lesbare Bestätigung beim Speichern statt JSON; alle von den Laboren geprüften Texte und IDs unverändert. Im Devnet geprüft: Einstellungen speichern ergibt „Angenommen“, Sprachwechsel auf „Node management“.
- Beleg: [tests/ux/test_ui_i18n.py](tests/ux/test_ui_i18n.py); Browserlauf im lokalen Devnet (4 Guardians, 1 Full Node): QR-Import, Zahlung 1,25 OMT von Wallet A nach B, Status „Abgeschlossen“, Wallet B zeigt den Eingang.
- Restarbeit: Docker-Browserlabore (tools/v20, v21, v24) auf dem Endstand erneut laufen lassen; Website-Status bei Gelegenheit nachziehen.
- Nachtrag 2026-12-19: Blockchain-Explorer direkt in der Wallet (Menüpunkt „Explorer“: Blöcke, Blockdetail, Zahlung, Adresse, Coin, Suche) über den nur lesenden Weg `/api/chain/`, der genau die Endpunkte des öffentlichen Explorers erlaubt. Schalter „Expertenansicht“ in den Einstellungen blendet „Für Fachleute“ (Netzwerk) und Rohdaten ein. Menüknopf klappt die Seitenleiste am Desktop ein und öffnet sie mobil als Schublade (vorher ohne Wirkung am Desktop).
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-19

### UX-001b – Omunta Core als Full Node starten, Guardians automatisch finden und verbinden
- Status: OFFEN
- Priorität: P1
- Bereich: Netzwerk und UI
- Abhängigkeiten: UX-001
- Abnahme: Wer einen Full Node betreiben will, installiert Omunta Core und startet die Software. Hinter einem gewöhnlichen Heimrouter verbindet sich Omunta Core beim ersten Start automatisch mit dem vorgesehenen P2P-Netz. Nur für ein privates Testnetz ist gegebenenfalls eine einmalige verifizierte Einladung nötig. Der Full Node findet die aktiven Guardians, prüft ihre Identitäten und baut selbstständig ausgehende P2P-Verbindungen auf. Kein Terminal, keine Bearbeitung von Konfigurationsdateien, keine manuelle Eingabe von Endpunkten oder Schlüsseln, keine Portfreigabe und kein VPN erforderlich.
- Stand: Einladungen und automatische Verbindungen zu hinterlegten Guardian-Adressen sind vorhanden. Im WAN-Lauf war der Seed erreichbar, während zunächst keine direkte Guardian-Verbindung bestand. Die öffentlichen Endpunkte mussten separat zugeordnet werden.
- Beleg: [Erster WAN-Lauf](research/v32/field/wan-01/README.md), [Verbindungsaufbau](src/omunta/node/daemon.py), [Bootstrap](src/omunta/node/bootstrap.py)
- Restarbeit: Über mehrere unabhängige Einstiegspunkte aktuelle, authentifizierte Adressen ermitteln und gegen den zertifizierten Guardian-Satz prüfen. Bei Adresswechsel, Rotation, Neustart und Netzwechsel automatisch neu verbinden. Veraltete Angaben und falsche Identitäten verwerfen. Schutzgrenzen für Adressgruppen beibehalten. In Omunta Core getrennt anzeigen, ob die Synchronisation läuft und wie viele Guardians tatsächlich verbunden sind. Bei fehlender Verbindung einen verständlichen Grund und eine Aktion zum erneuten Versuch anbieten.
- Nutzerablauf: Die Wahl von Omunta Core ist die Entscheidung für den Node-Betrieb. Es ist kein zusätzlicher Schalter in der Wallet-App erforderlich. Core richtet beim ersten Start den Full Node ein, erzeugt und sichert die Betreiberidentität lokal, verbindet sich mit den Guardians und synchronisiert. Die automatische Teilnahme am Service-Pool beginnt nach erfolgreicher Verbindungsprüfung. Ein Auszahlungsziel kann der Betreiber separat verknüpfen. Core zeigt Verbindungsaufbau, Synchronisation und aktive Teilnahme anhand tatsächlicher Netzwerkereignisse an. Beim Neustart verwendet Core dieselbe Identität und setzt die Teilnahme automatisch fort.
- Ende-zu-Ende-Abnahme: Eine Person ohne Vorwissen installiert Omunta Core ohne Wallet-App auf einem frischen Gerät und startet Core ohne Anleitung. Die Gegenstelle bestätigt einen authentifizierten P2P-Handshake. Eine reine API-Antwort zählt dafür nicht. Zeit bis zur ersten Verbindung, bis zur Synchronisation und bis zur aktiven Teilnahme sowie alle nötigen Eingaben protokollieren. Nach Neustart keine zweite Registrierung.
- Prüffälle: Im privaten Referenznetz mit 28 erreichbaren Guardians alle 28 authentifizierten Verbindungen nachweisen. Nur Seed erreichbar, Ausfall eines Einstiegspunkts, geänderte Adresse und falscher Schlüssel separat testen. Nach Wiederverbindung eine zugeteilte Aufgabe bis zur zertifizierten Lieferung verfolgen. Keine Vergütung allein aus der Verbindungszahl ableiten.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-19

### UX-001c – Wallet ohne eigenen Full Node direkt online nutzen
- Status: OFFEN
- Priorität: P1
- Bereich: Wallet und UI
- Abhängigkeiten: UX-001
- Abnahme: Nach Installation und Erstellen oder Wiederherstellen der Wallet über WLAN und Mobilfunk automatisch synchronisieren, Guthaben und Verlauf prüfen, empfangen und senden. Kein eigener Full Node, keine Operator-ID, keine Service-Anmeldung, keine manuelle API-Adresse, kein SSH-Tunnel, VPN oder Router-Eingriff erforderlich. Der Betrieb eines eigenen Nodes bleibt freiwillig.
- Stand: Die Wallet nutzt eine konfigurierte Node-API und prüft Belege lokal. Im privaten Testnetz funktionierte der Wechsel vom lokalen Full Node zu einem externen Full Node über einen gesicherten Tunnel. Die automatische Auswahl für Endnutzer fehlt.
- Beleg: [Wallet-Verbindung](src/omunta/wallet/server.py), [lokale Verifikation](src/omunta/wallet/verify.py), [Zahlungsversand](src/omunta/wallet/service.py)
- Restarbeit: Mehrere unabhängig betriebene, per TLS abgesicherte Wallet-Endpunkte automatisch auswählen und bei Ausfall wechseln. Nur benötigte Datendienste zulassen, keine Verwaltungsfunktionen veröffentlichen. Netzbindung, lokale Signatur und Belegprüfung erhalten. Private Schlüssel und Wiederherstellungsdaten bleiben auf dem Gerät. Adressabfragen minimieren und Datenschutzfolgen erklären. Eigenen Endpunkt optional anbieten.
- Prüffälle: Frische Installation ohne lokale Dienste, Wechsel von WLAN zu Mobilfunk, Ausfall während des Sendens, veralteter Stand, falsches Netz und ungültiger Beleg. Kein doppelter Versand beim Wechsel. Offline den letzten geprüften Stand kennzeichnen und nach Rückkehr automatisch aufholen. Zahlungsbestätigung mit einer zweiten Wallet abgleichen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-19

### PERF-001 – Skalierung, Hardware und Dauerbetrieb
- Status: OFFEN
- Priorität: P1
- Bereich: Leistung
- Abhängigkeiten: SCALE-001
- Abnahme: Messreihe 4 … 5.628 Guardians nur in zulässigen Profilen, größte stabile Konfiguration und erste Grenze protokolliert; Messgrößen p50/p95/p99, CPU, RSS, Netz, Zertifikatsgrößen; Hardwarebefehle vorbereitet; Messung, Simulation und Projektion getrennt.
- Stand: 28 Guardian-Daemons auf einem Rechner (v0.28) gemessen.
- Beleg: [docs/v028/ABSCHLUSSBERICHT.md](docs/v028/ABSCHLUSSBERICHT.md)
- Restarbeit: Unterpunkte a–c.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### PERF-001a – Lokale Messreihe mit echter Kryptografie
- Status: ERLEDIGT
- Priorität: P1
- Bereich: Leistung
- Abhängigkeiten: SCALE-001a
- Abnahme: Reproduzierbarer Workload, Messung vor und nach Änderungen, begrenzte Ressourcen.
- Stand: 100 serielle Wallet-Zahlungen mit Einzelzeiten für Annahme und lokale Finalität gemessen. Begrenzte AQ7-Messung mit echten ML-DSA-65-Signaturen, SQLite und festen Sitzgrößen. Eine Aufwärmrunde, danach standardmäßig 100 Blöcke. Je 100 Blöcke mit 28 und 56 Sitzen vor und nach den Explorer- und Heal-Änderungen gemessen. Keine Aussage zur WAN-Leistung. Die Reproduktion nutzt auf dev verfügbare Revisionen. Alle vier Kombinationen liefen zur Kontrolle mit je einem Messblock.
- Beleg: [WAN-Lauf 02](research/v32/field/wan-02/README.md), [Messskript](tools/v32/local_finality.py) [Messprotokoll und Reproduktion](research/v32/scaling/local-finality.md)
- Restarbeit: keine
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-22
- Abnahmenachweis: Vier vollständige Läufe, 400 Messwerte mit Zeitverteilung, CPU, RSS und Zertifikatsgrößen in [Rohdaten](research/v32/scaling/local-finality.json).

### WAN-003 – Blockierte Sitzübergabe und Ausfälle im privaten Testnetz
- Status: IN_ARBEIT
- Priorität: P0
- Bereich: Guardian-Betrieb und Wallet
- Abhängigkeiten: PAY-001h, PERF-001b
- Abnahme: Vollständige Übergabe mit 104 Coin-Entscheidungen einschließlich Replay und Clientvergleich prüfen. Lasttest über Nacht ohne Speicherausfall und mit bestätigter Wallet-Zahlung wiederholen.
- Stand: WAN-07 auf beiden VPS geprüft. Eintrag 859 enthält 22 Berichte und 113 Belege. Eintrag 860 bestätigt den Wechsel, danach 104 aufeinanderfolgende Slots. Spätere Wallet-Zahlung bei Stand 1011 auf beiden VPS bestätigt. Die neue Verteilung erlaubt keinen gemeinsamen Neustart der beiden Wähler in Region 2. Ältere Freeze-Berichte enthalten teils noch vollständige Belege, obwohl das Register inzwischen passende Archivverweise führt. Beim Erstellen des Seal-Vorschlags werden nur identische zertifizierte Claims kompakt dargestellt. 286 Tests und 30 Prozessprüfungen bestanden. Wahl 480, Schritt 830: 56 gebührenfreie Coin-Entscheidungen ohne Archivverweis überschreiten gemeinsam das Transportlimit. Archivierung mit Gebühr null, Größenprüfung und Aufholen bei verteilten Ansichten implementiert. 242 Tests, 30 Prozessprüfungen und gemischter Laborlauf bestanden. Fünf Signer aktualisiert. Zwei lange Neustarts und verzögerte Bestätigung von Schritt 833 beobachtet. 14 archivierte Eingänge, Übergabe noch offen. Stillstand bei Schritt 804 mit 27 offenen Zahlungen und 111 Eingängen. Lokale Timer begrenzen, alte Versuchsberichte freigeben und die Warteschlange nach Neustart erneut validieren. Einmalige Frist nach AQ7-Prepare ergänzt. Auskunft bei verdrängten Zahlungen korrigiert. 88 gezielte Tests und 30 Prozessprüfungen bestanden. Explizite lokale Einrichtung, signierte Bewerbung, getrennte Auszahlungen und Fortschrittsanzeige implementiert. Registeraufnahme eines WAN-Kandidaten nach Quorum bestätigt. Startgruppe blockiert frühe Nachrücker. Testumstellung auf 288 Mitgliedsrunden und getrennte 20-Runden-Gruppen für den zertifizierten Stichtag 176 vor Wahl 180 im privaten Startnetz festgelegt. 24 weitere Speicherabbrüche nach Swap. Neustart mit bestehender Genesis brachte Register und Claims wieder voran. Belegliste mit 15.301.378 Byte überschreitet das Limit. Lokale Vorprüfung, begrenzte Wiederholungen, Quittungsdiagnose je Aufgabe und Anzeige bei veraltetem Stand geändert. Im optionalen Archivprofil passen 104 bestätigte Belege als Verweise in das Übergabeformat. Register bis einschließlich Schritt 212 offline nachgespielt. Übergabe mit anschließender Zahlung im Labor geprüft. Vor Live-Umstieg alle 28 Signer auf offene Sperren geprüft. Einmalige 48-Stunden-Schonfrist ab erster Runde nach markierter Übergabe und Wiedereintritt mit beiden Schlüsseln implementiert und getestet. Live-Übergabe in Schritt 341 mit 21 besetzten Sitzen erfolgreich. Wallet prüft bereits zertifizierte Ausgaben lokal erneut. Zweiter WAN-Einstiegspunkt ab Genesis synchronisiert. Die Zuordnung von Coin und Transaktion stimmt bei 104 Entscheidungen auf beiden VPS überein. Stillstand bei Schritt 426 mit 13 von 20 aktiven Stimmen nachgestellt. Erledigte Antragsvarianten werden entfernt. Vorauseilende AQ7-Sitze warten pro Versuch einmal länger. Schritte 426–428 mit je 19 Stimmen bestätigt.
- Beleg: [Wahl 480](research/v32/field/wan-07/README.md), [111 Eingänge](tests/v32/test_zero_archive.py), [Schritt 804](research/v32/field/wan-06/README.md), [Last und Neustart](tests/v32/test_coin_window.py), [Zeitversatz](tests/v32/test_registry_pacing.py), [Antragsvarianten](tests/v23/test_admission_pool.py), [Kandidatur](research/v32/field/wan-03/CANDIDACY.md), [Tests](tests/v23/test_candidacy.py), [Messungen](research/v32/field/wan-03/README.md), [Übergabe](tests/v23/test_ocgp_handover_sim.py), [Schonfrist](tests/v24/test_service_pool.py), [Lokale Belegprüfung](tests/v20/test_stabilization.py), [Regression](tests/v32/test_wan_recovery.py), [Wallet](tests/ux/wan_balance.cjs)
- Restarbeit: Grenzen des Belegarchivs bei hoher Last prüfen. Weitere Wahlen mit gestaffeltem Start und längeren Netztrennungen unter Last messen. Späteren Wiedereintritt und Ablauf der Schonfrist beobachten. Speicherverlauf und Vergütung unter Dauerlast messen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-22

### PERF-001b – Hardwaremessungen (Pi Zero 2 W, Pi 5, Dell i5-9500, Proxmox)
- Status: EXTERN
- Priorität: P1
- Bereich: Leistung
- Abhängigkeiten: PERF-001a
- Abnahme: Messprotokolle mit Strombedarf, RAM, Last und k=32-Plot-Erstellung je Gerät.
- Stand: CPU und RAM der sieben Guardian-VMs auf Proxmox erfasst. Zwei Guardian-Dienste durch Speichermangel beendet und jeweils nach drei Sekunden neu gestartet.
- Beleg: [WAN-Lauf 02](research/v32/field/wan-02/README.md), [Speicherdruck](research/v32/field/wan-02/fairness.md)
- Restarbeit: Speicherreserve prüfen, Lasttest mit Gastmetriken wiederholen und Gerätereihen mit Stromverbrauch und k=32-Plot-Erstellung ergänzen.
- Verantwortlich: Eigentümer
- Aktualisiert: 2026-12-19
- Rolle: Eigentümer mit Zugriff auf die Geräte
- Verfahren: Befehle aus PERF-001a auf jedem Gerät ausführen, Ergebnis-JSON unter `research/v32/hardware/` ablegen.
- Erwarteter Beleg: je Gerät eine JSON-Datei mit Umgebungsdaten und Messwerten.

### PERF-001c – Privater Lauf mit zwei, dann vier unabhängigen Teilnehmern
- Status: EXTERN
- Priorität: P1
- Bereich: Betrieb
- Abhängigkeiten: PERF-001a, RELEASE-001a
- Abnahme: Getrennte Netze, Zahlungen, Rotation, Neustart und Betrieb nach Ausscheiden der Gründer protokolliert.
- Stand: Erster dokumentierter privater WAN-Lauf mit lokalem und externem Full Node. Drei zertifizierte Lieferungen nach sieben Ausfällen, ein bestätigter Claim. Alle 28 Guardians auf einem Host. Keine Betriebsfreigabe. 100 Zahlungen an einen zweiten Teilnehmer lokal geprüft und mit einem externen Full Node abgeglichen. Startarchiv mit 62 Registereinträgen, 18 Claims und vier Transaktionen nachgespielt. Beim reinen Registerlauf fehlten Coin-Entscheidungen. Mit deren Belegen war die Geldmenge nach jedem Schritt ausgeglichen.
- Beleg: [Startarchiv](research/v32/field/launch/README.md), [WAN-Lauf 01 mit Messdaten](research/v32/field/wan-01/README.md) [WAN-Lauf 02](research/v32/field/wan-02/README.md)
- Restarbeit: Empfängeransicht, vier unabhängige Teilnehmer, Rotation, Neustart, Gründer-Austritt und getrennte Fehlerdomänen prüfen.
- Verantwortlich: Eigentümer
- Aktualisiert: 2026-12-19
- Rolle: Eigentümer und von ihm eingeladene Teilnehmer
- Verfahren: TESTNET_GUIDE.md, danach Auswertungsskript.
- Erwarteter Beleg: Laufprotokoll und Auswertung unter `research/v32/field/`.

### PERF-001d – Dauerläufe 7 und 30 Tage
- Status: EXTERN
- Priorität: P1
- Bereich: Betrieb
- Abhängigkeiten: PERF-001c
- Abnahme: Echte Laufzeit (keine beschleunigte Zeit) mit Checkpoints und Auswertung.
- Stand: nicht begonnen
- Beleg: ausstehend
- Restarbeit: reale Zeit.
- Verantwortlich: Eigentümer
- Aktualisiert: 2026-12-17
- Rolle: Eigentümer
- Verfahren: Startbefehl aus PERF-001a mit Dauer, tägliche Checkpoints.
- Erwarteter Beleg: Auswertung mit Start- und Endzeit.

### DOC-001 – Reproduzierbarkeit und Forschungsdokumentation
- Status: IN_ARBEIT
- Priorität: P2
- Bereich: Dokumentation
- Abhängigkeiten: keine
- Abnahme: Berichte unter `docs/v32/`, Einstiegspunkte unter `tools/v32/`, Messdaten unter `research/v32/`; jede Zahl mit Herleitung oder Messbeleg; englischer LaTeX-Entwurf mit verifizierten Quellen.
- Stand: docs/v32 mit Berichten zu Skalierung, Vergütung, Rotation, Heal/Tresor, Freigabe, eCash, Statusentwurf und Abschluss; tools/v32 und research/v32 mit Einstiegspunkten und kompakten Ergebnissen.
- Beleg: [docs/v32/ABSCHLUSSBERICHT.md](docs/v32/ABSCHLUSSBERICHT.md)
- Restarbeit: Unterpunkte a–b.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### DOC-001a – Berichte unter docs/v32
- Status: IN_PRUEFUNG
- Priorität: P2
- Bereich: Dokumentation
- Abhängigkeiten: keine
- Abnahme: Berichte zu Skalierung, Vergütung, Geldmodell, Heal, Vault, Grenzen, Testbericht, Abnahmematrix und Abschluss (Q7, PoCC, Rotation-Mathematik liefert der parallele Thread).
- Stand: Vorhanden: SKALIERUNG, VERGUETUNG, ROTATION_HORIZONT, HEAL_UND_TRESOR_BESTAND, HEAL_BATCH, TRESOR_DIENST, TRESOR_VARIANTEN, FREIGABE, ECASH_SCHNITTSTELLEN, OMUNTA_ORG_STATUS_ENTWURF, ABSCHLUSSBERICHT; Geldmodell in aq7/ECONOMIC_SECURITY; Q7 und PoCC unter docs/v32/aq7; Testbericht unter research/v32. Neu: aus TODO.md erzeugte Abnahmematrix mit Generator und Test; Abschlussbericht um belegte Ergebnisse vom 2026-12-18 ergänzt (ECON, ROT, POCC, VAULT).
- Beleg: [Abnahmematrix](docs/v32/ABNAHMEMATRIX.md), [Generator](tools/v32/acceptance_matrix.py), [Test](tests/v32/test_acceptance_matrix.py), [Abschlussbericht](docs/v32/ABSCHLUSSBERICHT.md), [Testbericht](research/v32/TEST_REPORT_V32.md)
- Restarbeit: Q7-Wiederanlaufbericht ist verlinkt, Abnahmematrix aktualisiert, Zwischenstand im Abschlussbericht belegt. Testbericht nach der nächsten Gesamtregression erneuern und Review durchführen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### DOC-001b – Englischer LaTeX-Forschungsentwurf
- Status: OFFEN
- Priorität: P2
- Bereich: Forschung
- Abhängigkeiten: Q7-001, Q7-002
- Abnahme: Entwurf mit Joshua Dean Pond (ORCID 0009-0006-3743-8622) als vorgesehenem Autor; überprüfte Resultate, Vorschläge, Annahmen, offene Fragen getrennt; nur verifizierte Primärquellen; PDF kompiliert; keine Einreichung.
- Stand: nicht begonnen
- Beleg: ausstehend
- Restarbeit: nach Q7-Ergebnissen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### RELEASE-001 – Freigabe und unabhängiger Betrieb
- Status: IN_ARBEIT
- Priorität: P1
- Bereich: Freigabe
- Abhängigkeiten: keine
- Abnahme: Prüfbare Freigabekriterien je Stufe; reproduzierbare Builds, SBOM, Prüfsummen, Testsignaturen, Versionsbindung, Netztrennung, Genesis-Zeremonie, Betreiberwechsel; Statusentwurf für Omunta.org ohne Veröffentlichung; externe Punkte getrennt.
- Stand: Kriterien je Stufe, Abgleich mit alter Checkliste, Fragenkataloge und Statusentwurf vorhanden.
- Beleg: [docs/v32/FREIGABE.md](docs/v32/FREIGABE.md)
- Restarbeit: Unterpunkte a–f.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### RELEASE-001a – Freigabekriterien je Stufe
- Status: IN_PRUEFUNG
- Priorität: P1
- Bereich: Freigabe
- Abhängigkeiten: keine
- Abnahme: Dokument mit prüfbaren Kriterien für Labor, privates Testnetz, öffentliches Testnetz und Mainnet; Abgleich mit der historischen Checkliste.
- Stand: Prüfbare Kriterien L1–L4, P1–P6, Ö1–Ö8, M1–M5 mit TODO-IDs; Abgleich der elf alten Schritte.
- Beleg: [docs/v32/FREIGABE.md](docs/v32/FREIGABE.md)
- Restarbeit: Freigabe der Kriterien durch den Eigentümer.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### RELEASE-001b – Reproduzierbare Builds und gehashte Abhängigkeiten
- Status: IN_PRUEFUNG
- Priorität: P1
- Bereich: Freigabe
- Abhängigkeiten: keine
- Abnahme: Zwei unabhängige Builds ergeben identische Artefakte; Abhängigkeiten mit Hashes gepinnt (ROADMAP G8, KNOWN_LIMITATIONS Nr. 14).
- Stand: Zwei isolierte Builds derselben Revision erzeugen byte-identische Wheels und kanonische Quellarchive. Ein Wheel aus dem Quellarchiv stimmt ebenfalls überein. Build- und CPython-3.12-Laufzeitpakete für Linux x86-64/AArch64 und macOS arm64 sind mit SHA256 gepinnt. Native x86-64-Installation und ML-DSA-65-Signaturtest sind grün.
- Beleg: [Paketwerkzeug](tools/release/build_package.py), [Build-Hashes](requirements-build.txt), [Laufzeit-Hashes](requirements-runtime-python312.txt), [Build-Messung](research/v32/release_package_reproducibility.json)
- Restarbeit: Reproduzierbare Container-Artefakte und unabhängige Hardware-Builds. AArch64 und macOS auf echten Geräten ausführen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### RELEASE-001c – Statusentwurf für Omunta.org
- Status: IN_PRUEFUNG
- Priorität: P2
- Bereich: Kommunikation
- Abhängigkeiten: RELEASE-001a
- Abnahme: Sachlicher Entwurf im Repository, nicht veröffentlicht.
- Stand: Sachlicher Entwurf ohne Versprechen, nicht veröffentlicht. Inhalte am 2026-12-18 in die Informationsseite WEB-001 (`site/`) übernommen und um Geldpolitik, Grenzen und Ausschlüsse ergänzt.
- Beleg: [docs/v32/OMUNTA_ORG_STATUS_ENTWURF.md](docs/v32/OMUNTA_ORG_STATUS_ENTWURF.md)
- Restarbeit: Eigentümer prüft; Veröffentlichung erst nach RELEASE-001e.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

### RELEASE-001d – Unabhängige externe Sicherheitsprüfung
- Status: EXTERN
- Priorität: P1
- Bereich: Freigabe
- Abhängigkeiten: RELEASE-001a
- Abnahme: Schriftlicher Prüfbericht einer unabhängigen Stelle zu Konsens, Registry, Kryptointegration und Geldmodell (ROADMAP G2).
- Stand: Fragenkatalog und Unterlagenliste vorbereitet (FREIGABE.md §6); keine Kontaktaufnahme durch Entwicklung.
- Beleg: ausstehend
- Restarbeit: Fragenkatalog und Faktenblatt vorbereiten.
- Verantwortlich: Eigentümer
- Aktualisiert: 2026-12-17
- Rolle: Eigentümer beauftragt externe Prüfer
- Verfahren: Fragenkatalog und Faktenblatt (siehe RELEASE-001a) übergeben.
- Erwarteter Beleg: Prüfbericht mit Befunden und Antworten.

### RELEASE-001e – Rechtliche Beurteilung Deutschland/EU und Datenschutz
- Status: EXTERN
- Priorität: P1
- Bereich: Recht
- Abhängigkeiten: RELEASE-001a
- Abnahme: Schriftliche Beurteilung zu Zahlungsmittel-/Kryptoregulierung, Datenschutz, Verantwortlichkeit für fremde Inhalte im Tresor und Impressum.
- Stand: Faktenblatt und fünf Fragen vorbereitet (FREIGABE.md §7); keine rechtlichen Entscheidungen durch Entwicklung.
- Beleg: ausstehend
- Restarbeit: Fragen und Unterlagen vorbereiten.
- Verantwortlich: Eigentümer
- Aktualisiert: 2026-12-17
- Rolle: Eigentümer mit Rechtsberatung
- Verfahren: Fragenkatalog übergeben.
- Erwarteter Beleg: Gutachten bzw. schriftliche Stellungnahme.

### RELEASE-001f – Lizenzentscheidung
- Status: ERLEDIGT
- Priorität: P1
- Bereich: Recht
- Abhängigkeiten: keine
- Abnahme: Lizenz gewählt und in LICENSE eingetragen (ROADMAP G10, [LICENSE-DECISION.md](LICENSE-DECISION.md)).
- Stand: Eigentümer hat am 2026-12-18 eine freie Lizenz mit Patentklausel gewählt: Apache-2.0 (ausdrückliche Patenterteilung und Patent-Vergeltung in Abschnitt 3, keine Markenrechte in Abschnitt 6). [LICENSE](LICENSE) enthält den unveränderten Apache-2.0-Text, [NOTICE](NOTICE) den Urhebervermerk. LICENSE-DECISION.md, README, CONTRIBUTING, ROADMAP G10, RELEASE_CHECKLIST, SBOM-Erzeugung `tools/v19/release.py` und `pyproject.toml` (`license = "Apache-2.0"`, `license-files`, Build-Anforderung setuptools>=77 für SPDX-Lizenzausdrücke) sind angepasst. MIT wurde wegen fehlender Patentklausel verworfen. Marken und Rechtslage sind weiterhin nicht geprüft.
- Beleg: [LICENSE](LICENSE), [NOTICE](NOTICE), [LICENSE-DECISION.md](LICENSE-DECISION.md)
- Abnahmenachweis: `python -m build --wheel` erzeugt ein Wheel mit `License-Expression: Apache-2.0` sowie `licenses/LICENSE` und `licenses/NOTICE`; `md5sum LICENSE` ergibt 86d3f3a95c324c9479bd8986968f4327, die Prüfsumme des offiziellen LICENSE-2.0.txt.
- Restarbeit: keine für diese ID; die Prüfung von Name und Marken ist nicht Teil dieser Aufgabe.
- Verantwortlich: Eigentümer
- Aktualisiert: 2026-12-18

### RELEASE-001g – Repository für die Veröffentlichung vorbereiten
- Status: IN_PRUEFUNG
- Priorität: P1
- Bereich: Freigabe
- Abhängigkeiten: RELEASE-001f
- Abnahme: Gesamte Git-Historie auf Geheimnisse geprüft und Befund dokumentiert; README als Einstieg mit Status, Haftungs- und Verkaufsausschluss und Offenlegung der KI-Nutzung; Dokumentationsindex; veraltete Angaben (Lizenz) korrigiert; Zitierdatei; Sichtbarkeit und private Schwachstellenmeldung auf GitHub vom Eigentümer eingeschaltet.
- Stand: gitleaks 8.28.0 über alle 302 Commits: 63 Treffer, alle Fehlalarme (öffentliche ML-DSA-Schlüssel und ein Hash in Testdaten). README neu gegliedert (Status, Schnellstart, Aufbau, Dokumente, Arbeitsweise mit KI, Name, Lizenz); Versionsabschnitte stehen weiter im CHANGELOG. Neuer Index [docs/README.md](docs/README.md) trennt aktuelle Forschung und historische Berichte; historische Dateien wurden bewusst nicht verschoben, damit Verweise in Berichten und Prüfsummen gültig bleiben. KNOWN_LIMITATIONS Nr. 18 auf Apache-2.0 aktualisiert; CITATION.cff und Projektmetadaten (Autor, URLs) ergänzt.
- Beleg: [Secret-Scan](research/release/SECRET_SCAN_2026-12-18.md), [README](README.md), [Dokumentationsindex](docs/README.md), [CITATION.cff](CITATION.cff)
- Restarbeit: Eigentümer prüft README; Repository öffentlich schalten und „Private vulnerability reporting“ aktivieren (GitHub-Einstellungen); Marken- und Rechtsprüfung bleibt RELEASE-001e.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### DOC-002 – Whitepaper für die Veröffentlichung
- Status: IN_PRUEFUNG
- Priorität: P1
- Bereich: Dokumentation
- Abhängigkeiten: RELEASE-001g
- Abnahme: Englisches Whitepaper von Joshua Pond über das Gesamtsystem (Zahlungen, AQ7, Kryptografie, Zulassung/Sybil, Geldpolitik, Vergütung, Heal, Grenzen, Status); jede Zahl aus Code oder verlinktem Bericht; ungelöste Probleme ausdrücklich benannt; reproduzierbarer Build als Web- und PDF-Fassung.
- Stand: Forschungsentwurf 2.0, fünf Seiten. AQ7 für 28 Sitze, PoCC-Labor und Testnetz getrennt. 106 gespeicherte Transaktionen auf zwei VPS bei Schritt 466 verglichen. [Messprotokoll](research/v32/field/wan-04/README.md). HTML mit Pandoc und KaTeX, PDF mit Tectonic.
- Beleg: [Whitepaper-Quelle](docs/whitepaper/omunta-whitepaper.md), [LaTeX-Quelle](docs/whitepaper/omunta-whitepaper.tex), [PDF](site/whitepaper/omunta-whitepaper.pdf), [Build](tools/whitepaper/build.py)
- Restarbeit: Fachliche Durchsicht durch den Eigentümer; externe Begutachtung; Markdown- und LaTeX-Fassung bei Änderungen gemeinsam nachziehen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-20

### DOC-003 – Englische Fassungen der aktuellen Dokumentation
- Status: IN_PRUEFUNG
- Priorität: P1
- Bereich: Dokumentation
- Abhängigkeiten: RELEASE-001g, DOC-002
- Abnahme: Regeln (CONTRIBUTING, AGENTS, CLAUDE, PR-Vorlage) zweisprachig mit Englisch zuerst; zu jedem aktuellen deutschen Dokument in docs/v32, docs/v32/aq7, docs/heal, docs/v31, docs/v028 und research/v32 eine englische Fassung `NAME.en.md` mit Verweis auf das Original; README und docs/README.md verlinken die englischen Fassungen; historische Berichte v20–v26 bleiben deutsch und sind als historisch markiert (Entscheidung des Eigentümers 2026-12-18).
- Stand: Regeln zweisprachig. 44 englische Fassungen: docs/v32/aq7 (21), docs/v32 (12), docs/heal (3), docs/v31 (1), docs/v028 (4), research/v32 (3, DEV_REGRESSION, TEST_REPORT_V32, BASELINE). Nicht übersetzt sind nur erzeugte Dateien: docs/v32/ABNAHMEMATRIX.md (aus TODO.md, Feldnamen bleiben deutsch) und research/v32/TABLES.md (aus Rohdaten). Bei Abweichungen gilt das deutsche Original. Zahlen nur umformatiert (Dezimalpunkt, Tausendertrennzeichen), nicht neu berechnet; überholte Aussagen in historischen Berichten sind mit kurzen Hinweisen versehen (z. B. Lizenz inzwischen Apache-2.0, Q7-003b inzwischen behoben). docs/README.md verlinkt im Abschnitt „Current research“ nur noch die englischen Fassungen und erklärt die Sprachregel; README hat einen Abschnitt „Language“.
- Beleg: [docs/README.md](docs/README.md), [docs/v32/aq7/README.en.md](docs/v32/aq7/README.en.md), [docs/heal/STATUS.en.md](docs/heal/STATUS.en.md), [docs/v31/SYBIL_UND_SPEICHER.en.md](docs/v31/SYBIL_UND_SPEICHER.en.md), [CONTRIBUTING.md](CONTRIBUTING.md)
- Restarbeit: Fachliche Durchsicht der Übersetzungen durch den Eigentümer; künftige Änderungen an deutschen Dokumenten im selben Änderungssatz in beide Fassungen übernehmen (Regel in CLAUDE.md und AGENTS.md).
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### WEB-002 – Testnetzeinstieg und öffentliche Messwerte
- Status: IN_PRUEFUNG
- Priorität: P1
- Bereich: Kommunikation
- Abhängigkeiten: WAN-003, WEB-001
- Abnahme: Zweisprachiger Einstieg auf omunta.org/testnet, Start eines frischen Full Nodes, geprüfte Genesis und Kontakte, aggregierter Monitor ohne Adressen, Hardware- und Guardian-Anleitung, Diskussionskanal.
- Stand: ARM64-Beobachter nach Neustart der Linux-VM im selben Container und mit derselben Identität zurück. Lokale signierte Zielregel samt Abschaltung getestet. Hintergrundstart, Prüfung der Startbedingungen, Status bei Netzstörungen und signiertes Auszahlungsziel für eine getrennte Wallet. DE/EN mit bestehender Gestaltung veröffentlicht. Zwei frische Debian-Installationen erreichten Schritt 405 bzw. 406 mit je 31 Kontakten. Registrierung lokal signiert, Versand im Test unterdrückt. Messwerte, Zeitstempel, Fehleranzeige und GitHub Discussions geprüft. Explorer mit Netzschalter, öffentlicher Belegzugang, signierte Testzahlungen und Docker-Startdateien ergänzt. Genesis als Vorgänger von Schritt 0 verlinkt. Inhaltsabhängige Dateinamen und Neuladen in WebKit, Chromium und Firefox geprüft. Der Explorer läuft auf explorer.omunta.org. Die bisherige Adresse leitet weiter.
- Beleg: [Messungen](tools/portal/README.md), [Tests](tests/test_testnet_portal.py), [Website](site/README.md)
- Restarbeit: Windows, macOS-Anmeldung und produktionsnahe ARM64-Teilnahme testen. Ersten externen Eintritt mit diesem Installer und gleichzeitigen Beitritt von 20–50 Betreibern messen.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-22

### WEB-001 – Informationsseite omunta.org
- Status: IN_PRUEFUNG
- Priorität: P2
- Bereich: Kommunikation
- Abhängigkeiten: DOC-002, RELEASE-001c
- Abnahme: Statische Seite DE/EN ohne Cookies, Tracking und Fremdressourcen; Inhalte nur informierend (kein Verkauf, keine Spenden, keine Kursangaben); klarer Ausschluss von Token-Verkauf und Handel; Datenschutzhinweis; Whitepaper online und als PDF; hell/dunkel und mobil geprüft; Sicherheitsheader.
- Stand: [site/](site/) mit Startseite DE und EN, Whitepaper-Seite, 404, `_headers` (CSP nur `self`) und Betriebsanleitung. Logo und Einstiegstext der bisherigen Seite übernommen. Sichtprüfung per Chromium in hell, dunkel und 390 px Breite ohne Konsolenfehler oder fehlende Ressourcen. Ein Impressum ist auf Wunsch des Eigentümers nicht enthalten; ob die Seite als rein private Information davon befreit ist, ist eine Rechtsfrage (RELEASE-001e). Inhalte des Statusentwurfs RELEASE-001c übernommen.
- Beleg: [site/index.html](site/index.html), [site/en/index.html](site/en/index.html), [site/README.md](site/README.md)
- Restarbeit: Eigentümer prüft Texte; Hosting entscheiden (empfohlen Cloudflare Pages statt eigener IP); Veröffentlichung durch den Eigentümer.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-18

### FUTURE-001 – Omunta eCash
- Status: VERSCHOBEN
- Priorität: P3
- Bereich: Zahlungen (spätere Phase)
- Abhängigkeiten: keine
- Abnahme: Separat priorisierte Phase: private Zahlungen, Betragsvertraulichkeit, Nichtverknüpfbarkeit, Doppelausgabeschutz, PQ-Anforderungen, eindeutige OMT-Bilanz, unabhängige Prüfung.
- Stand: Laut Gesamtauftrag spätere eigenständige Phase; keine Änderung am laufenden Zahlungsprotokoll.
- Beleg: ausstehend
- Restarbeit: Schnittstellen dokumentieren (FUTURE-001a).
- Verantwortlich: Eigentümer (Priorisierung)
- Aktualisiert: 2026-12-17
- Begründung: Vom Eigentümer im Gesamtauftrag ausdrücklich als spätere Phase festgelegt.

### FUTURE-001a – Offenzuhaltende Kernschnittstellen für eCash
- Status: IN_PRUEFUNG
- Priorität: P3
- Bereich: Zahlungen (spätere Phase)
- Abhängigkeiten: keine
- Abnahme: Dokument der Schnittstellen, die der Kern offenhalten sollte, ohne Protokolländerung.
- Stand: Anforderungen und sechs offenzuhaltende Schnittstellen dokumentiert, keine Protokolländerung.
- Beleg: [docs/v32/ECASH_SCHNITTSTELLEN.md](docs/v32/ECASH_SCHNITTSTELLEN.md)
- Restarbeit: Review durch Eigentümer.
- Verantwortlich: Entwicklung
- Aktualisiert: 2026-12-17

## Änderungsprotokoll

| Datum | ID | Status | Ergebnis | Offener Rest |
|---|---|---|---|---|
| 2026-12-22 | Q7-003a | IN_ARBEIT | Nach der Übergabe ist die Phasensperre aufgehoben. | Negativtests für gesperrte Zwischenphasen abschließen. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | Übergabe mit gleichzeitiger Emission abgelehnt. | Negativtests für gesperrte Zwischenphasen abschließen. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | Seal mit gleichzeitiger Emission abgelehnt. | Negativtests für gesperrte Zwischenphasen abschließen. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | Freeze mit gleichzeitiger Emission abgelehnt. | Negativtests für gesperrte Zwischenphasen abschließen. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | Alle Sprünge über Zwischenstufen sind in beiden Richtungen negativ getestet. | Negativtests für gesperrte Zwischenphasen abschließen. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | Gleiche Ausgangs- und Zielgröße werden auf jeder Stufe abgelehnt. | Negativtests für gesperrte Zwischenphasen abschließen. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | Neulauf auf cbbb67a einschließlich Wiedergabe 68,2 Sekunden ab Prozessstart. Verkleinerung im Register geprüft. Grenzen und Versuchsparameter zweisprachig dokumentiert. | Negativtests für gesperrte Zwischenphasen abschließen. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | 56 Daemons auf Loopback bestätigten Freeze, Seal, Übergabe 28 → 56 und Folgerunde. r0-g0 wurde nach Freeze beendet und neu gestartet. Alle 56 Ledger stimmten bei der Wiedergabe überein. | Reproduktion und Grenzen dokumentieren. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | Ein signierter Snapshot nach dem Versiegeln rekonstruiert auch ohne lokalen Vorschlag die READY-Anfrage. Der geprüfte Nachfolger wird bis zum nächsten Schritt zwischengespeichert. | Live-Übergabe, Absturz und Wiederanlauf im Mehrprozessnetz prüfen. |
| 2026-12-22 | Q7-003 | IN_ARBEIT | Alt-Commit aus v028 §8 mit beiden Profilen wiederholt. v32-aq7-live hält vor der Buchung eines gültig signierten Widerspruchs zur versiegelten Bindung, auch nach SQLite-Neustart. Das bisherige Profil bleibt unverändert. | Q7-003a und Ausfallmatrix mit 56 Sitzen. Zweiter statischer Lauf blieb ebenfalls unter drei Schritten in 600 Sekunden. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | Konsens-API und Explorer zeigen die Übergabephase des Live-Profils. Fünf Ansichts- und Browsertests bestanden. | Live-Übergabe, Absturz und Wiederanlauf im Mehrprozessnetz prüfen. |
| 2026-12-22 | Q7-003 | IN_ARBEIT | Die zweite Messung zeigte wiederholte Verarbeitung von Endpunktmeldungen im dichten Netz. Weiterleitung unter v24 auf den konfigurierten Fächer begrenzt, Ursprung sendet weiter an alle direkten Peers. | Q7-003a, 56er-Prozessnetz und Alt-Commit-Prüfung. |
| 2026-12-22 | Q7-003 | IN_ARBEIT | Auf vier CPU-Kernen erreichten alle 57 Prozesse innerhalb von 600 Sekunden nur einen statt drei Schritten. Der Knoten speichert jetzt bis zu 1.024 geprüfte öffentliche Schlüssel-IDs für die wiederholte Einordnung der Peers. | Q7-003a, 56er-Prozessnetz und Alt-Commit-Prüfung. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | Der Snapshot-Test bestätigt die Wiederherstellung von 56 Sitzen nach erneutem Öffnen. Fremde Nachfolger und Größenänderungen ohne Live-Profil werden abgelehnt. Lokale Checkpoints verwenden das Heal-Limit, Netzrahmen bleiben unverändert. | Live-Übergabe, Absturz und Wiederanlauf im Mehrprozessnetz prüfen. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | 84 signierte Anträge im Labor, versiegelte Übergabe, 28 gespeicherte READY-Stimmen, Neustart eines Nachfolgers und erneutes Replay bis zur identischen Zustandswurzel bestanden. | Live-Übergabe, Absturz und Wiederanlauf im Mehrprozessnetz prüfen. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | Der Knoten hält Frei- und Übergabeschritte getrennt von Emission und Zahlungen und wartet auf READY der neuen Konfiguration. Ausstehende Belege bleiben vorgemerkt. | Live-Übergabe, Absturz und Wiederanlauf im Mehrprozessnetz prüfen. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | Die Zielstufe muss den genesisgebundenen Belegrahmen tragen. Die CLI begrenzt den Standard für Live-Netze auf eine Aufgabe. Ab 196 Sitzen fehlt weiterhin der skalierte Belegtransport. | Mehrprozesslauf und größere Geometrien mit SCALE-001f prüfen. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | Der erste Rückstufungstest scheiterte am fehlenden Phasenprüfer. Das Register erzwingt nun eigenständige Schritte für Freeze, Seal und Übergabe. | Live-Übergabe, Absturz und Wiederanlauf im Mehrprozessnetz prüfen. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | 56 → 28 nach sechs bestätigten Engpässen geprüft. Die erste Runde prüft die alte Sitzliste und vergütet fortgeführte Mandate auch nach Sitzwechsel. | Live-Übergabe, Absturz und Wiederanlauf im Mehrprozessnetz prüfen. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | Registertest 28 → 56 mit synthetischem Zulassungspool bestanden. Altes READY-Teilquorum abgelehnt, alte Konfiguration erhalten und nächste Runde geprüft. | Live-Übergabe, Absturz und Wiederanlauf im Mehrprozessnetz prüfen. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | Der Controller bewertet aufeinanderfolgende Wahlstichtage und plant nur vollständige Nachfolgebesetzungen mit globaler Kohortengrenze. | Live-Übergabe, Absturz und Wiederanlauf im Mehrprozessnetz prüfen. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | SQLite bindet die READY-Erklärung an den Schritt. Nach Neustart liefert der Unterzeichner dieselbe Signatur und lehnt widersprüchliche Erklärungen ab. | Live-Übergabe, Absturz und Wiederanlauf im Mehrprozessnetz prüfen. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | Das explizite Forschungsprofil v32-aq7-live bindet die Regel an die Genesis und prüft Kohortengrenze und Lieferlimit an der kleinsten Stufe. | Live-Übergabe, Absturz und Wiederanlauf im Mehrprozessnetz prüfen. |
| 2026-12-22 | Q7-003a | IN_ARBEIT | Kanonische Geometrien und benachbarte Größen für die Live-Übergabe geprüft. Alle acht Stufenwechsel in beiden Richtungen getestet. | Live-Übergabe, Absturz und Wiederanlauf im Mehrprozessnetz prüfen. |
| 2026-12-22 | PAY-001h | IN_PRUEFUNG | Zehn Laborfälle mit 30 Annahmezeiten dokumentiert. | Die konkrete Ursache in WAN-Slots 37–39 anhand von Empfang und Vorschlagszeit pro Registerstand prüfen. |
| 2026-12-22 | PAY-001h | IN_ARBEIT | Der Test misst pro Betreiber und Registerstand die tatsächliche Annahmezeit relativ zum Vorschlagsbeginn mit einer monotonen Uhr. | Empfang und Vorschlagszeit pro Registerstand korrelieren. Gebührenlast und Claims getrennt variieren, Latenzgruppen, Vergütung und Inaktivitätszähler vergleichen. Keine Wiederverwendung veralteter Quittungen. |
| 2026-12-22 | PAY-001h | IN_ARBEIT | Ein eigener Gebührenschritt entwertet wie ein Claim alle drei Quittungen. In vier Varianten zählen nur die vor dem Vorschlag erneuerten Lieferungen. | Empfang und Vorschlagszeit pro Registerstand korrelieren. Gebührenlast und Claims getrennt variieren, Latenzgruppen, Vergütung und Inaktivitätszähler vergleichen. Keine Wiederverwendung veralteter Quittungen. |
| 2026-12-22 | PAY-001h | IN_ARBEIT | Eine zertifizierte Zahlung mit Gebührenaufnahme in der Runde lässt alle drei Quittungen gültig. | Empfang und Vorschlagszeit pro Registerstand korrelieren. Gebührenlast und Claims getrennt variieren, Latenzgruppen, Vergütung und Inaktivitätszähler vergleichen. Keine Wiederverwendung veralteter Quittungen. |
| 2026-12-22 | PAY-001h | IN_ARBEIT | Bei simulierten Eingängen 1 ms vor und nach dem Stichtag enthält ein zweiter Vorschlag auf demselben Stand alle drei Lieferungen. | Empfang und Vorschlagszeit pro Registerstand korrelieren. Gebührenlast und Claims getrennt variieren, Latenzgruppen, Vergütung und Inaktivitätszähler vergleichen. Keine Wiederverwendung veralteter Quittungen. |
| 2026-12-22 | PAY-001h | IN_ARBEIT | Der Test stellt einen aus einem echten Labor-Claim entstandenen Coin für den Zahlungsversuch bereit. | Empfang und Vorschlagszeit pro Registerstand korrelieren. Gebührenlast und Claims getrennt variieren, Latenzgruppen, Vergütung und Inaktivitätszähler vergleichen. Keine Wiederverwendung veralteter Quittungen. |
| 2026-12-22 | PAY-001h | IN_ARBEIT | Im Labor kommen Nachlieferungen 1 ms nach dem Vorschlag an. Der Knoten nimmt sie an, der bestehende Vorschlag bleibt unverändert. | Empfang und Vorschlagszeit pro Registerstand korrelieren. Gebührenlast und Claims getrennt variieren, Latenzgruppen, Vergütung und Inaktivitätszähler vergleichen. Keine Wiederverwendung veralteter Quittungen. |
| 2026-12-22 | PAY-001h | IN_ARBEIT | Die fünf Laborfälle verwenden jetzt den regulären Vorschlag des Ledgers. | Empfang und Vorschlagszeit pro Registerstand korrelieren. Gebührenlast und Claims getrennt variieren, Latenzgruppen, Vergütung und Inaktivitätszähler vergleichen. Keine Wiederverwendung veralteter Quittungen. |
| 2026-12-22 | PAY-001h | IN_ARBEIT | Die Einzelgutschriften ergeben exakt das ausgezahlte Full-Node-Budget. | Empfang und Vorschlagszeit pro Registerstand korrelieren. Gebührenlast und Claims getrennt variieren, Latenzgruppen, Vergütung und Inaktivitätszähler vergleichen. Keine Wiederverwendung veralteter Quittungen. |
| 2026-12-22 | PAY-001h | IN_ARBEIT | Die Gutschriften entsprechen je Betreiber der Summe aus Guthaben- und Reserveänderung. | Empfang und Vorschlagszeit pro Registerstand korrelieren. Gebührenlast und Claims getrennt variieren, Latenzgruppen, Vergütung und Inaktivitätszähler vergleichen. Keine Wiederverwendung veralteter Quittungen. |
| 2026-12-22 | PAY-001h | IN_ARBEIT | Vor der Runde stimmen gespeicherte und aktive Quittungsschlüssel überein, nach Abrechnung ist der Speicher leer. | Empfang und Vorschlagszeit pro Registerstand korrelieren. Gebührenlast und Claims getrennt variieren, Latenzgruppen, Vergütung und Inaktivitätszähler vergleichen. Keine Wiederverwendung veralteter Quittungen. |
| 2026-12-22 | PAY-001h | IN_ARBEIT | Der Claim entfernt alle drei vorher gespeicherten Lieferungen auch aus SQLite. | Empfang und Vorschlagszeit pro Registerstand korrelieren. Gebührenlast und Claims getrennt variieren, Latenzgruppen, Vergütung und Inaktivitätszähler vergleichen. Keine Wiederverwendung veralteter Quittungen. |
| 2026-12-22 | PAY-001h | IN_ARBEIT | Veraltete Quittungen erhöhen den Fehlzähler um eins, rechtzeitig erneuerte setzen ihn auf null. | Empfang und Vorschlagszeit pro Registerstand korrelieren. Gebührenlast und Claims getrennt variieren, Latenzgruppen, Vergütung und Inaktivitätszähler vergleichen. Keine Wiederverwendung veralteter Quittungen. |
| 2026-12-22 | PAY-001h | IN_ARBEIT | Der Dienstzähler steigt ausschließlich bei bestätigten Lieferungen. | Empfang und Vorschlagszeit pro Registerstand korrelieren. Gebührenlast und Claims getrennt variieren, Latenzgruppen, Vergütung und Inaktivitätszähler vergleichen. Keine Wiederverwendung veralteter Quittungen. |
| 2026-12-22 | PAY-001h | IN_ARBEIT | Alle drei Zuweisungen zählen je einmal, unabhängig von der Zahl erneuerter Quittungen. | Empfang und Vorschlagszeit pro Registerstand korrelieren. Gebührenlast und Claims getrennt variieren, Latenzgruppen, Vergütung und Inaktivitätszähler vergleichen. Keine Wiederverwendung veralteter Quittungen. |
| 2026-12-22 | PAY-001h | IN_ARBEIT | Auch der Zwischenfall mit zwei erneuerten Quittungen ist geprüft. Genau zwei von drei Diensten werden bezahlt. | Empfang und Vorschlagszeit pro Registerstand korrelieren. Gebührenlast und Claims getrennt variieren, Latenzgruppen, Vergütung und Inaktivitätszähler vergleichen. Keine Wiederverwendung veralteter Quittungen. |
| 2026-12-22 | PERF-001a | ERLEDIGT | Die Reproduktion nutzt auf dev verfügbare Revisionen. Alle vier Kombinationen liefen zur Kontrolle mit je einem Messblock. | keine |
| 2026-12-22 | PERF-001a | ERLEDIGT | Je 100 Blöcke mit 28 und 56 Sitzen vor und nach den Explorer- und Heal-Änderungen gemessen. Keine Aussage zur WAN-Leistung. | keine |
| 2026-12-22 | PERF-001a | IN_ARBEIT | Begrenzte AQ7-Messung mit echten ML-DSA-65-Signaturen, SQLite und festen Sitzgrößen. Eine Aufwärmrunde, danach standardmäßig 100 Blöcke. | Vorher-/Nachher-Messwerte dokumentieren. |
| 2026-12-22 | VAULT-001e | ERLEDIGT | Deutsche und englische Bestandsaufnahme und Recovery-Dokumentation aktualisiert. | keine |
| 2026-12-22 | VAULT-001e | IN_ARBEIT | Die Heal-Ablage heißt CheckpointStore. Der bisherige Import bleibt ein Alias. Laborwerkzeuge und Tests nutzen den neuen Namen. | Benennung in der Dokumentation angleichen. |
| 2026-12-22 | SYBIL-002 | IN_ARBEIT | Chromium prüft den deutschen und englischen Hinweis mit der Konsensansicht des Einheitenprofils. | Ausfallannahmen und Wechsel unter Last prüfen, unabhängige Prüfung und WAN-Messungen zu Strömen, Prüfermehrheiten, Ausfällen und Kosten einholen. |
| 2026-12-22 | SYBIL-002 | IN_ARBEIT | Die Konsensansicht kennzeichnet gemeinsame Kontrolle für alle PoCC-Profile als unbekannt und warnt vor Mehrfachmandaten. | Ausfallannahmen und Wechsel unter Last prüfen, unabhängige Prüfung und WAN-Messungen zu Strömen, Prüfermehrheiten, Ausfällen und Kosten einholen. UI-Test ergänzen. |
| 2026-12-22 | PAY-001e | ERLEDIGT | Chromium prüft den echten Explorer-Proxy mit synthetischen Knotenantworten und fehlender Historie. | keine |
| 2026-12-22 | PAY-001e | IN_ARBEIT | Explorer zeigt Status, letzte beobachtete Aufgabe, geplanten Slot, bestätigte Arbeit, abrufbares Guthaben, Reserve und lokale Diagnose. Fehlende Beobachtungen bleiben unbekannt. | Browsertest einchecken. |
| 2026-12-22 | WEB-002 | IN_PRUEFUNG | Docker-Hintergrundstart und signierte Auszahlungsregel geprüft. ARM64-Beobachter nach VM-Neustart wieder aktiv. | Physische Neustarts unter den unterstützten Systemen. |
| 2026-12-22 | WAN-003 | IN_ARBEIT | Übergabe in Registereintrag 860 auf zwei Replikaten bestätigt, danach 104 lückenlose Slots. | Archivgrenze und Dauerlauf. |
| 2026-12-22 | WAN-003 | IN_ARBEIT | Spät archivierte Belege für die Sitzübergabe nutzen. Größe offener Belege für die lokale Auswahl zwischenspeichern. | Gemischter Betrieb und Archivgrenze im WAN. |
| 2026-12-21 | WAN-003 | IN_ARBEIT | Übergabe bei Wahl 480 durch nicht archivierte Nullgebührbelege verzögert. | Gemischter Betrieb, Archivgrenze und Dauerlauf. |
| 2026-12-21 | WAN-003 | IN_ARBEIT | Schritt 804 untersucht, Coin-Timer begrenzt und Wiederanlauf ergänzt. | Dauerlast und unabhängige WAN-Replikation offen. |
| 2026-12-20 | DOC-002 | IN_PRUEFUNG | Whitepaper 2.0 mit Labor-, Zahlungs- und Wahlmessungen. | Unabhängige Begutachtung und Langzeittest. |
| 2026-12-20 | WAN-003 | IN_ARBEIT | Blockade bei Schritt 426 reproduziert, Antragswarteschlange und Zeitsteuerung korrigiert. | Dauerlauf und weitere Wahlen. |
| 2026-12-22 | UX-001 | IN_PRUEFUNG | Wiederanlauf und Zahlungsübersicht geprüft, Chromium und WebKit mit Testdaten. | Feldmessung nach längerer Pause. |
| 2026-12-20 | UX-001 | IN_PRUEFUNG | Verschlüsselte Kontostandvorschau beim Öffnen, auch bei verzögertem Register. | Feldmessung und übrige Bedienabläufe. |
| 2026-12-20 | WEB-002 | IN_PRUEFUNG | Explorer auf explorer.omunta.org umgestellt. | Desktop-Tests und parallele Beitritte. |
| 2026-12-20 | WEB-002 | IN_PRUEFUNG | Genesis mit dem ersten Registerschritt verknüpft und Explorer-Dateien versioniert. | Desktop-Tests und parallele Beitritte. |
| 2026-12-20 | WEB-002 | IN_PRUEFUNG | Explorer, Wallet-Zugang, Farbwahl und Compose-Paket veröffentlicht. | Desktop-Tests und parallele Beitritte. |
| 2026-12-20 | WEB-002 | IN_PRUEFUNG | Live-Monitor, Startseiten, Installer, Testläufe und Anleitung veröffentlicht. | Externe Aufnahme und parallele Starts. |
| 2026-12-20 | WAN-003 | IN_ARBEIT | Übergabegrenze reproduziert, Wiederholungen begrenzt und Anzeige sowie Diagnose korrigiert. | Bestehender Freeze, Replay und Dauerlast. |
| 2026-12-19 | PERF-001c | EXTERN | Genesis-Eckdaten und erste Transaktionen archiviert. Register- und Coin-Belege gemeinsam geprüft. | Unabhängige externe Abnahme bleibt offen. |
| 2026-12-19 | UX-001b | OFFEN | Automatischen Full-Node-Beitritt ausdrücklich Omunta Core zugeordnet. Wallet-Betrieb bleibt separat unter UX-001c. | Core-Erststart ohne installierte Wallet prüfen. |
| 2026-12-19 | UX-001b | OFFEN | Erststart mit automatischer P2P-Verbindung und optionaler Full-Node-Teilnahme ohne manuelle Konfiguration präzisiert. | Unbegleiteten Erststart und Wiederanlauf nachweisen. |
| 2026-12-19 | UX-001b | OFFEN | Automatische Guardian-Suche, authentifizierter Verbindungsaufbau und Wiederverbindung als gemeinsames Ziel festgelegt. | WAN-Erstinstallation und Ausfälle testen. |
| 2026-12-19 | UX-001c | OFFEN | Wallet ohne eigenen Node mit automatischer Endpunktauswahl beschrieben. | Sicheren Wechsel und Zahlungsablauf über WLAN und Mobilfunk umsetzen und prüfen. |
| 2026-12-19 | PAY-001h | IN_ARBEIT | Slot 40 nach dem Zahlungslauf mit zwei bezahlten Lieferungen und zurückgesetzten Fehlzählern. | Kontrollvergleich mit gleicher Teilnehmerzahl. |
| 2026-12-19 | BASE-001d | IN_PRUEFUNG | Auf ceaee13 liefen 1.052 ausgewählte Tests erfolgreich, ein tmpfs-Test entfiel. Separater E2E-Lauf 30/30. | Vollständiger Endlauf und isolierter Linux-Test. |
| 2026-12-19 | PAY-001f | IN_PRUEFUNG | Native Zuweisung bis 65.536 Einträge zweimal mit gleicher Genesis gemessen. Rotationsprototyp separat bis eine Million simulierte Teilnehmer geprüft. | Betriebsgrenzen und Wartezeiten realer Teilnehmer. |
| 2026-12-19 | PERF-001a | IN_ARBEIT | 100 serielle Wallet-Zahlungen mit Einzelzeiten für Annahme und lokale Finalität gemessen. | Kontrollierte Vorher-Nachher-Messung mit Ressourcenlimits und reproduzierbarem Lastgenerator. |
| 2026-12-19 | PERF-001b | EXTERN | CPU und RAM der sieben Guardian-VMs auf Proxmox erfasst. Zwei Guardian-Dienste durch Speichermangel beendet und jeweils nach drei Sekunden neu gestartet. | Speicherreserve prüfen, Lasttest mit Gastmetriken wiederholen und Gerätereihen mit Stromverbrauch und k=32-Plot-Erstellung ergänzen. |
| 2026-12-19 | PERF-001c | EXTERN | 100 Zahlungen an einen zweiten Teilnehmer lokal geprüft und mit einem externen Full Node abgeglichen. | Empfängeransicht, vier unabhängige Teilnehmer, Rotation, Neustart, Gründer-Austritt und getrennte Fehlerdomänen prüfen. |
| 2026-12-19 | PAY-001h | IN_ARBEIT | 0/9 unter Last. Entwertung nach Registerwechsel in vier Labortests untersucht. | Annahmezeit und Auswahl beim Leader prüfen. |
| 2026-12-19 | PERF-001c | EXTERN | Erster privater WAN-Lauf mit externem Full Node. Messdaten zu Erreichbarkeit, Replikaten, Lieferungen und Claim. | Vier Teilnehmer, Zahlungen, Rotation, Neustart und Gründer-Austritt offen. |
| 2026-12-19 | UX-001a | IN_PRUEFUNG | Explorer in der Wallet (Blöcke, Suche nach Block, Adresse, Transaktion, Coin) über nur lesenden Proxy `/api/chain/`; Expertenansicht als Schalter; Menüknopf funktioniert jetzt auch am Desktop. Im Devnet per Browser geprüft. | Docker-Browserlabore. |
| 2026-12-19 | UX-001a | IN_PRUEFUNG | Betreiberkonsole im neuen Design mit gruppierten Kennzahlen und lesbarer Bestätigung; README beschreibt die neuen Oberflächen. | Docker-Browserlabore erneut laufen lassen. |
| 2026-12-19 | UX-001a | IN_ARBEIT | Explorer im neuen Design: Blöcke mit Detailseite, zentrale Suche (Block, Transaktion, `omt…`-Adresse, Coin, Betreiber), alle Ansichten DE/EN, keine Inline-Stile mehr. | Betreiberkonsole, README. |
| 2026-12-19 | UX-001a | IN_ARBEIT | Gemeinsames Designsystem und neue Wallet-Oberfläche in einfacher Sprache, DE/EN vollständig, hell/dunkel, mobil. Wallet akzeptiert jetzt echte `omt…`-Adressen (vorher fälschlich `omunta…`). | Explorer, Betreiberkonsole, README. |
| 2026-12-19 | SYBIL-002 | IN_ARBEIT | §20 trennt feste Gewinner-IDs von unbekannten Betreiberanteilen. Unter gleichverteilter Rangfolge beträgt der Erwartungswert für A von N zugelassenen Einheiten bei k Neuvergaben kA/N. Keine Aussage über unabhängige Betreiber. | Externe Belege und WAN offen. |
| 2026-12-19 | SYBIL-002 | IN_ARBEIT | README enthält den geprüften Genesis-Aufruf. Website und neu gebautes Whitepaper unterscheiden das Konsensprofil ohne Eigentümerdaten vom externen Offline-Vergleich. | Externe Belege und WAN offen. |
| 2026-12-19 | SYBIL-002 | IN_ARBEIT | Protokoll beschreibt Stichtagsbindung, globale Rangfolge, Sitzpriorität, Übergabe und Ausfallgrenzen der Einheitenwahl in beiden Sprachen. | Externe Belege und WAN offen. |
| 2026-12-19 | SYBIL-002 | IN_ARBEIT | Umkämpfte Wahl mit acht qualifizierten Einheiten aus derselben Anmelderegion. Sieben Gewinner übernehmen je eine andere Sitzregion, Platz acht bleibt Mitglied, alle 28 Sitze bleiben stimmberechtigt. | Externe Belege und WAN offen. |
| 2026-12-19 | SYBIL-002 | IN_ARBEIT | Negativtests im neuen Profil prüfen geänderte Ticketbindung, abgelaufene Leistung, Sperrfrist und mehrere Plots. Weder Reihenfolge des Snapshots noch Anmelderegion verändert die Ziehung. | Externe Belege und WAN offen. |
| 2026-12-19 | SYBIL-002 | IN_ARBEIT | CLI weist Kohortenparameter, abweichende Prüferzahl und mehrere Plots im Einheitenprofil zurück. Genesis mit 28 Sitzen erstellt und verifiziert, 75 Regressionstests und drei CLI-Tests bestanden. | Externe Belege und WAN offen. |
| 2026-12-19 | SYBIL-002 | IN_ARBEIT | Neue Genesis v32-pocc-units wählt global je qualifizierter Plot-Einheit mit eigenem Sitzschlüssel, ohne Betreiberlabels, Regionsvorteil bei der Ziehung oder Kohortendeckel. Zwei Registry-Instanzen erreichen nach Freeze, Seal und READY denselben Zustand. Der ältere Kontrollgruppenplaner bleibt ein getrennter Vergleich. | Externe Belege und WAN offen. |
| 2026-12-19 | SYBIL-002 | IN_ARBEIT | Entscheidung im isolierten Modell (§19): ein gleichzeitiges Mandat je extern belegter Kontrollgruppe. Bei fehlender Zulassung keine Neubesetzung. 89 Tests bestanden. Das Beispiel mit 43 Gruppen ergibt 172 Wahlen je Zyklus. | Externe Belege und WAN offen. |
| 2026-12-19 | SYBIL-002 | IN_ARBEIT | Whitepaper, README und beide Statusseiten benennen die zusätzliche Vertrauensannahme und die Beschränkung auf isolierte Planung. PDF und Webfassung neu gebaut. | Externe Belege und WAN offen. |
| 2026-12-19 | SYBIL-002 | IN_ARBEIT | CLI prüft das gemeinsame Fehlerbudget vor der Ausgabe. Mit 15 Prüfern höchstens sieben Fehler, mit drei höchstens einer. Ungültige Eingaben liefern keinen Plan. | Externe Belege und WAN offen. |
| 2026-12-19 | SYBIL-002 | IN_ARBEIT | Der Plan bindet auch die Warteliste und die absolute Wahlzahl an den Vorgänger. Umordnung unbesetzter Plätze und Sprünge über ganze Perioden werden abgelehnt. | Externe Belege und WAN offen. |
| 2026-12-19 | SYBIL-002 | IN_ARBEIT | Jeder geplante Sitz ist an Kontrollgruppe, Einheit und Schlüssel gebunden. Falsche Vorbelegung, doppelte Nominierung und fehlende erneute Qualifikation stoppen den Übergang. | Externe Belege und WAN offen. |
| 2026-12-19 | SYBIL-002 | IN_ARBEIT | Isolierter Planer für 7 × 4 feste Sitzpositionen mit höchstens einem Sitz je belegter Kontrollgruppe. Sechs volle Zyklen für 42 bis 97 Gruppen einschließlich Übergang zum Zyklusanfang geprüft. | Externe Belege und WAN offen. |
| 2026-12-19 | SYBIL-001 | ERLEDIGT | Forschungsabnahme über dokumentierte wirtschaftliche Grenze. 75 Tests bestanden. README und beide Statusseiten benennen die Einschränkung. | Öffentliches Netz bleibt unter SYBIL-002 gesperrt. |
| 2026-12-19 | SYBIL-001a | ERLEDIGT | Verweis auf die Betriebsprüfung aktualisiert. Rotationstests erneut bestanden. | SYBIL-002 bleibt offen. |
| 2026-12-19 | SYBIL-002 | OFFEN | Öffentliche Betriebsnachweise und Sitzentscheidung gesondert in Ö4 nachverfolgt. | Keine Netzfreigabe. |
| 2026-12-19 | SYBIL-001 | IN_PRUEFUNG | §18 belegt die wirtschaftliche Grenze durch zwei Tarife bei identischen Nachweisen. Gleitende Zeitfenster dürfen nicht addiert werden. | Externe Nachweise offen. |
| 2026-12-19 | SYBIL-001 | IN_PRUEFUNG | Die strikte Qualifikationsfunktion bestätigt 177 von 180 Epochen für eine, zwei und vier Einheiten. Je Einheit mindestens 2.212.500.000 Nutzbytes im Modell. Fehlende letzte Epoche ergibt trotz gleicher Gesamtmenge null Gewicht. | Externe Nachweise offen. |
| 2026-12-19 | SYBIL-001 | IN_PRUEFUNG | Gleicher Registry-Digest, zwei externe Kontrollannahmen. Ein Betreiber kontrolliert je nach Annahme einen oder alle 28 Sitze. Alle drei statischen Grenzen wechseln im Test. | Externe Nachweise offen. |
| 2026-12-18 | POCC-002e | IN_PRUEFUNG | Bedingten Nachweis für sieben frühe Ausfälle und Grenzen von Version 3 ergänzt. | Netz, Verwahrung, unabhängige Prüfung und Konsensintegration offen. |
| 2026-12-18 | POCC-002g | ERLEDIGT | Abdeckung, Eindeutigkeit, Kosten und Grenzen in §17 dokumentiert. | Konsens und Netz bleiben POCC-002e. |
| 2026-12-19 | POCC-002 | IN_PRUEFUNG | Im v32-Lauf scheiterte test_operator_envelopes an zwei chiapos-Lesezugriffen über das k18-Dateiende. Bei genau diesem 9998-Byte-Lesefehler überspringt der Laborprover die betroffene Herausforderung mit Warnung. Auf demselben Plot prüfte die Registry 15 von 15 gelieferten Beweisen bei geforderten vier. Fünf Operator-Tests bestanden. Andere Fehler und k32 bleiben unverändert. | WAN-Prüfung offen. |
| 2026-12-19 | POCC-002c | IN_ARBEIT | Jede lokale Messung weist die verbleibende Zeit nach Verifikation in Nanosekunden aus. Grenztests bei −1, 0 und +1 ns prüfen die Frist und die unabhängige Mindestbeweiszahl. | Komprimiertes k32 fehlt. |
| 2026-12-19 | POCC-002a | IN_PRUEFUNG | Abschnitt 11 dokumentiert Meldeausfälle und Nutzlast über 180 Epochen einschließlich Vorlauf. Unterhalb der Mehrheit genügt keine Senderate. | WAN-Prüfung offen. |
| 2026-12-19 | POCC-002a | IN_PRUEFUNG | Vier Lastfälle des strikten Profils geprüft. Bei gleichmäßiger Übertragung und maximal zulässigem Schweigen steigt der Bedarf je Einheit von 7,5 auf 15 Mbit/s für drei Sitze und von 9,375 auf 75 Mbit/s für 15 Sitze. | WAN-Prüfung offen. |
| 2026-12-19 | POCC-002a | IN_PRUEFUNG | strict_window_plan berechnet die nötige Nutzlast bei schweigenden Empfängern. Bytegenaue Schwellentests für 1 bis 15 Sitze und jede zulässige Ausfallzahl bestanden. | WAN-Prüfung offen. |
| 2026-12-19 | POCC-002a | IN_PRUEFUNG | Median-Garantie in beiden Sprachfassungen auf übereinstimmende ehrliche Meldungen begrenzt. | WAN-Prüfung offen. |
| 2026-12-19 | BASE-001i | IN_PRUEFUNG | Drei v32-Läufe und isolierter Prozesslauf mit [Einheiten und Durchsatz](research/v32/sybil/registry-runs.json). Letzter v32-Lauf 395 bestanden. In allen zwölf Varianten A, B1 und B2 je eine Einheit, C und D null. | WAN und Vergleich der Verteiler offen. |
| 2026-12-19 | BASE-001i | IN_PRUEFUNG | Der Registry-Test liest die archivierten C3-Werte direkt. Mit derselben Überhöhung erhält v32-pocc-strict null Einheiten. | WAN und Vergleich der Verteiler offen. |
| 2026-12-19 | BASE-001i | IN_PRUEFUNG | 24 Loopback-Messungen in [Rohdaten](research/v32/sybil/relay-skew.json). Schwelle mit überhöhter Meldung auf 50ed506 zweimal erreicht, mit FIFO in zwölf Versuchen nie. | WAN und Vergleich der Verteiler offen. |
| 2026-12-19 | BASE-001i | IN_PRUEFUNG | Die Wiederholung mit 50ed506 reproduziert die C3-Zuteilung. Registry-Test mit gemessenen 1941504, 1781760 und 3919872 bit/s ergibt null Einheiten, mit erster Meldung mal 20 eine Einheit. | WAN und historische Ursache offen. |
| 2026-12-19 | BASE-001i | IN_PRUEFUNG | Fehlt die Startbestätigung eines Prüfers, Relays oder Senders, bricht der Versuch mit Angabe der Rolle ab. Alle drei Fälle sind getestet. | WAN und historische Ursache offen. |
| 2026-12-19 | BASE-001i | IN_PRUEFUNG | Bei ausbleibendem Messergebnis räumt der Treiber Prüfer, Relays, Sender und Warteschlangen auch im Fehlerpfad auf. | WAN und historische Ursache offen. |
| 2026-12-19 | BASE-001i | IN_PRUEFUNG | Verbindungsende und Timeout ohne Nutzdaten ergeben jetzt content_ok=false und null Messbytes. | WAN und historische Ursache offen. |
| 2026-12-19 | BASE-001i | IN_PRUEFUNG | Ein deterministischer Empfangstest prüft beide inklusiven Fenstergrenzen und die Zuordnung unmittelbar benachbarter Blöcke. | WAN und historische Ursache offen. |
| 2026-12-19 | BASE-001i | IN_PRUEFUNG | Der JSON-Export speichert die Bytebilanz für gemeinsame und getrennte Fenster. | WAN und historische Ursache offen. |
| 2026-12-18 | POCC-002g | IN_ARBEIT | Lokaler Stichtagswähler prüft die Abdeckung vor der Signatur. Die SQLite-Sperre pro Kette, Epoche und Schlüssel übersteht das Wiederöffnen. 19 Beacon-Tests bestanden. | Nachweise und Annahmen dokumentieren. |
| 2026-12-18 | POCC-002g | IN_ARBEIT | Bei Vollbesetzung 10.000.731 Bytes Quittungen, maximal 769.287 je Liste. Ohne die Sitze 6 bis 13 reicht AQ7, die Abdeckungsprüfung verweigert jedoch die Freigabe. | Nachweise dokumentieren. |
| 2026-12-18 | POCC-002g | IN_ARBEIT | Ein gemeinsames AQ7-Zertifikat bindet alle 13 Listen. Im Versuch mit sieben frühen Ausfällen: 5.617.016 Bytes Quittungen, größte Liste 469.894 Bytes. | Grenzfälle und vollständige Belegung prüfen. |
| 2026-12-18 | POCC-002g | IN_ARBEIT | 13 Paarungen und Abdeckung aller 14er-Mengen geprüft. | Fixierung und Messung. |
| 2026-12-18 | POCC-002f | ERLEDIGT | Modell mit 1.001 Gruppen, Z3 und 500 Paarvergleichen geprüft. | Integration unter POCC-002e. |
| 2026-12-18 | POCC-002e | IN_PRUEFUNG | Version 2 mit 1.001 Vierergruppen von Paaren, drei frühe Paarverluste toleriert, vier können blockieren. 500 identische Wertepaare trotz sieben später Ausfälle, jeweils 0,576 Sitze. | Unabhängige Prüfung und Integration offen. |
| 2026-12-18 | POCC-002e | IN_ARBEIT | AQ7-Fixierung mit signierter Bindung und Z3-Quorenschnitt geprüft. Bei 136 Gruppen kann bereits eine vorab fehlende Quittung von Sitz 0 die öffentliche Abdeckungsprüfung verhindern. | Abdeckung bei Frühausfällen verbessern. |
| 2026-12-18 | POCC-002e | IN_ARBEIT | 500 Ziehungen mit öffentlicher Testbelegung: vollständige Öffnung und sieben schweigende Verwahrer liefern 500 identische Wertepaare, jeweils 0,654 Angreifersitze. Referenz 0,608 und 0,956. | Fixierung absichern, Modellannahmen und Grenzen dokumentieren. |
| 2026-12-18 | POCC-002e | IN_ARBEIT | Öffentliche Prüfung exposure_witness erkennt eine potentiell vollständig informierte Siebenergruppe bei zensierter Fixierung. 128 Teilnahmefälle vor Stichtag einer festen Koalition geprüft. | Rechtzeitige Aufnahme ehrlicher Quittungen unabhängig absichern. |
| 2026-12-18 | POCC-002e | IN_ARBEIT | ML-DSA-Sammelquittungen, eindeutige Fixierung und vollständige Öffnung in src/omunta/v32/beacon_lab.py. Alle 136 Gruppen mit jeweils sieben ausgefallenen Verwahrern geprüft. | Grenzen der Fixierung und Vergleich mit sybil.json prüfen. |
| 2026-12-18 | POCC-002e | IN_ARBEIT | Laborversuch mit 136 Gruppen zu acht Sitzen. Alle 1.184.040 Siebener-Fehlermengen und Z3 bestätigen eine vollständig ehrliche Gruppe sowie mindestens einen ehrlichen Sitz je Gruppe. | Signierte Speicherung und Öffnung am festen Stichtag prüfen. |
| 2026-12-18 | POCC-002b | ERLEDIGT | Dokumentierte Netzobergrenze einschließlich strikter Fensterplanung geprüft. | WAN separat unter POCC-001 und POCC-002a. |
| 2026-12-18 | POCC-002 | IN_PRUEFUNG | Commit/Reveal mit privatem Journal, Wiederaufnahme und Fristprüfung auf Basis lokaler Node-Daten. Strikter omuntad nahm das Commitment in den Mempool auf. Registry-Test prüft die Öffnung. | Absichtliches Zurückhalten bleibt möglich (POCC-002e). |
| 2026-12-18 | POCC-002 | IN_PRUEFUNG | report/combine signieren lokal gemessene Bytezahlen und prüfen Sitz, Mehrheit, Signatur und Mitglieder vor der Einreichung. Registry-Test mit manipulierten Raten. | Messwerte müssen unabhängig geprüft werden. |
| 2026-12-18 | POCC-002 | IN_PRUEFUNG | omunta pocc keygen/plot/register/prove mit lokalem k18-Plot und Registry verifiziert. | Prüferwerkzeug und externe Tests fehlen. |
| 2026-12-18 | POCC-002 | IN_PRUEFUNG | GET /v1/pocc?cred=ID liefert öffentliche Aufgaben je Zulassung, einschließlich Frist und Prüferzuweisung. Registry-Test und E2E 30/30 bestanden. | Lokale Werkzeuge anbinden. |
| 2026-12-18 | POCC-002 | IN_PRUEFUNG | CLI --pocc-probers für Genesis und Devnet. 28 lokale Genesis-Dateien mit gleicher Prüfsumme und 15 Prüfern verifiziert. | Prover und Prüfer anbinden. |
| 2026-12-18 | POCC-002 | IN_PRUEFUNG | Prover verwirft fremde Plots auch mit python -O (test_pocc_deadline.py). | Node-Werkzeuge und Folgeaufgaben. |
| 2026-12-18 | SYBIL-001 | IN_PRUEFUNG | Separater Docker-Test tools/v19/docker_partition.py (accelerated-test): 3→10 mit einem getrennten Guardian, 14 s Stillstand mit zwei, gemeinsamer Stand 23 nach Wiederverbindung. | Keine PoCC-WAN-Abnahme. |
| 2026-12-18 | SYBIL-001 | IN_PRUEFUNG | Docker-TCP-Messung (§14) zweimal durchgeführt. Beide Registry-Profile mit k18 geprüft. 3,3 Mbit/s ungleich verteilt ergibt strikt null, ursprünglich eine Einheit. | Anwendungsverzögerung auf einem Host, WAN bleibt offen. |
| 2026-12-18 | SYBIL-001 | IN_PRUEFUNG | Konfigurationsgebundene Prüfung in src/omunta/audit/sybil.py trennt statische Verfügbarkeit, Quorenschnittmenge und Prüfermehrheit (§13). Vier Tests bestanden. | Reale Kontrollgruppen und WAN-Ausfälle unabhängig belegen. |
| 2026-12-18 | SYBIL-001a | ERLEDIGT | Feste Einheiten, Zyklusprüfung und exakte Einzelwahlrisiken in §12 reproduziert. | Keine Übertragung auf die Protokollwahl. |
| 2026-12-18 | SYBIL-001a | IN_PRUEFUNG | Prüfbefehl tools/v32/audit_unit_rotation.py mit Exitcodes für Grenze, Überschreitung und Eingabefehler (§12). | Risikotabelle ergänzen. |
| 2026-12-18 | SYBIL-001a | IN_PRUEFUNG | Zyklusprüfung ermittelt die stärkste Koalition je Wahl aus vorausgesetzten Kontrollgruppen und meldet das erste Maximum. Grenze sieben von 28. | Externe Zuordnung ist keine Protokolleigenschaft. |
| 2026-12-18 | SYBIL-001a | IN_PRUEFUNG | 78.125 regionale Ausfallvektoren mit AQ7 ausgewertet. Exakte Einzelwahlrisiken und Vereinigungsgrenze für einen festen Zyklus. | Grenzen und Voraussetzungen dokumentieren. |
| 2026-12-18 | SYBIL-001a | IN_PRUEFUNG | Rotation fester Einheiten gegen alle 256 Zuordnungen geprüft. | AQ7-Risiko berechnen. |
| 2026-12-18 | SYBIL-001 | IN_PRUEFUNG | Registry-Test mit 15 zugewiesenen Prüfern: sieben Übertreibungen begrenzt, sieben Auslassungen reduzieren 4,8 auf 0,6 Mbit/s, acht Lügner können eine Einheit vortäuschen. | Anteil kontrollierter Sitze begrenzen. |
| 2026-12-18 | SYBIL-001 | IN_PRUEFUNG | Keine allgemeine Sitzproportionalität. Grenze und Prüfbedingungen in §§9–11 zusammengeführt. | Sitzmodell, unabhängige Prüfung und WAN-Kosten bleiben offen. |
| 2026-12-18 | SYBIL-001 | IN_PRUEFUNG | Strikter Standard je Einheit: mindestens 2,2125 GB beobachtete Nutzdaten unter §9, gleichmäßiger Modelllauf 4,05 GB (§11). | Unabhängige WAN-Messung, externe Prüfung und Entscheid zum Sitzmodell fehlen. |
| 2026-12-18 | SYBIL-001 | IN_PRUEFUNG | §10 zeigt die Grenze: zwei verschiedene Gewinner bei Vollbesetzung, Gewicht 2+1, nach Aufteilung 4/3 statt 1 Sitz im Erwartungswert. | Vertrauens- und Quorummodell unabhängig prüfen. |
| 2026-12-18 | SYBIL-001 | IN_PRUEFUNG | Striktes Wahlgewicht höchstens die zuletzt nachgewiesenen Einheiten an Stichtag und Wahl. Laufende Mandate bleiben bestehen. | Mehrplatzvorteil und WAN-Ausfälle bewerten. |
| 2026-12-18 | SYBIL-001 | IN_PRUEFUNG | Signierte Meldungen 6/6/100 ergeben strikt 4 Mbit/s, 6/6/fehlend nur 2. Zwei Lügner können weiterhin überhöhen. Replay beider Profile stimmt überein. | Unabhängige Messungen fehlen. |
| 2026-12-18 | SYBIL-001 | IN_PRUEFUNG | Genesis-Profil v32-pocc-strict begrenzt Bandbreite ohne Toleranz bei ehrlicher Prüfermehrheit und disjunkten gleichzeitigen Strömen (tests/v32/test_pocc_protocol.py). | Verweigerung, Rotation und WAN prüfen. |
| 2026-12-18 | SYBIL-001 | IN_PRUEFUNG | Vier Sitze, ein Wechsel je Wahl und eine Wahl Pause: zwei getrennte Kohorten halten in 430 von 2.000 Modellwahlen beide Sitze gleichzeitig, eine Kohorte nie. | Gegenmaßnahmen und WAN-Kosten prüfen. |
| 2026-12-18 | SYBIL-001 | IN_PRUEFUNG | Zwei freie Sitze mit Kohortenfilter in tests/v32/test_sybil_attacks.py: gleiche Kohorte 6.000, verschiedene 7.002. | Reguläre Rotation prüfen. |
| 2026-12-19 | BASE-001i | IN_PRUEFUNG | Die Prozessprobe trennt Bytes vor, im und nach dem Fenster sowie verworfene Nutzdaten. Der Test bilanziert jeden einzelnen Strom. | WAN und historische Ursache offen. |
| 2026-12-18 | POCC-002e | IN_ARBEIT | VDF und Threshold-ML-DSA bewertet (§8). 32 verschiedene gültige Signaturen. Modell mit 0,608 und 0,956 Plätzen reproduziert. Höheres Minimum erlaubt Ersatzwertwahl. | Extern geprüftes eindeutiges Post-Quanten-Verfahren und Ausfalltests fehlen. Zurückhalten bleibt wirksam. |
| 2026-12-18 | POCC-002c | IN_ARBEIT | Lokale 20-s-Messung mit Registry-Verifikation, 20/20 unkomprimierte k18-Läufe bestanden ([Daten](research/v32/sybil/deadline-k18.json)). | Komprimierte ticketgebundene k32-Plots auf geeigneter Hardware messen. Gemeinsame späte Herausforderung und Zeitbelege prüfen. |
| 2026-12-18 | POCC-002a | IN_PRUEFUNG | Konservative Untergrenze für ungleiche Ströme im Labor geprüft (tests/v32/test_pocc_accounting.py). Drei ehrliche gleichmäßige Ströme erfordern 7,275 Mbit/s. Kein Konsenswechsel. | BASE-001i bleibt offen. Verweigerungsrisiko, Kosten, gleichzeitige disjunkte Übertragung und verteilte WAN-Prüfer bewerten. |
| 2026-12-18 | SYBIL-001 | IN_PRUEFUNG | Registry mit synthetischen ungleichen Strömen: 3 Einheiten bei 9,9 Mbit/s. Gegenbeispiel vor Kohortenfilterung: Gewicht 2 gegen 2, zwei Plätze, aufgeteilt 7.002 statt 6.000 Plätze bei 6.000 Seeds. | Mehrplatzvorteil begrenzen, asymmetrische Ströme, externe Prüfung und WAN-Kosten untersuchen. |
| 2026-12-18 | BASE-001i | IN_PRUEFUNG | Gemeinsamer Zeitursprung und FIFO-Reservierung. Lastlauf inflate-sybil mit drei Meldungen, Median, Abstand und Aggregat in [Messdaten](research/v32/sybil/inflate-sybil.json): C erhielt 0 Einheiten, 8,002 Mbit/s empfangen. | Wiederholte repositoryweite Gesamtläufe und WAN-Prüfung. Ungleichverteilung reproduziert, Anteil weiterer Timing-Effekte offen. |
| 2026-12-18 | POCC-002b | IN_PRUEFUNG | Planungsgrenze je Prüfer und Gegenbeispiel zur Gleichverteilung dokumentiert (600 statt 5.600 bei einem Trio). | Lastverteilung und asymmetrische Ströme im WAN prüfen. |
| 2026-12-17 | TODO-001 | neu: IN_ARBEIT | TODO.md als einzige Liste angelegt; offene Punkte aus ROADMAP, KNOWN_LIMITATIONS, docs/v26/NEXT_STEPS, docs/v028 §8, docs/heal/STATUS §5 und docs/v31 übernommen | CI, Regeln, Verlinkung |
| 2026-12-17 | Q7-001, Q7-002, Q7-003, POCC-001 | neu: IN_ARBEIT | dem parallelen Thread „Build v0.32 Adaptive Q7 und PoCC“ (`dev-adaptive-q7`) zugeordnet | Ergebnisse beim Zusammenführen eintragen |
| 2026-12-17 | TODO-001a, TODO-001c, TODO-001d | → ERLEDIGT | Prüfer, Hook und Regeln mit 30 Tests belegt | – |
| 2026-12-17 | TODO-001b, BASE-001b | → IN_PRUEFUNG | CI-Workflow `todo` und Vollsuite-Job geschrieben | Lauf auf GitHub nach Push |
| 2026-12-17 | BASE-001a | → ERLEDIGT | Baseline: 1.237 bestanden, 165 fehlgeschlagen, 266 Fehler, 1 übersprungen; alle Ausfälle Umgebung | – |
| 2026-12-17 | SCALE-001a, SCALE-001b, SCALE-001c | → ERLEDIGT | Grenzen bestätigt, 5/2/1/1/0/0 mit echten Nachrichten, Heal-Planer exakt und effizient | – |
| 2026-12-17 | SCALE-001d, SCALE-001e, SCALE-001h, SCALE-001i | → IN_PRUEFUNG / neu | Inventar, Formatentwurf; neu: Zertifikat ab ≈ 316 Sitzen zu groß, Puffergrenze 64 | Implementierung |
| 2026-12-17 | PAY-001a, PAY-001c, PAY-001g | → IN_PRUEFUNG / ERLEDIGT / neu | Rollen dokumentiert; Qualifikation nur bis 2.073 bzw. 4.147 Mitglieder erreichbar; neue Lücke: unbeschränkte Wartezeit bei vollem Pool | Planung PAY-001d, Regel PAY-001g |
| 2026-12-17 | BASE-001c, BASE-001f | → IN_PRUEFUNG / neu | Nachlauf mit OpenSSL 3.5.4: 700/702 grün; ein nicht reproduzierbarer Fehlschlag im Speichermarkt-Test | Abschlussregression |
| 2026-12-17 | ECON-001a, ECON-001b | → ERLEDIGT / IN_ARBEIT | Standardwerte belegt; Erhaltung über Halving und Replay-Neustart getestet | Guardian-Wechsel, Checkpoint-Wiederherstellung |
| 2026-12-17 | ROT-001a | → IN_PRUEFUNG | 307 Wochen bestätigt, Alternativen mit K1-Schranke tabelliert | Simulation ROT-001b |
| 2026-12-17 | RELEASE-001a, RELEASE-001c, FUTURE-001a | → IN_PRUEFUNG | Freigabekriterien, Fragenkataloge, Statusentwurf, eCash-Schnittstellen | Eigentümer-Review |
| 2026-12-17 | PAY-001d, PAY-001f | → IN_PRUEFUNG | Rotationsprototyp mit beschränkter Wartezeit und atomgenauer Aufteilung; Skalierung: Planung billig, Arbeitsvolumen ist die Grenze | Konsensintegration PAY-001g, UI PAY-001e |
| 2026-12-17 | HEAL-001a, VAULT-001a, VAULT-001e | → ERLEDIGT / neu | Heal- und Tresorfunktionen je Prüfpunkt Tests zugeordnet, alle grün; Lücken benannt; Namenskollision Vault erfasst | HEAL-001b/c, VAULT-001b–d |
| 2026-12-17 | HEAL-001b, HEAL-001d, HEAL-001e | → IN_ARBEIT / neu | Übertragung ist schon gestückelt; Engpass ist ein Zertifikat je Coin: max. 532 (28 Sitze) bzw. 49 (308 Sitze) Entscheidungen in 64 MiB; Heal nur für 7 × 4 | Format, Streaming, Geometriebindung |
| 2026-12-17 | BASE-001c, BASE-001d | → ERLEDIGT | Abschlussregression auf 32e839b: 1.775 bestanden, 0 fehlgeschlagen, 1 übersprungen; e2e 30/30; Manifest, Heal-Prüfsummen, diff --check, TODO-Prüfung OK | TLA+, Docker-Interop, GitHub-Lauf nicht ausgeführt |
| 2026-12-17 | DOC-001, DOC-001a | OFFEN → IN_ARBEIT | Abschlussbericht und Wiederaufnahme aktualisiert; nächste fünf Aufgaben neu gesetzt | Abnahmematrix, Geldmodellbericht, LaTeX-Entwurf |
| 2026-12-17 | Q7-001, Q7-002, Q7-003, POCC-001 | Q7-002 → IN_PRUEFUNG, Rest IN_ARBEIT; neu: Q7-001a, Q7-003a, Q7-003b (OFFEN) | Ergebnisse aus `dev-adaptive-q7` eingetragen (AQ7-Regel, Referenz, Dimensionierung, Laborengine, PoCC-Labor, 28er-Mehrprozess-Netz) | Doku docs/v32, Live-Rekonfiguration, Wiederaufnahme nach Halt |
| 2026-12-17 | Q7-001 | IN_ARBEIT | Beweise und Maximalität schriftlich: docs/v32/aq7/MATHEMATICAL_PROOFS.md, MAXIMALITY.md; Process-Tool mit Log-Sicherung | formales Modell (Q7-001a), offene Maximalitätsfrage bei geradem d |
| 2026-12-17 | Q7-002, Q7-003 | unverändert | Dokumentation THIRTY_YEAR_MODEL.md, RECONFIGURATION.md, ROTATION.md unter docs/v32/aq7 | Zweitprüfung Q7-002; Q7-003a/b |
| 2026-12-17 | POCC-001 | IN_ARBEIT | Doku POCC.md, RESOURCE_MODEL.md, ECONOMIC_SECURITY.md; Satz P1 (Nicht-Verstärkung) schriftlich; Doku-Pfade im Code auf docs/v32/aq7 korrigiert | 1,75-MiB-Probe, vertrauensloser Bandbreitenbeweis, Entscheidung S0 vs. k=32 |
| 2026-12-17 | TODO-001b | IN_PRUEFUNG | Erster GitHub-Lauf: Änderungsprüfung OK, Selbsttests scheiterten an tests/conftest.py (cryptography fehlt); auf --noconftest umgestellt | Lauf nach Korrektur |
| 2026-12-17 | TODO-001b | IN_PRUEFUNG | Workflow `todo` nach Korrektur auf GitHub grün (Push von dev-todo) | PR-Fall |
| 2026-12-17 | Q7-001, Q7-003, POCC-001, Q7-004 | Q7-004 neu: OFFEN | Doku docs/v32/aq7 vollständig (19 Dateien außer Paper); dev-todo 28eab1e nachgemergt | Paper (Q7-004), Q7-003a/b |
| 2026-12-17 | BASE-001d | IN_ARBEIT | Regression auf dev, sieben Heal-Hashes abgeglichen, Manifesttest ergänzt | v28-Profiltest, Endlauf |
| 2026-12-17 | BASE-001d | IN_ARBEIT | Alle kooperativen Profile nach Name statt Listenposition geprüft, 32 Profiltests grün | Endlauf |
| 2026-12-17 | HEAL-001d | IN_ARBEIT | Signierter Entscheidungsstapel mit Manipulations- und Größenprüfung | Manifestbindung, Transaktionsprüfung, Refund und Node-Import. |
| 2026-12-17 | SCALE-001h | IN_ARBEIT | Begrenzte Zertifikatsteile mit AQ7-Prüfung | Digest-Ankündigung und Lebenszyklus pro Quelle und Runde in omuntad integrieren. |
| 2026-12-17 | SCALE-001f | IN_ARBEIT | Getrennte Custody-Belege mit gemeinsamer Bestätigung | Eigenes Genesis-Profil, Belegverfügbarkeit, Neustart und Zahlungsäquivalenz. |
| 2026-12-17 | BASE-001d | IN_ARBEIT | Worker-Ausfall bei 600 offenen Dateien reproduziert, Plotter in Kindprozess isoliert, Dateilimit geprüft | Erneuter Gesamtlauf |
| 2026-12-17 | PAY-001g | IN_ARBEIT | Genesis-gebundene FIFO-Rotation mit garantierter Frist ab akzeptierter Registrierung | Langlauf mit echten Lieferungen, vollständige Altprofilvergleiche und Review der Aufgabengerechtigkeit. |
| 2026-12-17 | BASE-001d | IN_PRUEFUNG | 1.873 bestanden, 0 Fehler, 1 Skip, E2E 30/30 auf 12a4527. Wiederaufnahme aktualisiert | ENOSPC mit tmpfs-Mount-Rechten |
| 2026-12-18 | HEAL-001d | IN_ARBEIT | AQ7-Manifest aus einer finalisierten Zahlung mit zwei Eingängen geprüft. Quorum bindet alle Stapel an einen Kopf. | Transaktionskörper, Eingangsabhängigkeiten, Refund und Node-Import |
| 2026-12-18 | HEAL-001d | IN_ARBEIT | Zahlungskörper und Eingangsabhängigkeiten gegen dasselbe Manifest geprüft. Labortest mit Folgezahlung, fehlenden oder doppelten Körpern und Refund-Eingang. | Zertifizierte Payouts, atomarer Node-Import und Belegweiterleitung |
| 2026-12-18 | ECON-001b | ERLEDIGT | Geldmengenerhaltung über Halving, Auszahlung, Guardian-Austausch, Recycling, Replay und Checkpoint-Wiederherstellung atomgenau geprüft. | – |
| 2026-12-18 | PAY-001g | IN_PRUEFUNG | 48 gesättigte Runden mit signierten Lieferbelegen. Aufnahme nach 2/4 Runden, erste Zahlung nach 3/5 Runden, je 24 vergütete Aufgaben. | Knappheit, Ausfälle, weitere Altprofilkonfigurationen |
| 2026-12-18 | SCALE-001h | IN_ARBEIT | Signierte Digest-Ankündigung und begrenzte Rekonstruktion je Quelle und Runde geprüft, mit Neuabruf nach Abbruch. | Peer-Nachrichten und Prozessprüfung |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Dateicodec mit byte-identischen MSR- und RS-Fragmenten, Restore über 64 MiB, atomarer Dateiübernahme und geprüftem Neuversuch. | Signierte Layouts, Abruf und Ledger-Import |
| 2026-12-18 | SCALE-001f | IN_ARBEIT | Registry-Labor vergleicht identische Abrechnung für Einzelbelege und bestätigten AQ7-Stapel, auch bei Teillieferung. | Genesis-Profil, Belegabruf, Wiederanlauf und Multiprozess-Abnahme |
| 2026-12-18 | ECON-001c | IN_PRUEFUNG | Kostenarten und Preisrückgänge für 100 bis 1.000.000 Teilnehmer modelliert. Nominelle Reserve und durchsetzbaren Verlust separat ausgewiesen. | Fachreview |
| 2026-12-18 | PAY-001g | IN_PRUEFUNG | Knappe Aufgaben und einzelner Lieferausfall über 48 Runden geprüft, drei Parametersätze der sieben Altprofile gegen 5b70f2c verglichen. | Fachreview ungleichmäßiger Takte und Ausfälle |
| 2026-12-18 | BASE-001b | IN_PRUEFUNG | Sammelfehler des schnellen CI-Jobs mit fehlendem NumPy reproduziert. v31-Laborabhängigkeiten in beiden Jobs explizit aktiviert. | Korrigierten GitHub-Lauf auswerten |
| 2026-12-18 | BASE-001f | ERLEDIGT | Flaky-Test reproduziert. Nullbytes waren auf dem Füllblatt bereits der gültige Inhalt. Garantierte Bitänderung und deterministischer Füllblatt-Test hinzugefügt. | – |
| 2026-12-18 | SCALE-001i | IN_ARBEIT | Collectortest mit 56, 84 und 112 Sitzen. Bei 112 Sitzen braucht das Quorum nach Pufferverlust erneut zugestellte Stimmen. | Mehrprozessmessung und Pufferanpassung |
| 2026-12-18 | HEAL-001d | IN_ARBEIT | Signierter AQ7-Checkpoint bindet Payouts und Zustand. Laborreplik prüft den vollständigen Beleg und übernimmt den nächsten zertifizierten Block. | Persistenz, Transport und vollständige Größenmessung |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Node prüft staged Fragmente dateibasiert vor dem Austausch und liest beim MSR-Versand nur den angeforderten Chunk. | Dateibasierte Snapshot-Erzeugung, Abruf und Ledger-Import |
| 2026-12-18 | PAY-001g, PAY-001d | PAY-001g ERLEDIGT | Aufnahmefrist von 3/6 Runden mit neun übersprungenen Slots und drei Lieferausfällen bestätigt. Bei ungeradem Takt 8/12/12/16 Aufgaben beobachtet. | Zuteilungsfairness in PAY-001d |
| 2026-12-18 | PAY-001d | IN_PRUEFUNG | Aufgabenbasierter Prototyp teilt im Vergleich 11/12/12/13 Aufgaben zu. Konservative Wartezeitschranke für vollständige Lieferungen dokumentiert. | Neustart, verspätete Zustellung und wiederholte Ausfälle |
| 2026-12-18 | SCALE-001h | IN_ARBEIT | 336 Signaturen über den TCP-Peer-Rahmencodec übertragen. Abbruch nach erstem Teil und vollständiger Neuabruf geprüft. | omuntad-Integration und Prozessprüfung |
| 2026-12-18 | HEAL-001d | IN_ARBEIT | Verifizierten AQ7-Checkpoint atomar in SQLite installiert, Neustart mit Folgeblock geprüft und identischen Folge-Checkpoint erzeugt. | Peer-Transport, omuntad-Import und Größenvergleich |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Dateibasierter Abruf und Rekonstruktion im Node-Staging. Neue Serviceinstanz verwendet geprüfte Stücke und fordert beschädigte Stücke erneut an. | Dateibasierter Export und größeres Peer-Format |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Dateibasierter Export liefert identische Fragmente. 29-Prozess-Test auf 17d7e4f stellt acht verlorene Ledger wieder her und bestätigt Übereinstimmung. | Größeres Peer-Format und begrenzte Dekodierung |
| 2026-12-18 | BASE-001b, TODO-001b | ERLEDIGT | Vier grüne GitHub-Jobs auf 07b4a61 und vollständige Suite-Zuordnung bestätigt. TODO-Workflow auf PR #8 und dev-Push grün. | Branchschutz und spätere Endregression bleiben separate Aufgaben |
| 2026-12-18 | ECON-001c | ERLEDIGT | Fachreview dokumentiert die Kostenbasis und trennt atomgenaue Planemission, modellierte Reserve und unbekannten Verlust. | – |
| 2026-12-18 | ROT-001c | ERLEDIGT | Reguläre Amtszeit, Sperrwahl, verspätete Bewerbung und verlängertes Mandat ohne Nachfolger im Registry-Labor geprüft. | – |
| 2026-12-18 | ROT-001b | IN_ARBEIT | Kapazitätsgewichtung und zwei Auslosungsvarianten mit globalem Kohorten-Cap zum Simulator hinzugefügt und getestet. | Gepaarter Vergleich |
| 2026-12-18 | Q7-003b | IN_ARBEIT | Startquorum als Sperre im AQ7-Prozessnetz beobachtet, Regression für Q7 und AQ7 und gezielte Korrektur bei intaktem Ledger. | Prozessvergleiche, Wiederholungen und Partitionen |
| 2026-12-18 | Q7-003b | IN_ARBEIT | Prozessprobe misst wiederholte Starts vom Halteschritt, verlangt alle Endpunkte und paginiert die gemeinsame zertifizierte Historie. | Messreihen und Auswertung |
| 2026-12-18 | Q7-003b | IN_ARBEIT | Loopback-Probe trennt erreichbare TLS-Pfade zweier laufender Guardian-Gruppen und prüft nach Zusammenschaltung den zertifizierten Verlauf aller Prozesse. | Partition und Wiedervereinigung für beide Profile messen |
| 2026-12-18 | ROT-001a | IN_PRUEFUNG | Kohortenrechnung mit den modellierten AQ7-Blockadegrenzen verbunden. Voraussetzung der 308-Wochen-Grenze präzisiert. | Beobachtete Wartezeiten |
| 2026-12-18 | ROT-001b | IN_ARBEIT | Reproduzierbaren Vergleichslauf und Tests für gemeinsame Bewerbungen, Aufnahmerückstand und offene Wartezeiten ergänzt. | Referenzdaten und Auswertung |
| 2026-12-18 | ROT-001a, ROT-001b | ERLEDIGT | 16 gepaarte Regelläufe und fünf 308-Sitze-Läufe dokumentiert. Basis-Cap nach 307,34 Wochen erstmals eingehalten. | – |
| 2026-12-18 | VAULT-001c | OFFEN → IN_PRUEFUNG | Vier Fragmentvarianten modelliert und mit dem v0.31-Codec rekonstruiert. Breite Codes überstehen bei sieben Regionen nur vier Regionsausfälle; korrelierte Ausfälle dominieren. | Fachreview, Prüfkosten, Standardwahl |
| 2026-12-18 | Q7-001a | OFFEN → IN_ARBEIT | Abnahme um Protokollmodellprüfung erweitert, Z3 für allgemeines n und TLA+/TLC für das Protokoll gewählt. | Z3-Beweise, TLA+-Modell |
| 2026-12-18 | VAULT-001, VAULT-001b, VAULT-001f | VAULT-001b OFFEN → IN_PRUEFUNG; VAULT-001f neu: OFFEN | Tresordienst mit sieben Halterprozessen: Upload, Liste, Abruf, Integrität, Fehleranzeige, Wiederaufnahme, keine Geheimnisse in Logs. | Einbindung in omuntad (VAULT-001f) |
| 2026-12-18 | POCC-001 | IN_ARBEIT | Plot-IDs im Register an den Ticket-Schlüssel gebunden; Blockade durch frühere Meldung eines fremden Plots verhindert. Testmodul lief ohne chiapos komplett nicht, jetzt nur der Plot-Test übersprungen. | 1,75-MiB-Probe, Kostenannahmen, vertrauensloser Bandbreitenbeweis, S0-Entscheidung |
| 2026-12-18 | Q7-001a | IN_ARBEIT | Z3-Beweise der AQ7-Sätze für n = 4 und alle n ≥ 8 (unbeschränkt), Mutationen je Geometrie widerlegt, Kodierung gegen Produktion getestet. | TLA+-Protokollmodell |
| 2026-12-18 | SCALE-001i | IN_ARBEIT | Globaler Puffer legt bei verworfenen Nachrichten keine leeren Instanzen mehr an. Pufferhöchststand und Verwürfe sind messbar. | Messung im Mehrprozessnetz und Anpassung der AQ7-Geometrie |
| 2026-12-18 | Q7-003b | IN_ARBEIT | Ein Wiederholungslauf verlor unter gleichzeitiger CPU-Last mehrere API-Stichproben. Parallele Abfragen und kurze Wiederholungen halten die Prüfung aller Knoten aufrecht. Ein Sample nach der Frist zählt nicht als rechtzeitige Wiederaufnahme. | Neue Messreihe unter geringerer Fremdlast |
| 2026-12-18 | POCC-001 | IN_ARBEIT | 1,75-MiB-Probe über TCP gemessen: Gleichzeitigkeit begrenzt einen Uplink, nacheinander bestehen alle. An der Grenze scheitern ehrliche Prover. Die v0.31-Probe belegt nur 2,94 statt 5 Mbit/s. | Toleranz, Probengröße, WAN-Messung, S0-Entscheidung |
| 2026-12-18 | Q7-003b | IN_ARBEIT | Vor dem Fix hielten beide Profile nach Neustart auf Schritt 13. AQ7-Pilot nach Fix öffnet den Signierer nach 8,573 s und zertifiziert weiter. Die Wiedervereinigung der AQ7-Partition gelang in 21,74 s mit übereinstimmenden Zertifikaten. | Wiederholungsmessung und Q7-Partition |
| 2026-12-18 | ECON-001 | IN_ARBEIT → IN_PRUEFUNG | Alle Halbierungsgrenzen, Emissionsende und 46-%-Reserve-Rundung atomgenau geprüft; Register über zweite Halbierung und Emissionsende mit Replay. | Fachreview, Feldeingaben |
| 2026-12-18 | SCALE-001f | IN_ARBEIT | Native AQ7-Stapelbestätigung bindet Genesis, Registry-Konfiguration und Zuteilung. Test weist Laborsignaturen, falsche Chain und zu kleines Quorum ab. | Opt-in-Profil, Ledger und P2P |
| 2026-12-18 | DOC-001a | IN_ARBEIT → IN_PRUEFUNG | Abnahmematrix aus TODO.md erzeugt; Abschlussbericht um belegte Ergebnisse zu ECON, ROT, POCC und VAULT ergänzt. | Testbericht nach Gesamtregression, Q7-Wiederanlaufbericht verlinken |
| 2026-12-18 | ROT-001e | neu: OFFEN | Bewerber aus der Genesis-Kohorte wartet unter F unbeschränkt, solange anderswo ein Gründer im Übergangsmandat sitzt; Test ergänzt. | Regelvergleich, Eigentümerentscheidung |
| 2026-12-18 | SCALE-001f | IN_ARBEIT | Genesis-Profil aktiviert Stapelprüfung in der Registry. Vergütungs- und Reserveabrechnung stimmen bei voller und teilweiser Lieferung mit Einzelbelegen überein. | Erzeugung, Peer-Abruf und Prozessabnahme |
| 2026-12-18 | POCC-001, VAULT-001b, VAULT-001c, ROT-001 | unverändert | CHANGELOG-Einträge für die Laborarbeiten nachgetragen; ROT-001 verweist auf ROT-001e. | – |
| 2026-12-18 | SCALE-001f | IN_ARBEIT | Node nimmt vollständig signierte Lieferstapel über den bestehenden Nachrichtenpfad an. SQLite-Neustart, Vorschlag, Scope-Löschung und verifizierte Abrechnung geprüft. | Automatische Sammlung, Teilnachrichten und Prozessprüfung |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Veraltete Prüfsumme von tests/heal/test_operational.py in HEAL-SHA256SUMS korrigiert; Manifesttest wieder grün. | – |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Werkzeug tools/heal/heal_sums.py (write/check) für HEAL-SHA256SUMS; ledger.py-Prüfsumme nach 33cbeb5 korrigiert; Schritt in die Commit-Reihenfolge aufgenommen. | – |
| 2026-12-18 | Q7-003b | IN_ARBEIT | Die durch AQ7-Partitionssimulation reproduzierte Ausnahme in der Übergangsdiagnose behoben. Regionale Defizitwerte und Rückkehr eines Sitzes für 28 und 56 Sitze geprüft. | Wiederanlaufmessreihen auswerten |
| 2026-12-18 | SCALE-001i, SCALE-001d | IN_ARBEIT | Adress- und Portplanung für 112 Guardians und zwei Full Nodes geprüft. Mit echten Deklarationen überschreitet der kanonische Genesis-Fingerprint-Eingang ab 84 der geprüften Sitze das 2-MiB-Limit. | Genesis-Datenpfad, Mehrprozessmessung und Pufferanpassung |
| 2026-12-18 | SCALE-001f | IN_ARBEIT | 30 Prozesse zertifizierten und vergüteten zwei Lieferungen aus einem an genau einen Full Node eingereichten Stapel. 199.270 statt 384.945 Byte. | Automatische Unterschriftensammlung und Teilnachrichten |
| 2026-12-18 | SCALE-001d | IN_PRUEFUNG | AQ7-Genesis-Fingerprint inkrementell je Deklaration berechnet. Kanonischer Hash bei 28 und 84 Sitzen verglichen; Nachrichtengröße weiterhin begrenzt. | Große Genesis-Dateien laden und transportieren |
| 2026-12-18 | Q7-001 | IN_ARBEIT | Fehlerbudget je geplanter Geometrie 28 … 840 exakt hergeleitet: kombiniertes Budget, Restbudget g_k nach k Regionsausfällen, byzantinische Regionen B_k = 2T − N − kn. | Statusmatrix bewiesen/geprüft/offen, Bericht |
| 2026-12-18 | POCC-001 | IN_ARBEIT | Probe gewählt: 4 s Vorlauf, 20 s Messfenster, 30 ‰ Gruppentoleranz, 15 MB je Einheit; Überanspruch 3,1 % statt 17 %. research/v32/SHA256SUMS für economics.json und rot_horizon.json nachgezogen. | WAN-Messung, S0-Entscheidung |
| 2026-12-18 | Q7-001a | IN_ARBEIT | TLA+-Modelle angelegt: Protokoll mit Epochenwechsel, konkurrierenden Nachfolgern und Partitionen (Apalache, induktive Invariante) und Stillstand/Wiederanlauf (TLC, erster Lauf ohne Verletzung). Erster Apalache-Entwurf war zu langsam und wurde umgebaut. | Induktionsschritte, Gegenproben, TLC-Konfigurationen |
| 2026-12-18 | Q7-002 | IN_PRUEFUNG | Korrelierte Ausfälle nach Zone, Region, Anbieter und Betreiber für 28 … 840 Sitze modelliert; Empfindlichkeitstabellen für Verfügbarkeit und Sicherheit. Infrastrukturkonzentration und Dreierzonen begrenzen, nicht die Sitzzahl. | Zweitprüfung, Messwerte, Durchsetzung der Obergrenzen |
| 2026-12-18 | Q7-001a | IN_ARBEIT | Protokollmodell auf skalare Variablen je Region umgestellt (funktionswertiger Entwurf: Apalache-Typprüfung und SMT zu langsam), Z3-Satz „drei ganze Regionen blockieren“ ergänzt, TLC-Läufer für Stillstand und Wiederanlauf. Manifest des vorigen Commits enthielt eine ungestagte Datei, hier korrigiert. | Induktionsschritte je Geometriepaar, TLC-Läufe |
| 2026-12-18 | Q7-001a | IN_ARBEIT | Apalache: Invariante nur nach dem Schritt und als eine Bedingung prüfen (303 Teilbedingungen je Übergang waren zu langsam); TLC-Auswertung erkennt Lebendigkeitsverletzungen der aktuellen TLC-Ausgabe. MATHEMATICAL_PROOFS.md verweist auf die Z3-Beweise. | Induktionsschritte, Bericht |
| 2026-12-18 | Q7-001a | IN_ARBEIT | TLC für 28 Sitze: vier Ausfallvektoren mit Quorum werden nach Wiedervereinigung final, drei ohne Quorum stehen sicher (Invariante hält, Lebendigkeit wie erwartet verletzt). Bericht FORMAL_VERIFICATION.md angelegt. | Apalache-Induktionsschritte |
| 2026-12-18 | Q7-005, Q7-001b | neu: OFFEN | Befunde aus Q7-002 (Anbieter- und Zonenobergrenzen) und Grenzen des Protokollmodells aus Q7-001a als eigene Aufgaben angelegt. | Entscheidung zu Obergrenzen, Modellerweiterung |
| 2026-12-18 | Q7-001a | IN_ARBEIT | Apalache: Gegenproben mit 2T − N byzantinischen Sitzen (alte Konfiguration) und mit drei byzantinischen Regionen finden Konflikte; Induktionsschritt „byzantinisch in zwei Regionen“ 28 → 56 hielt. Erhaltung und Nichtnegativität als je eine Prüfbedingung gruppiert, weil 300 triviale Bedingungen je Übergang die Laufzeit bestimmten; Läufe mit dem neuen Stand wiederholt. | Induktionsschritte 28 → 56, 560 → 840 |
| 2026-12-18 | Q7-001, Q7-001a | IN_ARBEIT → IN_PRUEFUNG | Apalache-Induktion für 28 → 56, 56 → 28, 560 → 840 (Byzantinerschranke und zwei Regionen) hält, Gegenproben finden Konflikte; Bericht FORMAL_VERIFICATION.md mit Statusmatrix bewiesen/begrenzt geprüft/offen. | Zweitprüfung, weitere Geometriepaare, Q7-001b |
| 2026-12-18 | RELEASE-001f | EXTERN → ERLEDIGT | Eigentümer wählt eine freie Lizenz mit Patentklausel: Apache-2.0. LICENSE und NOTICE angelegt; LICENSE-DECISION.md, README, CONTRIBUTING, ROADMAP G10, RELEASE_CHECKLIST und pyproject.toml angepasst; Wheel trägt License-Expression Apache-2.0. MIT wegen fehlender Patentklausel verworfen. | – |
| 2026-12-18 | RELEASE-001g, DOC-002, WEB-001, RELEASE-001c | neu: IN_PRUEFUNG | Secret-Scan der Historie ohne echte Treffer; README und Dokumentationsindex neu; englisches Whitepaper (Web und PDF) mit Build; statische Informationsseite DE/EN ohne Tracking; Lizenzangabe in KNOWN_LIMITATIONS korrigiert | Review durch Eigentümer, Repository öffentlich schalten, Hosting und Veröffentlichung |
| 2026-12-18 | DOC-002 | IN_PRUEFUNG | PDF-Fassung als LaTeX-Paper neu gesetzt (11 Seiten, Satz/Beweis, Abbildungen, Literatur); Build über latexmk | Review durch Eigentümer |
| 2026-12-18 | BASE-001g | neu: ERLEDIGT | Profiltest leitet AQ7-Profile aus `AQ7_PROFILES` ab; Stapelprofil wurde fälschlich als Dual-Profil geprüft | – |
| 2026-12-18 | DOC-003 | neu: IN_ARBEIT | Regeln zweisprachig; englische Fassungen für docs/v32 und docs/v32/aq7 | heal, v31, v028, research/v32, README |
| 2026-12-18 | DOC-003 | IN_ARBEIT → IN_PRUEFUNG | englische Fassungen auch für docs/heal, docs/v31, docs/v028 und research/v32 (insgesamt 44); Dokumentationsindex und README auf die englischen Fassungen umgestellt | Durchsicht durch Eigentümer |
| 2026-12-18 | SCALE-001d | IN_PRUEFUNG | Große AQ7-Genesis lässt sich in begrenzten Deklarationszeilen speichern und am selben Fingerprint laden. 84-Sitze-Datei, falscher Pin, Abbruch und zusätzliche Daten geprüft. | Mehrprozessstart, API und Wallet-Abruf |
| 2026-12-18 | Q7-003b | ERLEDIGT | Beide Profile pausieren bei acht Ausfällen und laufen in jeweils drei Wiederholungen nach Rückkehr eines Sitzes weiter. Beide 14/14-Partitionen heilen mit übereinstimmenden zertifizierten Verläufen. | – |
| 2026-12-18 | SCALE-001d | IN_PRUEFUNG | Genesis-API liefert bei großen AQ7-Dateien einen Kopf und Seiten mit höchstens 16 Deklarationen. 84-Sitze-Abruf bleibt je Antwort unter 2 MiB und rekonstruiert den vollständigen Fingerprint. | Wallet-Abruf und Mehrprozessmessung |
| 2026-12-18 | SCALE-001d | IN_PRUEFUNG | Wallet lädt 84 Deklarationen von einem echten lokalen Daemon, prüft Fingerprint vor atomarer Dateiübernahme und verwirft falsche Seiten oder abgebrochene Cache-Schreibvorgänge. | Mehrprozess-Konsens und UI bei großen Geometrien |
| 2026-12-18 | SCALE-001h | IN_ARBEIT | Native AQ7-Registry-COMMIT-Zertifikate über begrenzte Teile rekonstruiert und vom eigentlichen Quorumprüfer verifiziert. Wiederverbindung nach Abbruch mit 336 Signaturen geprüft. | omuntad-Integration und Prozessprüfung |
| 2026-12-18 | SCALE-001i | IN_ARBEIT | 84-Sitze-Probe dokumentiert Startgrenze im Vier-CPU-Labor. Probe stoppt jetzt nach verfehlter Startfrist und signalisiert alle Daemons vor der gemeinsamen Wartefrist. | Wiederholung mit kontrollierter Last und Pufferdiagnose |
| 2026-12-18 | SCALE-001h | IN_ARBEIT | Je Aussage und Runde sind zwei parallele Zertifikatsabrufe erlaubt. Eine dritte Quelle wartet auf Abschluss oder Abbruch; Speicher wächst damit linear zur Zertifikatsgröße. | Teilabruf nach Abbruch und Daemon-Routing |
| 2026-12-18 | SCALE-001h | IN_ARBEIT | Native Registry-Zertifikate nach Verbindungsabbruch ab dem ersten fehlenden Teil abgerufen. Abweichendes Wiederholungsangebot abgewiesen, vollständiges Quorum nach Zusammenbau geprüft. | omuntad-Routing und Prozessprüfung |
| 2026-12-18 | SCALE-001f | IN_ARBEIT | Collector sammelt pro Lieferstapel je Sitz eine gültige Bestätigung. AQ7-Regionalzähler werden inkrementell gepflegt und treffen dieselbe Entscheidung wie die Registry. | Automatische Angebote und Antworten im Node |
| 2026-12-18 | SCALE-001f | IN_ARBEIT | omuntad sammelt Lieferbestätigungen automatisch. Guardians bestätigen nur selbst beobachtete Fragmente. 28 Guardians und zwei Full Nodes nahmen einen automatisch signierten Stapel mit beiden Lieferungen in Schritt 1 auf. | Wiederholbare Probe, Fallback-Last und Teilnachrichten |
| 2026-12-18 | BASE-001g | ERLEDIGT | Nach Integration von v32-pocc prüft der AQ7-Profiltest die Regel aller registrierten AQ7-Profile einschließlich des neuen Profils. | – |
| 2026-12-18 | POCC-002 | neu: IN_ARBEIT | Genesis-Profil `v32-pocc`: Ticket-/Plotbindung, chiapos-Prüfung in jeder Replik, Antwortfrist, zugewiesene Bandbreitenprober, Haushaltsdeckel, PoCC-Qualifikation, gewichtete Guardian-Verlosung, eigene Genesis-Kohorte; 18 Registry-Tests. | Simulationen, Mehrprozesslauf, Doku |
| 2026-12-18 | POCC-002 | IN_ARBEIT | Mehrprozesslauf mit Prober-, Relay- und Prover-Prozessen durch die Registry: ehrliche Mitglieder je eine Einheit, Sybil-Gruppen hinter einem Uplink keine; getrennte Fenster vervielfachen einen Uplink. | Simulationen, Doku |
| 2026-12-18 | SCALE-001f | IN_ARBEIT | Reproduzierbare Mehrprozessprobe mit automatischer Sammlung vergütet zwei Lieferungen. 19 Bestätigungen, 139.591 Byte, übereinstimmende Historie und atomgenaue Geldmenge. | Fallback, Neustart und Teilnachrichten |
| 2026-12-18 | ROT-001e | OFFEN → IN_PRUEFUNG | Eigene Genesis-Kohorte im Simulator und im Profil v32-pocc; gegen F mit identischen Kriterien verglichen: früher Bewerber wartet 0 Wahlen, 308 Sitze längste offene Wartezeit 503 statt 32.255 Wahlen. | Eigentümerentscheidung |
| 2026-12-18 | SCALE-001f | IN_ARBEIT | Im Stapelprofil verlangt die erste rechtzeitige Fragmentlieferung keine Einzelbestätigung. Der Wiederholungsversuch aktiviert den Altpfad. Tests prüfen beide Nachrichtenformen und tatsächlichen Fragmentbesitz. | Mehrprozess-Fallback messen und Teilnachrichten anbinden |
| 2026-12-18 | SCALE-001i | IN_ARBEIT | AQ7-Collector reserviert pro Instanz und berechtigtem Sitz höchstens einen Eintrag für gültige Registry-COMMIT-Stimmen. Bei 56, 84 und 112 Sitzen entstehen Zertifikate ohne Neuzustellung. | Mehrprozessmessung unter kontrollierter Last |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Dateiindex und einzeln prüfbare Merkle-Pfade für ein Fragment über 65 MiB geprüft. Falsche Daten, vertauschte Positionen, unpassende Pfade und unvollständige Dateien werden abgewiesen. | Layout-Signatur, Node-Abruf und Prozessabnahme |
| 2026-12-18 | BASE-001d | IN_PRUEFUNG | Vollständige Zwischenregression auf 1e00f7c mit 2.027 bestandenen Tests, einem tmpfs-Skip und 30/30 E2E-Schritten. Beide Manifeste und TODO geprüft. | Auf dem tatsächlichen Endstand wiederholen |
| 2026-12-18 | POCC-002 | IN_ARBEIT → IN_PRUEFUNG | Angriffssimulationen und Auswertung SYBIL_RESISTANCE (DE/EN): proportional, Aufteilen neutral, Eigenhandel und Wechselgruppen wirkungslos; Grenzen Douceur, Prüfervertrauen, Prüferkapazität, GPU-Neuberechnung. | S0-Entscheidung, POCC-002a–d |
| 2026-12-18 | SYBIL-001 | OFFEN → IN_PRUEFUNG | Kosten je Identität an Plot und Upload gebunden, Grenze (Douceur, proportionaler Vorteil) mit Simulationen und Mehrprozesslauf dokumentiert. | externe Prüfung, Feldkosten |
| 2026-12-18 | POCC-002a, POCC-002b, POCC-002c, POCC-002d | neu: OFFEN | Offene Punkte aus der Sybil-Auswertung: mehrere Prüfer, Prüferkapazität, kurze Antwortfrist und komprimierte Plots, Beacon ohne Leiter-Einfluss. | – |
| 2026-12-18 | SCALE-001i | IN_ARBEIT | Puffer überholter Instanzen geben ihre belegten Plätze frei. Regression deckt beide Pufferbereiche ab. Eine 56-Sitze-Probe erreichte auf 57 Ledgern einen Schritt, verfehlte aber das Startkriterium von drei Schritten. | Mehrprozessmessung mit kontrollierter Last |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Versioniertes Heal-Layout bindet je Region einen Stück-Merkle-Root an den Snapshot-Pin. Lokale Erzeugung prüft zugleich den Codec-Digest. Altformat behält seine Grenze; neues Layout prüft Metadaten über 64 MiB separat. | Node-Transport und begrenzter Snapshot-Import |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Node-Recovery verwendet einen festen SQLite-Kandidaten. Neuversuch räumt verwaiste Datenbankdateien auf und behält verifizierte Fragmentstücke. | Neuer Stücktransport und begrenzter Snapshot-Import |
| 2026-12-18 | HEAL-001d | IN_ARBEIT | Beim Neustart dekodiert der Ledger gespeicherte Coin-Entscheidungen einzeln. Snapshot-Test vergleicht den Endzustand mit vollständigem Replay und prüft die schrittweise Verarbeitung. | Vollständiger Belegtransport und Größenmessungen |
| 2026-12-18 | HEAL-001c | OFFEN → IN_ARBEIT | Prozessprobe verlangt für Fall 4 einen ausgewählten Checkpoint vor dem Abbruch. Finalisierung unter Quorumverlust in Fall 6 führt jetzt zum Fehler. | Wiederholung auf dem Endstand |
| 2026-12-18 | HEAL-001d | IN_ARBEIT | Beim Replay sortiert SQLite nur Zeilen-IDs und lädt die Zertifikate danach einzeln. Reihenfolge und Verifikation bleiben erhalten. | Rohmessungen belegen, Belegtransport integrieren |
| 2026-12-18 | HEAL-001d | IN_ARBEIT | 1.024 verkettete Zahlungen mit echten Signaturen verglichen. Median-Spitzen-RSS 68.244 auf 67.712 KiB, Wiederanlauf 1,932 auf 2,146 s, gleicher Registry-Kopf und Coin-Präfix bei erhaltener Geldmenge. | Große Snapshots und Netzwerk-Recovery messen |
| 2026-12-18 | BASE-001h | neu: ERLEDIGT | Legacy-PoEA-Test wartet auf Quarantäne und Ledger-Fortschritt vor Neustart. CI-Log belegt das Eintreffen des Belegs vor dem zertifizierten Datensatz. | CI-Endstand unter BASE-001d |
| 2026-12-18 | HEAL-001c | IN_ARBEIT | 29-Prozess-Probe auf 1ebadf8: acht Recovery-Jobs in 31,27 s, kein Fortschritt unter Quorumverlust, gleicher zertifizierter Schritt 31 und gleiche Geldmenge nach Konvergenz. Eine Zwischenstichprobe nach Fall 4 war vorübergehend unausgeglichen. | Matrix und Diagnose der Zwischenstichprobe |
| 2026-12-18 | HEAL-001c | IN_ARBEIT | Diagnose erfasst je Knoten eine Geldmengenprobe mit Differenz in Atomen. Stichprobe und aggregierte Kennzahlen verwenden dieselben API-Antworten. | Wiederholung mit Diagnose und vollständige Matrix |
| 2026-12-18 | HEAL-001d | IN_ARBEIT | Snapshot-Import gibt den ersten geprüften Ledger und das dekodierte Dokument vor dem unabhängigen Replay frei. Zustandsvergleich bleibt erhalten. | Vollständigen Import und Prozess-RAM messen |
| 2026-12-18 | HEAL-001c | IN_ARBEIT | Diagnose auf b48e95a isoliert die Zwischenabweichung auf acht restaurierte Ledger mit jeweils 30.000 zusätzlichen Atomen in der lokalen Bilanz. Bei Schritt 20 stimmen alle 29 Bilanzen wieder überein. | Ursache und vollständige Matrix |
| 2026-12-18 | HEAL-001c | IN_ARBEIT | Reproduktion: Registry übernimmt eine Gebühr, bevor der zugehörige Coin-Datensatz eintrifft. Empfang verifizierter Registry-Seiten übernimmt nun die eingebetteten Coin-Zertifikate. Test prüft fehlenden Eltern-Datensatz und Neustart. | Prozessprobe und vollständige Matrix |
| 2026-12-18 | HEAL-001d | IN_ARBEIT | Snapshot-Import mit 1.024 echt signierten Zahlungen und separatem Replay je Lauf gemessen. Median-Spitzen-RSS 108.356 auf 90.824 KiB, Medianzeit 9,132 auf 10,062 s, gleicher Zustand und gleiche Ledgergröße. | Große Snapshots und Netzwerk-Recovery messen |
| 2026-12-18 | HEAL-001c | IN_ARBEIT | Fragmentierte Registry-Datensätze übernehmen eingebettete Coin-Zertifikate wie reguläre Seiten. Regression prüft beide Wege. Nachlauf des ersten Fixes belegt eine verbleibende vorübergehende Abweichung auf einem Guardian. | Neue Prozessprobe und vollständige Matrix |
| 2026-12-18 | DOC-001a | IN_PRUEFUNG | Abschlussbericht verlinkt die Q7-Prozessbelege und dokumentiert den Prüfstand mit Recovery-, Skalierungs- und RAM-Messungen. Abnahmematrix aus TODO neu erzeugt. | Endregression und Review |
| 2026-12-18 | POCC-002 | IN_PRUEFUNG | Eigentümerentscheidung: S0 = ein k32-Plot (≈ 97,5 GiB) für v32-pocc bestätigt. | POCC-002a–d |
| 2026-12-18 | HEAL-001c | IN_ARBEIT | Erneute Störprobe auf 6b0a41d: acht Ledger in 31,65 s wiederhergestellt. Auf allen 29 Knoten waren die erste und letzte Stichprobe ausgeglichen. | Weitere Regionspaare und vollständige Matrix |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Fragmentempfang prüft das Limit vor der Belegung. Ein abgelehnter Abruf verändert weder Puffer noch Dateisystem. Bereits begonnene Übertragungen laufen am Limit weiter. | Abgebrochene Übertragungen zuverlässig freigeben |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Leerlaufbereinigung gibt nach 15 Minuten unvollständige Dateien und Abrufplätze frei. Regression schützt laufende und jüngst aktive Schreibvorgänge. | Verwaiste Dateien nach Neustart erkennen, Teilnachweise anbinden |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Beim Neustart entfernt der Node verwaiste Upload-Dateien anhand ihres festen Namensformats. Prüfbare Recovery-Downloads bleiben auf der Platte. | Teilnachweise und begrenzte Snapshot-Dekodierung |
| 2026-12-18 | POCC-002a | IN_PRUEFUNG | Mehrere Prüfer je Gruppe mit Mehrheitswert in Registry und Mehrprozesslauf; ein bösartiger Prüfer von drei wirkungslos | Prüfermehrheit bleibt Annahme; WAN offen |
| 2026-12-18 | SCALE-001h | IN_ARBEIT | Nativer Registry-Abruf schreibt je Teil nur neue Nutzdaten. Rechnerischer Schreibaufwand am 2-MiB-Limit 14 auf 1,75 MiB zuzüglich Metadaten. Test prüft Wiederaufnahme mit beschädigtem Teil. | Geteilte native Zertifikate oberhalb des Rahmenlimits |
| 2026-12-18 | SCALE-001i | IN_ARBEIT | Node räumt Fragmentpuffer bei Wechsel auf reguläre Registry-Seiten und vor dem Wiederanlauf anhand des zertifizierten Cursors auf. | Weitere Mehrprozessmessungen |
| 2026-12-18 | SCALE-001i | IN_ARBEIT | Beim Neustart liest der Registry-Abruf nur begrenzte Metadaten und Nutzdaten ein. Tests weisen ungültige Stückindizes und übergroße Ablagedateien ab. | Weitere Mehrprozessmessungen |
| 2026-12-18 | SCALE-001h | IN_ARBEIT | Beim Quellenwechsel bindet der native Registry-Abruf weitere Stücke an das ursprüngliche Manifest. Abweichende Metadaten unter demselben Objekt-Digest werden zurückgewiesen. | Native Zertifikate oberhalb des Rahmenlimits übertragen |
| 2026-12-18 | PAY-001d | IN_PRUEFUNG | Genesis-Rotationsprofil mit signierter Quittung über zwei SQLite-Neustarts geprüft. Späte Wiederholung und Runde ohne neue Leistung zahlen nichts. 54/46, Poolwechsel, Geldmenge stimmen. | Aufgabenbasierte Amtsdauer, Wallet und Reservefreigabe |
| 2026-12-18 | BASE-001d, BASE-001i | IN_PRUEFUNG | Vollständiger Lauf auf c3c2c11: 2.061 bestanden, ein tmpfs-Skip, eine PoCC-Abweichung. E2E 30/30. Fünf PoCC-Fälle auf 3a730f5 gezielt grün. | Gesamtlauf des aktuellen Stands unter vergleichbarer Last |
| 2026-12-18 | PAY-001b | OFFEN → ERLEDIGT | Signierter Laborpfad vom Fragment zur Wallet: 432.000.000 Atome in Registry-Eintrag 6 und 368.000.000 Atome in Eintrag 9 nach Freigabe. Wallet und Node stimmen atomgenau überein. | Mehrrechner- und Dauerläufe separat |
| 2026-12-18 | PAY-001a | IN_PRUEFUNG → ERLEDIGT | Guardian und getrenntes Dienstkonto erhalten je die passende Vergütung an dieselbe Wallet-Adresse. Doppelte Quittung und wiederholter Claim abgewiesen, keine Vergütung ohne Lieferung. | – |
| 2026-12-18 | PAY-001f | IN_PRUEFUNG | Registry verwendet pro Runde eine gemeinsame Zuweisung für signierte Lieferungen. Tests im vollen Pool zählen einen Aufruf und prüfen die unveränderte Bilanz im unabhängigen Replay. | Laufzeit nach Poolgröße messen |
| 2026-12-18 | PAY-001f | IN_PRUEFUNG | Dynamische Custody-Auswahl nutzt den zertifiziert sortierten Dienstpool. Vier Aufgaben benötigen vier indizierte Lesezugriffe, im Test identische Aufgaben-Digests und Empfänger. | Laufzeitvergleich mit wachsenden Pools |
| 2026-12-18 | PAY-001f | IN_PRUEFUNG | Reale Registry-Auswahl mit synthetischem Pool verglichen. 65.536 aktive Konten: 12.926,99 auf 36,66 µs im Median. Zuweisungs-Digests stimmen je Größe überein. | Registrierung und Mehrprozessbetrieb separat messen |
| 2026-12-18 | PAY-001f, SCALE-001f | IN_PRUEFUNG / IN_ARBEIT | 30 Prozesse mit indizierter Zuweisung vergüten zwei automatisch gelieferte Fragmente. 20 Bestätigungen, 146.222 Byte, übereinstimmende Historie und erhaltene Geldmenge. | Größere Netze, Neustart und Teilnachrichten |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Node prüft lokale Fragmentdateien mit begrenztem Lesepuffer und unverändertem SHA3-384-Digest. Test prüft beschädigtes installiertes Fragment. | Dateibasierte Reparatur und neues Stückformat |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Reparatur aus derselben Region lädt auf Platte und verwendet vorhandene Stücke beim Quellenwechsel weiter. Das vollständig verifizierte Fragment wird atomar installiert. | Prozessprobe, speicherbegrenzte Querreparatur und neues Stückformat |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Node-Reparatur aus fünf Regionen rekonstruiert nur das Ziel in eine Datei. Tests prüfen Daten- und Paritätsfragmente, beide Codes und beschädigte Quellen. | Schnelle MSR-Reparatur ebenfalls dateibasiert machen |
| 2026-12-18 | BASE-001d, BASE-001i | IN_PRUEFUNG | Gesamtlauf mit POCC-002a auf 50ed506: 2.079 bestanden, ein tmpfs-Skip, erneut PoCC-Abweichung bei inflate-sybil. E2E 30/30. | Einzelraten, Schwellabstand und Gesamtgrenze nachmessen |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Datei-Rekonstruktion für die Fünf-Fragmente-Reparatur im Node abgeschlossen. 42 gezielte Tests und 30 v19-Abnahmeschritte bestanden. | Schnelle MSR-Reparatur und Wiederholung der Prozessmatrix |
| 2026-12-18 | POCC-002d | IN_PRUEFUNG | Commit-Reveal-Wert für Verlosung und Prüfer, Schlüssel je Kandidat, Sperre für Zurückhalter; Grinding alt gegen neu gemessen | Zurückhalte-Vorteil (POCC-002e) |
| 2026-12-18 | POCC-002e | OFFEN | Neue Aufgabe: Zurückhalte-Vorteil im Commit-Reveal-Beacon (gemessen in POCC-002d). | VDF/Schwellenverfahren bewerten |
| 2026-12-18 | HEAL-001c | IN_ARBEIT | 29-Prozess-Probe Fall 7 reparierte alle fünf Fragmente. Zwei Regionskopien à 390.272 Byte, drei MSR-Reparaturen à 1.170.816 Byte. Abschließende Historie und Geldmenge stimmen überein. | Vollständige Matrix |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Schnelle MSR-Reparatur prüft sechs dateibasierte Halbstücke und rekonstruiert ein Zielfragment in beschränkten Streifen. Referenzvergleich und beschädigter Helfer getestet. | Prozessprobe der file-basierten Reparaturen und neues Stückformat |
| 2026-12-18 | HEAL-001c | IN_ARBEIT | Prozessprobe verlangt für Fall 7 Reparatur aller fünf beschädigten Halter. Die Variante mit zusätzlichem Helferausfall erwartet den dateibasierten Fünf-Fragmente-Pfad. | Prozesslauf beider Varianten und vollständige Matrix |
| 2026-12-18 | HEAL-001b | IN_ARBEIT | Halter synchronisieren die verifizierte Fragmentdatei und Zielverzeichnisse vor der Speicherquittung. Test prüft die Reihenfolge nach der atomaren Installation. | Neue Stücklayouts im Node und begrenzte Snapshot-Dekodierung |
| 2026-12-18 | POCC-002a | IN_PRUEFUNG | Übergabe für die parallele PoCC-Arbeit: Abweichung in inflate-sybil auf 50ed506 und fehlende Durchsatzmessung unter BASE-001i verlinkt. | Prober-Messwerte und Aggregat im selben Lauf erfassen |
| 2026-12-18 | RELEASE-001b | OFFEN → IN_PRUEFUNG | Zwei getrennte Python-Paketbuilds ergeben nach deterministischer Archivierung identische Wheels und Quellarchive. Build-Abhängigkeiten mit SHA256 fixiert. | Laufzeit- und Container-Artefakte sowie unabhängige Rechner |
| 2026-12-18 | HEAL-001c | IN_ARBEIT | Reale 29-Prozess-Proben bestätigen die dateibasierte MSR-Reparatur und den Fünf-Fragmente-Pfad bei zusätzlichem Helferausfall. Alle beschädigten Halter repariert und gemeinsame Geldmengenbilanz. | Vollständige 21-Paar-Matrix |
| 2026-12-18 | RELEASE-001b | IN_PRUEFUNG | CPython-3.12-Laufzeitpakete für Linux x86-64/AArch64 und macOS arm64 auf Version und SHA256 fixiert. Download für alle Ziele verifiziert, Installation und ML-DSA-65 auf Linux x86-64 bestanden. | Hardwareläufe und reproduzierbare Container |
| 2026-12-18 | SCALE-001d | IN_PRUEFUNG → ERLEDIGT | Aktuelles Grenzinventar für Genesis, Transport, Heal, Konsenspuffer und Oberfläche in beiden Sprachfassungen abgeglichen. Der lokale 84-Sitze-Genesis-Abruf ist dokumentiert. | Mehrprozess-Freigabe, Puffer und UI in SCALE-001g, SCALE-001i und UX-001 |
| 2026-12-20 | WAN-003 | IN_ARBEIT | Archivverweise und vollständige Belegprüfung mit 104 Zahlungen sowie Altclient-Ablehnung getestet. | Generalprobe mit 28 Guardians und koordinierte Aktivierung. |
| 2026-12-20 | WAN-003 | IN_ARBEIT | 48 Stunden Schutz vor Inaktivitätsausschluss und signierter Wiedereintritt für bestehende Servicekonten im Archivprofil geprüft. | Live-Übergabe und späteres Aufholen. |
| 2026-12-20 | WAN-003 | IN_ARBEIT | Live-Übergabe und Schonfrist dokumentiert, 104 lokal vorhandene Transaktionen ohne Einzelabrufe erneut geprüft. | Wallet-Zahlung und Langzeitbeobachtung. |
| 2026-12-20 | WAN-003 | IN_ARBEIT | Zweiten Bootstrap mit authentifizierten Registerabrufen und Abgleich der 104 Coin-Entscheidungen geprüft. | Dauerlast und neue Wallet-Zahlung. |
| 2026-12-20 | WAN-003 | IN_ARBEIT | Automatische Kandidatur mit separatem Journal und Auszahlungsregel geprüft. Inaktive Testnetzänderung für Alter und Aufnahmegruppen im Registertest bis zur Sitzübergabe verifiziert. | Koordinierte Freigabe und WAN-Wahl ausstehend. |
| 2026-12-20 | POCC-001 | IN_ARBEIT | Import des Probenmoduls für macOS-Spawn korrigiert und fehlenden Testimport wiederhergestellt. | WAN-Messungen bleiben offen. |
| 2026-12-20 | WAN-003 | IN_ARBEIT | Stichtag 176 für 288 Mitgliedsrunden und Trennung der Startgruppe vor Wahl 180 festgelegt. | Registervergleich nach Aktivierung und spätere Sitzübergabe offen. |
