# v0.7 — Testbericht

Ausgeführte lokale Python-Experimente, keine real verteilten Server.

| Modul | Ergebnis |
|---|---|
| `experiment.py` | 50 ausgeführte Assertions: 45 positive und 5 reproduzierte Gegenbeispiele |
| `graph_admission.py` | 400 generierte Graphen mit jeweils 100 Nodes/90 Angreifern, 8 gezielte Assertions (einschließlich Grenzgegenbeispiel) |
| `mint_chain.py` | 16 Assertions, 28 zertifizierte Emissionsrunden, 140 positive eindeutige Test-Outputs, 508 atomare Testeinheiten |
| Quorum-Schnitt | 12.789 Kombinationen aus zwei 5er-Quoren und 0–2 bösartigen Positionen, mindestens ein gemeinsamer ehrlicher Zeuge |
| Siegel-Schnitt | 609 Kombinationen aus 5er-Zertifikat und 0–2 bösartigen Positionen, höchstens vier verbleibende Schlüssel nach idealer Löschung |

Alle Assertions wurden erfolgreich ausgeführt. Eine erfolgreich ausgeführte Gegenbeispiel-Assertion bedeutet, dass ein Angriff oder eine Einschränkung reproduziert wurde, nicht dass das System ihn abwehrt.

## TAP-Simulation

50 Graphen pro Anzahl gerichteter honest-to-bad Kanten, zwei bösartige Wurzeln. Anzahl Angreiferkandidaten, die die unbeschränkte Max-Flow-Pfadbedingung erfüllen: 0/50 bei 0, 1, 2 Kanten; 29/50 bei 3; 44/50 bei 5; 45/50 bei 10 und 20; 47/50 bei 50. Keine der 400 Graphen verletzt die Obergrenze min(7, b+g). Max-Flow ist eine Obergrenze für den Pfadverifier mit Längenlimit. Dies ist nicht die vollständige Zulassung mit altem Quorum, realer Betreiberprüfung und Handoff. Signierte Nachweise wurden separat gegen manipulierte Kanten, doppelte Pfade und Kontext-Replays geprüft. Keine externen Netzwerkdaten verwendet.

## Gegenbeispiele

1. Alte v0.5-ähnliche unbedingte Erstsperre: konkurrierende Vorschläge 3:2 bei zwei stummen Zeugen können den Coin blockieren.
2. Nachträglich wiederhergestellte Kopie eines im ungünstigsten Fall mindestens drei zu löschenden ehrlichen Siegel-Schlüssels: zusätzlicher Schlüssel ermöglicht widersprüchlichen Receipt.
3. Drei bösartige Zeugenpositionen: zwei widersprüchliche 5er-Zertifikate möglich.
4. Fünf korrekte Zulassungssignaturen können dennoch einen verdeckten Angreifer legitimieren, falls drei ehrliche Endorser getäuscht werden.
5. Reduzierung auf 4 Signaturen per Timeout: beide Konfliktwerte zertifizierbar.
6. TAP bei zwei bösartigen Wurzeln plus drei unabhängigen gerichteten Angriffskanten: ein bösartiger Kandidat kann fünf disjunkte Pfade erreichen.
7. Frischer Verifier kann aus einem gültigen Emissionspräfix nicht erkennen, dass spätere Runden verschwiegen wurden (Mint-Test prüft diese Eigenschaft ausdrücklich).

## Weitere Resultate

Zufallsauswahl von sieben Identitäten aus 100 mit 90 bösartigen: exakte hypergeometrische Wahrscheinlichkeit für höchstens zwei bösartige Sitze = 0,00006423714473725441 (0,006423714473725441 %). Keine Simulation einer Million echter Nodes. Das Graph-Schnittargument gilt bedingt unabhängig von der Anzahl innerer Angreiferidentitäten.

Im hypothetischen Markov-Modell mit 5 % bösartigen Ersatzkandidaten pro zufällig gewähltem Slot, gestartet bei 0 bösartigen Positionen, steigt die Wahrscheinlichkeit, irgendwann drei kontrollierte Sitze zu erreichen, von 0,378 % bei 10 Wechseln auf 10,968 % bei 100, 71,755 % bei 1000 und 99,9997 % bei 10.000. Kein empirischer Wert.

## Reproduzierbarkeit

`python run_all.py` führt alle drei Module aus. `results.json`, `graph_results.json` und `mint_results.json` enthalten die jeweiligen Detailprüfungen und Grenzen. Neue kryptografische Schlüssel und Genesis-Hashes sind zufällig; die Zählungen und deterministisch generierten Graph-Resultate sollten identisch sein. Die archivierten v0.6-Dateien wurden unverändert übernommen und ZIP-integritätsgeprüft, nicht in diesem Lauf erneut vollständig getestet.
