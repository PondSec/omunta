# Formale und mathematische Prüfung von Adaptive Q7 (Q7-001, Q7-001a)

Dieses Dokument trennt streng zwischen drei Arten von Aussagen:

* **Bewiesen (maschinell, alle n):** von Z3 für n = 4 und für jedes n ≥ 8 mit
  n ≡ 0 (mod 4) ohne obere Schranke gezeigt. Die AQ7-Parameter sind linear in n mit
  ganzzahliger Division durch Konstanten; alle Aussagen liegen deshalb in der entscheidbaren
  linearen Ganzzahlarithmetik. Vertrauensbasis: Z3 und die Kodierung in
  [tools/v32/aq7_smt.py](../../../tools/v32/aq7_smt.py), die
  [tests/v32/test_aq7_smt.py](../../../tests/v32/test_aq7_smt.py) gegen `aq7.accept` prüft.
* **Geprüft für begrenzte Modellgrößen:** Modellprüfung (TLA+ mit Apalache oder TLC) für
  bestimmte Geometrien. Die Aussage gilt für diese Größen und dieses Modell, nicht
  automatisch für andere.
* **Offen:** nicht gezeigt.

## 1. Kombinatorik der Regel (Z3, alle n)

Reproduktion: `python3 tools/v32/aq7_smt.py` (≈ 2 s), Ergebnis
[research/v32/formal/aq7_smt.json](../../../research/v32/formal/aq7_smt.json).

| Aussage | Status |
|---|---|
| Parameterlage d ≤ n, r ≥ 1, 5d ≥ h + 1, h ≥ 2d, N − T ≥ 2n | bewiesen, alle n |
| h ≤ N − T, also Toleranz τ = h (bisher nur bis n = 804 nachgerechnet) | bewiesen, alle n |
| h ≥ F für n ≥ 8; bei n = 4 Gegenbeispiel h = 7 < F = 8 | bewiesen, alle n |
| Monotonie (Satz 1) | bewiesen, alle n |
| Produktionsform „fünf größte Defizite“ = 21 Fünfergruppen (Satz 9) | bewiesen, alle n |
| Je zwei Quoren überlappen in ≥ 2T − N Sitzen (Satz 5) | bewiesen, alle n |
| Je zwei Quoren überlappen in ≥ 3 Regionen mit je ≥ r Sitzen (Satz 6) | bewiesen, alle n |
| Jede Verteilung von ≤ τ fehlenden Sitzen ist ein Quorum (Satz 3) | bewiesen, alle n |
| τ + 1 fehlende Sitze können blockieren (Schärfe von Satz 3) | bewiesen, alle n |
| Zwei ganz fehlende Regionen werden toleriert (Satz 7) | bewiesen, alle n |
| Drei ganz fehlende Regionen blockieren immer (3n > N − T) | bewiesen, alle n |
| ≤ 2T − N − 1 byzantinische Sitze, beliebig verteilt: zwei Quoren teilen einen ehrlichen Sitz | bewiesen, alle n |
| Byzantinische Sitze nur in zwei Regionen, beliebig viele: zwei Quoren teilen einen ehrlichen Sitz | bewiesen, alle n |
| Schärfe: 2T − N + 1, „vier Regionen“, r + 1 und „byzantinisch in drei Regionen“ sind falsch; zwei Quoren existieren (keine leere Aussage) | Gegenbeispiel für ein n gefunden **und** einzeln für jede geplante Geometrie 28 … 840 |
| Schärfe von Satz 5 und Satz 6 für jedes n allgemein | **offen** (für alle 13 Studiengrößen und alle Geometrien 28 … 840 gezeigt) |
| Maximalität bei geradem d (größere nicht budgetförmige Familie?) | **offen** (MAXIMALITY.md) |

## 2. Fehlerbudget der geplanten Geometrien (Q7-001)

Reproduktion: `python3 tools/v32/aq7_budget.py`, Ergebnis
[research/v32/formal/aq7_budget.json](../../../research/v32/formal/aq7_budget.json),
Test [tests/v32/test_aq7_budget.py](../../../tests/v32/test_aq7_budget.py).

* **Kombiniertes Budget.** b byzantinische und c ausgefallene oder nicht erreichbare Sitze
  sind für jede Verteilung sicher und (bei partieller Synchronität) lebendig, wenn
  b ≤ 2T − N − 1 und b + c ≤ τ (Folgerung aus den Z3-Sätzen oben).
* **Restbudget nach Regionsausfällen.** Fehlen k ganze Regionen, bleiben
  g_k = min(N − T − k·n, h − k·d) weitere beliebig verteilte Ausfälle tragbar. Exakt:
  Z3 zeigt je Geometrie, dass jede Verteilung von g_k Ausfällen ein Quorum lässt und eine
  Verteilung von g_k + 1 blockiert; für n = 4 und 8 zusätzlich durch Aufzählung.
* **Byzantinische ganze Regionen.** Kontrolliert ein Angreifer k ganze Regionen, braucht er
  außerhalb davon noch B_k = 2T − N − k·n Sitze, um zwei widersprüchliche Zertifikate zu
  ermöglichen (exaktes Minimum mit Z3). Regionale Bündelung schützt also über die globale
  Schranke hinaus nur, wenn außerhalb der zwei Regionen **kein** byzantinischer Sitz liegt.

| Sitze | T | 2T − N | b_max | τ | τ / N | g₁ | g₂ | B₁ | B₂ |
|---|---|---|---|---|---|---|---|---|---|
| 28 | 19 | 10 | 9 | 7 | 25,0 % | 4 | 1 | 6 | 2 |
| 56 | 38 | 20 | 19 | 17 | 30,4 % | 10 | 2 | 12 | 4 |
| 84 | 57 | 30 | 29 | 27 | 32,1 % | 15 | 3 | 18 | 6 |
| 140 | 94 | 48 | 47 | 42 | 30,0 % | 25 | 6 | 28 | 8 |
| 196 | 131 | 66 | 65 | 59 | 30,1 % | 35 | 9 | 38 | 10 |
| 308 | 206 | 104 | 103 | 92 | 29,9 % | 55 | 14 | 60 | 16 |
| 420 | 281 | 142 | 141 | 127 | 30,2 % | 76 | 19 | 82 | 22 |
| 560 | 374 | 188 | 187 | 169 | 30,2 % | 101 | 26 | 108 | 28 |
| 840 | 561 | 282 | 281 | 252 | 30,0 % | 151 | 39 | 162 | 42 |

Lesart für 840 Sitze: bis zu 281 byzantinische Sitze irgendwo gefährden die Sicherheit
nicht; bis zu 252 Ausfälle irgendwo halten das Netz am Laufen; sind schon zwei Regionen
weg, reichen 40 weitere Ausfälle zum Stillstand.

## 3. Protokoll (TLA+)

Spezifikationen unter [research/v32/formal/tla](../../../research/v32/formal/tla).
Werkzeuge (nicht eingecheckt): Apalache 0.63.0 und TLA+-Tools (tla2tools.jar) aus den
GitHub-Releases. Läufer: [tools/v32/aq7_tla.py](../../../tools/v32/aq7_tla.py).

### 3.1 Finalisierung und Rekonfiguration (AQ7Protocol.tla, Apalache)

Abstraktion von `src/omunta/v32/epochs.py`: Epoche 0 finalisiert Höhe 1 (Wert A oder B);
sechs Rekonfigurationsvorschläge (Höhe 0 oder Höhe 1 mit A/B) für **zwei konkurrierende
Nachfolgekonfigurationen X und Y** (gleichzeitige Guardian-Wechsel, z. B. Wachstum und eine
andere Sitzauslosung, je mit eigenen byzantinischen Sitzen); COMMIT durch ein altes Quorum,
READY durch ein neues, danach finalisiert der Nachfolger Höhe 1 erneut. Ehrliche Sitze
befolgen die Journalregeln aus `Guardian.sign_finality`, `sign_commit`, `sign_ready` (ein
Wert je Höhe, keine Finalität nach COMMIT, COMMIT nicht unter einer signierten Höhe, READY
nur nach COMMIT-Zertifikat). Byzantinische Sitze signieren alles. Regionen liegen auf Seite 1,
Seite 2 oder sind ausgefallen; jede Neuzuordnung ist erlaubt (Partition, Regionsausfall,
Wiedervereinigung). Ein Zertifikat entsteht auf einer Seite aus den ehrlichen Signaturen
dieser Seite und allen byzantinischen.

Ehrliche Sitze einer Region sind für die Regel austauschbar; der Zustand zählt sie je
Journalzustand (Zählabstraktion, unter dieser Symmetrie exakt). Die Byzantinerverteilung
wird in `ConstInit` symbolisch gewählt: **ein Lauf deckt jede Verteilung ab**, die die
Schranke erlaubt.

Geprüft wird eine **induktive Invariante** `IndInv` (Erhaltung der Sitze,
Zertifikate hatten ein Quorum, Wächter der Schritte galten, und die Sicherheitsaussagen):
`Init ⇒ IndInv` und `IndInv ∧ Next ⇒ IndInv'`. Daraus folgt die Sicherheit für **alle**
erreichbaren Zustände ohne Tiefengrenze, für die jeweilige Geometrie.

Sicherheitsaussagen: keine zwei Werte final auf Höhe 1 über beide Epochen (`Agreement`),
keine Finalität der alten Epoche nach einem COMMIT auf Höhe 0 (`NoFinalityAfterFreeze`),
höchstens ein COMMIT-Zertifikat (`OneCommit`), höchstens ein Übergangszertifikat
(`OneTransition`).

Ergebnisse: siehe Tabelle in Abschnitt 5 und
[research/v32/formal/aq7_tla.json](../../../research/v32/formal/aq7_tla.json).

### 3.2 Sicherer Stillstand und Fortsetzung nach Wiedervereinigung (AQ7Liveness.tla, TLC)

28 Sitze (n = 4), ein Blockwert eines korrekten Leiters nach Wiedervereinigung,
dauerhafte Ausfälle je Region als Konstante, beliebige Regionsausfälle und Partitionen vor
der Stabilisierung, danach alle Regionen erreichbar. Eine Seite mit höchstens vier Regionen
bildet nie ein Quorum (drei fehlende Regionen blockieren, Z3), daher genügt „erreichbar oder
abgeschnitten“. Geprüft: Invariante (ein Zertifikat nur mit Quorum, ohne erreichbares Quorum
keine Finalität) und `<>final` unter schwacher Fairness.

Ergebnisse: Abschnitt 5 und [research/v32/formal/aq7_tlc.json](../../../research/v32/formal/aq7_tlc.json).

## 4. Was das Modell nicht abdeckt

* Mehr als eine Höhe in Folge, mehr als ein Epochenwechsel hintereinander, View-Wechsel und
  Leiterwahl. Konflikte zwischen Werten derselben Höhe sind abgedeckt, Fortschritt bei
  wechselnden Leitern nicht.
* Lebendigkeit wurde nur für 28 Sitze und nur mit korrektem Leiter geprüft.
* Sicherheit des Protokolls ist durch Induktion nur für die Paare 28 → 56, 56 → 28 und
  560 → 840 geprüft (jede Byzantinerverteilung innerhalb der Schranke bzw. in zwei Regionen);
  für die übrigen Paare ist sie nicht modellgeprüft. Für „zwei Regionen“ fehlt der
  Init-Lauf als eigener Lauf; Init hat keine Zertifikate, die Invariante folgt dort aus
  der Sitzerhaltung.
* Kryptografie, Netzwerkzeitverhalten und die Implementierung selbst (omuntad) sind nicht
  Teil des Modells; das Modell ist eine Abstraktion der Laborengine `epochs.py`.
* Die Zählabstraktion nimmt an, dass ein Sitz genau einer Region angehört und dass ehrliche
  Sitze ihr Journal dauerhaft halten (SQLite `synchronous=FULL`).
* Kein Ergebnis ist von einer zweiten Person geprüft.

## 5. Ergebnisse der Modellprüfung

### TLC, AQ7Liveness.tla, 28 Sitze

Reproduktion: `python3 tools/v32/aq7_tla.py tlc` (TLA2TOOLS zeigt auf tla2tools.jar).
Die Invariante (kein Zertifikat ohne Quorum, ohne erreichbares Quorum keine Finalität)
hielt in allen Läufen über den vollständigen Zustandsraum.

| Lauf | dauerhafte Ausfälle je Region | Erwartung | Ergebnis | Zustände |
|---|---|---|---|---|
| live_capped_3_3_1 | 3, 3, 1, 0, 0, 0, 0 (7 = τ, Last 7 = h) | fortsetzen | `<>final` gilt | 1.290.516 |
| live_two_regions | 4, 4, 0, 0, 0, 0, 0 (zwei Regionen) | fortsetzen | `<>final` gilt | 403.899 |
| live_spread_1x7 | 1 in jeder Region | fortsetzen | `<>final` gilt | 2.118.180 |
| live_edge_9 | 1, 1, 1, 1, 1, 1, 3 (9 > τ, trotzdem Quorum) | fortsetzen | `<>final` gilt | 1.056.897 |
| stall_regional_3_3_2 | 3, 3, 2, 0, 0, 0, 0 (Last 8 > h) | sicher stehen | Invariante gilt, `<>final` verletzt | 967.500 |
| stall_global_10 | 2, 2, 1, 1, 1, 1, 2 (18 < T erreichbar) | sicher stehen | Invariante gilt, `<>final` verletzt | 891.648 |
| stall_three_regions | 4, 4, 4, 0, 0, 0, 0 | sicher stehen | Invariante gilt, `<>final` verletzt | 80.625 |

Die Stillstandsläufe sind die Gegenprobe: Ohne Quorum entsteht nie ein Zertifikat, und
das Modell meldet den Stillstand als Lebendigkeitsverletzung. In den Läufen mit Quorum wird
der Block nach der Stabilisierung immer final, gleich welche Ausfälle und Partitionen
vorher auftraten.

### Apalache, AQ7Protocol.tla

Reproduktion: `python3 tools/v32/aq7_tla.py check` (APALACHE_HOME zeigt auf Apalache 0.63.0).
„init“ prüft `Init ⇒ IndInv`, „step“ prüft `IndInv ∧ Next ⇒ IndInv'` (ein Schritt aus
einem beliebigen Zustand, der die Invariante erfüllt; zusammen mit „init“ gilt die
Sicherheit für alle erreichbaren Zustände ohne Tiefengrenze), „bmc“ sucht von `Init` aus
einen erreichbaren Konflikt (Gegenprobe gegen ein leeres Modell). Byzantinische Sitze:
„Schranke“ = jede Verteilung mit höchstens 2T − N − 1 je Konfiguration (alt, X, Y);
„zwei Regionen“ = beliebig viele, aber nur in zwei Regionen.

| Lauf | Art | Sitze alt → neu | Byzantinisch | Erwartung | Ergebnis | Zeit |
|---|---|---|---|---|---|---|
| init_28_56 | init | 28 → 56 | Schranke | hält | hält | 0.5 min |
| init_560_840 | init | 560 → 840 | Schranke | hält | hält | 0.4 min |
| init_56_28 | init | 56 → 28 | Schranke | hält | hält | 0.2 min |
| step_bound_28_56 | step | 28 → 56 | Schranke | hält | hält | 40.5 min |
| step_two_regions_28_56 | step | 28 → 56 | zwei Regionen | hält | hält | 10.0 min |
| step_bound_56_28 | step | 56 → 28 | Schranke | hält | hält | 19.4 min |
| step_bound_560_840 | step | 560 → 840 | Schranke | hält | hält | 50.5 min |
| step_two_regions_560_840 | step | 560 → 840 | zwei Regionen | hält | hält | 14.3 min |
| bmc_over_old_28_56 | bmc | 28 → 56 | 2T − N in alt | Konflikt | Konflikt gefunden | 0.7 min |
| bmc_three_regions_28_56 | bmc | 28 → 56 | drei Regionen, unbeschränkt | Konflikt | Konflikt gefunden | 0.6 min |

Nicht ausgeführt: die Gegenprobe mit 2T − N byzantinischen Sitzen nur in der
Nachfolgekonfiguration (braucht Tiefe 8, nach 20 min bei Tiefe 6 abgebrochen); die
entsprechende Schärfe der Regel ist durch die Z3-Mutationen je Geometrie belegt.

Laufzeiten stehen in [research/v32/formal/aq7_tla.json](../../../research/v32/formal/aq7_tla.json).
Weitere Geometriepaare (56 → 84 … 420 → 560, 840 → 560) sind im Läufer vorbereitet
(`--only 'step_.*'`), aber wegen der Laufzeit (10 … 60 min je Lauf auf einem Kern) nicht alle
ausgeführt; die nicht ausgeführten sind in der Tabelle nicht aufgeführt und gelten als
**nicht geprüft**.
