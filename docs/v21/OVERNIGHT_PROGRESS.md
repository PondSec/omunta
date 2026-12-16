# v0.21 Arbeitsjournal

Status: CHECKPOINT · Forschungsstand, offene Anforderungen in ACCEPTANCE_MATRIX.md

Baseline 634804e sichert v0.20 auf dev, ausgehend von ef2471f.
Kein automatischer Machtwechsel ohne sicheren Locktransfer. Keine Vergütung
für reine Prüfergebnisse. Die historischen Einträge weiter unten sind
Momentaufnahmen. Für den aktuellen Stand den letzten Eintrag lesen.

## Wiederaufnahme ohne Chat

Auftrag in ASSIGNMENT.txt vollständig lesen, MASTER_V20.txt und ../v20/TEST_REPORT.md ergänzen ihn.
Bestehendes lokales Repository /workspace/C3T_Cash, dev, keine Resets, kein Push, keine Käufe.
Zuerst git log -5, git status -sb, git diff, ps -eo pid,etime,comm, docker compose ls und
/workspace/scratch/v21 prüfen. Keine doppelte Entwicklung oder Tests starten. Bestehende
Labore und Volumes erhalten. Keine Cloud-Zeitplanung verfügbar, keine lokale CLI-Warteschlange.
Das gewünschte Zeitfenster endet am 16.12.2026 um 09:00 Europe/Berlin.
Neue Arbeit nur bei inaktivem früherem Lauf. Bereits bestandene Schritte nur
nach relevanten Änderungen wiederholen. Einzeltests unter tests/v21.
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

## 16.12.2026 07:54 UTC · Übergabe

Der saubere Export a290342 bestand 790 Tests in 350,95 s und 30/30
Prozessschritte in 68 s. Seitdem sind src und tests unverändert. Spätere
Laborskripte separat ausgeführt. f7d8d7d umfasst den Käufertransfer,
Beweisweiterleitung über die API und Abgleich aller 1546 Schritte mit
Tagesfenstern. coverage.json enthält die verifizierten Zähler. Der
Restatomvergleich late_epoch.py reproduziert die 24 unbezahlten Dienstschlüssel
und die Gegenvariante in echten signierten Registerschritten. economics.csv,
identities.csv, rotation.csv, metrics.json und transition.json bytegenau
reproduziert. Einzelheiten und Befehle in TEST_REPORT.md.

Das private v21-Labor ist gestoppt, das Volume erhalten. Das v20-Labor wurde
nicht heruntergefahren. Die Dauerbeobachtung endete um 05:23 UTC. Keine
laufende Regression oder automatische Fortsetzung. Bei Neustart auf derselben
Maschine tools/v21/lab.sh ps -a und den verfügbaren Speicher prüfen.
Andere Maschinen haben ohne Volume nur Quellen und Messergebnisse. Für
Reproduktion neue Wegwerfschlüssel und frische Genesis nach PROXMOX.md.
Keinen alten Signer gleichzeitig zweimal betreiben. Ein Git-Bundle des
lokalen dev kann in einem leeren Arbeitsbereich mit
`git clone -b dev /pfad/c3t-cash-dev.bundle C3T_Cash` ausgecheckt werden.

Nächste sinnvolle Arbeit bei Fortsetzung ist das Profiling des 32er-Laufs
mit ausreichend reservierter CPU und getrennten Messungen von P2P-Warteschlange,
Signaturprüfung und RPC. Parallelität von Arbeitsläufen vermeiden. Die
Aufnahme- und Freeze-Modelle erst nach belastbaren Nachweisen für korrekte
vollständige Übernahme offener Entscheidungen weiter integrieren. Kein
Quorum reduzieren. Für den Hardwaretest und die echte Sieben-Tage-Messung
fehlen Zielgerät, bestätigter Langzeitspeicher und gesicherte Laufzeit.

## 07:56 UTC · Exportkontrolle

Der erste Archivtest ergab bei identischen Zahlen eine andere Reihenfolge
der Histogrammschlüssel. Sortierung in late_epoch.py festgelegt und die
Ausgabe mit neuen Schlüsseln byteweise verglichen. Das Quellarchiv und
c3t-cash-dev.bundle werden lokal unter /workspace/scratch/v21 erzeugt.
Die Prüfsummen neben den Dateien beziehen sich auf den jeweiligen Export.
