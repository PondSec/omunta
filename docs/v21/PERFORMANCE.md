# Messungen

Die Dateien before.json und after.json enthalten Zähler ausgewählter
Containerprozesse über 644 Sekunden. Die CPU-Prozente beziehen sich auf einen
Kern. RX/TX kommen vom Netzwerk-Namespace, die Dateigrößen schließen WAL ein.
Die neu gestarteten Prozesse full0 und wallet-b sind vom Delta ausgeschlossen.

| Prozess | RSS Ende / Spitze MiB | CPU % | RX/TX MB | MB/h | lineare GiB/Jahr |
|---|---:|---:|---:|---:|---:|
| r0-g0 | 121,29 / 129,80 | 4,047 | 1275,7 / 1439,9 | 108,29 | 883,46 |
| full27 | 76,71 / 76,78 | 1,343 | 188,2 / 163,2 | 49,41 | 403,10 |
| Wallet A | 47,79 / 72,39 | 0,045 | 1,35 / 0,81 | 8,64 | 70,47 |
| Explorer | 35,26 / 36,96 | 0,012 | 0,05 / 0,08 | 0 | 0 |

Die Hochrechnung beschreibt ausschließlich konstante Fortsetzung des kurzen
Messfensters bei 15 Sekunden. WAL-Wiederverwendung, neue Stimmenindizes und
Laständerungen können die Werte stark ändern. Bei naiver Multiplikation über
die Rollen entstehen rund 1,83 GB/h. 60 GiB genügen damit nicht als gesicherte
Wochenkapazität. Im aktualisierten Code bleiben bis zu 8255 Originalstimmen
je SQLite-Journal zusätzlich erhalten. Für eine Woche zuerst langfristige
Dateideltas messen, Reserve einplanen und überwachen. Die SQLite-Node hält jetzt höchstens
4 MiB rohe Registerdaten im Cache sowie pro Schritt einen 32-Byte-Hash
mit Python-Verwaltungsaufwand. Weitere Indizes und Coin-Daten wachsen.
Beim Kaltstart mit 1525 Schritten erreichte full0 nach 27,84 s die frühere
Höhe. Der Prozess benötigte bis zur Messung 25,8 CPU-Sekunden, 81,49 MiB
Spitzen-RSS und 310189158 Byte im Volume. Die QR-Zahlung blieb final.
Siehe cold.json und recovered.json. Dies garantiert keine Dauergrenze von
192 MiB pro Container.

Eine sichere Kompaktierung müsste neben Registry- und Coin-Wurzeln auch
unaufgelöste Transaktionen, Refunds, Commit-once-Tabellen, alle Haftungsfristen,
Nonces, historische Signaturschlüssel, Behauptungen und Archivverfügbarkeit
erhalten. WAL-Checkpointing allein verkleinert die logische Historie nicht.
Derzeit kein automatisches Pruning. Keine SQLite-Dateien im Betrieb kopieren.
Für Sicherungen konsistente Datenbank-Backups und Signer-Journale gemeinsam
sichern. Nie zwei schreibende Kopien eines Signers betreiben.

## Zahlungen und Prüfung

Die QR-Zahlung aus browser.json benötigte ab Bestätigung bis zur beobachteten
Finalität 1,224 s. Der Neustart von full0 und Wallet B bis zur API-Antwort
dauerte 2,597 s. traffic.jsonl enthält drei Batches mit je acht unabhängigen
Inputs im separaten 4+1-Netz. 24 / 22,436 s ergeben 1,070 TPS über
Sende- und Beobachtungszeiten. Mit Einrichtung, Claims und einem Neustart
ergaben 24 / 63,655 s 0,377 TPS. Das ist keine maximale Netzkapazität.
Der Neustart aller vier Guardians bis zur Fortschrittsprüfung dauerte 14,791 s.
Messungen aus proofs.json ergeben bei 208,776 µs Median rund 4790 einzelne
ML-DSA-Prüfungen pro CPU-Sekunde, ohne Netz oder Zustandsübergang.
Eine lokale Beweisweitergabe über zwei Prüfer dauerte 1,725 ms. Der Übergang
über das Netzwerk wurde hier nicht gemessen.

## Prozessgruppen

scale.jsonl enthält frische Netzwerke mit einem zusätzlichen Full Node.
In 21,3 / 22,4 / 19,8 / 24,0 / 32,5 Sekunden erreichten 4 / 7 / 10 / 16 / 25
Guardians und der jeweilige Full Node einen gemeinsamen Kopf ab Schritt 2.
32 erreichten lokal Schritt 2 ohne gemeinsamen Messpunkt. Die erste 64er-
Initialisierung scheiterte am korrekten Genesis-Limit für vier Quittungen.
large.jsonl begrenzt auf einen Auftrag und vergleicht den zertifizierten Wert
von Schritt 1 statt zeitgleicher Köpfe. Bei 32/64 sah der Full Node höchstens
Schritt 3/1. Der komplette Vergleich gelang nicht. Das Zeitfenster kann durch
sequenzielle HTTP-Abrufe überzogen werden. sparse.jsonl mit vier statischen
Zielen je Guardian zeigte 0/1. Unter Last waren zeitweise zwei Docker-Dienste
unhealthy und erholten sich wieder. Keine beobachtete Konflikturkunde.
Ein Timeout beweist weder Sicherheit noch gegensätzliche Finalität.

Im Kontrollversuch parallel.jsonl prüft scale.py die HTTP-Endpunkte je
Prozess zeitgleich in eigenen Threads. In 120 Sekunden erreichte der
einzelne Full Node Schritt 2. Maximal 14 von 33 Prozessen antworteten im
selben Durchgang mit einem zertifizierten Wert für Schritt 1. Kein Prozess
war vorher beendet. Mit ausstehenden HTTP-Anfragen vergingen 131,448 s.
Die seriellen Abrufe waren somit nicht das einzige Problem. Der Test
belegt keine zuverlässige Verfügbarkeit unter dieser Last.
