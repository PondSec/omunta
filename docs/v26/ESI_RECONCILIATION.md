# ESI-Abgleich der v0.25-Langzeitzahlen

Werkzeug: `python tools/v26/esi_reconcile.py --out research/v26/esi-reconciliation.json`
(≈ 25 s; exakte Brüche und ganzzahlige Atome, Registry-Prüfung mit dem
echten Konsenscode). Test: `test_esi_reconciliation_headline_and_recursion`.

## 1. Die vier v0.25-Zahlen sind arithmetisch konsistent

| Größe | Herleitung | Wert | v0.25 |
|---|---|---|---|
| Guardian-Budget pro Tag | 20 OMT · 288 Runden · 60 % | 3456 OMT | – |
| gesperrter Zufluss pro Tag | · 46 % | 1589,76 OMT | – |
| X (gesperrter Bestand) | · 180 Tage Sperrfrist | **286 156,8 OMT** | 286 156,8 |
| aktuell gebunden | X/3 (drei offene Verpflichtungen zu Epochenbeginn, weil die Frist inklusiv ist: Epoche L + Beweisfenster W = 2 Tage) | **95 385,6 OMT** | 95 385,6 |
| Koalitionsreserve 16 Sitze | · mc/n = 6/16 | **35 769,6 OMT** | 35 769,6 |
| gedeckter Gewinn | · P = 0,900924 · V = 5/8 / Ziel 10 | **2014,11 OMT** | 2014,10 (abgerundet) |

Rekursion der Epochenbindung: `b_e = X_e − b_(e−1) − b_(e−2)`. Bei
konstantem X folgt `b_e = b_(e−3)`: periodisch mit Periode 3, nicht
konvergent. Mit der 180-Tage-Rampe (180 ≡ 0 mod 3) fallen die drei Phasen
zusammen und jede Epoche bindet genau X/3; während der Rampe pendelt das
Verhältnis (1, 1/2, 1/3, 1/2, 2/5, 1/3, 3/7 …).

## 2. Was die Zahlen voraussetzen – und wo das nicht trägt

### 2.1 Statische Menge (M = n)

Die Koalitionsreserve `X/3 · mc/n` setzt voraus, dass der gesamte gesperrte
Bestand bei den n aktiven Guardians liegt. Unter bindenden Amtszeiten
(v0.24) rotiert die Rolle über den ganzen Pool M. Ein Credential hält im
Mittel `n/M` der Zeit ein Mandat und damit etwa `X/M` des Bestands.

Registry-Prüfung (v25-secure, [4], Pool 16, Sperrfrist 400 Runden, Zyklus
320): Anteil des gesperrten Bestands bei aktiven Guardians gemessen
**0,3157** gegen `n/M = 0,25`; gebundener Anteil gemessen 0,342 gegen
1/3. Die Abweichung zum Idealwert kommt daher, dass die Sperrfrist (400)
länger als der Rotationszyklus (320) ist.

| Sitze | Pool M | Koalition (Epoche) | gedeckter Gewinn V_static | V_dynamic |
|---|---|---|---|---|
| 16 | 16 | 35 769,6 | 2014,11 | 805,64 |
| 16 | 100 | 5 723,1 | 322,26 | 128,90 |
| 16 | 1000 | 572,3 | 32,23 | 12,89 |
| 64 | 1000 | 2 098,5 | 100,44 | 35,45 |
| 202 | 1000 | 6 486,2 | 295,07 | 98,36 |

(OMT, wertlose Testeinheiten; Spalten aus `rotation_dilution`.)

### 2.2 V bei 16 Sitzen = 5/8

`V_static = 1 − (mnq − mc)/n = 1 − (12 − 6)/16 = 5/8`. Die Formel nimmt an,
dass der Angreifer während des Recycling-Horizonts (105 120 Runden) genau
seine nicht verurteilten Sitze behält und keinen weiteren gewinnt. Unter
Rotation gewinnt er neue Sitze hinzu. Allein aus A1 folgt nur: in jeder
späteren Runde höchstens mnq Sitze, also

`V_dynamic = 1 − mnq/n`: [4] → 1/2, [4,4,4,4] → 1/4, flach [16] → 3/8.

v0.26 verwendet für `v26-decentralized` in der CONSERVATIVE-Kategorie
`V_dynamic` (`econ/view.py`, `test_v_bounds_and_v26_conservative_uses_dynamic_bound`).
v25-secure zeigt unverändert die v0.25-Werte.

## 3. Korrigierte Kennzahlen

| Kategorie | v0.25 | v0.26-Lesart | Quelle |
|---|---|---|---|
| Labor 4 Guardians MODEL | 119,23 | 119,23 (unverändert) | v0.25 |
| Labor OBSERVED | 165,60 | 165,60 (unverändert) | v0.25 |
| Labor CONSERVATIVE | 149,19 (V = 1) | **74,60** (V = 1/2) | `esi_corrections` |
| GUARANTEED | 0 | 0 | – |
| Jahr 1, 16 Sitze, G = 100, CONSERVATIVE | 201,41 | **80,56** (V_dynamic, M = 16) | |
| dito, Pool M = 100 | – | **12,89** | |
| dito, Pool M = 1000 | – | **1,289** | |

Lesart: ESI ≥ 10 Zielmarge im Modell; 1 < ESI < 10 negative erwartete
Nettorendite, aber unter Zielmarge; ESI < 1 positiver erwarteter Anreiz
unter den Annahmen. Bei großem Pool liegt die Jahr-1-Kennzahl für 16 Sitze
damit unter dem Zielwert. Das ist kein neuer Fehler von v0.26, sondern
eine Folge der Rotation, die v0.25 nicht eingerechnet hatte.

## 4. Kampagnensicht

Pro Kampagne beschlagnahmt eine Verurteilung den gesamten gesperrten
Bestand der verurteilten Credentials, nicht nur den gebundenen Teil. Der
noch nicht gereifte Bestand ist `U ≥ X·(1 − 3/180)`. Diese Sicht ist für
die Abschreckung eines Einzelnen günstiger, ändert aber nicht die
Verdünnung durch M.

## 5. Mögliche Regel (nicht umgesetzt)

Kohorten verurteilter Credentials vom Recycling ausschließen. Das würde
den Rückgewinn eines Angreifers über neue Credentials derselben Kohorte
senken. Nicht umgesetzt, weil es ehrliche Mitglieder derselben Kohorte
mitbestraft; offen in [NEXT_STEPS.md](NEXT_STEPS.md).
