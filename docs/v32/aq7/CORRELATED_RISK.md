# Korrelierte Ausfälle: Region, Betreiber, Infrastruktur (Q7-002)

Werkzeug: [tools/v32/correlated_risk.py](../../../tools/v32/correlated_risk.py),
Rohdaten: [research/v32/risk/correlated.json](../../../research/v32/risk/correlated.json),
Test: [tests/v32/test_correlated_risk.py](../../../tests/v32/test_correlated_risk.py).
Reproduktion: `python3 tools/v32/correlated_risk.py --samples 200000 --seed 3202`.

Das bestehende 30-Jahres-Modell ([THIRTY_YEAR_MODEL.md](THIRTY_YEAR_MODEL.md)) rechnet
Regionsausfälle und korrelierte Sitzfehler getrennt. Dieses Modell legt sie in eine
Hierarchie und zeigt für jede geplante Geometrie, wie stark Verfügbarkeit und
Fehlertoleranz von jeder Annahme abhängen. Alle Zahlen gelten **je Beobachtung**
(z. B. ein Tag). Sie sind Modellergebnisse unter den genannten Annahmen und keine
Messungen.

## Modell

| Ebene | Annahme | Basiswert |
|---|---|---|
| Zone | 3 Makrozonen mit 3, 2 und 2 Regionen (z. B. gemeinsames Seekabel, eine Rechtsordnung); Zone fällt mit q_zone aus | 10⁻⁴ |
| Region | jede Region fällt unabhängig mit q_region aus | 10⁻³ |
| Infrastruktur | 6 Anbieter (Cloud, AS, Hosting), Marktanteile geometrisch fallend ab dem größten Anteil; Anbieter fällt mit q_provider aus und nimmt alle bei ihm gehosteten Betreiberblöcke in allen Regionen mit | Anteil 35 % (35/24/17/11/8/5 %), q = 10⁻³ |
| Betreiber | Blöcke von k Sitzen eines Betreibers in einer Region, Block auf einem Anbieter; Betreiberabsturz q_operator | k = 1, q = 0,5 % |
| Sitz | unabhängiger Ausfall q_seat | 1 % |
| Kompromittierung | Betreiber mit p_operator (ganzer Block byzantinisch), Anbieter mit p_provider (alle Blöcke darauf byzantinisch) | 10 %, 0 |

*Verfügbarkeit:* Die erreichbaren ehrlichen Sitze je Region müssen die AQ7-Regel erfüllen
(vektorisiert, gegen `aq7.accept` geprüft). Monte Carlo mit 200.000 Stichproben je Punkt.
Kontrolle gegen exakte Aufzählung (n = 4, nur Sitzausfälle 10 %): exakt 3,14·10⁻³, innerhalb
des 95-%-Intervalls der Simulation. Wird kein Ausfall beobachtet, steht die einseitige
95-%-Schranke 3/S (< 2·10⁻⁵) in der Tabelle, nie 0.

*Sicherheit:* Widersprüchliche Zertifikate brauchen mindestens 2T − N byzantinische Sitze
(Satz 5, für alle n mit Z3 bewiesen). P(byzantinisch ≥ 2T − N) ist deshalb eine obere Schranke
des Risikos je Beobachtung. Sie wird exakt berechnet (Binomialmischung über alle
Anbieterteilmengen).

## Zwei feste Grenzen, die keine Sitzzahl aufhebt

1. **Drei ganze Regionen blockieren immer**, weil 3n > N − T für jedes n gilt. Damit ist
   P(mindestens drei Regionen fehlen) eine Untergrenze der Nichtverfügbarkeit. Mit einer
   Dreierzone ist sie praktisch gleich q_zone: 1,0·10⁻⁴ (Basis), 1,0·10⁻³ und 1,0·10⁻² für
   q_zone = 10⁻³ und 10⁻². Ohne Zonen und mit q_region = 10⁻³ wären es 3,5·10⁻⁸.
2. **Gleichmäßiger Verlust in allen Regionen.** AQ7 akzeptiert höchstens folgenden Verlust,
   wenn er alle sieben Regionen gleich trifft:

   | Sitze | 28 | 56 | 84 | 140 | 196 | 308 | 420 | 560 | 840 |
   |---|---|---|---|---|---|---|---|---|---|
   | Sitze je Region | 1 | 2 | 3 | 6 | 9 | 14 | 19 | 26 | 39 |
   | Anteil | 25 % | 25 % | 25 % | 30 % | 32,1 % | 31,8 % | 31,7 % | 32,5 % | 32,5 % |

   Ein Anbieter mit größerem Marktanteil ist ein einzelner Ausfallpunkt für das ganze Netz,
   gleich wie viele Sitze es gibt.

## Verfügbarkeit: Empfindlichkeit (Nichtverfügbarkeit je Beobachtung)

Jeweils ein Parameter verändert, alle anderen auf dem Basiswert.

| Parameter | Wert | 28 | 56 | 84 | 140 | 196 | 308 | 420 | 560 | 840 |
|---|---|---|---|---|---|---|---|---|---|---|
| Basis | – | 1,3e-3 | 8,8e-4 | 9,8e-4 | 9,4e-4 | 8,1e-4 | 8,6e-4 | 9,7e-4 | 1,0e-3 | 1,0e-3 |
| q_provider | 0 | 8,5e-5 | 7,0e-5 | 1,3e-4 | 1,4e-4 | 1,0e-4 | 1,2e-4 | 1,1e-4 | 1,0e-4 | 6,5e-5 |
| q_provider | 1e-2 | 1,3e-2 | 8,2e-3 | 8,4e-3 | 8,5e-3 | 8,4e-3 | 8,8e-3 | 9,2e-3 | 9,7e-3 | 9,8e-3 |
| q_provider | 5e-2 | 6,7e-2 | 4,8e-2 | 4,9e-2 | 4,8e-2 | 4,8e-2 | 5,0e-2 | 5,3e-2 | 5,4e-2 | 5,4e-2 |
| größter Anteil | 20 % | 5,7e-4 | 1,5e-4 | 1,1e-4 | 1,3e-4 | 8,0e-5 | 8,5e-5 | 1,1e-4 | 1,1e-4 | 1,2e-4 |
| größter Anteil | 50 % | 1,6e-3 | 1,4e-3 | 1,2e-3 | 1,1e-3 | 1,1e-3 | 1,1e-3 | 1,1e-3 | 1,1e-3 | 1,2e-3 |
| q_zone | 0 | 1,2e-3 | 6,9e-4 | 8,9e-4 | 8,5e-4 | 8,2e-4 | 8,9e-4 | 8,1e-4 | 9,0e-4 | 9,3e-4 |
| q_zone | 1e-3 | 2,2e-3 | 1,9e-3 | 1,7e-3 | 1,8e-3 | 1,8e-3 | 1,8e-3 | 1,8e-3 | 1,9e-3 | 2,0e-3 |
| q_zone | 1e-2 | 1,2e-2 | 1,1e-2 | 1,1e-2 | 1,1e-2 | 1,1e-2 | 1,1e-2 | 1,1e-2 | 1,1e-2 | 1,1e-2 |
| q_region | 1e-2 | 1,6e-3 | 1,0e-3 | 1,1e-3 | 1,0e-3 | 9,7e-4 | 1,0e-3 | 1,2e-3 | 1,0e-3 | 1,1e-3 |
| q_region | 5e-2 | 7,0e-3 | 6,0e-3 | 5,9e-3 | 5,3e-3 | 5,3e-3 | 5,1e-3 | 5,3e-3 | 5,2e-3 | 5,1e-3 |
| q_seat | 5e-2 | 1,8e-3 | 1,2e-3 | 1,3e-3 | 1,3e-3 | 1,1e-3 | 1,1e-3 | 1,2e-3 | 1,0e-3 | 1,2e-3 |
| q_seat | 1e-1 | 7,1e-3 | 1,9e-3 | 1,8e-3 | 1,7e-3 | 1,7e-3 | 1,6e-3 | 1,6e-3 | 1,6e-3 | 1,5e-3 |
| q_operator | 5e-2 | 2,0e-3 | 1,0e-3 | 1,3e-3 | 1,2e-3 | 1,2e-3 | 1,4e-3 | 1,3e-3 | 1,2e-3 | 1,2e-3 |
| Blockgröße k | 8 | – | 9,8e-4 | – | – | – | – | – | 9,4e-4 | 8,7e-4 |

Statistische Unsicherheit: bei 10⁻³ etwa ±1,4·10⁻⁴ (95 %). Unterschiede unter diesem Wert
sind Rauschen. Alle Werte und Intervalle stehen in der JSON-Datei.

**Lesart.** Die Basis liegt bei etwa 10⁻³, und das ist fast vollständig der Ausfall des
größten Anbieters (35 % > Grenze aus Tabelle oben). Ohne Anbieterausfälle sinkt die
Nichtverfügbarkeit um eine Größenordnung auf ≈ 10⁻⁴, dann dominiert die Dreierzone.
Mehr Sitze helfen gegen unabhängige Ausfälle (q_seat = 10 %: 7,1·10⁻³ bei 28 Sitzen,
1,5·10⁻³ bei 840), aber kaum gegen korrelierte. Bei 28 Sitzen ist die Toleranz mit 25 %
am kleinsten, deshalb reagiert diese Geometrie am stärksten auf Sitzausfälle.

## Sicherheit: Empfindlichkeit (P(byzantinisch ≥ 2T − N) je Beobachtung)

| Parameter | Wert | 28 | 56 | 84 | 140 | 196 | 308 | 420 | 560 | 840 |
|---|---|---|---|---|---|---|---|---|---|---|
| p_operator | 5 % | 5,6e-7 | 1,3e-12 | 3,5e-18 | 3,1e-27 | 2,8e-36 | 2,6e-56 | 2,6e-76 | 8,3e-100 | 9,9e-149 |
| p_operator | 10 % (Basis) | 2,4e-4 | 2,2e-7 | 2,3e-10 | 6,8e-15 | 2,1e-19 | 9,8e-30 | 4,9e-40 | 6,9e-52 | 6,9e-77 |
| p_operator | 20 % | 3,9e-2 | 4,5e-3 | 5,9e-4 | 5,5e-5 | 5,1e-6 | 1,1e-8 | 2,5e-11 | 3,9e-14 | 2,4e-20 |
| p_operator | 25 % | 1,4e-1 | 4,9e-2 | 1,9e-2 | 8,8e-3 | 4,1e-3 | 3,6e-4 | 3,3e-5 | 3,5e-6 | 1,7e-8 |
| p_operator | 30 % | 3,2e-1 | 2,1e-1 | 1,5e-1 | 1,6e-1 | 1,5e-1 | 8,5e-2 | 5,1e-2 | 3,7e-2 | 1,4e-2 |
| Blockgröße k | 2 | 9,2e-3 | 2,4e-4 | 7,0e-6 | 3,5e-8 | 1,8e-10 | 1,1e-15 | 7,2e-21 | 7,9e-27 | 2,3e-39 |
| Blockgröße k | 4 | 2,6e-2 | 9,2e-3 | 6,1e-4 | 9,1e-5 | 2,8e-6 | 1,4e-8 | 1,5e-11 | 3,2e-14 | 7,2e-21 |
| Blockgröße k | 8 | – | 2,6e-2 | – | – | – | – | – | 3,5e-8 | 1,5e-11 |
| p_provider | 10⁻³ | 1,6e-3 | 1,2e-3 | 1,1e-3 | 1,3e-3 | 1,3e-3 | 1,2e-3 | 1,2e-3 | 1,2e-3 | 1,1e-3 |
| p_provider | 10⁻² | 1,4e-2 | 1,2e-2 | 1,2e-2 | 1,3e-2 | 1,3e-2 | 1,3e-2 | 1,2e-2 | 1,2e-2 | 1,2e-2 |
| größter Anteil (p_provider = 10⁻³) | 20 % | 1,1e-3 | 3,6e-4 | 1,8e-4 | 1,2e-4 | 8,8e-5 | 3,4e-5 | 2,1e-5 | 1,7e-5 | 1,5e-5 |
| größter Anteil (p_provider = 10⁻³) | 30 % | 1,5e-3 | 9,4e-4 | 8,4e-4 | 9,7e-4 | 1,0e-3 | 1,0e-3 | 1,0e-3 | 1,0e-3 | 1,0e-3 |

**Lesart.** Gegen unabhängig kompromittierte Betreiber hilft Größe sehr stark, solange
p_operator deutlich unter dem Überlappungsanteil (2T − N)/N ≈ 33,6 % liegt. Betreiberblöcke
der Größe k wirken wie eine um den Faktor k kleinere Geometrie (840 Sitze mit k = 8 ≈ 105
unabhängige Einheiten). Eine kompromittierte Infrastruktur, die zusammen mit den übrigen
kompromittierten Betreibern über den Überlappungsanteil kommt, macht das Risiko gleich
p_provider, **unabhängig von der Sitzzahl**: Bei 30 % Anteil und 10 % kompromittierten
Betreibern liegt der erwartete Anteil bei 37 % > 33,6 %.

## Folgerungen für die Dimensionierung

1. Bis 840 Sitze ist die Sitzzahl nicht der begrenzende Faktor für die Verfügbarkeit.
   Begrenzend sind Infrastrukturkonzentration und Zonen mit drei oder mehr Regionen.
2. Eine wirksame Obergrenze je Anbieter ist nötig: unter der Grenze aus der Tabelle
   „Gleichmäßiger Verlust“ (≤ 25 % bis 84 Sitze, ≤ 30 % ab 140 Sitzen) mit Sicherheitsabstand
   für Binomialschwankung je Region. Mit 20 % Höchstanteil sinkt die Nichtverfügbarkeit
   auf ≈ 10⁻⁴.
3. Für die Sicherheit muss gelten: größter Infrastrukturanteil + Anteil kompromittierter
   Betreiber < (2T − N)/N. Das ist eine Annahme über die Vergabe, die das Protokoll heute
   nicht durchsetzt (Anbieter werden nicht erfasst).
4. Keine Zone darf drei Regionen enthalten, sonst ist q_zone die Untergrenze der
   Nichtverfügbarkeit.

## Grenzen

* Alle Parameter sind Annahmen, keine Messwerte. Die Tabellen zeigen Empfindlichkeit, keine
  Vorhersage.
* Ein Anbieter wird bei Ausfall vollständig angenommen. Teilausfälle (einzelne
  Rechenzentren) liegen dazwischen.
* Die Sicherheitsschranke 2T − N ist notwendig, aber nicht hinreichend für einen Konflikt;
  das wahre Risiko kann kleiner sein. Adaptive Angreifer, die nach der Wahl kompromittieren,
  sind wie im 30-Jahres-Modell nicht erfasst.
* Je Beobachtung, nicht über 30 Jahre summiert. Die Summierung über Wahlen steht im
  30-Jahres-Modell; Verfügbarkeitsausfälle sind vorübergehend und werden nicht summiert.
