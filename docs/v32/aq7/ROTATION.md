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
