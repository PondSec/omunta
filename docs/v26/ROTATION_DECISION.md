# Entscheidung: Rotationsverfahren für v0.26

## 1. Entscheidungsmatrix

Gleiche Kriterien für alle Kandidaten (Auftrag Abschnitt 12). "Beweis" heißt
bewiesen unter den genannten Annahmen; "Sim." heißt nur simuliert. Zahlen
zur Konzentration: [FIFO_ANALYSIS.md](FIFO_ANALYSIS.md) (koordinierte
Blocks) und [THIRTY_YEAR_MODEL.md](THIRTY_YEAR_MODEL.md).

| Kriterium | A FIFO | B Interleaving | C Auslosung | D adaptiver Cap | E Vertrauenskapazität | F FIFO + fester Kohorten-Cap |
|---|---|---|---|---|---|---|
| Sicherheitsgarantie gegen zeitlich konzentrierte Gruppe | keine (Block hält alle Sitze einer Region) | keine | keine (nur Erwartung) | Schranke `⌈n/K_e⌉`, vom Angreifer beeinflussbar | Gäste ≤ ⌊A/K⌋ | **Beweis K1:** `cap·(⌈D/W⌉+1)` |
| Gegen zufällig verteilte Angreifer | wie alle (L1) | wie alle | wie alle | wie alle | abhängig vom Kern | wie alle (L1) |
| Annahmen | A1 | A1 | A1 + unverzerrbarer Beacon (fehlt) | A1 | A1 + vertrauter Kern | A1 + K-A1 (+ K-A3 für F1) |
| Faire Teilnahme | gleiche Amtszeit (Beweis) | gleich nur bei festem Pool | im Erwartungswert | innerhalb Kohorten | Gäste abhängig von Bürgen | gleich innerhalb einer Kohorte; F2 streng verletzt |
| Maximale Konzentration (Kohorte) | `n_r` je Region | unbeschränkt unter `n_r` | zufällig | `⌈n/K_e⌉` | – | `cap` |
| Langfristige Stabilität | stabil | stabil | stabil | Cap schwankt | Kern statisch | stabil; Übergangsmandate bei zu wenigen Kohorten |
| Betreiberunabhängigkeit | nicht nachweisbar | nicht nachweisbar | nicht nachweisbar | nicht nachweisbar | nicht nachweisbar | nicht nachweisbar |
| Zusätzliche Vertrauensinstanz | keine | keine | Beacon | keine | **Kern** | keine |
| Energie | vernachlässigbar | vernachlässigbar | Beacon-Runden | vernachlässigbar | vernachlässigbar | vernachlässigbar |
| Speicher | – | – | Beacon-Zustand | Kohortenzählung | Bürgschaftsbuch | zwei Genesis-Felder |
| Nachrichten | – | – | Commit + Reveal je Wahl | – | Bürgschaftsnachrichten | – |
| Signaturen | – | – | je Teilnehmer und Wahl | – | K je Gast | – |
| Durchsatz | unverändert | unverändert | Wahl wartet auf Beacon | unverändert | unverändert | unverändert |
| Wartezeit | `M_r − n_r` Wahlen | ≈ gleich, schwankend | geometrisch, unbeschränkt | variabel | – | Kohortengröße bestimmt |
| Postquanten-Kompatibilität | ja | ja | **offen** (kein PQ-VRF) | ja | ja (ML-DSA) | ja |
| Implementierungskomplexität | vorhanden | gering | hoch | mittel | hoch | gering (≈ 110 Zeilen) |
| Auditierbarkeit | voll | voll | nur mit Beacon-Transkript | voll | voll | voll, deterministisch |
| Auswirkung auf ESI | – | – | – | – | Gäste ohne Reserve? offen | indirekt: weniger Sitze einer Blockgruppe |
| Kleine Betreiber | gleich | gleich | gleich | gleich | brauchen Bürgen | Einzelaufnahmen werden in kleinen Kohorten bevorzugt |

## 2. Entscheidung

**Gewählt: F**, implementiert als Profil `v26-decentralized`.

Begründung:

1. Einziges Verfahren mit einer beweisbaren, vom Angreiferverhalten
   unabhängigen Schranke für gleichzeitige Sitze einer zeitlich
   konzentrierten Gruppe (K1), ohne neue Vertrauensinstanz.
2. Deterministisch, auditierbar, keine neuen Nachrichten oder Signaturen,
   postquantenneutral.
3. Erhält die Gleichheit von A innerhalb einer Kohorte und alle
   Übergabemechanismen.

Nicht gewählt:

* **A** – Problem A bleibt (Block übernimmt Konfiguration).
* **B** – kein beweisbarer Vorteil gegenüber F; Gleichverteilungsbeweis
  gilt nur für festen Pool.
* **C** – keine belastbare PQ-Zufallsquelle; bleibt experimentell.
* **D** – Schranke vom Angreifer manipulierbar (viele Kleinkohorten).
* **E** – braucht einen dauerhaft vertrauenswürdigen Kern (Zielkonflikt
  mit "keine Gründerprivilegien").

Zusätzliche Komplexität von F gegenüber A: eine Zählung pro Wahl und eine
Bedingung pro Kandidat. Nutzen belegt durch K1 und durch die Blockstudie.

## 3. Aktivierung

`v26-decentralized` ist ein **Forschungsprofil**. Es wird nicht
produktiv aktiviert: Ziel 1 (Sybil-Resistenz) ist offen, die
30-Jahres-Ziele werden bei kleinen Geometrien nicht erreicht, und die
Parameterwahl (`cohort_seat_cap`) braucht reale Aufnahmeraten. Alle
älteren Profile, auch `v25-secure`, bleiben unverändert reproduzierbar.

## 4. Parameterempfehlung

| Geometrie | mb | `cohort_seat_cap` | Kohorten zum Blockieren | Diversitätshorizont (W = 7 Tage) |
|---|---|---|---|---|
| [4] | 2 | 1 | 2 | 3 Wochen |
| [4,4,4,4] | 4 | 1 | 4 | 15 Wochen |
| [8]×4 | 6 | 1 | 6 | 31 Wochen |
| [16]×4 | 12 | 3 | 4 | 21 Wochen |

`cohort_rounds = 2016` (7 Tage bei 300 s). Längere Kohorten verlängern
den Horizont proportional.
