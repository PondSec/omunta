# v0.21 Arbeitsjournal

Status: ACTIVE

Baseline 634804e sichert v0.20 auf dev, ausgehend von ef2471f. Keine externen Veröffentlichungen.
Seit 22:57 UTC läuft tools/v20/soak.py im bestehenden privaten v20-Labor, Protokoll /workspace/scratch/v21/soak.jsonl.
Auftrag in /workspace/attachments/458c6a08-4f07-4185-ae67-7032f4515faf/Eingefügter Text.txt.
Vor Wiederaufnahme git status, git log, laufende Prozesse und Logs unter /workspace/scratch/v21 prüfen.
Zeitfenster der Kontrolle bis 16.12.2026 09:00 Europe/Berlin. Cloud-Thread lokal nicht verfügbar.
Nächste Arbeit: Regression, historische Lieferungen, Qualifikationsbeobachtung, Modelle, Labor, Bericht und Export.
Kein automatischer Machtwechsel ohne sicheren Locktransfer. Keine Vergütung für reine Prüfergebnisse.

## Wiederaufnahme ohne Chat

Auftrag in ASSIGNMENT.txt vollständig lesen, MASTER_V20.txt und ../v20/TEST_REPORT.md ergänzen ihn.
Bestehendes lokales Repository /workspace/C3T_Cash, dev, keine Resets, kein Push, keine Käufe.
Zuerst git log -5, git status -sb, git diff, ps -eo pid,etime,comm, docker compose ls und
/workspace/scratch/v21 prüfen. Keine doppelte Entwicklung oder Tests starten. Bestehende
Labore und Volumes erhalten. .venv/bin/python -m pytest -q läuft seit 22:58 UTC als
Baseline mit Ausgabe in /workspace/scratch/v21/regression.log. Einzeltests unter tests/v21.
Zeitsteuerung prüft lokal nur Zustand, kein Zugriff auf externe Cloud-Zeitplanung.
Nach Quota-Unterbrechung nur bei ausreichendem Kontingent weiterarbeiten. Je Teilziel lokal committen.
Am Ende alle Ergebnisse dokumentieren, SHA256SUMS erneuern, aus git archive prüfen und auf Deutsch berichten.

## 23:05 UTC

Separate Genesis v21-custody, lokaler Dienstschlüssel, direkte Fragmente, Empfangsquorum,
Abrechnung und Beobachtungszähler integriert. Zweites Compose-Labor auf 8745/8750/8751/8760
erreichte vier von vier Lieferungen in Slot 2. B03 mit persistenter Abhängigkeit bestanden.
Erster Volltest 761 bestanden und ein Fehler bei ² in parse_amount, einzeln reproduziert,
ASCII-Prüfung ergänzt. 30/30 echte Prozessschritte. Kein Cloud-Scheduler, lokaler Beobachter
gestoppt. Nächste Schritte sind Browser, Buchhaltungsabgleich, Modelle und vollständiger Neulauf.

## 23:08 UTC

Gutschrift und Wallet-QR-Zahlung mit Browser erfolgreich. Separate Abrechnung für 14 zertifizierte Schritte
inklusive Gebühren abgeglichen. Eigene lokale Operatoroberfläche optional über operator_port, kein
privater Zugriff über Explorer. Größenlauf tools/v21/scale.py fortlaufend, bisher 4 bis 25 bestanden.
Nächster Schritt Browserprüfung der Verwaltung, Wirtschaft und Übergangsmodell.

## 23:14 UTC

Operatorlauf wiederholt, Claim bestätigt, nach Korrektur kein offener asyncio-Task im Log.
24 Zahlungen in drei Batches, vier Guardians gleichzeitig neu gestartet. Skalierung 32
ohne gemeinsamen Messpunkt innerhalb des ersten Zeitfensters. 64 erforderte eine
kleinere Auftragsgrenze, erneuter Test läuft. Modell prüft 19.079.424 Schnitte bei 16 Sitzen.
Zwei fehlerhafte von vier ergeben weiterhin Konflikte. Unabhängige Verfügbarkeit, echte
Nachfrage, Feldkosten und sichere automatische Aufnahme bleiben unbewiesen. Nächste Schritte
sind Stabilisierung, historische Beweise, Ressourcenmessung, Dokumentation und Export.

## 23:21 UTC

Größenläufe abgeschlossen. 32/64 erreichten das gemeinsame Prüfziel auch bei dünnerem
Netz nicht. Sehr hohe gleichzeitige CPU-Last, keine Freigabe. Alte Stimmen jetzt
bounded in observed_votes, signierte Übergangsberichte im Forschungsmodul.
SQLite-Schreibfehler vor Veröffentlichung des neuen Registry-Zustands abfangen.
Als Nächstes gezielter Abschlusslauf, neues Image, Manifest und sauberer Export.

## 23:22 UTC

Erster Integrationslauf 102 bestanden. Zusätzliche Käuferstudie begleicht
42 Testatome einmalig an einen freien Dienstanbieter, kein Stimmrecht.
Tests für SQLite-Abbruch und synchronisierte Register folgen im Abschlusslauf.
Keine neue Wallet auf bestehendem Volume anlegen, bestehende Testzahlung prüfen.

## 16.12.2026 07:35 UTC

Nach der Wiederaufnahme liefern 489 Stichproben des v20-Labors über 23189,57 Sekunden
keine lokale Bilanzabweichung und keinen Halt. Kein Nachweis für die Zeit nach 05:23 UTC.
Voriger Lauf 769 bestanden, ein historischer RPC-Fehler, isoliert reproduziert.
Instrumentierung misst ein inventory-Timeout bei 3,02 s. Der alte RPC validierte für
jeden Aufruf die komplette Historie erneut. Cache für bereits authentifizierte exakte
Präfixe mit Kontrolle auf geänderte Bytes ergänzt. Kein Quorum oder Zeitlimit gesenkt.
SQLite-Register der aktuellen Node auf 4 MiB Rohdaten-Cache mit SHA3-Index umgestellt.
Das v21-Labor ist für ein Upgrade mit erhaltenen Volumes angehalten, v20 läuft.
Volltest protokolliert nach /workspace/scratch/v21/regression-final.log.
Nächste Aktion Wiederanlauf der gespeicherten v21-Historie, neue Prüfung und Quellarchiv.

## 16.12.2026 07:47 UTC

786 Tests im vorigen Lauf bestanden, 30/30 Prozessschritte in 72 s.
Nach dem Neustart bestätigte full0 Schritt 1525 mit der früheren QR-Zahlung.
Nachrechnung über 1525 Schritte ohne Abweichung. Fortschritt bis Schritt 1546
beobachtet, danach ausschließlich eigenes v21-Labor gestoppt, Volumes erhalten.
ec33cfb Wallet-Sprachwahl, af8b4d8 Einzelclaims ohne Auszahlungsschlüssel
auf der Node, 1d1abe2 Überlappungsschutz und Ressourcen, a290342 alternative
Restatomrotation. Die Variante weighted-cursor benötigt eine neue Genesis.
Keine Änderung an laufenden Netzen. Browserprüfung cursor.json mit 0,01 Test-C3T.
32er-Test auch mit parallelen Abfragen verfehlt. Volltest des sauberen Exports
a290342 läuft in /workspace/scratch/v21/clean-regression.log. Keine zweite
Regression starten. Nächste Schritte Käuferablauf im Prozesslabor, Bericht,
Manifest, Git-Bundle und verifizierter Export.
