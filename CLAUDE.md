# CLAUDE.md – Anweisungen für Claude und andere KI-Assistenten

Diese Datei ergänzt [CONTRIBUTING.md](CONTRIBUTING.md); dort stehen die allgemeinen Projektregeln
(Konsens- und Geldänderungen nur mit Test, PROTOCOL.md und CHANGELOG; keine eigenen
Kryptoprimitive; kein Burn, kein zusätzlicher Mint; keine Schlüssel oder Wallets einchecken).

## TODO.md – Pflicht für jede Änderung

[TODO.md](TODO.md) im Repository-Stamm ist die **einzige maßgebliche Aufgabenliste**.
Keine konkurrierenden Aufgabenlisten in Versionsordnern; dortige Berichte sind historisch.

1. **Vor Arbeitsbeginn** TODO.md lesen. Eine bestehende ID wählen oder eine neue ID anlegen
   (Format `BEREICH-NNN`, Unterpunkte `BEREICH-NNNa`). Neue Erkenntnisse sofort eintragen.
2. **Jede fachliche Änderung** an Code, Tests, Forschung, Konfiguration oder Dokumentation
   enthält im selben Änderungssatz (Commit bzw. PR) die betreffende ID und eine inhaltliche
   Aktualisierung des Eintrags in TODO.md sowie eine Zeile im Änderungsprotokoll. Auch
   Fehlerkorrekturen, Teilfortschritte und gescheiterte Versuche werden dokumentiert. Eine
   bloße Datumsänderung reicht nicht.
3. **Vor Abschluss** Status, Abnahme, Stand, Beleg und Restarbeit aktualisieren. Bei einer
   Regression die ursprüngliche ID wieder öffnen. Erledigte Einträge bleiben sichtbar.
   IDs nie recyceln oder entfernen; Duplikate mit Verweis konsolidieren (Status VERWORFEN
   mit Begründung „Duplikat von …“).
4. **ERLEDIGT** erst, wenn alle Abnahmekriterien erfüllt und reproduzierbar belegt sind
   (relativer Link auf Test, Bericht, Resultat oder Reproduktionsbefehl plus Feld
   `Abnahmenachweis`). Implementiert, aber nicht verifiziert: IN_PRUEFUNG. Ein bestandener
   Labortest schließt keine WAN-, Hardware-, Sicherheits- oder Mainnet-Aufgabe. Simulation
   und produktive Umsetzung sind getrennte IDs.
5. **Neue Aufgaben** auch außerhalb des eigenen Arbeitspakets ergänzen. Keinen unbekannten
   Sachverhalt als erledigt darstellen.
6. Status: OFFEN, IN_ARBEIT, IN_PRUEFUNG, BLOCKIERT (mit `Fehlende Voraussetzung`,
   `Nächster Schritt`), EXTERN (mit `Rolle`, `Verfahren`, `Erwarteter Beleg`), ERLEDIGT,
   VERSCHOBEN und VERWORFEN (beide mit `Begründung`, zählen nie als erledigt).

Werkzeuge: `make todo-check` (Inhalt), `make todo-update` (erzeugte Übersicht neu schreiben),
`make todo-diff BASE=dev` (Änderungsvergleich), `make todo-hook` (optionaler Pre-Commit-Check
auf dem Index, überschreibt keine privaten Hooks), `make todo-test`. In CI läuft der Job
`todo-check` (Workflow `todo`). Ob er verpflichtend ist, hängt vom Branchschutz ab
(TODO-001e); ohne aktivierten Branchschutz gibt es **keine serverseitige Erzwingung**.
Ausgenommen vom Änderungsvergleich sind nur die generierten Manifeste `SHA256SUMS` und
`HEAL-SHA256SUMS`; TODO.md enthält keine Hashes, damit kein Zyklus entsteht.

## Arbeitsweise

- Vor dem Commit: `make todo-check`, betroffene Tests, bei Node-Änderungen `make v19-e2e`.
- Kein Push, Merge, Tag oder Release ohne ausdrücklichen Auftrag des Eigentümers.
- Nur isolierte Testnetze, Wegwerfschlüssel und synthetische Daten.
- Neue Protokollregeln nur in ausdrücklich aktivierten, an die Genesis gebundenen Forschungsprofilen.
