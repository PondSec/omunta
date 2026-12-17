# Rotationskandidaten A–F

Gemeinsame Mechanik aller Modelle (wie `ocgp/state.py`): Wahl alle 20
Runden, pro Region die k = 1 dienstältesten fällig, Vakanzen zuerst,
Abklingzeit eine Wahl, unbesetzbare Slots behalten den Amtsinhaber,
Aufnahmen höchstens `admissions` pro Region und Wahl. Simulator:
`src/omunta/research/rotation26.py`; Studie:
`python tools/v26/rotation_study.py --out research/v26/rotation-study.json --jobs 3`
(deterministische Seeds; Ergebnisse in [FIFO_ANALYSIS.md](FIFO_ANALYSIS.md)
und [THIRTY_YEAR_MODEL.md](THIRTY_YEAR_MODEL.md)).

Lemma L1 (MATHEMATICAL_MODEL §3) gilt für alle Modelle: Gegen zufällig
verteilte Angreifer sind sie pro Komitee gleichwertig. Die Modelle
unterscheiden sich gegen koordinierte Gruppen, in Fairness und Kosten.

## Modell A – FIFO (v0.23–v0.25, unverändert)

Längstes Warten zuerst, Gleichstand nach Poolindex.

* Volle Abdeckung, gleiche Amtszeit `n_r/M_r`, Wartezeit `M_r − n_r`
  Wahlen, deterministisch (geschlossene Form, getestet).
* Maximale Kohortenkonzentration: unbeschränkt bis `n_r` je Region. Ein
  Block aufeinanderfolgender Credentials hält zusammenhängend alle Sitze.
* Wachsender Pool: Wartezeit wächst linear in M.

## Modell B – deterministische Durchmischung (Interleaving)

Aus der FIFO-Liste der Länge L wird mit Schrittweite `s` (teilerfremd zu
L, nahe `L/φ`) und Startpunkt `e·s mod L` gewählt.

* Beweisbar: Bei festem L durchläuft `i ↦ (start + i·s) mod L` alle
  Positionen (s teilerfremd) – volle Abdeckung je Durchlauf.
* Nicht beweisbar: Gleichmäßige Amtszeit bei wechselndem L. L ändert sich
  jede Wahl (Ausgänge, Eingänge), dadurch wechseln s und Startpunkt; die
  Abdeckungsgarantie gilt nur für einen festen Pool.
* Kohortenkonzentration: Durchmischung verteilt Blocks über Zeit, begrenzt
  sie aber nicht. Ein Block von b Credentials in einem Pool L wird mit
  Anteil ≈ b/L gezogen; das Maximum über viele Wahlen ist nicht beschränkt
  durch eine Konstante unter `n_r`.
* Durchmischung der Eintrittsreihenfolge beweist keine
  Betreiberunabhängigkeit.

## Modell C – kryptografische Auslosung

Gleichverteilte Ziehung unter den zulässigen Kandidaten mit öffentlichem
Zufall nach eingefrorenem Snapshot.

* Erwartungstreu fair, Wartezeit geometrisch (unbeschränkt im
  schlimmsten Fall – F1 nur fast sicher).
* Zufallsquelle: Kein PQ-VRF im Code. Der vorhandene Commit-Reveal-Beacon
  (`research/beacon.py`) erlaubt dem letzten Enthüller, zwischen
  Offenlegen und Zurückhalten zu wählen; mit t zurückhaltenden
  Teilnehmern bis zu `2^t` Kandidatenergebnisse. Der Simulator bildet das
  als `bias_bits` ab (bestes von `2^t` Ergebnissen). Hash über
  Blockchain-Daten ist vom Vorschlagenden beeinflussbar.
  Literatur: Algorand (Gilad et al. 2017) braucht VRFs auf klassischer
  Kryptografie; RandHound/RandHerd (Syta et al. 2017) brauchen
  Schwellen-Kryptografie; VDFs (Boneh et al. 2018) entschärfen
  Last-Revealer-Bias, ihre PQ-Sicherheit hängt von der Konstruktion ab.
* Status: **experimentell**, nicht für den Konsens.

## Modell D – adaptive Kohortenobergrenze

Cap pro Wahl `⌈n / K_e⌉`, K_e = Zahl der Kohorten unter Sitzen und
zulässigen Kandidaten; FIFO unter dem Cap.

* Passt sich der Kohortenvielfalt an: weniger Übergangsmandate als ein
  fester Cap bei wenigen Kohorten.
* Gegenbeispiel: Ein Angreifer, der viele kleine Kohorten mit je einem
  Credential füllt, *vergrößert* K_e und senkt den Cap für alle – oder
  bei wenigen ehrlichen Kohorten steigt der Cap, und eine Blockkohorte
  erhält `⌈n/K_e⌉` Sitze. Die Grenze ist nicht unabhängig vom
  Angreiferverhalten; K1 gilt nicht mit fester Konstante.
* Mathematisch: Eine Eintrittskohorte erreicht die Konfliktschwelle nie,
  wenn `⌈n/K_e⌉ < mc`, also `K_e > n/(mc−1)`; bei [4,4,4,4] (mc = 6)
  heißt das K_e ≥ 4. Für mb gilt analog `K_e > n/(mb−1)`.

## Modell E – begrenzte Vertrauenskapazität

A Kernbürgen, K Bürgschaften pro Gast, `G_max = ⌊A/K⌋`
(`research/trustcap26.py`). Referenz 169 + 33 = 202, Q = 135:
Kernüberlappung `2(Q−G) − A = 35`, höchstens 34 fehlerhafte Kernsitze
für Sicherheit und Lebendigkeit (O = 0).

* Übertragbarkeit auf regionale Quoren: Die Formel ist flach. Mit
  regionaler Bedingung müssen Gäste je Region gezählt werden; wenn alle
  Gäste einer Region zugeordnet sind, kann dort `n_r − q_r + 1` schon von
  Gästen erreicht werden (Blockade), obwohl die flache Formel sicher ist.
* Zielkonflikt: Das Modell funktioniert nur mit einem vertrauenswürdigen
  Kern. Besteht der Kern aus Gründern, ist das ein dauerhaftes
  Gründerprivileg (Auftrag verbietet es). Rotiert der Kern, verschiebt
  sich das Problem auf die Auswahl des Kerns.
* Status: Forschung, nicht im Konsens.

## Modell F – Hybrid (gewählt): FIFO unter globalem Kohorten-Cap

Kombination aus A (gleiche Amtszeit innerhalb einer Kohorte, endliche
Wartezeit, deterministisch, billig), D (Kohortenbegrenzung, aber mit
festem, in der Genesis gebundenem Cap statt adaptivem) und den bestehenden
Mechanismen (Qualifikation über Dienstnachweis, Quorum-Review, gestaffelte
Rotation k = 1, regionale Quorumsicherung, Freeze/Seal/READY).

Nicht übernommen: Durchmischung (B, kein beweisbarer Nutzen über F
hinaus), Auslosung (C, keine belastbare PQ-Zufallsquelle), Bürgschaften
(E, braucht vertrauten Kern).

* Beweisbar: Invariante I, Satz K1, Umkehrung, F1 unter K-A3, F3, F4.
* Kosten: eine Zählung pro Wahl, keine Nachrichten, keine Signaturen.
* Grenze: wirkt nur gegen zeitlich konzentrierte Gruppen (K3).

## Eigene geprüfte Variante: regionaler Cap

Ein Cap je Region statt global wurde verworfen: Er erlaubt `m·cap` Sitze
einer Kohorte insgesamt. Bei [4,4,4,4] und regionalem cap 2 blockiert
eine einzige Kohorte mit [2,2,0,0] (zwei Regionen ohne lokales Quorum);
beim globalen Cap 2 hält sie höchstens 2 Sitze. Mit regionalem cap 1
erreicht sie 4 Sitze (= mb als Anzahl, aber nicht in blockierender Form);
der globale Cap 1 erlaubt einen.

## Ergebnisse koordinierter Blocks

664 deterministische Läufe (13 Geometrien × 2 Pools × 5 Modelle × voller
und gezielter Block × zwei Aufnahmekapazitäten): Tabelle und Bewertung in
[FIFO_ANALYSIS.md](FIFO_ANALYSIS.md) §3. Kurz: A, B und C erreichen in
jeder Geometrie mögliche Blockaden (A hält bei voller Aufnahme fast die
ganze Konfiguration); D und F nie, F hält höchstens cap Sitze des Blocks.
