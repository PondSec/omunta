# Contributing to Omunta

**Read [TODO.md](TODO.md) first** – the single authoritative task list. Every change updates it (rules below).

* Work on `dev`; changes reach `main` through a pull request with a merge commit. No force pushes.
* Small commits, one logical change each, with tests.
* Consensus or money changes need: a test that fails before and passes after, an update of `docs/v19/PROTOCOL.md`, and a note in `CHANGELOG.md`. Never lower a threshold, add a mint path or a burn path.
* Never implement cryptographic primitives; use OpenSSL through `omunta.core.pq` or pyca/cryptography. No classical fallback.
* Never commit private keys, wallets, databases, `.env` files or devnet state (`.gitignore`, `.dockerignore`).
* Keep counterexamples. A failing research result is evidence, not something to delete to make CI green.
* Run `make v19-test` (and `make v19-e2e` for node changes) before opening a pull request.
* Historical code in `src/omunta_legacy/` is frozen research; change it only to keep it runnable.
* Omunta is licensed under the Apache License 2.0 (`LICENSE`, `NOTICE`). Contributions are accepted under the same license (section 5), including its patent grant (section 3).
* Run `make todo-check` and `make todo-diff BASE=dev` before opening a pull request.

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
