# Langfristige Wirtschaft v0.25 (Simulation)

Werkzeug: `tools/v25/longterm_sim.py`, Daten: `research/v25/longterm.json`
(Art: **SIMULATION**, Git-Revision `8c469dd`). Tests der Invarianten:
`tests/v25/test_longterm.py`.

## Experiment

* **Ziel:** Entwicklung von Emission, gesperrter und gebundener Reserve und
  absicherbarem Vorteil über 30 Jahre und bis nach der letzten Emission.
* **Hypothese:** Ohne Gebühren fällt die Reserve mit jedem Halving auf die
  Hälfte und 180 Tage nach der letzten Emission auf 0; die Emission
  erreicht genau die Höchstmenge.
* **Voraussetzungen / Annahmen:** normative Parameter (300 s/Runde,
  L = W = 288 Runden = 1 Tag, Sperrfrist 180 Tage, 60 % Guardian-Anteil),
  alle Full-Node-Aufgaben geliefert (100 %), keine Verurteilungen,
  Gebühren werden den Guardian-Sitzen gutgeschrieben und wie Vergütung
  zu 46 % gesperrt. Gebühren sind **angenommene** Szenarien, keine
  Prognosen und keine Marktpreise.
* **Aufbau:** exakte Tagesschritte (Ganzzahl-Atome) über 45.985 Tage
  (≈ 125,9 Jahre), Emission halving-genau über `params.reward`, Buckets mit
  Reife nach 180 Tagen, Verpflichtungen je Tag (Epoche) mit Frist
  Epochenende + W, Reifung nur bis `locked − bound` (wie im Konsens).
  Täglich geprüft: `issued + unissued = scheduled`, `issued ≤ Maximum`,
  `locked = Σ Buckets ≥ bound`.
* **Berechnungsweg:** Reserve aggregiert über alle Sitze; der absicherbare
  Vorteil je Netzgröße n verteilt die laufende Epochenbindung gleichmäßig
  auf n Sitze und nimmt die `min_conflict` Sitze als Koalition
  (G_max = R·P·V/10). Netzgrößen 100 und 202 analytisch (MAX_SEATS = 64,
  `exact_geometry: false`).
* **Reproduktion:** `python3 tools/v25/longterm_sim.py --out research/v25/longterm.json`

## Emission

Volle Emission bis Runde 13.033.019 (Tag 45.253): Summe exakt
1.681.679.994.534.540 Atome = Höchstmenge (`supply_check.equal = true`).
Nicht ausgegebene Vergütungen (`unissued`) sind im Modell 0, weil alle
Aufgaben als geliefert angenommen sind; nicht gelieferte Aufgaben würden
als nicht ausgegeben gezählt und die Geldmenge unter der Höchstmenge
lassen (Parameter `delivered_percent`, nicht als Szenario ausgewertet).

## Reserve aller Guardians (OMT)

| Szenario (Gebühr/Tag, angenommen) | Jahr 1 gesperrt | Jahr 1 laufende Epoche | Jahr 30 gesperrt | Jahr 30 laufende Epoche | nach letzter Emission gesperrt |
|---|---|---|---|---|---|
| keine Nachfrage (0) | 286.156,8 | 95.385,6 | 2.235,6 | 745,2 | **0** |
| sehr gering (1) | 286.239,6 | 95.413,2 | 2.318,4 | 772,8 | 82,8 |
| moderat (100) | 294.436,8 | 98.145,6 | 10.515,6 | 3.505,2 | 8.280 |
| starkes Wachstum (10·1,5^Jahr, max 10.000) | 287.282,9 | 95.761,4 | 830.235,6 | 276.745,2 | 828.000 |
| Stagnation (20·Jahr, max 100) | 287.405,9 | 95.803,5 | 10.515,6 | 3.505,2 | 8.280 |
| Rückgang (1.000·0,8^Jahr) | 356.165,5 | 118.707,6 | 2.322,7 | 774,2 | 0 |

Verzögerte Freigaben durch Bindung (`deferred_releases`): 0 in allen
Szenarien, weil Sperrfrist (180 Tage) ≫ Epoche + Frist (2 Tage).

## Absicherbarer Vorteil bei ESI ≥ 10 (ohne Gebühren)

P = 0,900924 (konservativ), V = 1 (ein Angreifer, kein Rückfluss). Für
V = V_geom (MATHEMATICAL_MODEL §5) mit V_geom multiplizieren.

| Guardians | min_conflict | Jahr 1 (OMT) | Jahr 30 (OMT) | nach letzter Emission |
|---|---|---|---|---|
| 4 | 2 | 4.296,76 | 33,57 | 0 |
| 7 | 3 | 3.682,94 | 28,77 | 0 |
| 16 | 6 | 3.222,57 | 25,18 | 0 |
| 28 | 10 | 3.069,11 | 23,98 | 0 |
| 52 | 18 | 2.974,68 | 23,24 | 0 |
| 100 (analytisch) | 34 | 2.921,80 | 22,83 | 0 |
| 202 (analytisch) | 68 | 2.892,87 | 22,60 | 0 |

Mehr Guardians verteilen dieselbe Reserve auf mehr Sitze; die
Konfliktkoalition wächst etwa mit n/3, deshalb sinkt G_max nur leicht.
Mit moderaten Gebühren (100 OMT/Tag) bleibt nach der letzten Emission
für 4 Guardians G_max = 124,33 OMT, bei 1 OMT/Tag 1,24 OMT.

## Sensitivität (16 Sitze, Jahr 1, G_max in OMT)

| P \ V | 1/2 | 5/8 | 4/5 | 1 |
|---|---|---|---|---|
| 1/2 | 894,24 | 1.117,80 | 1.430,78 | 1.788,48 |
| 9/10 | 1.609,63 | 2.012,04 | 2.575,41 | 3.219,26 |
| 0,900924 | 1.611,28 | 2.014,11 | 2.578,06 | 3.222,57 |
| 99/100 | 1.770,60 | 2.213,24 | 2.832,95 | 3.541,19 |
| 1 | 1.788,48 | 2.235,60 | 2.861,57 | 3.576,96 |

## Break-even

Damit die gesperrte Reserve nach der letzten Emission wieder dem Niveau
von Jahr 1 (286.156,8 OMT) entspricht, braucht es Gebühren von
**3.456 OMT pro Tag** an die Guardian-Sitze (0,46 · 180 · f = R).

## Full Nodes (Einkommen je Mitglied des Service-Pools, OMT/Tag)

Pool-Obergrenze 1.024 Mitglieder (`service_pool_max`), Guardians 4.

| Population | im Pool | Anteil mit Einkommen | Jahr 0 | Jahr 4 | Jahr 30 |
|---|---|---|---|---|---|
| 10 | 10 | 1 | 230,40 | 115,20 | 1,80 |
| 100 | 100 | 1 | 23,04 | 11,52 | 0,18 |
| 1.000 | 1.000 | 1 | 2,304 | 1,152 | 0,018 |
| 10.000 | 1.024 | 64/625 | 2,25 | 1,125 | 0,0176 |
| 100.000 | 1.024 | 32/3125 | 2,25 | 1,125 | 0,0176 |
| 1.000.000 | 1.024 | 16/15625 | 2,25 | 1,125 | 0,0176 |

Große Populationen sind analytisch gerechnet: Das Einkommen je
Pool-Mitglied ist durch die Pool-Obergrenze begrenzt, der Anteil der
Population mit Einkommen sinkt mit 1.024/Population.

## Rotation, Generationenwechsel, inaktive Mandate, Recycling

* Rotation und vollständiger Generationenwechsel verändern die aggregierte
  Reserve nicht; die Reserve bleibt beim Credential gesperrt und
  verpflichtet, bis Sperrfrist und Fristen abgelaufen sind
  (DYNAMIC_RESERVE). Pro Sitz sinkt die Reserve neuer Mitglieder, weil sie
  erst ab Amtsantritt verdienen: Ein neues Mitglied hat in den ersten
  Epochen kaum Reserve. Das ist eine reale Schwäche: **Ein frisch
  rotierter Sitz ist wirtschaftlich fast ungedeckt.** Der konservative R
  (kleinste Beträge) bildet das ab.
* Inaktive Mandate erhalten keine Vergütung und bauen keine Reserve auf.
* Recycling: Ohne Verurteilungen bleibt der Pool leer
  (`confiscated_pool = 0`). Ein Testlauf mit Beschlagnahme
  (`test_confiscation_moves_the_whole_locked_reserve_once`) zeigt die
  einmalige Übertragung der gesamten gesperrten Reserve.

## Liquidität und verfügbare Geldmenge

Gesperrter Anteil der ausgegebenen Menge: 27,6 % am Tag 0, 13,6 % nach
einem Jahr, 0,013 % im Jahr 30 (ohne Gebühren). v0.25 ändert die Gesamtmenge nicht und
verlängert die Sperre höchstens um Epoche + Frist.

## Einschränkungen

Keine Marktpreise, keine Nachfrage-Rückkopplung, keine Verurteilungen im
Hauptlauf, gleichmäßige Reserve je Sitz (real ungleich durch Rotation),
Gebührenszenarien in Gleitkomma erzeugt und auf 0,01 OMT gerundet (nur
Eingabe des Werkzeugs, kein Konsenscode).
