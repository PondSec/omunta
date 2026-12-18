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

## Emission (PROVEN, aus den Protokollkonstanten)

20 OMT je Block in Jahr 1 und 2, danach Halbierung nach dem bestehenden Plan. Davon
gehen 54 % sofort an Guardians und 46 % als Reserve. Summe über 30 Jahre: 16 718 672 OMT.
Die Reserve ist **aufgeschobene Vergütung**. Sie gibt kein Stimmgewicht, keinen Sitz und
kein Auswahlgewicht. Die nominelle Reserve pro Sitz ist ein **Modellwert**.
Sie setzt vollständige Emission, gleichen Anteil pro Sitz und die reguläre
Sperrdauer voraus. Der durchsetzbare Verlust ist **UNKNOWN**. Er hängt von
tatsächlich gebundener, nach den Profilregeln einziehbarer Reserve und einem
fristgerecht zertifizierten Beweis ab. Ihr Euro-Wert bleibt offen. In der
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
