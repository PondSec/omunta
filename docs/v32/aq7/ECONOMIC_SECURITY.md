# Ökonomische Sicherheit

Kennzeichnung jeder Zahl: **PROVEN** (aus Protokollregeln), **MEASURED**, **MODELLED**
(aus Annahmen berechnet), **ASSUMED**, **UNKNOWN**. Ein OMT-Preis wird nicht angenommen
(UNKNOWN).

## Beweisbare monetäre Untergrenze: 0 € (PROVEN)

Das Protokoll legt Ressourcenmengen fest (S0, B0, Probezeit), aber keine Preise. Ein
Angreifer, der ungenutzten Speicher und Upload bereits besitzt, hat keine Grenzkosten.
Aus den Regeln folgt deshalb keine positive Euro-Untergrenze für einen Angriff. Alle
Euro-Werte unten sind MODELLED aus ASSUMED-Preisen.

## Annahmen (ASSUMED)

| Szenario | €/TiB·Monat | €/Mbit·Monat | €/kWh | W je Einheit |
|---|---|---|---|---|
| niedrig | 1,5 | 0,2 | 0,10 | 3 |
| mittel | 4,0 | 1,0 | 0,25 | 5 |
| hoch | 10,0 | 4,0 | 0,40 | 8 |

Profi-Kostenfaktor 0,35. Einheitenmix siehe RESOURCE_MODEL.md.

## Nach Netzgröße (MODELLED, mittlere Preise, Angreiferanteil 25 %)

| Teilnehmer | n | Sitze | tolerierter f (ε = 1 %) | Qualifikation € | laufend €/Monat |
|---|---|---|---|---|---|
| 100 | 12 | 84 | 10 % | 2 490 | 421 |
| 500 | 60 | 420 | 20 % | 12 452 | 2 106 |
| 1 000 | 120 | 840 | 25 % | 24 904 | 4 212 |
| 10 000 | 120 | 840 | 25 % | 249 039 | 42 115 |
| 100 000 | 120 | 840 | 25 % | 2 490 386 | 421 152 |
| 1 000 000 | 120 | 840 | 25 % | 24 903 863 | 4 211 520 |

„Qualifikation“ sind die Kosten, um über die Probezeit 25 % der qualifizierten Einheiten
zu halten. Bei 100 Teilnehmern trägt der Pool nur 84 Sitze und damit nur einen
tolerierten Anteil von 10 %. Ein Angreifer mit 25 % ist dort nicht abgedeckt.

## Hardwarepreisverfall (MODELLED, 10 000 Teilnehmer, f = 25 %)

| jährlicher Preisverfall | Jahr 1 | Jahr 30 | Summe 30 Jahre |
|---|---|---|---|
| 0 % | 505 382 € | 505 382 € | 15,2 Mio. € |
| 10 % | 505 382 € | 23 804 € | 4,8 Mio. € |
| 20 % | 505 382 € | 782 € | 2,5 Mio. € |

## Emission (PROVEN, aus den Protokollkonstanten)

20 OMT je Block in Jahr 1 und 2, danach Halbierung nach dem bestehenden Plan. Davon
gehen 54 % sofort an Guardians und 46 % als Reserve. Summe über 30 Jahre: 16 718 672 OMT.
Die Reserve ist **aufgeschobene Vergütung**. Sie gibt kein Stimmgewicht, keinen Sitz und
kein Auswahlgewicht, und sie verfällt bei zertifiziertem Fehlverhalten. In der
Laborengine wird keine Münze vernichtet: Gebühren werden aufgeteilt, und `supply_check`
prüft die Geldmenge nach jedem Block.

## Folgerungen

* Mit wachsender Teilnehmerzahl steigen die modellierten Angriffskosten linear, aber nur
  unter den Preisannahmen.
* Fällt der Hardwarepreis schnell, werden Angriffe in späten Jahren billig. Die
  Probezeit verzögert, verhindert aber nicht.
* Sicherheit hängt damit an der Annahme, dass kein Angreifer einen großen Teil der
  qualifizierten Kapazität besitzt. Das ist eine Annahme und kein Beweis.

Werkzeug: `tools/v32/economics.py`, Rohdaten `research/v32/economics/economics.json`.
