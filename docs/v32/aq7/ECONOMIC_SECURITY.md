# Ökonomische Sicherheit

Kennzeichnung jeder Zahl: **PROVEN** (aus Protokollregeln), **MEASURED**, **MODELLED**
(aus Annahmen berechnet), **ASSUMED**, **UNKNOWN**. Ein OMT-Preis wird nicht angenommen
(UNKNOWN).

## Beweisbare monetäre Untergrenze: 0 € (PROVEN)

Das Protokoll legt Ressourcenmengen fest (S0, B0, Probezeit), aber keine Preise. Ein
Betreiber kann vorhandene Kapazität nutzen und trotzdem Strom- oder Opportunitätskosten
haben. Deren Höhe folgt nicht aus den Regeln. Alle
Euro-Werte unten sind MODELLED aus ASSUMED-Preisen.

## Annahmen (ASSUMED)

| Szenario | €/TiB·Monat | €/Mbit·Monat | €/kWh | W je Einheit |
|---|---|---|---|---|
| niedrig | 1,5 | 0,2 | 0,10 | 3 |
| mittel | 4,0 | 1,0 | 0,25 | 5 |
| hoch | 10,0 | 4,0 | 0,40 | 8 |

Profi-Kostenfaktor 0,35 als Sensitivität für die Qualifikation. Die Teilnehmerzahl
bezeichnet die ehrliche Ausgangspopulation. Bei Anteil `f` umfasst die zusätzliche
Kapazität `ehrliche Einheiten × f/(1−f)`. Bruchteile sind Rechenwerte aus dem
Einheitenmix, abrufbar in den Rohdaten. Die Euro-Raten sind Szenarioannahmen im
Preisniveau 2026. Speicher- und Uploadraten setzen Tarife ohne enthaltenen Strom voraus.
Ein Kostemonat hat 30,44 Tage. Die Last bleibt über den Zeitraum konstant,
Energie wird durchgehend angesetzt, und die Beträge sind undiskontierte Summen.
Anschaffung, Ersatz, Aufstellkosten, Arbeitszeit, Inflation und Erlöse sind nicht
separat modelliert. Ein belegter Upload von 5 Mbit/s je Einheit ist eine
Kapazitätsannahme und gibt kein übertragenes Datenvolumen an.

## Nach Netzgröße (MODELLED, mittlere Preise, Angreiferanteil 25 %)

| Teilnehmer | n | Sitze | tolerierter f (ε = 1 %) | Qualifikation € | laufend €/Monat |
|---|---|---|---|---|---|
| 100 | 12 | 84 | 10 % | 2 490 | 421 |
| 500 | 60 | 420 | 20 % | 12 452 | 2 106 |
| 1 000 | 120 | 840 | 25 % | 24 904 | 4 212 |
| 10 000 | 120 | 840 | 25 % | 249 039 | 42 115 |
| 100 000 | 120 | 840 | 25 % | 2 490 386 | 421 152 |
| 1 000 000 | 120 | 840 | 25 % | 24 903 863 | 4 211 520 |

„Qualifikation“ bewertet die gebundene Kapazität über 180 Tage. Der separat
ausgewiesene Betrieb deckt 30 Jahre kontinuierlicher Kapazität ab. Kosten für
denselben Zeitraum dürfen dabei nur einmal angesetzt werden. Die Spalte zum
Anteil gibt den höchsten in der Binomialtabelle geprüften Wert an, dessen
stabile Sitzanforderung für das Intersektionsereignis bei ε = 1 % erfüllt ist.
Gleichverteilung über sieben Regionen ist eine Modellannahme. Insbesondere
passen bei den gewählten 64 GiB je Einheit keine k32-Plots gemäß der derzeitigen
PoCC-Kompatibilitätsprüfung. Die Tabellen bewerten Ressourcenszenarien.

## Betriebskosten über 30 Jahre (MODELLED)

Mittlere Preise, Angreiferanteil 25 %, jährlicher Preisrückgang von 10 %
für Speicher und Upload, gleichbleibender Strompreis. Alle Werte in Euro,
auf ganze Euro gerundet. Die Rohdaten enthalten auch die niedrigen und
hohen Preise sowie Szenarien mit 0 % und 20 % Preisrückgang.

| Teilnehmer | Speicher | Upload | Energie |
|---|---:|---:|---:|
| 100 | 1.963 | 39.262 | 22.465 |
| 500 | 9.815 | 196.310 | 112.324 |
| 1.000 | 19.631 | 392.620 | 224.647 |
| 5.000 | 98.155 | 1.963.098 | 1.123.236 |
| 10.000 | 196.310 | 3.926.196 | 2.246.472 |
| 50.000 | 981.549 | 19.630.981 | 11.232.360 |
| 100.000 | 1.963.098 | 39.261.963 | 22.464.720 |
| 500.000 | 9.815.491 | 196.309.813 | 112.323.600 |
| 1.000.000 | 19.630.981 | 392.619.625 | 224.647.200 |

### Preisrückgang für Speicher und Upload bei 10.000 Teilnehmern

| jährlicher Preisverfall | Jahr 1 | Jahr 30 | Summe 30 Jahre |
|---|---|---|---|
| 0 % | 505 382 € | 505 382 € | 15,2 Mio. € |
| 10 % | 505 382 € | 95 160 € | 6,4 Mio. € |
| 20 % | 505 382 € | 75 549 € | 4,4 Mio. € |

## Planemission und nominelle Reserve

Der Plan setzt 20 OMT pro Emissionsrunde zu 300 Sekunden an, mit erster Halbierung
ab Slot 420.420 am Ende des vierten Modelljahrs. Die jährlichen Atomsummen und
die 30-Jahre-Summe folgen exakt aus diesem Plan (**PROVEN**).
Für die Reserveprojektion (**MODELLED**) werden 60 % der Planemission als
Guardian-Budget angesetzt, davon rechnerisch 54 % sofort und 46 % verzögert.
Die 60 % stammen aus den v24-Profilen. Die Modellrechnung verwendet Jahresbeträge
und setzt gleichmäßige Zuteilung voraus. Die AQ7-Laborengine verwendet
eine feste Blockemission, individuelle Abrundung und zwölf Blöcke Sperrdauer.
Die Reserve ist **aufgeschobene Vergütung**. Sie gibt kein Stimmgewicht, keinen Sitz und
kein Auswahlgewicht. Die nominelle Reserve pro Sitz ist ein **Modellwert**.
Sie setzt vollständige Emission, gleichen Anteil pro Sitz und die reguläre
Sperrdauer voraus. Der durchsetzbare Verlust ist **UNKNOWN**. Er hängt von
tatsächlich gebundener, nach den Profilregeln einziehbarer Reserve und einem
fristgerecht zertifizierten Beweis ab. Ihr Euro-Wert bleibt offen. In der
Laborengine wird keine Münze vernichtet: Gebühren werden aufgeteilt, und `supply_check`
prüft die Geldmenge nach jedem Block.

### Halbierungen, Emissionsende und Reserve-Rundung (ECON-001, 2026-12-18)

Geprüft in [tests/v32/test_econ_halving_reserve.py](../../../tests/v32/test_econ_halving_reserve.py)
(**PROVEN** für die Planwerte, **getestet** für das zertifizierte Register):

* Alle 31 Halbierungsgrenzen: `reward(b) = reward(b−1) >> 1`, und `scheduled_between` stimmt in einem
  Fenster um jede Grenze mit der Einzelsumme überein. Nach dem letzten belohnten Slot
  (31 × 420.420 − 1 = 13.033.019, nach rund 124 Jahren) ist die Emission 0. Die Gesamtsumme ist exakt `MAX_SUPPLY_ATOMS`.
* Eine Ära dauert 1.459,8 Tage. Nach 30 Jahren (365,25 Tage) sind 7 Ären vollständig. Dann sind
  1.671.867.187.500.000 Atome geplant, also 99,42 % der Obergrenze.
* Die 46-%-Reserve mit kumulativer Rundung (`reserve_part`) sperrt über beliebige Gutschriften aus allen
  Ären, bis hinunter zu 1-Atom-Belohnungen, immer genau `⌊Summe · 46/100⌋`. Kein Atom geht verloren
  oder entsteht (Hypothesis, 300 Folgen). 100 Gutschriften zu 1 Atom sperren genau 46 Atome.
* Das zertifizierte Register überquert die zweite Halbierung und das Emissionsende mit ausgelassenen
  Dienstsitzen. In jedem Schritt gilt `scheduled = issued + unissued`, die Geldmengenidentität und
  `burned = 0`. Nach dem letzten Slot wächst die Emission nicht mehr, und ein Replay stellt denselben
  Zustand her.
* `ESI_GUARANTEED` wird nur mit dokumentierten **und** verifizierten Annahmen grün
  ([tests/v25/test_esi.py](../../../tests/v25/test_esi.py),
  `test_guaranteed_status_requires_verified_assumptions`). Heute erfüllt kein Netz diese Bedingung.

## Folgerungen

* Mit wachsender Teilnehmerzahl steigen die modellierten Angriffskosten linear, aber nur
  unter den Preisannahmen.
* Bei sinkenden Speicher- und Uploadpreisen steigt der Energieanteil an den
  modellierten laufenden Kosten.
* Sicherheit hängt damit an der Annahme, dass kein Angreifer einen großen Teil der
  qualifizierten Kapazität besitzt. Das ist eine Annahme und kein Beweis.

Werkzeug: `tools/v32/economics.py`, Rohdaten `research/v32/economics/economics.json`.
