# Abschlussbericht v0.32 – Adaptive Q7 und PoCC

Branch `dev-adaptive-q7`, Start f33c73a, gemergt nach `dev` zusammen mit `dev-todo`.

## Ergebnis in Kürze

* **AQ7** (7 × n, 28 … 5 628 Sitze) ist implementiert, unabhängig referenziert und
  erschöpfend bis n = 20 ohne Abweichung geprüft. Bewiesen sind Monotonie, Symmetrie,
  Toleranz min(N − T, h), globale Überlappung 2T − N, regionale Überlappung ≥ r in ≥ 3
  Regionen, zwei ganze Regionen und die Q7-Gleichheit bei n = 4.
* **Maximalität:** Q7 ist maximal (Brute Force). AQ7 ist genau bei ungeradem d eindeutig
  maximal, bei geradem d ist die Frage offen.
* **Dimensionierung:** Faktor 20 verworfen. Bei ε = 1 % über 30 Jahre: 84 / 140 / 308 Sitze
  für 10 / 15 / 20 % sind exakt minimal, für 25 % reichen 812 (840), für 30 % 5 404 (5 628).
  Korrelierte Fehler (ρ ≥ 0,01 bei 25 %) lassen sich mit keiner Größe ausgleichen.
* **Rekonfiguration:** Laborengine mit COMMIT/READY, Linie, Journal, SafetyHalt und Reserve
  ohne Burn. 12 Tests grün. Nicht in omuntad.
* **PoCC:** Laborprofil. Nicht-Verstärkung bewiesen. 64 GiB passt zu keinem k = 32-Plot
  (≈ 97,5 GiB). Bandbreite ist nur eine Messung. Monetäre Untergrenze 0 €.
* **Skalierung:** Kryptografie ist nicht die Grenze. Zuerst begrenzen die Lieferbelege
  (196 Sitze), dann der 2-MiB-Rahmen (≈ 316 Signaturen). Echtes Mehrprozess-Netz mit
  28 Sitzen: Toleranz und Halt bestätigt, **keine Wiederaufnahme nach Halt**.
* **UI:** „Konsens & Dezentralisierung“ in Explorer und Operator-UI, DE/EN, hell/dunkel,
  jede Zahl gekennzeichnet. Das Laborprofil wird nicht als mainnet-reif gezeigt.

## Reife

| Stufe | Bewertung |
|---|---|
| privates Labor (localhost) | AQ7 mit 28 Sitzen lauffähig, Rekonfiguration nur Laborengine |
| privates Testnetz mit mehreren Teilnehmern | nicht bereit (Q7-003a, Q7-003b, SCALE-001f) |
| öffentliches Testnetz | nicht bereit |
| Mainnet | nicht bereit |

## Offen

Q7-001a, Q7-003a, Q7-003b, Q7-004 (Paper), POCC-001-Restarbeit. Siehe TODO.md.
