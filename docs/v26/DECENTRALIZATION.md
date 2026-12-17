# Dezentralisierung und Guardian-Rotation – Überblick v0.26

Ausgangsstand `cb94dba` (v0.25). Zielstand v0.26.0 auf `dev`, nur lokal,
kein Push. Alle Netze sind isolierte lokale Forschungsnetze mit wertlosen
Testeinheiten.

## 1. Ergebnis in einem Absatz

FIFO verteilt Amtszeit gleich, lässt aber eine gleichzeitig aufgenommene
Gruppe die ganze Konfiguration übernehmen (Problem A). v0.26 führt im neuen
Profil `v26-decentralized` einen globalen Sitz-Cap pro Aufnahmekohorte ein.
Damit gilt beweisbar: Credentials, die innerhalb von D Runden aufgenommen
wurden, halten höchstens `cap·(⌈D/W⌉+1)` Sitze (Satz K1). Das ist eine
Begrenzung *gleichzeitiger* Stimmen zeitlich konzentrierter Gruppen, keine
Sybil-Resistenz: Eine geduldige Gruppe verteilt sich über Kohorten und
erreicht ihren Aufnahmeanteil. Verschiedene Schlüssel, Credentials oder
Kohorten beweisen keine verschiedenen Betreiber (Problem C bleibt offen).
Die konservative ESI-Rechnung wurde auf eine Schranke umgestellt, die
allein aus A1 folgt; sie ist kleiner als die v0.25-Zahl.

## 2. Bestandsaufnahme und Baseline

* Regression auf `cb94dba` in einem sauberen Worktree: **1116 passed**
  (`research/v26/regression-baseline-cb94dba.txt`). Voraussetzung im
  Container: OpenSSL 3.5.x für `omunta_legacy` (aus dem Quellcode
  gebaut, `LD_LIBRARY_PATH=/opt/openssl35/lib`); mit dem System-OpenSSL
  3.0 schlägt ein Legacy-Test fehl. Das ist eine Umgebungsfrage, kein
  Codefehler.
* v0.25-Angaben geprüft: 1116 Tests (bestätigt), ESI-Laborwerte
  119,23/165,60/149,19/0 (aus `docs/v25`, rechnerisch reproduziert in
  `esi_corrections`), P = 0,900924 (v0.25 `STATISTICAL_METHODS`, wird
  unverändert verwendet), 54/46 und 60/40 (aus `core/params.py`,
  Rechnung in ESI_RECONCILIATION §1), FIFO (`ocgp/state.py::plan`,
  Sortierschlüssel `queue_since`, Poolindex). Die Zahl "78 neue Tests" und
  die Serie 168/168 wurden nicht erneut ausgeführt; sie stammen aus
  `docs/v25/TEST_REPORT.md`.

## 3. Fünf Ziele (verbindliche Unterscheidung)

| Ziel | Mechanismus v0.26 | Status |
|---|---|---|
| Verhinderung zusätzlicher Identitäten | keiner neu; Aufnahme per Quorum-Review und Dienstnachweis (v0.23/v0.24); ein Dienstkonto stützt ein Credential (F5) | OPEN |
| Begrenzung ihres Einflusses | Kohorten-Cap (K1) gegen zeitlich konzentrierte Gruppen | PARTIALLY_SOLVED |
| Begrenzung ihrer wirtschaftlichen Vorteile | Mandatszeit pro Credential sinkt in großen Kohorten; sonst linear in der Zahl der Identitäten | OPEN |
| Begrenzung gleichzeitig aktiver Stimmen | K1: `≤ cap·(⌈D/W⌉+1)` | PROVEN_UNDER_EXPLICIT_ASSUMPTIONS (K-A1) |
| Kontrolle über Generationen | Genesis-Kohorte schrumpft (F3); Summen über Zeit unbegrenzt (K3) | PARTIALLY_SOLVED |

## 4. Literatur (geprüft)

Nur Quellen, deren Titel, Autoren und Kernaussage geprüft wurden.

| Quelle | Kernaussage | Übertragbar auf OMUNTA | Zusätzliche Annahme |
|---|---|---|---|
| J. R. Douceur, "The Sybil Attack", IPTPS 2002, LNCS 2429, doi 10.1007/3-540-45748-8_24 | Ohne logisch zentrale vertrauenswürdige Instanz sind Sybil-Identitäten nicht verhinderbar, außer unter unrealistischen Ressourcenannahmen | ja: begründet, warum Rotation allein Ziel 1 nicht erreicht | – |
| M. Yin, D. Malkhi, M. K. Reiter, G. Golan Gueta, I. Abraham, "HotStuff: BFT Consensus in the Lens of Blockchain", arXiv 1803.05069 (PODC 2019) | BFT mit n ≥ 3f+1, lineare Sichtwechsel | Quorum-Schnitt-Argument entspricht der flachen Bedingung | f < n/3 *Sitze* (A1) |
| A. Lewis-Pye, T. Roughgarden, "Permissionless Consensus", arXiv 2304.14701 | Klassifikation erlaubnisfrei/quasi-erlaubnisfrei; Unmöglichkeiten je Modell | OMUNTA ist mit Quorum-Aufnahme eher "permissioned with reconfiguration" | Aufnahme durch bestehendes Quorum |
| E. Budish, A. Lewis-Pye, T. Roughgarden, "The Economic Limits of Permissionless Consensus", arXiv 2405.09173 | EAAC (ökonomische Haftbarkeit) in quasi-erlaubnisfreien, teilweise synchronen Netzen ab 1/3 Angreiferanteil unmöglich | Grenze für ESI-Aussagen: Beschlagnahme setzt A1 voraus | A1 |
| B. Mazorra Roig, N. Della Penna, "The Cost of Sybils, Credible Commitments, and False-Name Proof Mechanisms", arXiv 2301.12813 | Wie Kosten pro Identität falschnamenresistente Mechanismen ermöglichen | Rahmen für Ziel 3 (wirtschaftlicher Sybil-Vorteil) | Kosten pro Identität |
| O. Poupko, G. Shahaf, E. Shapiro, N. Talmon, "Sybil-Resilient Conductance-Based Community Expansion", arXiv 1901.00752 | Wachstum einer Gemeinschaft mit Konduktanzbedingung begrenzt Sybil-Anteil | Idee für Aufnahmeseite (NEXT_STEPS) | ehrlicher Anfangskern, Graphbedingung |
| Der im Auftrag genannte Titel "Building a Sybil-Resilient Digital Community Utilizing Trust-Graph Connectivity" | **nicht als veröffentlichter Titel verifiziert**; inhaltlich nächstliegend ist arXiv 1901.00752 (oben) | – | – |
| N. Tran, B. Min, J. Li, L. Subramanian, "Sybil-Resilient Online Content Voting" (SumUp), NSDI 2009 | Stimmen über Max-Flow im Vertrauensgraphen, Sybil-Einfluss durch Angriffskanten begrenzt | Muster "Kapazität pro Kante" ähnelt Modell E | Vertrauensgraph, wenige Angriffskanten |
| H. Yu, P. B. Gibbons, M. Kaminsky, F. Xiao, "SybilLimit", IEEE S&P 2008 | O(log n) Sybils pro Angriffskante bei schnell mischendem ehrlichem Graph | wie SumUp | schnelle Mischung des ehrlichen Graphen |
| P. Kuznetsov, A. Tonkikh, "Asynchronous Reconfiguration with Byzantine Failures", DISC 2020, arXiv 2005.13499 | Rekonfiguration ohne Konsens; "I still work here"-Angriff, Lösung über vorwärtssichere Signaturen | Generationswechsel (GENERATION_TRANSITION §3) | vorwärtssichere Signaturen |
| Y. Gilad et al., "Algorand", SOSP 2017, eprint 2017/454 | Kryptografische Sortition per VRF | Modell C | VRF (klassisch), Stake-Gewichtung – nicht übernommen |
| E. Syta et al., "Scalable Bias-Resistant Distributed Randomness" (RandHound/RandHerd), IEEE S&P 2017 | verzerrungsresistenter verteilter Zufall | Modell C | Schwellenkryptografie, ehrliche Mehrheit in Gruppen |
| D. Boneh, J. Bonneau, B. Bünz, B. Fisch, "Verifiable Delay Functions", CRYPTO 2018, eprint 2018/601 | VDFs gegen Last-Revealer-Bias | Modell C | PQ-Sicherheit konstruktionsabhängig |
| RFC 8391 (XMSS), NIST FIPS 205 (SLH-DSA) | hashbasierte PQ-Signaturen | Vorwärtssicherheit (NEXT_STEPS) | Zustandsverwaltung (XMSS) |

Themen des Auftrags ohne eigene Quelle hier (Fair Scheduling,
Diskrepanztheorie, Blockdesigns, Expander): verwendet wurden nur
elementare Aussagen (teilerfremde Schrittweite durchläuft Z_L, Modell B);
es wird keine Neuheit beansprucht.

## 5. Dokumente

| Dokument | Inhalt |
|---|---|
| [FIFO_ANALYSIS.md](FIFO_ANALYSIS.md) | Modell A geschlossen und simuliert, Blockangriffe |
| [ROTATION_CANDIDATES.md](ROTATION_CANDIDATES.md) | Modelle A–F |
| [ROTATION_DECISION.md](ROTATION_DECISION.md) | Entscheidungsmatrix, Wahl von F |
| [MATHEMATICAL_MODEL.md](MATHEMATICAL_MODEL.md) | Definitionen, L1, K1, K2, K3 |
| [FAIRNESS_PROOFS.md](FAIRNESS_PROOFS.md) | F1–F10 |
| [CONCENTRATION_ANALYSIS.md](CONCENTRATION_ANALYSIS.md) | fünf Ebenen, Metriken, exakte Komiteewahrscheinlichkeiten |
| [TRUST_ASSUMPTIONS.md](TRUST_ASSUMPTIONS.md) | Annahmen |
| [GENERATION_TRANSITION.md](GENERATION_TRANSITION.md) | Generationswechsel |
| [THIRTY_YEAR_MODEL.md](THIRTY_YEAR_MODEL.md) | 30-Jahres-Studie |
| [ECONOMIC_IMPACT.md](ECONOMIC_IMPACT.md), [ESI_RECONCILIATION.md](ESI_RECONCILIATION.md) | Wirtschaft, ESI |
| [SCALING.md](SCALING.md) | Ressourcen |
| [PROTOCOL_CHANGES.md](PROTOCOL_CHANGES.md) | Protokolländerungen |
| [TEST_REPORT.md](TEST_REPORT.md), [ACCEPTANCE_MATRIX.md](ACCEPTANCE_MATRIX.md) | Tests, Abnahme |
| [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md), [NEXT_STEPS.md](NEXT_STEPS.md) | Grenzen, nächste Schritte |

## 6. Antworten auf die Forschungsfragen (Abschnitt 17)

1. **Ist FIFO als langfristige Auswahlstrategie geeignet?** Nein, allein
   nicht. FIFO verteilt Amtszeit exakt gleich und ist billig und
   auditierbar, lässt aber einen gleichzeitig aufgenommenen Block die
   Konfiguration übernehmen (bei 202 Sitzen 192 von 202, FIFO_ANALYSIS §3).
   Als Ordnung *innerhalb* einer Kohorte bleibt FIFO in v0.26 erhalten.
2. **Bestes Verfahren für nachweisbare Konzentrationsbegrenzung?** F (FIFO
   unter globalem Kohorten-Cap): einziges Verfahren mit einer
   angreiferunabhängigen, bewiesenen Schranke (Satz K1).
3. **Vorteile gegenüber v0.25?** Gleichzeitige Sitze einer zeitlich
   konzentrierten Gruppe sind auf `cap·(⌈D/W⌉+1)` begrenzt (Registry-Test:
   4 → 1 Sitz; Simulation: nie eine mögliche Blockade in 664 Blockläufen);
   Gründerkohorte schrumpft beweisbar; Halt-Gründe sind sichtbar; ESI
   konservativ nur noch auf A1 gestützt. Keine neuen Nachrichten,
   Signaturen oder Vertrauensinstanzen.
4. **Kann eine zusammenhängende Eintrittskohorte weiterhin überproportional
   viele Mandate gleichzeitig erhalten?** Nein, eine Kohorte hält
   höchstens cap Sitze (Invariante I). Eine Gruppe, die über mehrere
   Kohorten verteilt aufgenommen wird, hält bis zu cap je Kohorte.
5. **Ist die langfristige Verteilung fair?** Innerhalb einer Kohorte ja
   (FIFO-Gleichheit). Über Kohorten nicht im strengen Sinn: Mitglieder
   großer Kohorten warten länger (F2 streng widerlegt, FAIRNESS_PROOFS §2;
   Messwerte THIRTY_YEAR_MODEL).
6. **Können alle Gründer vollständig ausscheiden?** Ja, unter K-A3 (genug
   verschiedene Kohorten): getestet über drei Generationen auf der echten
   Registry. Ohne K-A3 bleiben Gründer sichtbar als Übergangsmandate.
7. **Bleibt die Sicherheit über Generationen erhalten?** Die
   Quorumsschwellen, die atomaren Übergaben und die Reservebindung bleiben
   über Generationen unverändert (getestet). Ob ehrliche Mehrheiten
   erhalten bleiben, hängt an A1 und an der Aufnahme; das ist nicht
   beweisbar (Douceur 2002).
8. **Bewiesene Eigenschaften:** Invariante I, Satz K1 und Umkehrung, Lemma
   L1, F1 unter K-A3 und beschränktem Pool, F3 unter K-A3, F4,
   FIFO-Gleichheit, Modell-E-Schranken (Arithmetik), Konsistenz der
   v0.25-Langzeitzahlen, `V_dynamic` aus A1.
9. **Nur simuliert:** Wartezeiten, Gini, Anteil nie Gewählter,
   Konzentration verteilter Gruppen über 30 Jahre, Verhalten bei
   wachsenden/schrumpfenden Populationen, Vergleich B/C/D in
   Blockszenarien.
10. **Erforderliche Vertrauensannahmen:** A1–A4 (v0.25), K-A1 (zertifizierte
    Aufnahmerunde), K-A3 (Kohortenvielfalt) für F1/F3; für jede
    Aussage über Betreiber: keine verfügbare Annahme (TRUST_ASSUMPTIONS).
11. **Konzentrationsgrenzen:** Schlüssel: 1 Sitz je Schlüssel (VERIFIED).
    Credentials: 1 Sitz je Credential (VERIFIED). Kohorten: höchstens cap
    (Beweis); Gruppen mit Aufnahmespanne D: `cap·(⌈D/W⌉+1)`.
    Tatsächliche Betreiber: **keine Grenze bekannt** (UNKNOWN).
12. **Übernahme in 30 Jahren:** Für zufällig verteilte Angreifer mit Anteil
    p gibt es exakte Komiteewahrscheinlichkeiten und eine Boole-Obergrenze
    (z. B. 16 Sitze regional, 15 %: ≤ 0,161; 64 Sitze, 15 %: ≤ 3·10⁻¹⁶).
    Für koordinierte, geduldige Angreifer ist keine Wahrscheinlichkeit
    zulässig, nur die Schranke K1. Keine Zahl ist eine garantierte
    Netzwerksicherheit.
13. **Blockade in 30 Jahren:** Für zufällig verteilte Angreifer verfehlen
    alle Geometrien bis 64 Sitze das Ziel < 1 % (Boole-Schranke 1); erst
    große Geometrien (202 regional bei 10 %, 256 regional bei 15 %)
    erreichen es. Die Schranken überschätzen, sind aber die einzige ohne
    Unabhängigkeitsannahme zulässige Aussage.
14. **ESI gegenüber v0.25:** MODEL und OBSERVED unverändert;
    CONSERVATIVE sinkt im Labor von 149,19 auf 74,60, weil V nur noch aus
    A1 folgt; GUARANTEED bleibt 0. Bei großem Pool sinkt die
    Koalitionsreserve mit n/M (ESI_RECONCILIATION).
15. **Kann V verbessert werden?** Nicht nachweisbar ohne stärkere
    Annahme. `V_static = 5/8` bei 16 Sitzen beruht auf einer
    Zusatzannahme; die nur aus A1 folgende Schranke ist 1/4 ([4,4,4,4])
    bzw. 3/8 (flach [16]). Flache Geometrien haben das höhere
    `V_dynamic`, aber andere Blockadeeigenschaften. Eine Recycling-Regel
    (Kohorten Verurteilter ausschließen) ist beschrieben, nicht umgesetzt.
16. **Zusätzlicher Ressourcenverbrauch:** Keine neuen Nachrichten oder
    Signaturen; 21 Byte Zustand; Wahlplanung ≤ ≈ 1 ms bei 64 Sitzen;
    Prozesslabor mit 4 Guardians ohne messbaren Mehrverbrauch (SCALING).
17. **Grenzen durch das regionale Quorum:** Blockade schon mit mb Sitzen
    (202: 34 statt 68 flach); lokale Konzentration in zwei Regionen
    genügt. Der Cap ist deshalb global.
18. **Teilnahme ohne Kapital?** Ja: Aufnahme über Dienstnachweis (v0.24),
    keine Einzahlung, Reserve entsteht aus eigener Belohnung; der Cap
    ändert daran nichts (`test_reserve_size_never_changes_the_v26_plan`).
19. **Was fehlt für ein öffentliches Testnet?** Wirksame Aufnahmeseite
    gegen Sybils (Ziel 1), reale Kohortenraten zur Wahl von cap,
    Mehrprozess-Messungen mit 7–64 Guardians auf getrennter Hardware,
    externe Prüfung des Konsenscodes, Betriebsdokumentation. Bis dahin
    nur isolierte Forschungsnetze.
20. **Was fehlt für ein Mainnet?** Zusätzlich zu 19: externe
    Sicherheitsaudits, vorwärtssichere Schlüssel/Long-Range-Schutz,
    belastbare Gebührenökonomie nach den Halvings (Problem F aus v0.25),
    Langzeitbetrieb eines Testnets, rechtliche Prüfung. Ein Mainnet ist
    nicht Gegenstand dieser Arbeit.

## 7. Bewertung der drei Forschungsziele

| Ziel | Bewertung | Begründung |
|---|---|---|
| 1 Wirtschaftlich belastbare Sybil-Resistenz | **OPEN** | Rotation kann Identitäten nicht verhindern (L1, Douceur). Ein Dienstkonto stützt ein Credential (F5), aber Arbeit kann mehrfach geleistet werden; der Vorteil zusätzlicher Identitäten bleibt linear. |
| 2 Langfristige Begrenzung der Machtkonzentration | **PARTIALLY_SOLVED** (Teil "gleichzeitige Sitze zeitlich konzentrierter Gruppen": PROVEN_UNDER_EXPLICIT_ASSUMPTIONS, IMPLEMENTED) | K1, Gründerkohorte schrumpft; verteilte, geduldige Gruppen und Betreiberidentität offen. |
| 3 Nachhaltige Finanzierung der Netzwerksicherheit | **PARTIALLY_SOLVED** | ESI-Rechnung abgeglichen und konservativer; Verdünnung durch Pool und Halvings ohne Gebühren bleibt; CONSERVATIVE ≥ 10 nur für kleine Pools. |

