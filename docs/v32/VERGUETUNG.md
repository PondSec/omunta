# Full-Node-Vergütung: Rollen, Qualifikation, Grenzen (PAY-001)

Stand: 2026-12-17, Branch `dev-todo`, Code-Stand `c8bac69`. Arbeitsstand: [TODO.md](../../TODO.md), PAY-001a–f.

## 1. Rollen und was einen Anspruch begründet (PAY-001a)

| Rolle | Zustand im Code | Anspruch entsteht durch | Quelle |
|---|---|---|---|
| Gewöhnlicher Full Node | kein Konto im Ledger oder nicht registriert | **keinen**; Synchronisieren und Weiterleiten wird nicht bezahlt | – |
| Registrierter Dienstanbieter, wartend | `service-pending`, in `service_pool.queue` | keinen; Eintrag verfällt nach höchstens `10·election_interval` = 200 Runden | `ocgp/service.py` `_register`, `on_round` |
| Aktiver Dienstanbieter | `full-reward`, in `service_pool.active` | zugewiesene Custody-Aufgabe geliefert **und** von einem Doppelquorum der Guardians bestätigt; Anteil am festen Full-Node-Budget der Runde | `core/registry.py` `_round` (d), `core/rewards.py` `delivery` |
| Guardian | Konto mit Sitz (`seat`) und Status `member`/aktiv | Teilnahme an der Runde (`participants`); Sitzanteil am Guardian-Budget, bei Übergangsmandat gekürzt; Gebühren und Recycling nur für aktive Inhaber | `core/registry.py` `_round` (d), (e) |
| Bewerber für einen Guardian-Sitz | Anwendung mit `service`-Verweis | keinen; nur Zulassung, wenn das verknüpfte Dienstkonto qualifiziert ist | `ocgp/state.py` `service_record_ok` |

**Doppelrollen:** Ein Dienstkonto muss sitzlos sein (`seat is None`), und ein Dienstkonto kann nur eine
Bewerbung stützen. Dieselbe Person kann aber mit verschiedenen Schlüsseln beide Rollen betreiben; das ist
nicht verhinderbar und keine Sybil-Resistenz (SYBIL-001). **Doppelte Bezahlung derselben Arbeit** ist im
Code ausgeschlossen: Lieferungen einer Runde müssen eindeutig und sortiert sein (`earned == sorted(set(earned))`),
jedes zugewiesene Konto erhält höchstens einen Anteil, nicht verdiente Anteile bleiben `unissued`
(weder gebrannt noch an Guardians umverteilt).

**Fehlende Zuweisung ≠ Verweigerung:** `misses` zählt nur Runden, in denen das Konto zugewiesen war und
nicht geliefert hat (`on_round`: Schleife über `assigned`). Ein nie zugewiesenes Konto hat
`assigned = delivered = 0`; die 95-%-Quote ist erfüllt, das Minimum von 100 Lieferungen nicht.


Ein Test führt einen Guardian und ein separates Dienstkonto, deren
Auszahlungen dieselbe Wallet-Adresse nutzen. Der Guardian erhält seinen
Sitzanteil und das Dienstkonto erhält genau einen Anteil für das
bestätigte Fragment. Eine doppelte Quittung und ein wiederholter Claim
werden abgewiesen. Das zweite zugewiesene Dienstkonto erhält ohne
Lieferung null Atome.

[Regression der Doppelrolle](../../tests/v32/test_pool_rotation.py)

## 2. Ist die Qualifikation erreichbar? (PAY-001c)

Werkzeug [tools/v32/pay_qualification.py](../../tools/v32/pay_qualification.py), Ergebnis
[research/v32/pay_qualification.json](../../research/v32/pay_qualification.json), Abgleich mit der echten
Zuweisungsfunktion in `tests/v32/test_pay_qualification.py`.

Die Zuweisung ist exaktes Round-Robin: je Runde ein Fenster von `W = min(full_task_limit, P)`
aufeinanderfolgenden Mitgliedern des sortierten Pools. Jedes Mitglied wird in jeder Periode von
`P/g` Runden genau `W/g`-mal zugewiesen (`g = ggT(P, W)`). Damit braucht das am ungünstigsten liegende
Mitglied für 100 Lieferungen zwischen `(k−1)·P/g + 1` und `k·P/g` Runden mit `k = ⌈100·g/W⌉`.

| Pool P | W = 4: Tage bis 100 Lieferungen (obere Schranke) | in 180 Tagen? | W = 8: Tage | in 180 Tagen? | längste Lücke zwischen zwei Aufgaben (W = 4) |
|---:|---:|---|---:|---|---:|
| 100 | 8,7 | ja | 4,3 | ja | 2,1 h |
| 1.000 | 86,8 | ja | 43,4 | ja | 20,8 h |
| 1.024 (Standard-Maximum) | 88,9 | ja | 44,4 | ja | 21,3 h |
| 2.073 | 179,9 | ja | 93,6 | ja | 43,3 h |
| 4.096 | 355,6 | nein | 177,8 | ja | 85,3 h |
| 10.000 | 868,1 | nein | 434,0 | nein | 8,7 Tage |
| 65.536 (konfigurierbares Maximum) | 5.688,9 | nein | 2.844,4 | nein | 56,9 Tage |
| 100.000 | 8.680,6 | nein | 4.340,3 | nein | 86,8 Tage |
| 1.000.000 | 86.805,6 | nein | 43.402,8 | nein | 2,4 Jahre |

In 51.840 Runden gibt es insgesamt nur 207.360 (W = 4) bzw. 414.720 (W = 8) Zuweisungen. Die
Qualifikation ist deshalb **nur bis 2.073 (W = 4) bzw. 4.147 (W = 8) aktive Mitglieder** innerhalb von
180 Tagen erreichbar. Das konfigurierbare Maximum von 65.536 ist mit den Qualifikationswerten unvereinbar.

## 3. Befund: Neue Teilnehmer kommen bei vollem Pool nie an die Reihe

Aktive Mitglieder verlassen den Pool nur durch Austritt oder 8 aufeinanderfolgende verpasste
*zugewiesene* Aufgaben. Ist der Pool mit 1.024 zuverlässigen Mitgliedern voll, wird niemand aus der
Warteschlange aufgenommen; jeder Eintrag verfällt nach höchstens 200 Runden (≈ 16,7 h), und die
Schlange fasst nur 256 Einträge. Die Wartezeit eines Neuankömmlings ist dann **unbeschränkt**. Das ist
eine Fairnesslücke gegenüber späteren Teilnehmern, kein Fehler der Implementierung gegenüber ihrer
Spezifikation. Getestet ist der Mechanismus in `tests/v24/test_service_pool.py`; der Fall „Pool voll, keine
Fluktuation“ ist jetzt hier analytisch dokumentiert.

## 4. Anforderungen an die neue Dienstplanung (Eingabe für PAY-001d)

1. **Keine zusätzliche Emission und keine erfundenen Aufgaben:** Das Full-Node-Budget je Runde bleibt fest;
   mehr Teilnehmer teilen dieselbe Menge echter Arbeit. Daraus folgt zwingend: Bei P aktiven Mitgliedern
   und W Aufgaben je Runde erhält ein Mitglied im Mittel `W/P` Aufgaben pro Runde. Regelmäßige
   Einsätze für alle sind bei großem P nur durch **mehr echte Arbeit** (zusätzliche Custody-, Abruf- oder
   Tresoraufgaben) oder durch **Bündelung** möglich, nicht durch Umverteilung.
2. **Faire Rotation statt fester Besetzung:** Pool begrenzt lassen, aber Mitglieder nach einer festen Zahl
   erfüllter Aufgaben in die Warteschlange zurückstellen (Rotation), damit die Wartezeit eines
   Neuankömmlings durch `⌈(Queue + P)/Aufnahmerate⌉` beschränkt ist.
3. **Qualifikation an die Poolgröße koppeln oder auf Zuweisungen statt Runden beziehen:** z. B. 100
   Lieferungen bei ≥ 95 % ohne Zeitbezug, oder die Rundenzahl aus `100·P/W` herleiten. Das ist eine
   Konsensänderung und nur in einem neuen, an die Genesis gebundenen Profil zulässig.
4. **Sammelabrechnung:** Bestätigung mehrerer Lieferungen in einem Beleg (SCALE-001e, Variante B/D),
   atomgenaue Verteilung mit dem vorhandenen `shares`/`remainder_offset`-Mechanismus.

Die aufgabenbasierte Planung ist im folgenden Forschungsprototyp umgesetzt.

## 5. Prototyp einer rotierenden Dienstplanung (PAY-001d) und Skalierung (PAY-001f)

Modul [src/omunta/research/service_rotation.py](../../src/omunta/research/service_rotation.py) (Forschung,
**nicht** im Konsens, kein Profil), Tests [tests/v32/test_service_rotation.py](../../tests/v32/test_service_rotation.py).
Es bildet den v0.24-Pool nach (begrenzte aktive Menge, FIFO-Schlange, Round-Robin, Inaktivität nur für
zugewiesene Fehlrunden, festes Budget je Runde, atomgenaue Aufteilung mit `shares`) und ergänzt eine Regel:
Wer in seiner Amtszeit `term_tasks` Aufgaben geliefert hat, stellt sich hinten an, sobald jemand wartet.

Belegt durch Tests: ohne Rotation bleibt ein Neuankömmling bei vollem Pool für immer ohne Aufgabe;
mit Rotation kommt jedes Mitglied zum Zug, die gemessene größte Wartezeit liegt unter
`q·term/W + term·⌈A/W⌉ + 1` Runden, die gelieferte Arbeit unterscheidet sich zwischen Mitgliedern um
höchstens eine Amtszeit plus eine Aufgabe; `bezahlt + nicht emittiert = Budget` in jeder Runde, auch
ohne Nachfrage, bei Austritt und Wiedereintritt; die Anzeige liefert „unbekannt“, solange der nächste
Einsatz nicht berechenbar ist.

Für dieselben zwei aktiven Plätze, eine Aufgabe pro Runde, 48 Runden und
Ausfälle in den Messrunden 13, 14 und 27 wurde der Prototyp mit dem
[Aufnahmeprofil](PROTOCOL.md) verglichen. Das Aufnahmeprofil teilt 8, 12,
12 und 16 Aufgaben zu. Der Prototyp mit drei erfolgreichen Lieferungen
je Amtszeit teilt 11, 12, 12 und 13 Aufgaben zu. Im Prototyp erfolgen die
Aufnahmen nach einer und sechs Runden und die ersten Zahlungen nach drei
und acht Runden ab Registrierung. Die Messung gilt für diesen Ablauf.

Für vollständige Lieferungen gibt es eine konservative Wartezeitschranke.
Bei `A` aktiven Mitgliedern erhält ein aktives Mitglied innerhalb von
`⌈A/W⌉` Runden eine Zuweisung. Bei einem Wechsel tritt das neue Mitglied
hinter die noch wartenden aktiven Mitglieder, und die Reihenfolge der
verbleibenden Mitglieder bleibt erhalten. Bei einer Amtszeit von `T`
Lieferungen entsteht innerhalb von `T · ⌈A/W⌉` Runden eine freie Position,
solange eine Warteschlange vorhanden ist. Bei `q` Vorgängern dauert die
Aufnahme damit höchstens `(q + 1) · T · ⌈A/W⌉` Runden. Die Schranke setzt
einen gesättigten Pool, vollständige Lieferungen und fortlaufende
Abrechnung voraus.

Skalierung ([tools/v32/pay_rotation_scale.py](../../tools/v32/pay_rotation_scale.py),
[research/v32/pay_rotation_scale.json](../../research/v32/pay_rotation_scale.json); A = 1.024, W = 4, term = 100):

| Teilnehmer | gemessen: ms je Runde (Prototyp, 2.000 Runden) | Modell: Tage zwischen zwei Aufgaben im Mittel | Modell: Tage, bis der Letzte der Schlange arbeitet |
|---:|---:|---:|---:|
| 100 | 0,003 | 0,09 | 0 |
| 1.000 | 0,004 | 0,87 | 0 |
| 10.000 | 0,004 | 8,7 | 779 |
| 100.000 | 0,006 | 86,8 | 8.592 |
| 1.000.000 | 0,004 | 868 | 86.717 |

Die Rechenzeit der Planung ist kein Engpass (gemessen). Der Engpass ist das **Arbeitsvolumen**: Bei vier
echten Aufgaben je 300-s-Runde erhält jedes von N Mitgliedern im Mittel `4/N` Aufgaben pro Runde, egal wie
geplant wird. Ab etwa 10.000 dauerhaft aktiven Einheiten kommt eine Einheit unter diesen Annahmen nicht mehr
regelmäßig (innerhalb von Wochen) an die Reihe. Abhilfe nur durch mehr echte Arbeit (z. B. Tresor-,
Abruf- und Reparaturaufgaben) oder durch größere, gebündelte Aufgaben; nicht durch zusätzliche Emission.

## Neustart und verspätete Lieferung im Rotationsprofil

Ein Ledger-Test für `v32-service-rotation` speichert eine vollständig
signierte Lieferquittung vor der Zertifizierung und öffnet SQLite erneut.
Die nächste zertifizierte Runde vergütet die Lieferung genau einmal.
Eine verspätete Wiederholung wird abgewiesen, und eine Runde ohne weitere
Lieferung zahlt keinen Full-Node-Anteil aus. Die Warteschlange nimmt den
nächsten Dienstleister auf. Nach einem zweiten Neustart stimmen der aktive
Pool und die Geldmengenbilanz überein. Der Test prüft die Teilung 54/46
atomscharf beim Dienstkonto.

## Durchgehende Wallet-Prüfung mit Reservefreigabe (PAY-001b)

Der signierte Labortest verwendet das Genesis-Profil
`v32-service-rotation` mit drei Sperrrunden. Die Wallet lädt die
zertifizierte Registry über eine lokale Testantwort und verifiziert
beide Claims unabhängig mit der festgelegten Genesis.

| Station | Zertifizierter Zeitpunkt | Betrag |
|---|---|---:|
| Bestätigte Fragmentlieferung | Slot 2, dritte zertifizierte Runde | 800.000.000 Atome |
| Auszahlung des freien Anteils | Registry-Eintrag 6 | 432.000.000 Atome |
| Reservefreigabe | sechste zertifizierte Runde | 368.000.000 Atome |
| Auszahlung der freigegebenen Reserve | Registry-Eintrag 9 | 368.000.000 Atome |

Ein Claim über die gesperrte Reserve wird vor der Freigabe abgewiesen.
Die Wallet verifiziert 800.000.000 Atome insgesamt. Die Beträge stimmen
zwischen Wallet-Replay und Node überein. Das Verfahren ist ein Laborlauf
mit beschleunigten Runden und ohne unabhängige Rechner.

[Registry- und Wallet-Test](../../tests/v32/test_pool_rotation.py)

## Wiederverwendung einer zertifizierten Zuweisung (PAY-001f)

Die Registry baut pro Runde eine Aufgabenzuweisung und verwendet sie
für alle separat signierten Lieferbelege. Der Custody-Pfad berechnet
keinen zweiten ungenutzten Plan nach Slot. Bis zu zwei signierte
Lieferungen pro Runde wurden am vollen Dienstpool geprüft. Der Test
zählt die tatsächlichen Aufrufe in der Registry und vergleicht weiterhin
Vergütung und Zähler mit dem unabhängigen Replay.

Die dynamische Registry nutzt die bereits zertifiziert sortierten
Dienstkonten direkt. Die Zuweisung liest bei vier Aufgaben nur vier
Einträge, auch wenn deutlich mehr Konten aktiv sind. Die Arbeit für
diese Auswahl hängt von der Anzahl der Aufgaben ab.

## Laufzeit der nativen Aufgabenauswahl

Je Poolgröße wurden 128 native Registry-Zuweisungen mit vier Aufgaben
ausgeführt. Angegeben ist der Median der drei gemessenen Mediane
in Mikrosekunden. Beide Versionen verwendeten dieselbe Genesis
und dieselben synthetisch aufgebauten Dienstkonten. Die Digests aller
Zuweisungen waren für dieselbe Poolgröße bytegleich.

| Aktive Dienstkonten | Vorher (µs) | Nachher (µs) |
|---:|---:|---:|
| 100 | 44,00 | 36,78 |
| 1.000 | 117,28 | 36,64 |
| 10.000 | 1.558,86 | 36,62 |
| 65.536 | 12.926,99 | 36,66 |

Die Messung betrifft die Auswahlroutine der echten Registry mit einem
synthetischen Pool. Die Konten wurden für diesen Vergleich im Speicher
erzeugt. Ein paralleler Regressionslauf belastete den Testrechner. Der
Mehrprozessbetrieb und die Registrierung großer Pools benötigen eigene
Messungen.

[Einzelmessungen](../../research/v32/pay_registry_assignment.json) ·
[Messprogramm](../../tools/v32/pay_assignment_scale.py)

Ein separater Lauf mit 28 Guardians und zwei Full Nodes zertifizierte
beide real übertragenen Fragmente in Registry-Schritt 1. Alle 30
Prozesse bestätigten dieselbe Historie und die Geldmengenbilanz.
[Rohdaten des Prozesslaufs](../../research/v32/scaling/process-delivery-batch-indexed-assignment.json)
