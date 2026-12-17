# FIFO-Analyse (Modell A) und Blockangriffe

## 1. Experiment

| Feld | Inhalt |
|---|---|
| Ziel | Verhalten der bestehenden FIFO-Rotation bestimmen und mit B, C, D, F gegen einen koordinierten Block vergleichen |
| Hypothese | H1: FIFO lässt einen gleichzeitig aufgenommenen Block die Konfiguration übernehmen. H2: Unter dem Kohorten-Cap (F) hält der Block höchstens `cap` Sitze pro Kohorte (K1) |
| Ausgangsrevision | Code `cc3b2a0` (Simulator), Regel identisch mit Konsensfunktion (`test_simulator_f_equals_consensus_select`) |
| Voraussetzungen | Python 3.13, numpy; keine Netzwerkverbindung |
| Größen | `max_concurrent`: höchste Zahl gleichzeitiger Sitze des Blocks; `elections_block_possible`: Wahlen, in denen die Blocksitze das Zertifikatsprädikat blockieren könnten (flach oder regional); `first_block_after`: erste solche Wahl nach Blockankunft |
| Reproduktion | `python tools/v26/rotation_study.py --out research/v26/rotation-study.json --jobs 4` (Abschnitt `block`, 664 Läufe; `--quick` für einen Kurzlauf) |
| Parameter | 13 Geometrien (4 … 256; ab 16 vier Regionen), Pool 100 oder 1000 ehrliche Credentials über zwei Jahre aufgenommen, dann ein Block: `full` (n Credentials, je Region n_r) oder `targeted` (genau mb in blockierender Form); Aufnahmekapazität 1 oder 16 pro Region und Wahl; W = 2016; cap = `max(1, ⌊(mb−1)/3⌋)` |
| Seeds | 1 (A, B, D, F deterministisch), C mit Seeds 1–3 (Maximum berichtet) |
| Grenzen | Modell, kein Netz; B und C bei 100 Sitzen und mehr nur mit Pool 100 |

## 2. Geschlossene Form (A)

Mit k = 1, Region n_r, Pool M_r (ohne Abgänge): Amtszeit n_r Wahlen,
Wartezeit `M_r − n_r` Wahlen, Amtszeitanteil `n_r/M_r`, für alle gleich
(`test_fifo_closed_form_equal_tenure`). Eine Wahl alle 20 Runden = 100
Minuten.

| Sitze | Pool | maximale Wartezeit (Wahlen) | in Tagen | Amtszeit (Tage) |
|---|---|---|---|---|
| 4 | 28 | 28 | 1,9 | 0,28 |
| 4 | 1 000 | 1 000 | 69 | 0,28 |
| 4 | 1 000 000 | 1 000 000 | 69 444 (≈ 190 Jahre) | 0,28 |
| 16 | 1 000 | 250 | 17 | 0,28 |
| 16 | 1 000 000 | 250 000 | 17 361 (≈ 48 Jahre) | 0,28 |
| 64 | 10 000 | 2 500 | 174 | 1,11 |
| 202 | 1 000 000 | 252 475 | 17 533 (≈ 48 Jahre) | 3,54 |

(`fifo_exact` in der Studie; alle Größen 4–256 × Pools 28–1 000 000 in
`research/v26/rotation-study.json`.)

Folgerungen für A:

* **Wachsender Pool:** Die Wartezeit wächst linear. Ab etwa 250 000
  wartenden Credentials pro Region erhält ein neues Mitglied innerhalb von
  30 Jahren kein Mandat. Das gilt für jede Regel, die pro Wahl k = 1 Sitz
  je Region vergibt; es ist eine Kapazitätsgrenze, keine FIFO-Eigenheit.
* **Unterschiedliche Regionsgrößen:** Amtszeit `n_r` und Wartezeit
  `M_r − n_r` hängen von der eigenen Region ab; kleine Regionen rotieren
  schneller.
* **Generationen:** Nach `n_r` Wahlen ist jeder Gründer ersetzt
  (`test_r1_all_founders_replaced_and_equal_tenure`, v0.23).

## 3. Blockangriffe – Ergebnisse

Maximal gleichzeitige Sitze des Blocks (in Klammern: Wahlen mit möglicher
Blockade). mb = minimale blockierende Sitzzahl.

| Sitze | mb | Pool | Block | Aufn./Wahl | A | B | C (max 3 Seeds) | D | F (cap) |
|---|---|---|---|---|---|---|---|---|---|
| 4 | 2 | 100 | voll | 16 | 4 (30) | 2 (2) | 2 (9) | 1 (0) | 1 (0), cap 1 |
| 7 | 3 | 100 | voll | 16 | 7 (54) | 3 (7) | 3 (6) | 1 (0) | 1 (0), cap 1 |
| 16 | 4 | 100 | voll | 16 | 16 (70) | 12 (28) | 6 (21) | 1 (0) | 1 (0), cap 1 |
| 16 | 4 | 1000 | voll | 16 | 16 (20) | 4 (0) | 3 (0) | 1 (0) | 1 (0), cap 1 |
| 16 | 4 | 100 | gezielt | 16 | 4 (45) | 4 (8) | 3 (0) | 1 (0) | 1 (0), cap 1 |
| 32 | 6 | 100 | voll | 16 | 32 (132) | 20 (64) | 13 (82) | 2 (0) | 1 (0), cap 1 |
| 64 | 12 | 100 | voll | 16 | 64 (189) | 32 (132) | 28 (179) | 3 (0) | 3 (0), cap 3 |
| 64 | 12 | 1000 | voll | 16 | 64 (84) | 12 (0) | 12 (0) | 1 (0) | 3 (0), cap 3 |
| 64 | 12 | 1000 | gezielt | 1 | 12 (22) | 4 (0) | 4 (0) | 1 (0) | 3 (0), cap 3 |
| 202 | 34 | 100 | voll | 16 | 192 (370) | 104 (585) | 107 (604) | 8 (0) | 11 (0), cap 11 |
| 202 | 34 | 1000 | voll | 16 | 192 (217) | – | – | 2 (0) | 11 (0), cap 11 |
| 256 | 44 | 1000 | voll | 16 | 244 (260) | – | – | 3 (0) | 14 (0), cap 14 |

Alle 664 Läufe: `research/v26/rotation-study.json`, Abschnitt `block`.

Bewertung:

* **H1 bestätigt.** Unter A hält ein voller Block (Aufnahme 16/Wahl) die
  ganze Konfiguration bzw. bis auf wenige Sitze (202: 192 von 202). Mit
  Aufnahme 1/Wahl verschränkt FIFO den Block mit ausscheidenden
  Mitgliedern; dann hält er etwa die Hälfte (4 Sitze: 2; 202: 102). In
  jeder Geometrie entstehen Wahlen mit möglicher Blockade.
* **B und C** senken die Konzentration bei großem Pool deutlich
  (Durchmischung bzw. Zufall verdünnen den Block), bei kleinem Pool aber
  nicht unter mb. Ohne Schranke.
* **H2 bestätigt.** F hält in allen 664 Läufen höchstens cap Sitze des
  Blocks (der Block liegt in einer, selten zwei Kohorten); nie eine
  mögliche Blockade. Das ist keine statistische Aussage, sondern die
  Folge von K1 (deterministisch, für jede Eingabe).
* **D** bleibt hier ebenfalls niedrig; seine Schranke ist aber vom
  Angreifer beeinflussbar (ROTATION_CANDIDATES).

## 4. Gegenbeispiele und Grenzen

* Ein Block, der über `⌈mb/cap⌉` Kohorten verteilt aufgenommen wird
  (Aufnahmespanne ≥ `(⌈mb/cap⌉−2)·W + 1` Runden), kann unter F blockieren.
  Bei [4,4,4,4], cap 1: 4 Kohorten, ≥ 2W + 1 Runden ≈ 14 Tage.
* Die Läufe messen eine einzige Blockankunft; wiederkehrende Kampagnen
  und verteilte Angreifer: [THIRTY_YEAR_MODEL.md](THIRTY_YEAR_MODEL.md).
