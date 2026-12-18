# Mathematische Beweise zu AQ7

Bezeichnungen wie in [ADAPTIVE_Q7.md](ADAPTIVE_Q7.md). Für einen Signatursatz A sei
x_i = n − s_i die Zahl der fehlenden Sitze in Region i, m_i = min(x_i, d) und
L(A) = Summe der fünf größten m_i („Last“). A ist ein Quorum ⇔ Σ x_i ≤ N − T und L(A) ≤ h.

Kennzeichnung: **Bewiesen** heißt, der Beweis steht unten und gilt für jedes zulässige n.
**Geprüft** heißt, die Aussage wurde für alle zulässigen n (4 … 804) oder erschöpfend bis
n = 20 maschinell nachgerechnet (`tools/v32/aq7_math.py`, `tests/v32/test_aq7_math.py`),
ohne allgemeinen Beweis. Seit Q7-001a sind die Sätze 1, 3 (mit Schärfe), 5, 6, 7 und 9 sowie die
Parameterlage aus Satz 4 für n = 4 und alle n ≥ 8 mit Z3 maschinell bewiesen, siehe
[FORMAL_VERIFICATION.md](FORMAL_VERIFICATION.md).

## Satz 1 – Monotonie (bewiesen)

Mehr Signaturen machen aus einem Quorum nie ein Nicht-Quorum. Wird ein s_i erhöht, sinkt x_i.
Σ x_i und jedes m_i sind dann nicht größer, also auch L. Beide Bedingungen bleiben erfüllt.
Zusätzlich erschöpfend geprüft für n = 4 … 20: 0 Verletzungen.

## Satz 2 – Symmetrie (bewiesen)

Die Regel hängt nur von den Zählwerten je Region ab, also nicht von der Identität der Sitze in
einer Region. L ist eine symmetrische Funktion der m_i, also invariant unter Vertauschung der
Regionen. Geprüft: Für n = 4 und 8 wurden alle geordneten Sitzvektoren mit allen
Permutationen verglichen, mit 0 Verletzungen.

## Satz 3 – Garantierte Toleranz und minimale Blockade (bewiesen)

Toleranz τ = min(N − T, h), minimale Blockade = τ + 1.

*Untere Schranke.* Fehlen k ≤ τ beliebige Sitze, gilt Σ x_i = k ≤ N − T und
L ≤ Σ m_i ≤ Σ x_i = k ≤ h.

*Schärfe.* Ist h < N − T, setze x_i = d in Regionen 1, 2, … bis zusammen h + 1 Sitze fehlen,
höchstens fünf Regionen. Das geht, weil 5d ≥ h + 1, und d ≤ n ist für alle zulässigen n
geprüft. Dann ist L = h + 1 > h. Ist N − T ≤ h, verletzen N − T + 1 fehlende Sitze die erste
Bedingung.

## Satz 4 – Toleranz ≥ F für n ≥ 8 (bewiesen), Ausnahme n = 4

Für n ≥ 8 ist d = ⌊2F/5⌋ + 1 > 2F/5, also 5d ≥ 2F + 1 und h = ⌊(5d − 1)/2⌋ ≥ F.
Dass zugleich h ≤ N − T gilt, ist für alle n = 8 … 804 geprüft (Gleichheit bei n = 12).
Daraus folgt τ = h ≥ F.
Bei n = 4 ist d = 3 festgelegt, um Q7 zu entsprechen: h = 7 < F = 8. **Das Ziel F wird bei
28 Sitzen verfehlt.** Das ist eine Eigenschaft von Q7 selbst und kein Implementierungsfehler.

## Satz 5 – Globale Überlappung genau 2T − N (bewiesen)

Für zwei Quoren A, B gilt |A ∩ B| ≥ |A| + |B| − N ≥ 2T − N.
Schärfe: Für alle 13 Studiengrößen ist ein Paar mit Überlappung genau 2T − N konstruiert
und als gültig geprüft (`global_overlap_witness`). Die Konstruktion verteilt die N − T
fehlenden Sitze jedes Quorums möglichst gleichmäßig („balanced deficit“) und disjunkt.

## Satz 6 – Regionale Überlappung ≥ r in mindestens drei Regionen (bewiesen)

Seien A, B Quoren. In Region i überlappen sie in mindestens n − x_i^A − x_i^B Sitzen.
Nenne Region i *schwach*, wenn diese Zahl < r = n − d + 1 ist, also x_i^A + x_i^B ≥ d.
Für schwache Regionen gilt min(x_i^A, d) + min(x_i^B, d) ≥ min(x_i^A + x_i^B, d) = d.
Gäbe es fünf schwache Regionen G, wäre L_G(A) + L_G(B) ≥ 5d. Wegen 2h ≤ 5d − 1 ist aber
L_G(A) + L_G(B) ≤ 2h < 5d, ein Widerspruch. Also sind höchstens vier Regionen schwach, und
in mindestens drei überlappen A und B in ≥ r Sitzen.
*Schärfe von „drei“:* Für alle Studiengrößen gibt es Quorenpaare mit genau vier schwachen
Regionen (`regional_witness`).

## Satz 7 – Zwei ganze Regionen werden toleriert (bewiesen)

x = (n, n, 0, …, 0): Σ x = 2n ≤ N − T, weil N − T ≥ 7n − 14n/3 − 1 = 7n/3 − 1 ≥ 2n für n ≥ 3.
L = 2d ≤ h, weil h ≥ (5d − 2)/2 ≥ 2d für d ≥ 2.

## Satz 8 – Minimales Quorum und maximales Nicht-Quorum

* Das kleinste Quorum hat genau T Sitze (geprüft für alle n = 4 … 804). Die gleichmäßige
  Verteilung der N − T Fehlstellen hält L ≤ h.
* Größtes Nicht-Quorum = N − minimale Blockade (bewiesen). Das Komplement eines Nicht-Quorums
  ist eine blockierende Menge und umgekehrt. Werte: 20 (n = 4), 38 (n = 8), 56 (n = 12),
  587 (n = 120). Bei n = 8 hat das größte Nicht-Quorum T Sitze: **eine Menge mit T Sitzen ist
  nicht automatisch ein Quorum.** Das ist beabsichtigt, denn die regionale Bedingung greift.

## Satz 9 – Gleichwertigkeit der Implementierungen (geprüft)

Produktion (`sorted(m)[2:]`) und Referenz (21 Gruppen, Bruchrechnung): 0 Abweichungen auf
allen Zählvektoren für n = 4 … 20 und auf allen geordneten Vektoren für n = 4 und 8
(78.125 und 4.782.969). Die Gleichwertigkeit gilt allgemein, weil die schwerste Fünfergruppe
aus den fünf größten m_i besteht.

## Satz 10 – Q7-Kompatibilität (geprüft und bewiesen)

Für n = 4 ist d = 3, h = 7, T = 19, und es gilt min(4 − s, 3) = 3 − max(0, s − 1). Die
Bedingung „fünf größte Defizite ≤ 7“ ist also gleich „fünf kleinste max(0, s_i − 1) ≥ 8“,
und das ist die v0.28-Q7-Regel. Maschinell geprüft: 0 Abweichungen auf 78.125 Vektoren.

## Vakante Sitze

Ein unbesetzter Sitz zählt wie ein fehlender. Er ist Teil von x_i und verbraucht damit
Toleranz. Die Laborengine besetzt bei jedem Übergang alle Sitze (`epochs.plan_seats`). Der
Regler wächst nur, wenn jede Region mindestens 2 · n qualifizierte Kandidaten hat, und
schrumpft, wenn eine Stufe dauerhaft nicht füllbar ist. Eine geplante Vakanz entsteht so
nicht. Eine Prüfung, die Konfigurationen mit Vakanzen ausdrücklich ablehnt, fehlt noch
(KNOWN_LIMITATIONS.md).

## Grenzen der Aussagen

* Alle Sätze sind kombinatorisch. Aus ihnen folgt keine Sicherheit gegen einen Angreifer,
  der 2T − N oder mehr Sitze kontrolliert.
* Satz 6 sagt nichts über die *Identität* der überlappenden Sitze. Die Garantie hilft nur,
  wenn die Regionen tatsächlich unabhängig sind (Annahme, siehe TRUST_ASSUMPTIONS.md).
* „Geprüft“ ist kein Beweis für n außerhalb des geprüften Bereichs.

## Satz P1 – Nicht-Verstärkung der PoCC-Kapazität (bewiesen)

Für C(S, B) = min(⌊S/S0⌋, ⌊B/B0⌋) und beliebige Aufteilungen S = Σ S_i, B = Σ B_i gilt
Σ C(S_i, B_i) ≤ C(S, B).
Beweis: Σ min(a_i, b_i) ≤ min(Σ a_i, Σ b_i), und Σ ⌊S_i/S0⌋ ≤ ⌊Σ S_i/S0⌋ (ebenso für B).
Das Aufteilen derselben Ressource auf mehrere Schlüssel bringt also nie mehr Einheiten.
Zusätzlich mit Hypothesis geprüft (`test_non_amplification_by_splitting`).
Die Aussage sagt **nichts** darüber, ob zwei Schlüssel zwei Menschen gehören. Sie begrenzt
nur, wie viele Einheiten eine feste physische Ressource beanspruchen kann.
