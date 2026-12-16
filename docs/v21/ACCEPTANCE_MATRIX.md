# Nachverfolgung

## Matrix 1 · ursprüngliche Abnahmekriterien

| Quelle | Zuordnung | Befund |
|---|---|---|
| MASTER_V20.txt | angeforderte ursprüngliche 23 IDs | nicht rekonstruierbar |
| Vorliegende Vorgeschichte | nummerierte Abschnitte im deutschen Auftrag | mehrere Listen mit erneut beginnender Nummerierung, keine eindeutige 23er-Liste |
| Frühere Testberichte | A01–S03 und 30 Prozessschritte | eigenständige Legenden, keine Ersatznummerierung |

Die Suche im vorhandenen Repository und im gelieferten deutschen Mastertext
ergab keine Liste mit diesen 23 IDs. ASSIGNMENT.txt verlangt sie, enthält sie
aber nicht. Die erste Matrix bleibt bis zum Vorliegen dieser Quelle offen.

## Matrix 2 · Befunde aus v0.20

Die unveränderte [frühere Gesamttabelle](../v20/TEST_REPORT.md) enthält
alle A01–S03. Nachfolgend stehen die konkret erneut beauftragten offenen Befunde.

| ID | Stand | Überprüfung und Grenze |
|---|---|---|
| B03 | bestanden im Nachrichtenlauf | 48 Inputs, fehlende Entscheidung, Refund und Kind, Teilseiten, zwei SQLite-Neustarts, test_refund_across_incomplete_peers_and_two_restarts |
| C03 | teilweise | test_oversized_history_stops_at_cursor und HTTP 413, keine Rekonstruktion übergroßer Einzelobjekte |
| D03 | teilweise | traffic.jsonl, restartfähige Receipts, test_observed_original_across_restart für drei Phasen, begrenzte Historie |
| G03 | teilweise | coverage.json, eigener statischer Abgleich über 1546 Schritte, keine wechselnden Sitze |
| H03 | teilweise | Aufgaben aus zertifiziertem Kopf, keine manipulationssichere Zufallsquelle |
| I02 | Gegenbeispiel bestätigt | proofs.json, korrekt geratene Ergebnisse nicht unterscheidbar |
| I03 | teilweise | reale Fragmente und Käuferstudie, physischer Ursprung offen |
| J03 | teilweise | gossip.json, 1500 HTTP-Meldungen und Einzug auf fünf Prozessen, keine WAN-Messung |
| K03 | teilweise | test_delayed_evidence_after_retirement_and_censorship, keine offene Erweiterung |
| M03 | teilweise | economics.csv, keine Feldkosten |
| N03 | teilweise | identities.csv, kein Alias-Orakel |
| O02 | teilweise | coverage.json, 6060 von 6168, keine unabhängige Verfügbarkeit |
| O03 | offen | lokale Einwilligung und review, keine Aufnahme |
| P03 | offen | Freeze-Studie und getrennte Prozessgruppen, kein Live-Wechsel |
| Q03 | teilweise | online.json, offline.json, language.json, Detailtexte teilweise englisch |
| R02 | teilweise | 4 bis 25 mit gemeinsamem Kopf, 32/64 verfehlt, keine Pi-Messung |
| R03 | teilweise | soak.jsonl und traffic.jsonl, noch keine Betriebswoche |

## Matrix 3 · Auftrag v0.21

| Abschnitt | Ergebnis und Primärbeleg |
|---|---|
| 0 | lokaler Baseline-Commit 634804e und OVERNIGHT_PROGRESS.md |
| 1 | zwei Rollen, neue Genesis, unveränderte Emissionskonstanten, tests/v21/test_network.py |
| 2 | die beiden vorstehenden Matrizen, Lücke der Ursprungsquelle |
| 3 | INDEPENDENT_WORK.md, proofs.py und Käuferstudie, physische Eigenleistung offen |
| 4 | PROTOCOL.md und Worker, echte disjunkte Bereiche, manipulationssichere Wahl und externe Nachfrage offen |
| 5 | SYBIL_RESISTANCE.md, offene Kundenverträge nur als Prototyp |
| 6 | ACCOUNTABILITY.md, GOSSIP.md, begrenzte Originale und zertifizierte Sanktion |
| 7 | GUARDIAN_QUALIFICATION.md, GUARDIAN_ELECTION.md, Tagesdaten teilweise modelliert |
| 8 | DYNAMIC_CONSENSUS.md, handoff.py, transition.json, Live-Wachstum gesperrt |
| 9 | ECONOMIC_SECURITY.md mit separatem Bedarfsmodell, keine wirtschaftliche Freigabe |
| 10 | WALLET.md, lokale Administration mit Chromium, GUI-Lücken ausgewiesen |
| 11 | PROXMOX.md und PERFORMANCE.md, Zielhardware nicht vorhanden |
| 12 | TEST_REPORT.md mit Messdaten, Fehlern und Zeitgrenzen |
| 13 | persistente Abhängigkeiten und Votes, SQLite-Fehlerinjektion, Shutdown, CI und Manifest |
| 14 | docs/v21, research/v21, tests/v21, tools/v21 und Quellarchiv |
| 15 | TEST_REPORT.md und sauberer Export, bekannte Grenzen separat |
| 16 | deutscher Ergebnisbericht und OPERATOR_GUIDE.md |
| 17 | lokale Commits, Wiederaufnahme dokumentiert, keine Cloud-Automation |
