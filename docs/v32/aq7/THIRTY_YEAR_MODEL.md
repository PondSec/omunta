# 30-Jahres-Risikomodell und Dimensionierung

**Der Faktor 20 ist verworfen.** Die Größe des Guardian-Satzes folgt hier aus einer
ausdrücklichen Risikoschranke über 30 Jahre.

## Ereignisse

Je Wahl (Neubesetzung des Satzes) werden getrennt betrachtet:

| Ereignis | Bedeutung | Bedingung bei X fehlerhaften Sitzen |
|---|---|---|
| E_int | Verlust der Schnittgarantie: zwei widersprüchliche Quoren wären möglich | X ≥ 2T − N |
| E_blk | Blockade: Fehlerhafte können jedes Quorum verhindern | X ≥ N − T + 1 oder eine Fünfergruppe mit gedeckelter Last > h (obere Schranke über 21 Gruppen) |
| E_ctl | Kontrolliertes Quorum: Fehlerhafte bilden allein ein Quorum | X ≥ T |

E_int ist eine *notwendige* Bedingung für widersprüchliche Finalität. Ob sie tatsächlich
eintritt, hängt zusätzlich vom Verhalten der Fehlerhaften und vom Netz ab. Das Modell
überschätzt das Sicherheitsrisiko daher bewusst. Verfügbarkeit (ehrliche, aber offline
Sitze) und Wiederherstellungszeit stehen in eigenen Abschnitten.

## Schranke über 30 Jahre

30 Jahre mit einer Wahl je 6 000 s ergeben 157 788 Wahlen. Gefordert ist
P(irgendeine Wahl schlecht) ≤ ε. Mit dem Union-Bound genügt ein Budget je Wahl von
ε / 157 788. Bei ε = 1 % ist das 10^−7,198. Der Union-Bound gilt **für jede Abhängigkeit
zwischen den Wahlen**, auch bei vollständig korrelierten Wahlen. Eine Unabhängigkeit der
Wahlen wird also nicht angenommen.

## Modelle für X innerhalb einer Wahl

* **Binomial**: Jeder Sitz ist unabhängig mit Wahrscheinlichkeit f fehlerhaft
  (großer Kandidatenpool). Exakt mit `scipy.stats.binom.logsf`.
* **Hypergeometrisch**: endlicher Pool P mit Anteil f, Ziehen ohne Zurücklegen.
* **Beta-Binomial**: korrelierte Fehler (gemeinsamer Betreiber, ISP, Rechenzentrum) mit
  Korrelation ρ.
* **Betreiberblöcke**: Ein Betreiber hält k Sitze gemeinsam.
* **Gewichtete Auswahl ohne Zurücklegen**: Die Binomialverteilung mit dem größten
  Einzelgewicht dominiert. Per Monte Carlo geprüft (4 000 Ziehungen, die Schranke hält).

## Ergebnisse (ε = 1 %, COMPUTED)

| f | kleinstes stabiles n (N) | Hypothese | Bewertung |
|---|---|---|---|
| 10 % | 12 (84) | 84 | exakt minimal |
| 15 % | 20 (140) | 140 | exakt minimal |
| 20 % | 44 (308) | 308 | exakt minimal |
| 25 % | 116 (812) | 840 | 840 reicht, ist aber nicht minimal |
| 30 % | 764 (5 348) für E_int, 772 (5 404) für E_blk | 5 628 | 5 628 reicht, nicht minimal |
| 33 % | im Bereich n ≤ 804 nicht erreichbar | – | 556 000 … 824 000 Sitze geschätzt |

Strengere Schranken: Bei f = 30 % und ε = 0,1 % wären ≈ 6 216 Sitze nötig, mehr als der
untersuchte Bereich. Vollständige Tabelle für alle f und ε: research/v32/TABLES.md §2.

## Empfindlichkeit

Ein Schätzfehler von ±2,5 Prozentpunkten im Fehleranteil verändert die nötige Größe stark:

| f | −2,5 pp | Basis | +2,5 pp |
|---|---|---|---|
| 10 % | 8 | 12 | 12 |
| 15 % | 12 | 20 | 28 |
| 20 % | 28 | 44 | 68 |
| 25 % | 68 | 116 | 240 |

## Korrelation ist der begrenzende Faktor

Mit Beta-Binomial-Korrelation gibt es eine **untere Grenze**, die keine Größe unterschreitet:
P(Anteil ≥ 1/3) konvergiert gegen einen festen Wert. Bei f = 25 % und ρ = 0,01 ist das
10^−1,48, bei f = 20 % und ρ = 0,05 sind es 10^−1,08. Dort ist **kein n ausreichend**.
Betreiberblöcke vervielfachen die nötige Größe ungefähr mit der Blockgröße
(f = 20 %: 44 → 84 → 168 → 336 bei 1, 2, 4, 8 Sitzen je Betreiber).
Folgerung: Ohne wirksame Begrenzung gemeinsamer Betreiber (Kohorten-Cap, Regionen,
Ressourcenbelege) helfen größere Sätze kaum.

## Endlicher Pool

Bei P = 1 000 Kandidaten und f = 30 % braucht man n = 120 bei maximal möglichen 140.
Bei P = 100 sind höchstens 12 Sitze je Region möglich. Kleine Netze können hohe
Fehleranteile also grundsätzlich nicht tragen.

## Verfügbarkeit und Regionsausfall

Ganze Regionen fallen mit Wahrscheinlichkeit q aus. Zwei Regionen werden immer toleriert.
Damit ist P(Blockade) = 3,5·10^−8 bei q = 0,1 %, 3,4·10^−5 bei q = 1 % und 3,8·10^−3 bei
q = 5 %. Für unabhängige Ausfälle einzelner Sitze stehen Schranken in
`availability_correlated` (bei n = 4 und 10 % Ausfall liegt P(Blockade) zwischen
3,9·10^−4 und 8,4·10^−3).

## Numerische Stabilität

Exakte Bruchrechnung, scipy, Log-Raum und mpmath stimmen bis auf 6,3·10^−13 in log10 überein
(N = 84, 308, 840, 5 628).

## Grenzen des Modells

* f ist eine Annahme. Woher ein Angreifer seinen Anteil bekommt, beschreibt
  ECONOMIC_SECURITY.md.
* Adaptive Angreifer, die nach der Wahl Sitze korrumpieren, sind nicht modelliert. Die
  Rotation begrenzt nur die Dauer.
* Die Werte gelten für eine Wahl unter dem jeweiligen Modell. Ein falsches Modell (z. B.
  unterschätzte Korrelation) macht die Zahlen wertlos.

Werkzeug: `tools/v32/sizing.py`, Rohdaten: `research/v32/sizing/sizing.json`.
