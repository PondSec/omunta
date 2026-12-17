# Adaptive Q7 (AQ7)

## Regel

Sieben Regionen mit je n Sitzen, n ein Vielfaches von 4 (4 ≤ n ≤ 804). Mit
N = 7n gelten:

| Größe | Definition |
|---|---|
| T | ⌊2N/3⌋ + 1 (globale Schwelle) |
| F | ⌊0,3 · N⌋ (Ziel-Toleranz) |
| d | ⌊2F/5⌋ + 1, bei n = 4 fest d = 3 (Deckel je Region) |
| h | ⌊(5d − 1)/2⌋ (Budget für fünf Regionen) |
| r | n − d + 1 (regionale Mindestüberlappung) |

Sei s_i die Zahl der Signaturen aus Region i und m_i = min(n − s_i, d) das
gedeckelte Defizit. Ein Signatursatz ist ein Quorum genau dann, wenn

1. Σ s_i ≥ T und
2. für jede der 21 Fünfergruppen G ⊂ {1,…,7}: Σ_{i∈G} m_i ≤ h.

Bedingung 2 ist gleichbedeutend damit, dass die Summe der fünf größten m_i
höchstens h ist, denn die schwerste Fünfergruppe besteht aus den fünf
größten m_i. Die Produktionsversion prüft deshalb
`sum(sorted(m)[2:]) ≤ h`.

## Parameter (Auszug, COMPUTED)

| n | N | T | F | d | h | r | Toleranz | 2T − N |
|---|---|---|---|---|---|---|---|---|
| 4 | 28 | 19 | 8 | 3 | 7 | 2 | 7 | 10 |
| 8 | 56 | 38 | 16 | 7 | 17 | 2 | 17 | 20 |
| 12 | 84 | 57 | 25 | 11 | 27 | 2 | 27 | 30 |
| 20 | 140 | 94 | 42 | 17 | 42 | 4 | 42 | 48 |
| 44 | 308 | 206 | 92 | 37 | 92 | 8 | 92 | 104 |
| 120 | 840 | 561 | 252 | 101 | 252 | 20 | 252 | 282 |
| 804 | 5628 | 3753 | 1688 | 676 | 1689 | 129 | 1689 | 1878 |

Vollständige Tabelle: `research/v32/math/aq7_math.json` (n = 4 … 804).

## Implementierungen

* **Produktion** `src/omunta/core/aq7.py`: nur Ganzzahlen, `params(n)` mit Cache,
  `accept(counts, n)`, `worst_group_load`, `min_blocking`, `guaranteed_tolerance`,
  `max_non_quorum`, `min_quorum_size`, `global_overlap`, `analysis`.
* **Referenz** `tests/v32/aq7_reference.py`: unabhängig geschrieben, Parameter mit
  `fractions.Fraction`, prüft alle 21 Fünfergruppen explizit.
* **Konsens** `core/quorum.py`: Regel `AQ7 = "aq7"`. Die Sitzgrenze `MAX_SEATS` wird nur
  für `aq7` auf 7 × 804 angehoben. Der Geometrie-Digest nutzt die Domäne
  `OMUNTA/v0.32/geometry` und bindet Regel und Sitze je Region. Damit kann kein
  bestehendes Profil (dual: `OMUNTA/v0.19`, q7: `OMUNTA/v0.28`) mit AQ7 verwechselt werden.
* **Profil** `v32-adaptive-q7` in `core/params.py` (`AQ7_PROFILES`). Die alten Profile
  sind unverändert. Bei n = 4 ist AQ7 identisch zur v0.28-Q7-Regel (78.125 Vektoren
  geprüft).

## Konfliktprüfung

`quorum.aq7_min_conflict` liefert für ehrliche Knoten die minimale Überlappung 2T − N
mit einem per Assertion geprüften Zeugen. Mit einer Grenze für byzantinische Sitze
nutzt sie für n = 4 den Q7-Pfad und für n ≤ 8 Brute Force. Für größere n ist
`conflict_possible` konservativ: Die Funktion meldet „möglich“, sobald die globale
Schranke das nicht ausschließt.

## Was die Regel garantiert und was nicht

Die Regel liefert **kombinatorische** Garantien: Je zwei Quoren überlappen in mindestens
2T − N Sitzen und in mindestens drei Regionen mit jeweils ≥ r Sitzen. Bis zu h beliebig
verteilte Ausfälle blockieren nicht, zwei ganze Regionen ebenfalls nicht.
Volle BFT-Sicherheit braucht darüber hinaus ein korrektes Protokoll (Sign-once,
Zertifikatsprüfung, Synchronisationsannahmen) und eine Schranke für byzantinische Sitze
**unter** 2T − N. Diese Schranke ist eine Annahme über die Sitzvergabe und wird im
30-Jahres-Modell nur mit einer Wahrscheinlichkeit belegt
(siehe [THIRTY_YEAR_MODEL.md](THIRTY_YEAR_MODEL.md)).
