# Guardian-Konzentration und Quorumsicherheit v0.25

Code: `src/omunta/econ/concentration.py` (Analyse), Quorumregel
`src/omunta/core/quorum.py` (unverändert), Rotation `src/omunta/ocgp/`
(unverändert, deterministische FIFO-Rotation). Werkzeug
`tools/v25/rotation_concentration.py`, Daten
`research/v25/rotation-concentration.json`.

Alle Zahlen zählen **Sitze bzw. Credentials, nicht unabhängige
Betreiber**. Eine Person kann mehrere Credentials halten; die Reserve ist
kein Nachweis unabhängiger Betreiber, und ein hoher ESI ersetzt keine
fehlende Konsensgarantie.

## 1. Getrennte Sicherheitsziele

| Ziel | worauf es beruht | Beitrag von v0.25 |
|---|---|---|
| Safety | Quorumsüberschneidung ≥ 1 ehrlicher Sitz | keiner (Regel unverändert) |
| Liveness | ≥ `required_available_seats` erreichbar und ehrlich | keiner |
| Wirtschaftliche Abschreckung | gebundene Reserve, Beweis, Frist | **ja** (Verpflichtungen, ESI) |
| Betreiberunabhängigkeit | nicht prüfbar (keine Identitätsprüfung) | keiner; selbstdeklarierte Abhängigkeits-Tags nur angezeigt |
| Sybil-Resistenz | Zulassung (v0.24: offen, Kapazitätsgrenzen) | keiner |
| Zensurresistenz | Zensurregel für Beweise; Rotation | Fristen machen Zensur bis zum Fristende wirtschaftlich relevant |
| Datenverfügbarkeit | Replikation, Service-Pool | keiner |

## 2. Quorumprofile (exakt, `quorum_profile`)

| Geometrie | n | min. Überschneidung | max. byzantinisch für Safety | min. blockierende Sitze | nötige Verfügbarkeit | Ausfall einer Region überlebt? | max_non_quorum | V_geom |
|---|---|---|---|---|---|---|---|---|
| [4] | 4 | 2 | 1 | 2 | 3/4 | nein | 2 | 1 |
| [7] | 7 | 3 | 2 | 3 | 5/7 | nein | 4 | 6/7 |
| [4,4,4,4] | 16 | 6 | 5 | **4** | 13/16 | ja | 12 | 5/8 |
| [7,7,7,7] | 28 | 10 | 9 | **6** | 23/28 | ja | 22 | 4/7 |
| [13,13,13,13] | 52 | 18 | 17 | **10** | 43/52 | ja | 42 | 7/13 |
| [16,16,16,16] | 64 | 22 | 21 | 12 | 53/64 | ja | 52 | 17/32 |
| 100 ([25]×4) | 100 | ≤ 34 (nur flache Schranke) | – | 18 | – | – | – | analytisch |
| 202 ([50,50,51,51]) | 202 | ≤ 68 (nur flache Schranke) | – | 34 | – | – | – | analytisch |

Befunde:

* **Liveness ist bei regionalen Geometrien deutlich schwächer als Safety.**
  Bei 16 Sitzen genügen 4 Sitze (je 2 in zwei Regionen), um den
  Fortschritt zu stoppen; Safety hält bis 5 byzantinische Sitze. Ein
  Stillstand friert nach Satz 1 die Reserve ein, gibt sie aber nicht frei.
* Ab 100 Sitzen ist das Protokoll nicht lauffähig (`MAX_SEATS = 64`);
  die Werte sind analytisch, die flache Überschneidung `2F − n` ist eine
  **obere** Schranke für die kombinierte Überschneidung und keine Garantie.
* Regionale Ausfälle: Bei 4 Regionen überlebt das Netz den Ausfall einer
  ganzen Region, bei einer Region nicht.

## 3. Gemeinsame organisatorische Abhängigkeiten

Die API zeigt selbstdeklarierte Abhängigkeits-Tags (`declared_dependency_tags`,
`max_seats_one_tag`) mit dem Hinweis „self-declared, not verified“. Eine
gemeinsame Abhängigkeit (Hoster, Rechenzentrum, Person) ist aus dem
Protokoll heraus nicht beweisbar; sie wirkt wie eine Koalition. Für Safety
zählt nur, ob eine Koalition `min_conflict` Sitze erreicht.

## 4. Konzentration durch Rotation (Experiment)

* **Ziel:** Wie viele Sitze erreicht eine Gruppe von Angreifer-Credentials
  unter der tatsächlich implementierten deterministischen FIFO-Rotation
  (`rotation_k = 1`, längste Amtszeit raus, längste Wartezeit rein)?
* **Hypothese:** Die Rotation verteilt Sitze ungefähr proportional zur
  Zahl der Credentials; eine Minderheit erreicht nie `min_conflict`.
* **Aufbau:** Registry-Ebene (World-Harness), Wahlen alle 20 Runden,
  Zulassung je Wahl begrenzt; ehrliche Credentials je Region wie angegeben,
  Angreifer treten entweder **im Block** (direkt nacheinander) oder
  **verteilt** zwischen ehrlichen Bewerbern ein. 52–64 Wahlen je Lauf.
  Keine Zufallsauswahl, keine Seeds (deterministisch).
* **Git-Revision:** Arbeitsbaum auf `6f5e246` (Werkzeug in `e493dc9`
  committet, unverändert).
* **Reproduktion:** `python3 tools/v25/rotation_concentration.py --out research/v25/rotation-concentration.json`

| Geometrie | Angreifer | ehrlich/Region | Platzierung | max. gleichzeitige Sitze | min_conflict | erste Wahl mit ≥ min_conflict | Anteil Sitz-Wahlen |
|---|---|---|---|---|---|---|---|
| [4] | 1 | 8 | Block / verteilt | 1 / 1 | 2 | – / – | 16/208 |
| [4] | 2 | 8 | Block | **2** | 2 | **10** | 32/224 |
| [4] | 2 | 8 | verteilt | 1 | 2 | – | 32/224 |
| [4] | 4 | 8 | Block | **4** | 2 | **10** | 64/256 |
| [4] | 4 | 8 | verteilt | 2 | 2 | 4 | 64/256 |
| [7] | 3 | 13 | Block | 3 | 3 | 16 | 84/672 |
| [7] | 3 | 13 | verteilt | 2 | 3 | – | 88/672 |
| [7] | 7 | 9 | Block | **7** | 3 | 12 | 242/784 |
| [7] | 7 | 9 | verteilt | 4 | 3 | 5 | 245/784 |
| [4,4,4,4] | 8 | 8 | Block | **8** | 6 | 10 | 128/896 |
| [4,4,4,4] | 16 | 8 | Block | **16** | 6 | 10 | 256/1024 |
| [4,4,4,4] | 16 | 8 | verteilt | 8 | 6 | 4 | 256/1024 |

**Gegenbeispiel zur Hypothese:** Der Langzeitanteil an Sitz-Wahlen ist
proportional zur Zahl der Credentials (z. B. 32/224 = 1/7 bei 2 von 14).
Die **gleichzeitige** Besetzung ist es nicht: Eine im Block eintretende
Gruppe rückt im FIFO geschlossen nach und hält zeitweise alle Sitze
gleichzeitig, auch wenn sie nur 2 von 10 (bzw. 16 von 48) Credentials
stellt. Mit 2 von 10 Credentials erreicht sie bei [4] in Wahl 10
`min_conflict` und damit einen Konflikt, bei [4,4,4,4] mit 8 von 40
Credentials in Wahl 10 ebenfalls. Die Rotation ist deterministisch und
vorhersehbar; eine Gruppe kann ihren Eintritt planen.

Einordnung: Das ist keine Kapitalgewichtung, sondern eine Folge von
Sybil-Zugang plus deterministischer Reihenfolge (vgl. Douceur). Die
Reserve hilft hier nicht: Ein neu eingetretener Sitz hat kaum Reserve.
Mögliche Gegenmaßnahmen (nicht umgesetzt, weil sie die Auswahlstrategie
ändern und das nicht unbemerkt geschehen darf; siehe NEXT_STEPS):
Begrenzung neu eintretender Sitze je Region und Wahl, Mindestabstand
zwischen Credentials gleicher Zulassungskohorte, öffentlich überprüfbarer
Zufall aus zertifizierten Daten statt reiner FIFO-Reihenfolge.

## 5. Mandatsverteilung und Aufnahmeprofile

Die API zeigt je Netz `credentials_with_mandate`, `total_mandates`,
`max_mandates_one_credential` und den HHI der Mandate. Im Prozesslabor
(4 Guardians, keine Rotation in 64 Schritten) ist HHI = 1/4. Strengere
Aufnahmeprofile (v24 `v24-objective`, Qualifikationsrunden/-aufgaben)
verzögern den Eintritt eines Blocks, verhindern ihn aber nicht; die
Wirkung wurde in v0.24 untersucht und hier nicht neu gemessen.

## 6. Konzentration durch lange Reservebindung und Kosten

Die Reserve gibt keine Sitze und keine Stimmen (MATHEMATICAL_MODEL §6).
Lange Bindung und unterschiedliche Betriebskosten wirken über den Verbleib:
Wer Liquidität braucht oder höhere Kosten hat, scheidet eher aus, und wer
billig betreibt, bleibt. Das kann über Jahre zu Betreiberkonzentration
führen, ohne Stimmgewicht zu verschieben. Nicht gemessen; benötigt
Feldbeobachtung.
