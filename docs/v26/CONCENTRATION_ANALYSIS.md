# Konzentrationsanalyse

## 1. Fünf Ebenen, getrennt

| Ebene | Was das Protokoll weiß | Status in `/v1/decentralization` |
|---|---|---|
| Schlüssel | Guardian-Schlüssel der Sitze | VERIFIED (Registry) |
| Credentials | Credential-ID pro Sitz, Aufnahmerunde, Kohorte | VERIFIED |
| Sitze | Sitze pro Credential (immer 1) und pro Kohorte | VERIFIED |
| Organisationen | nur deklarierte Abhängigkeits-Tags | CONDITIONAL (Deklaration, nicht geprüft) |
| Betreiber | nichts | UNKNOWN |

Verschiedene Schlüssel oder Credentials beweisen keine verschiedenen
Betreiber. Die Ansicht zeigt deshalb nie "dezentral" als Ergebnis und keine
globale Sicherheitsprozentzahl (`test_operators_are_unknown_and_keys_are_not_operators`,
Browserprüfung in [TEST_REPORT.md](TEST_REPORT.md)).

## 2. Metriken

* **HHI** `Σ s_i²` über Anteile; **Gini** der Mandatszahl bzw. der Amtszeit
  pro Präsenzwahl; **Nakamoto-Koeffizient** kleinste Zahl von Haltern, die
  eine Schwelle (mb für Blockade, mc für Konflikt) erreichen; **Wartezeit**
  (Mittel, p50, p99, Max); **Anteil nie gewählter** Credentials.
* Auf Sitzebene ist jeder Halter genau ein Sitz – HHI = 1/n, Nakamoto =
  mb bzw. mc. Das ist eine Tatsache über Credentials, nicht über Betreiber.
* Auf Kohortenebene (v26): Nakamoto(Blockade) ≥ `⌈mb/cap⌉`. Für Betreiber
  bleibt der Koeffizient UNKNOWN.

## 3. Lokale versus globale Konzentration (Problem B)

Die regionale Geometrie macht kleine, lokal konzentrierte Gruppen stark:
Zur Blockade genügt es, in `m − R + 1` Regionen jeweils `n_r − q_r + 1`
Sitze zu halten. Bei 202 Sitzen in vier Regionen sind das 34 Sitze, flach
wären es 68. Exakte Werte für alle Studiengrößen:
`research/v26/geometry.json`.

Der Kohorten-Cap ist bewusst **global** (eine Zählung über alle Regionen).
Ein regionaler Cap würde einer Gruppe erlauben, in jeder Region cap Sitze
zu halten, also `m·cap` insgesamt.

## 4. Exakte Komiteewahrscheinlichkeiten (zufällig verteilte Angreifer)

`tools/v26/committee_probabilities.py` →
`research/v26/committee-probabilities.json/.csv`. Binomial (unendlicher
Pool), regionale Studiengeometrie und flache Vergleichsgeometrie,
Anteile 5–30 %. "30 J." ist die Boole-Schranke über 157 788 Wahlen; sie
ist eine obere Grenze und überschätzt stark (aufeinanderfolgende Komitees
teilen `n − m` Sitze). Ziel aus dem Auftrag: Blockade < 1 % und Kontrolle
< 10⁻⁸ über 30 Jahre.

| Sitze | Geometrie | Anteil | Blockade/Komitee | Kontrolle/Komitee | Blockade 30 J. | Konflikt 30 J. | Kontrolle 30 J. |
|---|---|---|---|---|---|---|---|
| 16 | regional | 10 % | 1,57·10⁻² | 1,5·10⁻⁸ | 1 | 1 | 2,36·10⁻³ |
| 16 | regional | 15 % | 6,47·10⁻² | 1,02·10⁻⁶ | 1 | 1 | 0,161 |
| 16 | flach | 15 % | 2,35·10⁻² | 1,81·10⁻⁶ | 1 | 1 | 0,285 |
| 64 | regional | 15 % | 3,24·10⁻³ | 1,94·10⁻²¹ | 1 | 1 | 3,06·10⁻¹⁶ |
| 64 | flach | 15 % | 9,5·10⁻⁵ | 5,52·10⁻²¹ | 1 | 1 | 8,7·10⁻¹⁶ |
| 100 | flach | 10 % | 7,0·10⁻¹¹ | 9,6·10⁻⁴³ | 1,1·10⁻⁵ | 1,1·10⁻⁵ | 1,5·10⁻³⁷ |
| 202 | regional | 10 % | 1,2·10⁻¹⁰ | 3,7·10⁻⁸⁵ | 1,89·10⁻⁵ | 9,6·10⁻¹⁵ | 5,8·10⁻⁸⁰ |
| 202 | regional | 15 % | 3,43·10⁻⁶ | 5,0·10⁻⁶³ | 0,54 | 5,08·10⁻⁶ | 7,8·10⁻⁵⁸ |
| 202 | flach | 15 % | 3,22·10⁻¹¹ | 4,0·10⁻⁶² | 5,08·10⁻⁶ | 5,08·10⁻⁶ | 6,2·10⁻⁵⁷ |
| 202 | regional | 20 % | 1,51·10⁻³ | 6,7·10⁻⁴⁸ | 1 | 0,595 | 1,1·10⁻⁴² |
| 256 | regional | 15 % | 5,42·10⁻⁸ | 8,9·10⁻⁷⁹ | 8,55·10⁻³ | 1,63·10⁻⁸ | 1,4·10⁻⁷³ |

Ergebnisse:

* Das Blockadeziel wird nur bei großen Geometrien oder kleinen Anteilen
  erreicht (z. B. 202 regional bei 10 %, 256 regional bei 15 %, alle
  flachen ab 151 bei 15 %). Bei 16 Sitzen verfehlen beide Ziele jede
  Schranke.
* Das Kontrollziel (< 10⁻⁸) wird ab 52 Sitzen bei ≤ 15 % erreicht (bei 10 % schon ab 32), ab 64
  Sitzen auch bei 20 %.
* MAX_SEATS = 64 im Konsens. Geometrien darüber sind Forschung; eine
  Erhöhung wurde nicht vorgenommen (Auftrag: keine unbegründete Erhöhung).
* Lemma L1: Diese Werte gelten für jede etikettenblinde Regel gleich. Der
  Kohorten-Cap ändert sie nicht; er wirkt gegen koordinierte Gruppen.

Endlicher Pool (202 aus 1000, 15 %): Blockade pro Komitee 9,5·10⁻⁸
(regional), Boole 30 J. 1,5·10⁻².

## 5. Koordinierte Gruppen (Problem A)

Siehe [FIFO_ANALYSIS.md](FIFO_ANALYSIS.md): Unter FIFO hält ein Block
gleichzeitig aufgenommener Credentials irgendwann alle Sitze einer
Region; unter dem Cap höchstens `cap · (Zahl seiner Kohorten)`.

## 6. Problem C: Schlüssel ≠ Betreiber

Ungelöst. Kein Mechanismus in v0.26 kann prüfen, wer hinter einem
Credential steht. Was v0.26 tut: es zeigt diese Unkenntnis an (UNKNOWN),
trennt deklarierte Organisationen (CONDITIONAL) und begrenzt mit K1 den
Schaden einer zeitlich konzentrierten Gruppe. Status OPEN.
