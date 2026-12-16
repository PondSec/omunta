# Testbericht v0.25

## Volle Regression

| Stand | Ergebnis | Dauer | Datei |
|---|---|---|---|
| Ausgangsstand `cc9536c` (v0.24.0) | 1038 bestanden | 294,8 s | `research/v25/regression-baseline-cc9536c.txt` |
| Zwischenlauf `b7e9dd7` | 1111 bestanden | 450,7 s | `research/v25/regression-final-b7e9dd7.txt` |
| Abnahme `50053bc` (letzter Code-Commit; danach nur Dokumentation) | **1116 bestanden**, 0 fehlgeschlagen, 0 übersprungen | 476,6 s | `research/v25/regression-final-50053bc.txt` |

Befehl: `LD_LIBRARY_PATH=/opt/ossl35/root/usr/lib/x86_64-linux-gnu python3 -m pytest -q -p no:cacheprovider tests`
(Container, 4 CPU-Kerne, Python 3.11+, libcrypto aus OpenSSL 3.5.5 für
ML-DSA/ML-KEM). Kein bestehender Test wurde entfernt, abgeschwächt oder
geändert; 78 Tests in `tests/v25/` kamen hinzu (1116 − 1038).

## Neue Tests (`tests/v25/`)

| Datei | Art | Inhalt |
|---|---|---|
| `test_esi.py` (20) | Unit, Grenzwert, Referenz | Fälle A–D, 16 historische Szenarien, 999 OMT, Rundung, UNKNOWN, G = 0, Floats/Überlauf, Kategorien, Status ohne Grün bei Unbekanntem |
| `test_stats.py` (7) | Statistische Referenz | Bonferroni, geschlossene Form, exaktes Raster, Beta-Quantile, Randfälle, deterministische Wiederholungen ≠ Evidenz |
| `test_reserve.py` (12 Funktionen) | Unit, Integration, Property (Hypothesis), Rotation, Handover, Bilanz | Exklusivität, keine Freigabe vor Frist, einmalige Beschlagnahme, Unbeteiligte, Handover, Replay über Knoten, keine Stimmgewichtung, Zufallshistorien gegen Auditor |
| `test_compat.py` (1) | Migration/Replay | v24-open-Historie aus `cc9536c` byte-identisch |
| `test_view.py` (7) | Integration | Laborbericht nie als Netzmessung, Feldbericht, nie Grün, Profil ohne Bindung, Bilanz, Brute-Force-Quorum, Endpoint |
| `test_longterm.py` (4) | Langzeitsimulation | volle Emission = Höchstmenge, keine Freigabe in Bindung, Reserve 0 nach Emission ohne Gebühren, Beschlagnahme |
| `test_persistence.py` (1) | Persistenz, Wiederherstellung | echte NodeLogic + SQLite, Neustart, gleicher State-Root und Reservezustand, Invarianten, Geldmenge |

Browser-Test: `tools/v25/browser_check.js` über `tools/v25/process_lab.py`
(Playwright/Chromium gegen den laufenden Explorer eines echten
Prozessnetzes): 4/4 Kombinationen DE/EN × hell/dunkel geladen, Titel
„Wirtschaftliche Sicherheit“ / „Economic Security“, Status
UNZUREICHENDE DATEN / INSUFFICIENT DATA mit Klasse `badge warn` (nicht
grün), 4 ESI-Zeilen, Diagramm vorhanden. Kein pytest-Test, weil er ein
laufendes Prozessnetz braucht.

## Messungen

### Registry-Anwendung (`tools/v25/resource_probe.py`, `research/v25/resources.json`, Rev. `6f5e246`)

200 Schritte, ein Prozess:

| Sitze | v24-open ms/Schritt | v25-secure ms/Schritt | Zustand v24 | Zustand v25 | davon Reserve |
|---|---|---|---|---|---|
| 4 | 0,689 | 0,968 | 104.894 B | 141.828 B | 35.797 B |
| 16 | 2,315 | 2,866 | 353.904 B | 407.690 B | 49.517 B |
| 64 | 8,885 | 10,591 | 1.349.079 B | 1.469.156 B | 104.192 B |

Der Reserveanteil am Zustand besteht überwiegend aus der auf 64 Einträge
begrenzten Liste geschlossener Verpflichtungen; er wächst nicht mit der
Laufzeit.

### SimNet-Prozess (4 Guardians + Beobachter, 120 simulierte Sekunden, gleicher Seed)

| Größe | v24-open | v25-secure |
|---|---|---|
| CPU gesamt | 7,709 s | 8,566 s (+11 %) |
| CPU je Schritt (alle Knoten) | 64,2 ms | 71,4 ms |
| SQLite Beobachter | 6.573.632 B | 6.573.632 B |
| Nachrichten / Bytes | 5.229 / 70.840.449 B | identisch |
| Signaturen / Prüfungen | 1.440 / 24.342 | identisch |
| Verpflichtungen angelegt | – | 80 |
| Neustart-Replay | 0,161 s | 0,203 s, gleicher Root |
| Spitzen-RSS des Messprozesses | 147.736 KiB (gesamt) | |

### Echte Prozesse (`tools/v25/process_lab.py`, `research/v25/process-v24.json`, `process-v25.json`)

5 Betriebssystemprozesse (4 Guardians, 1 Full Node), 2 s/Runde, 120 s,
danach synthetischer Beweis über `/v1/submit`. Arbeitsbaum zwischen
`6f5e246` und `e493dc9` (Unterschied: Messwerkzeuge, Meldungstexte und
Explorer-Übersetzungen, kein Konsenscode).

| Größe | v24-open | v25-secure |
|---|---|---|
| CPU je Guardian | 2,75–2,85 s | 2,61–2,69 s |
| Spitzen-RSS je Guardian | 65.988–66.188 KiB | 66.036–66.372 KiB |
| Datenverzeichnis je Guardian | 13,70–13,79 MB | 13,73–13,77 MB |
| Full Node CPU / RSS / Daten | 2,53 s / 63.192 KiB / 5,53 MB | 2,34 s / 62.952 KiB / 5,01 MB |
| Verurteilung auf allen 5 Knoten nach Einreichung | 0,73 s | 0,72 s |
| Beschlagnahmt = gesperrt | ja (78,66 OMT) | ja (24,84 OMT; kürzere Sperrfrist) |
| Geldmenge erhalten | ja | ja |

Die Unterschiede bei echten Prozessen liegen im Rauschen eines einzelnen
Laufs; die SimNet- und Registry-Messung zeigen den Mehraufwand genauer.

Beweisgröße: ein No-Mercy-Beweis (zwei ML-DSA-65-Signaturen à 3.309 B,
öffentlicher Schlüssel 1.952 B, zwei Stimmen) ist kodiert 17.934 B, als
Nachricht 17.959 B; unverändert gegenüber v0.24.

### Sanktionsversuche

Serie 2: 168/168, Serie 1: 156/168 (siehe
[STATISTICAL_METHODS.md](STATISTICAL_METHODS.md)).

## Nicht ausgeführt

* Messung auf Raspberry Pi / i5 (keine Hardware) – BLOCKED.
* Messung über mehrere Hosts / WAN – BLOCKED.
* Prozessnetze mit 16 oder mehr Guardians für v25 – nicht ausgeführt
  (Zeit); Registry-Messung bis 64 Sitze vorhanden.

## Experimentsteckbrief der Ressourcenmessungen

* **Ziel:** Mehraufwand von v0.25 gegenüber v0.24 bei CPU, RAM, SQLite,
  Netzwerk, Signaturen, Replay und Reserveoperationen.
* **Hypothese:** Die Verpflichtungen verursachen nur lokalen
  Rechenaufwand; Nachrichten, Signaturen und Speicherbedarf der Datenbank
  bleiben gleich.
* **Ergebnis:** bestätigt für Nachrichten, Signaturen und SQLite-Größe;
  lokaler Mehraufwand +19 bis +40 % bei der Registry-Anwendung, +11 %
  CPU im SimNet-Gesamtlauf; Zustand +36 bis +120 KB, begrenzt.
* **Gegenbeispiele:** keine beobachtet.
* **Einschränkungen:** ein Container, ein Lauf je Profil, keine schwache
  Hardware.
* **Reproduktion:**
  ```
  python3 tools/v25/resource_probe.py --out research/v25/resources.json --seconds 120
  NODE_PATH=$(npm root -g) python3 tools/v25/process_lab.py --profile v24-open --out process-v24.json --seconds 120
  NODE_PATH=$(npm root -g) python3 tools/v25/process_lab.py --profile v25-secure --out process-v25.json --shots gui --seconds 120
  ```
