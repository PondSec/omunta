# Skalierung v0.24

Umgebung: Cloud-Container, 4 vCPU (Intel Xeon 2,1 GHz), 15 GiB RAM,
OpenSSL 3.5.4 / 4.0.1 (pyca). Alle Prozesse auf **einem** Host; das ist
keine Messung auf Pi oder i5-9500 und keine Mehrhost-Messung.

## 1. Ursache des 64-Guardian-Stillstands (gemessen, b77a711)

`tools/v24/consensus_probe.py` zählt je zertifiziertem Schritt jede
Nachricht, ihre kanonische Größe, Signaturen, CPU und SQLite-Anweisungen
an echten `NodeLogic`-Instanzen (SimNet, direkte Zustellung). Daraus wird
das Flooding des v0.23-Daemons (jede Nachricht über (N−1)² Kanten, TTL 4)
und das v0.24-Gossip modelliert.

Gefundene Ursachen in v0.23:

1. Commit-Votes gingen an alle; **jeder** Knoten baute ein Commit-QC und
   verbreitete es (zweimal: beim Bauen und beim Entscheiden). Ein QC
   trägt den vollen Body inklusive Dienstliste mit n ML-DSA-Signaturen
   (≈ 6,6 KB je Eintrag hex-kodiert) → O(n²) Zertifikate der Größe O(n).
2. Der Daemon flutete jede Konsensnachricht über alle Guardian-Verbindungen
   (TTL 4) → (N−1)² Frames je eindeutiger Nachricht.
3. Je Verbindung 4 MiB Konsens-Warteschlange; Überlauf verwarf Nachrichten.
4. Überschreiten des Bandbreiten-Token-Buckets führte zu Reject → Strafe
   50 → 600 s Bann. Unter Last bannten sich Guardians gegenseitig
   (selbst erzeugte Partition).

| Guardians | v23 direkt MB/Schritt | v24 direkt MB/Schritt | Faktor | v23 Flood-Modell MB | v24 Gossip-Modell MB | v24 Empfang je Knoten MB | View-Wechsel v24 | Präfix gleich |
|---|---|---|---|---|---|---|---|---|
| 4 | – | 0.56 | – | – | 1.9 | 0.37 | 0 | True |
| 7 | 10.01 | 1.40 | 7.2 | 81 | 6.0 | 0.75 | 0 | True |
| 10 | 27.19 | 3.01 | 9.0 | 302 | 13.3 | 1.21 | 0 | True |
| 16 | 106.65 | 7.25 | 14.7 | 1,938 | 33.3 | 1.96 | 0 | True |
| 25 | 378.98 | 14.09 | 26.9 | 9,782 | 66.4 | 2.55 | 0 | True |
| 32 | 822.23 | 26.48 | 31.1 | 27,408 | 127.2 | 3.85 | 0 | True |
| 64 | 6,201.22 | 109.36 | 56.7 | 407,602 | 536.1 | 8.25 | 0 | True |

(4 Guardians fehlt in der v23-Datei; 16 und 32 wurden in v24 zweimal
gemessen, angezeigt ist der letzte Lauf. Die CPU-Werte der Probe teilen
einen prozessweiten Verifikationscache und sind deshalb **nicht** als
CPU je Knoten verwendbar; dafür gilt Abschnitt 3.)

## 2. Änderungen

Siehe [PROTOCOL_CHANGES.md](PROTOCOL_CHANGES.md): Kollektoren für
Commit-Votes, ein Commit-QC je Slot, Body-Referenzen, leichte NEW-VIEWs,
semantische Relay-Deduplizierung, Gossip mit Fanout 4, Drosselung statt
Bann, Verifikationscache. Schwellen und signierte Formate unverändert.

**Nachträglich gefundener Fehler (während der finalen Matrix):** Bei 32
Guardians in einem /16-Netz begrenzte das Adressbuch die Einträge je
Netzgruppe auf 16 (Eclipse-Schutz). Die Hälfte der Guardians hatte keine
direkten Sitzungen untereinander; Fanout-Gossip verlor sitzadressierte
Votes und NEW-VIEWs; der Konsens stand in zwei Läufen bei Schritt 5
(CPU-Auslastung 6 %). Behoben in `caad882`: zertifizierte
Registry-Endpunkte sind vom Gruppenlimit ausgenommen; ein Knoten ohne
direkte Sitzung zu allen Guardians erweitert seinen Gossip-Fanout um zwei
je fehlender Guardian-Verbindung (`91fe279`; in `caad882` noch Weiterleitung an alle,
was bei einem ausgefallenen Guardian ca. 2,4 MB/s je Guardian kostete). Die Vorab-Matrix (4–25, vor dem Fix) liegt
in `research/v24/native-matrix-pre-fix-04a3e20.jsonl`; alle Zahlen unten
stammen vom finalen Code.

Zweiter Laborfehler: Messports lagen im ephemeren Portbereich
(32768–60999), einzelne Daemons fanden ihren Port belegt und beendeten
sich. Messports liegen jetzt darunter; jeder Lauf protokolliert
`exited_during_run`.

## 3. Native Matrix (gemessen)

`tools/v24/scale_native.py`: echte Daemon-Prozesse, eigene 127.x-Adresse
je Knoten, Profil `v24-open`, 15-s-Runden, 1 Full Node, Stichprobe alle
10 s über die API. „Nachhaltig“ = gemeinsamer Schritt aller Knoten steigt
nach dem Warm-up um ≥ 10 und kein Fork. 15-s-Runden begrenzen den
Durchsatz auf 1 Schritt je 15 s; gemessen wird, ob das Netz diesen Takt
hält.

| Routing | Guardians | Läufe | nachhaltig | s/Schritt (Median) | Schritte nach Warm-up | CPU-Kerne gesamt | CPU je Guardian | RSS MiB je Prozess | Senden KiB/s je Guardian | Empfang KiB/s je Guardian | View-Wechsel | Forks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v24 | 4 | 3 | 3/3 | 15.01 | 16, 16, 16 | 0.03 | 0.006 | 53.8 | 45.2 | 49.4 | 0, 0, 0 | 0 |
| v24 | 7 | 3 | 3/3 | 15.03 | 16, 16, 16 | 0.06 | 0.008 | 58.7 | 115.5 | 116.3 | 0, 0, 0 | 0 |
| v24 | 10 | 3 | 3/3 | 15.03 | 16, 16, 16 | 0.10 | 0.009 | 64.2 | 173.7 | 167.4 | 0, 0, 0 | 0 |
| v24 | 16 | 3 | 3/3 | 15.05 | 16, 16, 16 | 0.21 | 0.012 | 77.3 | 305.0 | 284.6 | 0, 0, 0 | 0 |
| v24 | 25 | 3 | 3/3 | 15.09 | 16, 16, 16 | 0.51 | 0.019 | 99.2 | 550.8 | 509.8 | 0, 0, 0 | 0 |
| v24 | 32 | 1 | 1/1 | 15.18 | 30 | 0.83 | 0.024 | 131.2 | 757.8 | 700.3 | 0 | 0 |

Code-Stand `d7ecefb`, Daten `research/v24/native-matrix-v24-d7ecefb.jsonl`. Die Reihe wurde nach 16 Läufen auf Wunsch abgebrochen: 32 Guardians (Wiederholung 2 und 3), 64 Guardians und der v23-Vergleich auf nativem Stand fehlen. Nachholen mit:

~~~sh
python tools/v24/scale_native.py --sizes 32 64 --repeats 3 --window 600 --warmup 150 --profile v24-open --output research/v24/native-matrix-v24.jsonl
~~~

Ausfall-Szenario (ein Guardian stoppt nach 300 s):

Nicht gemessen (Reihe abgebrochen). Nachholen mit `--sizes 32 64 --repeats 1 --stop-guardians 1 --stop-at 300`.

## 4. 128 und 256 Guardians (Forschung)

Nur Größenmodell, keine Probe auf finalem Code. Die Probe-Tabelle oben zeigt O(n²) Bytes je Schritt (64: 109 MB direkt in v24). Hochgerechnet ≈ 440 MB bei 128 und ≈ 1,75 GB bei 256 je Schritt (mathematisch hergeleitet, quadratisch). Die Genesis mit 128 Guardians überschreitet `MAX_WIRE` (2 MiB); `MAX_SEATS` bleibt 64.

## 5. Bewertung

Auf einem Host hält v24 bis 32 Guardians den 15-s-Takt ohne View-Wechsel (gemessen). 64 Guardians wurden auf finalem Code nicht geprüft: offen. Mehrhost-Messungen fehlen.
