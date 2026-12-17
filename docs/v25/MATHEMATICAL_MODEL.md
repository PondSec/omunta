# Mathematisches Modell v0.25

Code: `src/omunta/econ/esi.py`, `src/omunta/econ/concentration.py`,
`src/omunta/core/reserve.py`. Alle Größen sind exakte Brüche
(`fractions.Fraction`) bzw. ganzzahlige Atome (1 OMT = 10⁸ Atome);
Gleitkommazahlen werden abgelehnt (`EconError`).

## 1. ESI

ESI = (C + R·P·V) / G

| Symbol | Bedeutung | Quelle in Omunta |
|---|---|---|
| C | nachweisbare zusätzliche unvermeidbare Kosten | 0 (kein Mining, keine Einzahlung); andere Werte nur wenn belegt |
| R | tatsächlich verfügbare und gefährdete Reserve | Reserve der kleinsten Konfliktkoalition in der laufenden Epoche (Abschnitt 4) |
| P | Wahrscheinlichkeit fristgerechter Sanktionierung | Messreihe (STATISTICAL_METHODS) oder Planungswert |
| V | wirksamer Verlustanteil | Messung bzw. geometrische Untergrenze (Abschnitt 5) |
| G | maximal plausibler Bruttovorteil | vom Betrachter anzugeben |

Abgeleitete Größen (Ziel `t`, Standard 10):

* R_min = max(0, (t·G − C)/(P·V)), **aufgerundet** auf ganze Atome
  (`required_reserve`).
* G_max = (C + R·P·V)/t, **abgerundet** (`maximum_covered_gain`).
* Effektive Strafe R·P·V, abgerundet (`effective_penalty`).
* Anzeige des ESI auf 6 Stellen, abgerundet (`Result.display`).

Sonderfälle (alle getestet in `tests/v25/test_esi.py`):

| Fall | Ergebnis |
|---|---|
| G unbekannt | UNKNOWN (kein Wert) |
| G = 0 | undefiniert, Hinweis „zero gain must be shown, not assumed“; nie „unendlich sicher“ |
| P = 0 oder V = 0 | ESI = C/G; R spielt keine Rolle, auch nicht unbekanntes R; R_min = INFEASIBLE |
| fehlende Messwerte | UNKNOWN; nie durch positive Standardwerte ersetzt |
| fehlende Reserve | R = 0 ist ein bekannter Wert; R unbekannt → UNKNOWN |
| abgelaufene / bereits gebundene Reserve | `available_security_budget` zählt nur offene Verpflichtungen mit Frist ≥ Stichtag, jede genau einmal |
| widersprüchliche Daten | doppelte Verpflichtungs-ID, negativer Betrag, unbekannter Status → Fehler |
| Überlauf | Beträge > 2⁶³−1 Atome oder negativ → Fehler; P, V ∉ [0, 1] → Fehler |
| Kategorienmischung | z. B. MODEL-P mit OBSERVED-V → `CategoryMix` |

Statuslogik (`evaluate_security_status`), Vorrang von oben nach unten:

1. GUARANTEED – nur wenn alle Annahmen ausdrücklich als verifiziert
   übergeben werden und der Garantiewert das Ziel erreicht.
2. Vollständige Messung im betreffenden Netz: OBSERVED_TARGET_MET, wenn
   der konservative Wert das Ziel erreicht, sonst BELOW_TARGET.
3. Unvollständige oder fremde Messung: INSUFFICIENT_DATA.
4. Keine Messung: MODEL_TARGET_MET oder BELOW_TARGET aus dem Modellwert.
5. Sonst UNKNOWN.

Grün ist nur OBSERVED_TARGET_MET oder GUARANTEED.

## 2. Die vier Kategorien

| Kategorie | P | V |
|---|---|---|
| MODEL | 9/10 (Annahme) | 4/5 (Annahme) |
| OBSERVED | Erfolgsquote k/n | kleinster beobachteter Verlustanteil |
| CONSERVATIVE | min der Bonferroni-Clopper-Pearson-Untergrenzen | min(V beobachtet, V_geom) |
| GUARANTEED | 0 ohne verifizierte Annahmen | – |

**Satz 0 (Garantiewert).** Ohne Annahmen über Netz und Mehrheiten gibt
es kein P > 0, das garantiert ist: Eine Koalition mit Quorum kann jeden
Beweis zensieren und die Registry anhalten. Deshalb ESI_GUARANTEED = C/G
= 0. Die bedingte Schranke unter A1–A4 (Satz 1: P = 1 für gebundene
Reserve, V ≥ V_geom) wird im Explorer getrennt als „bedingte Schranke
(keine Garantie)“ angezeigt.

## 3. Satz 1: Keine Freigabe gebundener Reserve vor der Verurteilung

Annahmen:

* **A1** Die Sitze des Angreifers erfüllen allein das Zertifikatsprädikat
  nicht (weder flach noch regional).
* **A2** Ein Beweis (zwei widersprüchliche Signaturen desselben Schlüssels)
  liegt einem ehrlichen Guardian spätestens in Runde
  `(e + 1)·L + W − 1` vor, wenn die Signaturen in Epoche e entstanden.
* **A3** Ehrliche Guardians wenden die Zensurregel an
  (`ledger._check_no_censorship`): Sie stimmen keinem Vorschlag zu, der
  einen bekannten Beweis nach einer Runde Karenz weglässt, es sei denn,
  der Vorschlag enthält bereits ≥ 8 Beweise.
* **A4** Zertifizierte Runden laufen weiter, oder sie stehen still.
  (Fristen zählen in zertifizierten Runden, nicht in Wanduhrzeit.)

**Satz.** Sei o die Verpflichtung des Credentials `op` für Epoche e mit
Betrag a. Unter A1–A4 wird o nicht `released`; bei einer Verurteilung
wird mindestens a beschlagnahmt.

**Beweis.** (i) Invariante: Solange o offen ist, gilt
`bound[op] ≥ a` und `locked[op] ≥ bound[op]`. `locked` sinkt nur durch
Reifung oder Bann. Reifung gibt höchstens `locked − bound` frei
(`ReserveBook.releasable`), erhält also `locked ≥ bound`. (ii) o wird nur
durch `finalize` (wenn `deadline < rounds`) oder durch `confiscate` beim
Bann geschlossen; ein geschlossener Eintrag ändert sich nie wieder.
(iii) Nach A2 kennt ein ehrlicher Guardian den Beweis spätestens in Runde
`deadline − 1`. Nach A3 und A1 kann kein Vorschlag ohne den Beweis ein
Zertifikat erhalten, sobald die Karenz verstrichen ist, außer bei ≥ 8
Beweisen im Block; dann verzögert sich die Aufnahme um höchstens
⌈|B|/8⌉ Runden bei |B| ausstehenden Beweisen, was in A2 einzurechnen ist.
Nach A4 rückt `rounds` entweder vor, wodurch der Beweis vor
`deadline < rounds` zertifiziert und `confiscate` ausgeführt wird, oder
`rounds` steht still, dann wird `finalize` nie ausgelöst. In beiden Fällen
wird o nicht `released`. Bei der Verurteilung gilt nach (i)
`locked ≥ bound ≥ a`; die Registry beschlagnahmt die ganze `locked`. ∎

Grenzen: Satz 1 sagt nichts über eine Koalition mit Quorum (A1 verletzt),
nichts über Beweise, die niemand sieht (A2 verletzt), und nichts über
Reserve, die bereits vor der Tat frei war. Die Karenzzeit einer Runde und
die 8-Beweise-Ausnahme verkürzen die nutzbare Beweisfrist.

## 4. R: Reserve der kleinsten Konfliktkoalition

Zwei widersprüchliche Zertifikate teilen mindestens `min_conflict`
Sitze (exakt per dynamischer Programmierung in `Geometry.min_conflict_keys`).
Jeder dieser Sitze hat doppelt signiert. Der Angreifer wählt die
billigsten: R = Summe der `min_conflict` kleinsten Beträge, die in der
laufenden Epoche gebunden sind (`econ.view.coalition_input`,
`esi.coalition_reserve`). Frühere, noch offene Epochen werden **nicht**
mitgezählt, damit dieselbe Reserve nicht für mehrere gleichzeitig
angegriffene Epochen zählt. Bei L = W entspricht das etwa einem Drittel
der gesperrten Reserve.

## 5. V: Rückfluss über den Recycling-Pool

Beschlagnahmte Reserve geht in den Recycling-Pool und wird über 105.120
Runden in gleichen Sitzquoten an aktive, dienende Sitzinhaber ausgezahlt.
Ein Angreifer, der Sitze behält, die nicht doppelt signiert haben, erhält
deren Quoten zurück.

**Satz 2.** Unter A1 hält der Angreifer höchstens `max_non_quorum`
Sitze, braucht `min_conflict` davon für den Konflikt und behält höchstens
`k = max_non_quorum − min_conflict` zahlende Sitze. Also
V ≥ 1 − k/n.

`max_non_quorum = max(flat − 1, Σ(Größen der regional − 1 größten
Regionen) + Σ(lokal − 1 der übrigen))` – per Brute Force über alle Sitzmengen
der Geometrien [4], [5], [7], [4,4,4,4], [3,4,5], [4,7,4,7], [4,4,4,4,4] geprüft (`test_max_non_quorum_matches_brute_force`).

| Geometrie | n | min_conflict | max_non_quorum | V_geom |
|---|---|---|---|---|
| [4] | 4 | 2 | 2 | 1 |
| [7] | 7 | 3 | 4 | 6/7 |
| [4,4,4,4] | 16 | 6 | 12 | **5/8** |
| [7,7,7,7] | 28 | 10 | 22 | **4/7** |
| [13,13,13,13] | 52 | 18 | 42 | **7/13** |
| 100, 202 | – | 34, 68 | – | nur analytisch (MAX_SEATS = 64) |

**Gegenbeispiel zur Planungsannahme V = 0,8:** Für alle regionalen
Geometrien ab 16 Sitzen ist die beweisbare Untergrenze kleiner als 0,8.
Die regionale Quorumregel lässt große Nicht-Quorum-Mengen zu, die nach dem
Konflikt weiter Quoten beziehen. Der konservative ESI verwendet deshalb
min(V beobachtet, V_geom). Verbesserungsvorschlag (nicht umgesetzt, da
Konsensänderung): Recycling-Quoten für die Dauer einer Beweisfrist nur an
Sitze auszahlen, die in der betroffenen Epoche nicht im selben
Konflikt-Zertifikat standen, oder Recycling an Full-Node-Pool statt an
Guardians.

## 6. Kein verstecktes Proof of Stake

**Satz 3.** Kein Konsensentscheid (Sitzvergabe, Quorum, Rotation,
Wahlreihenfolge, Vorschlagsrecht) hängt von `locked`, `bound`,
`available` oder `earned` ab.

Beleg: Das Verpflichtungsbuch wird nur in der Reifungsregel gelesen.
`Registry._config` und `ocgp.plan` lesen keine dieser Größen; der Test
`test_reserve_size_never_changes_seats_quorum_or_rotation_order` verändert
alle Reserven um Größenordnungen und vergleicht Schlüssel, Wählbarkeit,
Geometrie, Konfigurations-Digest und Rotationsplan (gleich). Das ist ein
Test, kein formaler Beweis über alle Codepfade; Status
IMPLEMENTED/TESTED.

## 7. Langfristige Reserve (geschlossene Form)

Ohne Gebühren und ohne Beschlagnahme ist die gesperrte Reserve aller
Guardians am Tag d gleich 46 % der Guardian-Vergütung der letzten 180
Tage (exakt bis auf die kumulative Rundung `⌊0,46·E⌋`):
R_locked(d) = ⌊0,46·E(d)⌋ − ⌊0,46·E(d − 180)⌋. Bei konstanter Belohnung
b je Runde: 0,46 · 0,6 · b · 51.840. Jahr 1 (b = 20 OMT):
286.156,8 OMT – identisch mit der Simulation. Nach der letzten Emission
(Runde 13.033.019, Tag 45.253) ist R_locked nach 180 Tagen 0, außer bei
Gebühren f je Tag: R_locked = 0,46 · 180 · f.
