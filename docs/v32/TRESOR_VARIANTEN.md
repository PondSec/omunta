# Tresor: Fragmentvarianten 5/7, 8/14, 20/50, 34/85 (VAULT-001c)

Stand: 2026-12-18. Arbeitsstand: [TODO.md](../../TODO.md), VAULT-001c. Modell
[src/omunta/research/vault_variants.py](../../src/omunta/research/vault_variants.py), Werkzeug
[tools/v32/vault_variants.py](../../tools/v32/vault_variants.py), Daten
[research/v32/vault_variants.json](../../research/v32/vault_variants.json), Tests
[tests/v32/test_vault_variants.py](../../tests/v32/test_vault_variants.py).

Reproduktion: `PYTHONPATH=src python tools/v32/vault_variants.py --out research/v32/vault_variants.json` (≈ 6 s).

Kennzeichnung: Wahrscheinlichkeiten, Verkehr und Netzzeiten sind **MODELL**; die Codec-Zeiten sind
**lokal gemessen** (eine CPU des Testcontainers, synthetische 4-MiB-Datei, Median aus 3 Läufen) und
keine Hardwaremessung im Sinne von PERF-001b. Jeder Codec-Lauf verwirft genau n−k Fragmente und prüft
die byte-identische Rekonstruktion.

## Ergebnisse

| Variante | Speicherfaktor | tolerierte Verluste | ganze Regionen (von 7) | nicht erreichbar, a = 98 % | Verlust/Jahr, 0,3 %/Tag, Reparatur 7 Tage | Codieren / Rekonstruieren 4 MiB |
|---|---:|---:|---:|---:|---:|---:|
| 5/7 | 1,40 | 2 | 2 | 2,6·10⁻⁴ | 3,5·10⁻² | 0,04 s / 0,04 s |
| 8/14 | 1,75 | 6 | 3 | 3,9·10⁻⁹ | 1,1·10⁻⁶ | 0,10 s / 0,05 s |
| 20/50 | 2,50 | 30 | 4 | 4,5·10⁻⁴⁰ | 3,9·10⁻³⁷ | 0,42 s / 0,17 s |
| 34/85 | 2,50 | 51 | 4 | 9,4·10⁻⁶⁶ | 1,6·10⁻⁶² | 0,65 s / 0,29 s |

**Korrelierte Ausfälle** (gleiche Daten):

| Variante | nicht erreichbar bei Regionsausfall 1 % (a = 98 %) | … bei 5 % | Verlust, wenn ein Betreiber mit 20 % der Halter verschwindet | … mit 33 % |
|---|---:|---:|---:|---:|
| 5/7 | 8,5·10⁻⁴ | 9,3·10⁻³ | 0,148 | 0,422 |
| 8/14 | 7,2·10⁻⁶ | 7,6·10⁻⁴ | 0,012 | 0,143 |
| 20/50 | 1,6·10⁻⁸ | 1,4·10⁻⁵ | 1,1·10⁻¹⁰ | 2,5·10⁻⁵ |
| 34/85 | 9,8·10⁻⁹ | 1,0·10⁻⁵ | 1,4·10⁻¹⁶ | 9,6·10⁻⁸ |

**Reparatur:** Ein verlorenes Fragment wird mit Reed-Solomon aus k Fragmenten der Größe F/k neu berechnet.
Jede Reparatur lädt also unabhängig von der Variante **die ganze Datei F** herunter; jeder Helfer sendet
F/k. Bei 50 Mbit/s Download und 10 Mbit/s Upload (Annahme, nicht gemessen) dauert die Netzübertragung für
4 MiB in allen Varianten 0,67 s, begrenzt durch den Download des Reparierenden. Breitere Codes senken die Last je
Helfer (819 KiB bei 5/7, 120 KiB bei 34/85), aber nicht den Gesamtverkehr je Reparatur.

## Befunde

1. **Der Speicherfaktor kauft vor allem Unabhängigkeit, nicht Regionen.** Bei sieben Regionen trägt jede
   Region bei 20/50 bis zu 8, bei 34/85 bis zu 13 Fragmente. Beide überstehen nur vier gleichzeitig
   ausgefallene Regionen, obwohl 34/85 51 Verluste toleriert.
2. **Ab 20/50 bestimmen korrelierte Ausfälle das Risiko.** Das unabhängige Modell liefert Werte unter
   10⁻³⁹, Regionsausfälle von 1 % ergeben dagegen etwa 10⁻⁸. Unter 10⁻⁹ sind die unabhängigen Zahlen ohne
   Aussagekraft.
3. **5/7 ist gegen einen großen Betreiber schwach.** Hält ein Betreiber 20 % der Halter, verliert ein
   zufällig platziertes 5/7-Objekt bei dessen Verschwinden mit 15 % Wahrscheinlichkeit Daten. 8/14 senkt das
   auf 1,2 %. Das setzt voraus, dass Halter nicht nach Betreiber gestreut werden können: Betreiber sind für
   das Protokoll unsichtbar (SYBIL-001).
4. **20/50 und 34/85 haben denselben Speicherfaktor 2,5.** 34/85 gewinnt nur gegen Betreiberkonzentration
   und verdoppelt Fragmentzahl, Prüfaufwand und Codec-Zeit. Ohne belastbare Betreiberzahlen ist 20/50 die
   sparsamere der beiden breiten Varianten.

## Grenzen und offene Punkte

* Ausfallraten, Reparaturzeiten, Regions- und Betreiberanteile sind Annahmen. Feldwerte kommen erst aus
  PERF-001c/d.
* Das Modell zählt dauerhafte Abgänge und vorübergehende Nichterreichbarkeit getrennt. Gemeinsame
  Abgänge ganzer Regionen sind nur als Nichterreichbarkeit modelliert.
* Die Prüfkosten je Fragment und Epoche (Merkle-Proben) steigen mit n und sind hier nicht bewertet.
* Eine Auswahl der Standardvariante ist eine Parameterentscheidung des Eigentümers. Der Code
  (`storage_market.K, N = 5, 7`) bleibt unverändert.
