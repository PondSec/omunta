# Mathematisches Modell v0.26 – Guardian-Auswahl, Rotation, Kohorten

Ausgangsstand `cb94dba` (v0.25, 1116 Tests grün,
`research/v26/regression-baseline-cb94dba.txt`). Alle Sätze gelten nur unter
den hier genannten Annahmen. Zahlen ohne Quelle stehen nicht in diesem
Dokument; jede Zahl verweist auf ein Werkzeug in `tools/v26/` mit festem
Seed oder auf eine geschlossene Formel.

## 1. Begriffe

| Symbol | Bedeutung |
|---|---|
| `n`, `m`, `n_r` | Sitze gesamt, Regionen, Sitze der Region r (MAX_SEATS = 64 im Konsens; größere `n` nur in der Forschung) |
| `F = n − ⌊(n−1)/3⌋` | flaches Quorum |
| `R = m − ⌊(m−1)/3⌋` | Zahl der Regionen, die ihr lokales Quorum erreichen müssen |
| `q_r = n_r − ⌊(n_r−1)/3⌋` | lokales Quorum |
| `mc` | `min_conflict`: kleinste Sitzzahl, mit der zwei widersprüchliche Zertifikate möglich sind (exakte DP, `core/quorum.py`, `research/geom26.py`) |
| `mb` | `min_blocking`: kleinste Sitzzahl, deren Ausfall jedes Zertifikat verhindert |
| `mnq` | `max_non_quorum`: größte Sitzmenge, die allein kein Zertifikat bildet |
| `W` | `cohort_rounds`, Länge einer Aufnahmekohorte in zertifizierten Runden (Default 2016 = 7 Tage bei 300 s) |
| `cap` | `cohort_seat_cap`, höchstens so viele Sitze pro Kohorte in jeder Konfiguration (Default 1) |
| `coh(x) = ⌊admitted(x)/W⌋` | Kohorte eines Credentials; `admitted` ist die zertifizierte Runde der ersten Aufnahme und hängt am Credential, nicht am Schlüssel |
| `E_30 = 157 788` | Wahlen in 30 Jahren (`⌊30·365,25·86400/(300·20)⌋`) |

Die geometrischen Größen aller Studiengrößen (4 … 256 Sitze) stehen in
`research/v26/geometry.json` (`tools/v26/geometry_study.py`). Für die
Größen bis 64 stimmt `geom26` mit der Konsens-Geometrie überein
(`tests/v26/test_research.py::test_geom26_equals_consensus_geometry`, 70
Geometrien).

## 2. Fünf getrennte Ziele

Der Auftrag verlangt fünf Dinge auseinanderzuhalten. v0.26 ordnet jedem
Ziel einen Mechanismus und einen Status zu (Details in
[DECENTRALIZATION.md](DECENTRALIZATION.md)):

1. **Verhinderung zusätzlicher Identitäten** – nicht durch Auswahlregeln
   erreichbar (Lemma L1 unten). Bleibt bei Aufnahmeprüfung
   (Quorum-Review, Qualifikation). OPEN.
2. **Begrenzung ihres Einflusses** – Kohorten-Cap begrenzt Sitze einer in
   kurzer Zeit aufgenommenen Gruppe (Satz K1). Wirkt nicht gegen geduldige
   Gruppen. PARTIALLY_SOLVED.
3. **Begrenzung ihres wirtschaftlichen Vorteils** – Belohnung pro Sitz und
   Rotation; Cap ändert keine Belohnungsformel. Siehe
   [ECONOMIC_IMPACT.md](ECONOMIC_IMPACT.md).
4. **Begrenzung gleichzeitig aktiver Stimmen** – direkt durch K1:
   `≤ cap·(⌈D/W⌉+1)` Sitze für eine Aufnahmespanne D.
5. **Langfristige Kontrolle über Generationen** – gleichzeitige Sitze sind
   begrenzt, die Summe über Zeit nicht (Beobachtung K3).

## 3. Lemma L1: Etikettenblinde Regeln

**Annahme.** Jedes Credential im Pool ist unabhängig mit Wahrscheinlichkeit
p "Angreifer" (i.i.d.-Etiketten), und die Auswahlregel sieht das Etikett
nicht (FIFO, Interleaving, Sortition, Kohorten-Cap mit i.i.d.-Ankünften).

**Aussage.** Für jede solche Regel ist die Zahl der Angreifersitze in
Region r in einer festen Konfiguration Binomial(`n_r`, p) verteilt, und die
Regionen sind unabhängig.

**Beweis.** Die Regel wählt eine Sitzmenge als Funktion von Daten, die
von den Etiketten unabhängig sind. Bedingt auf die gewählte Menge sind die
`n_r` Etiketten i.i.d. Bernoulli(p). ∎

**Folgerung.** Gegen *zufällig verteilte* Angreifer unterscheiden sich die
Modelle A–F pro Komitee nicht. Unterschiede entstehen nur gegen
*koordinierte* Angreifer, die ihre Aufnahmezeitpunkte wählen (Block,
Kampagne). Die exakten Komiteewahrscheinlichkeiten in
[CONCENTRATION_ANALYSIS.md](CONCENTRATION_ANALYSIS.md) gelten daher für
alle etikettenblinden Regeln gleichermaßen.

## 4. FIFO in geschlossener Form (Modell A, v0.23–v0.25)

Annahmen: k = 1 pro Region und Wahl, Pool `M_r ≥ n_r` qualifizierter
Credentials in Region r, keine Abgänge, Abklingzeit eine Wahl.

* Amtszeit: `n_r` Wahlen. Wartezeit zwischen zwei Mandaten:
  `M_r − n_r` Wahlen. Zyklus: `M_r` Wahlen.
* Anteil an der Amtszeit: `n_r / M_r` (für jedes Credential gleich).
* **Blockkohorte:** b Credentials einer Gruppe, die direkt nacheinander in
  die Warteschlange einer Region kommen, halten nach höchstens
  `M_r` Wahlen gleichzeitig `min(b, n_r)` Sitze, und zwar
  aufeinanderfolgend. FIFO verteilt Zeit gleich, verhindert aber keine
  gleichzeitige Konzentration: Ein Block von `n_r` Credentials hält
  irgendwann alle Sitze der Region (`tools/v26/rotation_study.py`,
  Abschnitt `fifo`, `block`).

## 5. Satz K1: Kohorten-Schranke (v26-decentralized)

**Regel** (`ocgp/selection.py::select`, aufgerufen in
`ocgp/state.py::Cooperative.plan`): Für jede Wahl wird eine globale Zählung
`counts[c]` der aktiven Sitze je Kohorte über alle Regionen gebildet. Ein
Slot wird mit dem FIFO-ersten Kandidaten x besetzt, für den
`counts[coh(x)] − [coh(x) = coh(out)] < cap` gilt; die Zählung wird sofort
aktualisiert. Gibt es keinen solchen Kandidaten, bleibt der Amtsinhaber
(Übergangsmandat, `overdue`), und die Wahl meldet
`cohort cap: no admissible successor`, wenn nichts anderes geändert wird.

**Invariante I.** Für jede Kohorte c und jede zertifizierte Konfiguration
gilt `seats_c ≤ max(cap, seats_c(Genesis))`; ist `seats_c > cap`, so
steigt `seats_c` nie.

*Beweis.* Sitze entstehen nur durch `select` (Rotation, Vakanz) – Gewählte
erhöhen `counts` nur, wenn danach `counts[c] ≤ cap`. Alle anderen
Übergänge (Verurteilung, Austritt, Räumung abgelaufener Mandate) entfernen
Sitze. Schlüsselrotation ändert das Credential nicht und damit nicht die
Kohorte (`test_cohort_is_bound_to_credential_not_key`).
Der Plan wird atomar übernommen; zwischen Plan und Ausführung entstehen
keine Sitze. ∎

**Satz K1.** Credentials, deren Aufnahmerunden in einem Intervall der
Länge D liegen, halten in jeder Konfiguration nach Abbau des
Genesis-Überhangs höchstens `cap · (⌈D/W⌉ + 1)` Sitze.

*Beweis.* Ein Intervall `[a, a+D]` schneidet höchstens `⌈D/W⌉+1`
Kohorten; jede hält nach I höchstens cap Sitze. ∎

**Umkehrung.** Um s Sitze zu halten, braucht eine Gruppe
`k = ⌈s/cap⌉` verschiedene Kohorten, also eine Aufnahmespanne von
mindestens `(k−2)·W + 1` Runden (`selection.min_span_for_seats`).

**Empfohlener Cap.** `cap* = max(1, ⌊(mb−1)/3⌋)`; dann braucht eine
blockierende Gruppe mindestens vier Kohorten, d. h. eine Aufnahmespanne
von mindestens `2W + 1` Runden (≈ 14 Tage bei W = 2016). Bei der
Genesis wird `cap < mb` erzwungen (`core/registry.py`).

| n | Geometrie | mb | mc | cap* | Kohorten zum Blockieren | zum Konflikt |
|---|---|---|---|---|---|---|
| 4 | [4] | 2 | 2 | 1 | 2 | 2 |
| 16 | [4,4,4,4] | 4 | 6 | 1 | 4 | 6 |
| 32 | [8]×4 | 6 | 12 | 1 | 6 | 12 |
| 64 | [16]×4 | 12 | 22 | 3 | 4 | 8 |

**Grenze.** K1 begrenzt Sitze pro *Aufnahmezeitraum*. Eine Gruppe, die
geduldig über viele Kohorten verteilt aufgenommen wird, unterliegt nur dem
Anteil, den sie an den Kohorten erreicht. Der Cap verwandelt
"Sitzanteil" in "Zeitanteil der Aufnahmehistorie"; Sybil-Resistenz
ersetzt er nicht.

## 6. Satz K2: Diversitätshorizont und Preis des Caps

Jede volle Konfiguration besteht aus mindestens `⌈n/cap⌉` Kohorten und
reicht daher mindestens `(⌈n/cap⌉ − 1)·W` Runden in die Aufnahmehistorie
zurück. Folgen:

* Ein Netz, dessen ehrliche Aufnahmen weniger als `⌈n/cap⌉` Kohorten
  umfassen, kann nicht vollständig erneuert werden; die übrigen Sitze
  bleiben Übergangsmandate (Gegenbeispiel zu F1 in
  `tests/v26/test_simulator.py::test_f1_counterexample_single_cohort`).
* Mit `cap = 1` und 64 Sitzen sind das 63 Kohorten (≈ 63 Wochen). Darum
  empfiehlt v0.26 `cap = cap*` statt des Defaults 1 bei großen Geometrien;
  die Genesis legt den Wert explizit fest.

Der Zielkonflikt: Ein kleiner Cap verlängert die nötige Angreiferspanne
`(⌈mb/cap⌉−2)·W`, verlängert aber im selben Maß den Diversitätshorizont.

## 7. Beobachtung K3 (kein Satz): Kontrolle über Generationen

Eine Gruppe, die in jeder Kohorte einen Anteil α der Aufnahmen stellt,
wird vom Cap nicht unter ihren Anteil gedrückt: Der Cap begrenzt Sitze pro
Kohorte, nicht den Anteil einer gleichmäßig verteilten Gruppe innerhalb der
Kohorten. In den Simulationen (Kampagne alle fünf Jahre, zufällig verteilte
15 %-Gruppe) folgt der Sitzanteil der verteilten Gruppe ihrem
Aufnahmeanteil (`research/v26/rotation-study.json`, Abschnitt `thirty`,
Feld `random15`); das ist eine Messung im Modell, kein Beweis. Mechanismen, die *Summen über Zeit*
begrenzen, existieren in v0.26 nicht. Langfristige Kontrolle hängt daher an
der Aufnahme (Ziel 1), nicht an der Rotation. Status OPEN.

## 8. Komiteewahrscheinlichkeiten und Zeithorizont

Für etikettenblinde Regeln (L1) mit Angreiferanteil p:

* pro Komitee exakt über DP der Regionsverteilungen
  (`research/sortition26.py::joint_events`, geprüft gegen
  Vollenumeration in `test_joint_events_match_brute_force`);
* über einen Zeitraum mit E Komitees: Boole-Schranke `min(1, E·P)`. Sie
  braucht keine Unabhängigkeit, überschätzt aber stark, weil
  aufeinanderfolgende Komitees bei k = 1 in `n−1` Sitzen übereinstimmen.
  Die Schranke ist eine obere Grenze, keine Wahrscheinlichkeit.
* Null beobachtete Ereignisse in N unabhängigen Versuchen begrenzen die
  Rate nur auf ≈ 3/N (95 %, `rule_of_three`). Eine Simulation ohne
  Fehler beweist keine Fehlerwahrscheinlichkeit null.

Die historischen Werte (0,0000000177 % und 0,18397 %) entstehen exakt aus
einer hypergeometrischen Ziehung von 202 aus 1000 mit Blockade bei ≥ 68
Angreifern, multipliziert mit 10 958 Tagen
(`test_historical_figures_reproduce`). Sie übertragen sich *nicht* auf die
reale Geometrie, weil die regionale Bedingung schon mit 34 Sitzen (mb)
blockiert: Für 202 Sitze in vier Regionen bei 15 % ist die
Blockadewahrscheinlichkeit pro Komitee 3,43·10⁻⁶ statt 3,22·10⁻¹¹ flach
(`research/v26/committee-probabilities.json`).

## 9. Modell E: begrenzte Vertrauenskapazität

A Kernmitglieder bürgen mit je höchstens `capacity` Bürgschaft für Gäste,
jeder Gast braucht K verschiedene Bürgen aus dem Kern, keine Weitergabe.

* `G_max = ⌊A·capacity/K⌋`; Referenz 169 Kern, K = 5 → 33 Gäste, 202 Sitze.
* Sicherheit bei Quorum Q: zwei Quoren überlappen im Kern in mindestens
  `2(Q−G) − A` Sitzen; sicher, solange `B < 2(Q−G) − A` fehlerhafte
  Kernsitze. Referenz: 35 → B ≤ 34.
* Lebendigkeit: `Q ≤ A − B − O` (O = ausgefallene Kernsitze) → B ≤ 34
  bei O = 0.
* Beide zusammen: höchstens 34 fehlerhafte Kernsitze (`trustcap26.reference`).

Modell E setzt einen vertrauten Kern voraus. Das widerspricht dem Verbot
dauerhafter Gründerprivilegien, wenn der Kern aus den Gründern besteht;
es wurde deshalb nicht in den Konsens übernommen (siehe
[ROTATION_DECISION.md](ROTATION_DECISION.md)).

## 10. ESI-Größen

`ESI = (C + R·P·V)/G`. v0.26 ändert nur die konservative Schätzung von V
für `v26-decentralized`:

* v0.25: `V_static = 1 − (mnq − mc)/n` – setzt voraus, dass der Angreifer
  während des Recycling-Horizonts keinen weiteren Sitz gewinnt.
* v0.26: `V_dynamic = 1 − mnq/n` – folgt allein aus A1 (der Angreifer hält
  in jeder späteren Runde höchstens mnq Sitze).

Für [4,4,4,4]: `V_static = 5/8`, `V_dynamic = 1/4`. Herleitung und Wirkung
in [ESI_RECONCILIATION.md](ESI_RECONCILIATION.md).
