# Ressourcen und Skalierung v0.26

Alle Messungen in diesem Container (4 CPUs, 15 GB RAM, Python 3.13).
**Keine Hardwaremessung**, keine Raspberry-Pi-Messung, keine Hochrechnung
auf reale Geräte. Während der Messungen liefen drei Simulationsprozesse
parallel (3 von 4 Kernen belegt); Zeitunterschiede unter etwa 30 % sind
daher nicht vom Rauschen zu trennen.

## 1. Echte Prozesse (4 Guardians + 1 Full Node, Loopback)

`python tools/v26/process_lab.py --profile <p> --out research/v26/process-<p>.json [--shots research/v26/gui]`,
Rundenlänge 2 s, 120 s Laufzeit, gleiche Parameter bis auf das Profil.

| Größe | v25-secure | v26-decentralized |
|---|---|---|
| zertifizierte Schritte nach 120 s | 58 | 58 |
| CPU-Sekunden je Guardian | 4,76–4,81 | 4,36–4,42 |
| CPU-Sekunden Full Node | 4,05 | 3,77 |
| Spitzen-RSS je Prozess | 62–66 MiB | 63–66 MiB |
| Datenverzeichnis je Guardian | 13,5–13,6 MB | 13,7–13,8 MB |
| Datenverzeichnis Full Node | 3,8 MB | 5,0 MB (enthält Explorer-Abrufe der Browserprüfung) |
| Geldmenge erhalten | ja | ja |

In diesem Lauf gab es keine Rotation (kein Bewerberpool). Der Cap wirkt
nur in der Wahlplanung; Nachrichten und Signaturen sind identisch
(keine neuen Nachrichtentypen, keine zusätzlichen Signaturen).
SQLite-Wachstum, Bootstrap und Wiederherstellung: Neustart mit Replay ist
in `tests/v26/test_v26_persistence.py` geprüft (gleicher Zustand); die
Größenordnung entspricht v0.25 (`research/v25/resources.json`).

Rotationsdauer: Eine Übergabe braucht wie in v0.23–v0.25 Freeze, Seal und
READY innerhalb einer Wahlperiode (20 Runden); v0.26 ändert daran nichts.

Prozessmessungen mit 7, 16, 32 und 64 Guardians wurden nicht
durchgeführt: Mit 4 CPUs und gleichzeitig laufender Simulation wäre das
Ergebnis von CPU-Konkurrenz dominiert. Diese Läufe stehen in NEXT_STEPS.

## 2. Registry-Ebene (4/16/64 Sitze)

`python tools/v26/resource_probe.py --out research/v26/resources.json`.

`Registry.apply` je Schritt (200 Schritte, vorab signiert):

| Sitze | v25-secure ms/Schritt | v26 ms/Schritt | Zustand v25 | Zustand v26 |
|---|---|---|---|---|
| 4 | 1,74 | 2,33 | 139 621 B | 139 621 B |
| 16 | 5,58 | 5,54 | 465 677 B | 465 698 B |
| 64 | 18,00 | 20,25 | 1 689 684 B | 1 689 705 B |

Der Zustand wächst um 21 Byte (zwei Genesis-Parameter). Die
Laufzeitunterschiede liegen im Bereich der Störung durch die parallel
laufende Simulation; Rundenschritte enthalten keine Wahlplanung.

Kosten einer Wahlplanung `Cooperative.plan` (Median aus 15 Läufen):

| Sitze | Pool | v25 ms | v26 ms | Änderungen v26 | durch Cap blockiert |
|---|---|---|---|---|---|
| 4 | 16 | 0,089 | 0,058 | 1 | 0 |
| 4 | 256 | 0,355 | 0,360 | 1 | 0 |
| 16 | 64 | 0,117 | 0,207 | 1 | 0 |
| 16 | 256 | 0,374 | 0,396 | 1 | 0 |
| 64 | 16 | 0,166 | 1,124 | 3 | 1 |
| 64 | 64 | 0,256 | 0,342 | 4 | 0 |
| 64 | 256 | 0,542 | 0,642 | 4 | 0 |

Schlechtester Fall: Wenn Kandidaten am Cap scheitern, durchläuft `select`
die Kandidatenliste je Slot (O(Slots · Pool)). Bei 64 Sitzen und kleinem
Pool kostet das ≈ 1 ms pro Wahl (alle 20 Runden).

## 3. Analytisch für große Pools

`plan()` sortiert den Snapshot-Pool je Region: O(P log P) pro Wahl, plus
O(k · P) für den Cap im schlechtesten Fall. Der Simulator zeigt, dass ein
Index je Kohorte (`select_capped_fast`) dieselben Entscheidungen trifft
(`test_fast_index_equals_reference_scan`) und Millionen-Pools in Sekunden
pro simuliertem Jahr bewältigt. Für den Konsens wurde er nicht übernommen,
weil die Poolgröße durch `admissions_per_election ≤ 16` und die
Aufnahmeprüfung begrenzt wird und die Messung keinen Bedarf zeigt.

Speicher: zwei ganze Zahlen in der Genesis; die Kohorte wird aus dem
vorhandenen Feld `admitted` berechnet. Kein zusätzlicher Speicher pro
Mitglied.

## 4. Energie

Kein Mining, keine Arbeitsbeweise, keine zusätzlichen Signaturen. Die
zusätzliche Rechenarbeit pro Wahl liegt im Bereich von Millisekunden
(Abschnitt 2).
