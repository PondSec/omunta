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

{{PROBE_TABLE}}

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
direkte Sitzung zu allen Guardians leitet Konsensnachrichten an alle
seine Guardian-Peers weiter. Die Vorab-Matrix (4–25, vor dem Fix) liegt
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

{{NATIVE_TABLE}}

Ausfall-Szenario (ein Guardian stoppt nach 300 s):

{{FAILURE_TABLE}}

## 4. 128 und 256 Guardians (Forschung)

{{RESEARCH_128}}

## 5. Bewertung

{{ASSESSMENT}}
