# Auswahl und Rotation – Vergleich A–F

Simulation: `tools/v32/selection.py`, Seed 3207, 1 500 Wahlen, 7 Regionen, Start mit
4 Gründern je Region, Probezeit 30 Wahlen, Kohortenlänge 10 Wahlen, Cap 1 je Kohorte und
Region, Rotation 1 Sitz je Region und Wahl. Kennzeichnung: SIMULATED.

| Verfahren | Beschreibung |
|---|---|
| A | FIFO nach Eintritt |
| B | FIFO mit Kohorten-Cap |
| C | uniforme Auslosung |
| D | kapazitätsgewichtete Auslosung |
| E | PoCC-Qualifikation + Kohorten-Cap |
| F | E + adaptives AQ7 (Wachstum nach Regler) |

## Nur Haushalte

| | Wartezeit Ø | Gini | Gründer ersetzt nach Wahl | Guardians am Ende |
|---|---|---|---|---|
| A | 168 | 0,54 | 105 | 28 |
| B | 171 | 0,54 | 51 | 28 |
| C | 309 | 0,74 | 364 | 28 |
| D | 290 | 0,76 | 196 | 28 |
| E | 145 | 0,60 | 100 | 28 |
| F | 149 | 0,57 | 100 | 308 |

## Mit professionellen Betreibern

| | max. Sitzanteil einer Entität | Gini | Wahlen mit Blockadegröße |
|---|---|---|---|
| A | 0,143 | 0,65 | 0 |
| B | 0,036 | 0,65 | 0 |
| C | 0,107 | 0,80 | 0 |
| D | 0,143 | 0,90 | 0 |
| E | 0,036 | 0,78 | 0 |
| F | 0,054 | 0,63 | 0 |

## Befunde

* Der Kohorten-Cap (B, E) begrenzt große Betreiber am wirksamsten (max. 3,6 %).
  Kapazitätsgewichtung (D) belohnt Größe und hat die höchste Ungleichheit.
* Uniforme Auslosung (C, D) führt zu langen Wartezeiten und hoher Ungleichheit über die
  Zeit, weil Amtszeiten nicht begrenzt sind (Ø 28 Wahlen).
* Die Gründer sind mit B nach 51 Wahlen vollständig ersetzt, mit A, E, F nach etwa 100.
* F wächst auf 308 Sitze, senkt den Gini-Wert gegenüber E und hält den größten Anteil
  bei 5,4 %.
* In keinem Lauf erreichte eine Entität Blockadegröße. Das ist ein Simulationsergebnis
  unter den angenommenen Betreibergrößen und kein Beweis.

Der Gesamtauftrag-Thread vergleicht die Rotationsregeln mit identischen Kriterien unter
ROT-001b. Diese Simulation ist eine Vorarbeit dazu.

## Gepaarter Vergleich (ROT-001b)

[Werkzeug](../../../tools/v32/rot_compare.py) und
[Rohdaten](../../../research/v32/rotation_comparison.json) sind mit
`python tools/v32/rot_compare.py` reproduzierbar.

Der Vergleich umfasst 52 Wochen bei 28 Sitzen (7 × 4), 20 Runden pro Wahl,
höchstens eine Aufnahme und einen regulären Wechsel pro Region und Wahl.
Je Seed (11 und 29) erhalten alle acht Regeln dieselbe Folge aus einer
täglichen Bewerbung und zwei zusätzlichen Bewerbungen pro Woche. Die
synthetischen Kapazitätsgewichte sind 1, 2 oder 4 Einheiten. Die Studie
vereinfacht die Qualifikation zu sofortiger Eignung nach Aufnahme und
simuliert keine Abgänge. Die Reihenfolge der Regionen bleibt fest. Jede
Bewerbung steht für ein eigenes Credential.

Die Wartezeit beginnt mit der Bewerbung, einschließlich Wartezeit vor der
Aufnahme. Die Tabelle gibt die Spannweite zwischen den beiden Seeds an.
Laufende Wartezeiten sind zum Stichtag gemessen. Der Amtszeit-Gini zählt
alle neu aufgenommenen Credentials einschließlich ungewählter. Die
mittlere Amtsdauer zählt abgeschlossene Mandate einschließlich
Gründungsmandaten. Maxima für abgeschlossene und am Stichtag laufende
Mandate stehen in den Rohdaten. „Generationen“ zählt je 28 verschiedene
erstmals gewählte Credentials eine rechnerische Generation. Einzelne
Gründer können nach einem Wechsel später erneut gewählt werden.

| Regel | Amtszeit-Gini | Ø Amtsdauer (Wahlen) | Längste abgeschlossene Wartezeit (Wahlen) | Ungewählt am Ende | Längste laufende Wartezeit (Wahlen) | Gründer am Ende | Generationen |
|---|---:|---:|---:|---:|---:|---:|---:|
| FIFO (A) | 0,458–0,459 | 4,05–4,06 | 70–71 | 5 | 61–65 | 0–2 | 16 |
| Verzahntes FIFO (B) | 0,460–0,461 | 4,05–4,06 | 212–254 | 6–7 | 100–200 | 2 | 16 |
| Gleichverteilte Auslosung (C) | 0,456–0,458 | 4,05–4,06 | 234–271 | 3–6 | 85–262 | 0–4 | 16 |
| Adaptives Cap mit FIFO (D) | 0,472–0,473 | 4,75–4,76 | 135–176 | 5 | 61–65 | 0–1 | 16 |
| Festes Cap mit FIFO (F) | 0,470–0,477 | 8,15–8,23 | 2.886–2.903 | 4–5 | 46–61 | 0–1 | 16 |
| Kapazitätsgewichtete Auslosung | 0,517–0,527 | 4,05–4,06 | 431–596 | 7–8 | 200–624 | 0–2 | 16 |
| Festes Cap mit gleichverteilter Auslosung | 0,477–0,485 | 8,07–8,27 | 3.079–3.122 | 1–7 | 83–136 | 1 | 16 |
| Festes Cap mit gewichteter Auslosung | 0,508–0,526 | 8,15–8,16 | 3.182–3.491 | 7–9 | 314–369 | 0–1 | 16 |

Alle anfänglichen Gründer wurden mindestens einmal abgelöst. Die festen
Caps hielten jede neue Kohorte bei höchstens einem Sitz. Die anderen Regeln
erreichten acht bis neun Sitze in einer einzelnen neuen Kohorte. Bei 28
Sitzen liegt die theoretische AQ7-Blockadegrenze bei acht. Die
Kapazitätsgewichtung ging in beiden Seeds mit einem höheren Amtszeit-Gini
als die jeweilige ungewichtete Auslosung einher. Für den gewählten Takt
hat FIFO die kürzeste längste abgeschlossene Wartezeit. Das feste Cap
verlängert die Wartezeit und begrenzt die gleichzeitige Kohortenbelegung.
Die Ergebnisse gelten für diese synthetischen Bewerbungsfolgen.
