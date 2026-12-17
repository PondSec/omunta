# Maximalität von Q7 und AQ7

## Frage

Gibt es eine größere symmetrische Quorumfamilie mit denselben Garantien, also mit gleicher
globaler Schwelle T, gleicher garantierter Toleranz τ und regionaler Überlappung ≥ r in
≥ 3 Regionen?

## Kompatibilität

Ein Signaturprofil s (|s| ≥ T) heißt *kompatibel*, wenn es jede Menge B aus N − τ Sitzen
(jede Menge, die bei τ Ausfällen noch lebt) in mindestens drei Regionen in ≥ r Sitzen
schneidet. Jede Familie, die Lebendigkeit bei τ Ausfällen **und** die regionale Garantie
gegenüber diesen Mengen liefern will, darf nur kompatible Profile enthalten.

Die Kompatibilität ist exakt berechenbar. Der Gegner wählt B voll in den zwei Regionen
mit den meisten Signaturen und in den anderen fünf Regionen jeweils
min(n, n − s_i + r − 1) Sitze. s ist genau dann kompatibel, wenn dieses größte B kleiner
als N − τ ist. Das ergibt ein Budget für die gedeckelten Defizite der fünf schwersten
Regionen von **5d − τ − 1**.

## Ergebnis

* **Q7 (n = 4) ist maximal.** Per Brute Force ohne die abgeleitete Formel: Alle 5.950
  Zählvektoren mit 19 oder 20 Stimmen sind gegen alle 21-Stimmen-Mengen geprüft. Es gibt
  0 kompatible Nicht-Q7-Vektoren und 0 nicht kompatible Q7-Vektoren. Alle Paare der
  840 minimalen Q7-Vektoren erfüllen die regionale Garantie.
* **AQ7 allgemein.** Für n ≥ 8 ist τ = h, also das kompatible Budget 5d − h − 1.
  Es ist genau dann gleich h, wenn 5d − 1 gerade ist, also **wenn d ungerade ist**.
  * d ungerade (z. B. n = 4, 8, 12, 20, 44, 60, 120): AQ7 ist die eindeutige maximale
    kompatible Familie (erschöpfend bestätigt für n = 4, 8, 12, 20).
  * d gerade (z. B. n = 16, 28, 80, 116, 764, 804): Das kompatible Budget ist h + 1. Es gibt
    mehr kompatible Profile als AQ7 (n = 16: 1.537). Diese größere Familie ist aber **nicht
    paarweise zulässig**, denn zwei Quoren mit Last h + 1 können wegen 2(h + 1) > 5d − 1 in
    fünf Regionen schwach überlappen (Satz 6 bricht). Unter den Familien mit gemeinsamem
    Budget ist AQ7 deshalb weiterhin die größte, die Satz 6 erfüllt.

## Offene Frage

Ob es für gerades d eine *nicht* budgetförmige, symmetrische und paarweise zulässige Familie
gibt, die echt größer als AQ7 ist, ist **nicht entschieden**. Der Satz oben deckt nur
Familien mit einem Lastbudget ab. Die Frage ist als Forschungsfrage in TODO.md
(Q7-001a) vermerkt.

Rohdaten: `research/v32/math/aq7_math.json`, Schlüssel `maximality_q7_bruteforce` und
`maximality_general`.
