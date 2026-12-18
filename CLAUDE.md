# CLAUDE.md – instructions for Claude and other AI assistants

Supplements [CONTRIBUTING.md](CONTRIBUTING.md), which holds the general project rules (consensus
and money changes only with a test, PROTOCOL.md and CHANGELOG; no home-made cryptographic
primitives; no burn, no additional mint; never commit keys or wallets). The German version
below is equivalent.

## TODO.md – required for every change

[TODO.md](TODO.md) in the repository root is the **single authoritative task list**.
No competing task lists in version folders; reports there are historical.
TODO.md itself is written in German, and its status words and field names are checked by
`tools/todo/todo_check.py`, so they stay German (glossary below).

1. **Before starting**, read TODO.md. Pick an existing ID or create a new one
   (format `AREA-NNN`, sub-items `AREA-NNNa`). Record new findings immediately.
2. **Every substantive change** to code, tests, research, configuration or documentation
   carries, in the same change set (commit or PR), the ID concerned, a substantive update of
   its entry in TODO.md and one line in the change log (`## Änderungsprotokoll`). Bug fixes,
   partial progress and failed attempts are documented too. Changing only the date is not
   enough.
3. **Before finishing**, update status, acceptance, state, evidence and remaining work. On a
   regression, reopen the original ID. Finished entries stay visible. Never recycle or remove
   IDs; consolidate duplicates with a reference (status VERWORFEN with the reason
   "Duplikat von …").
4. **ERLEDIGT (done)** only when all acceptance criteria are met and reproducibly proven
   (relative link to a test, report, result or reproduction command, plus the field
   `Abnahmenachweis`). Implemented but not verified: IN_PRUEFUNG. A passing lab test never
   closes a WAN, hardware, security or mainnet task. Simulation and production
   implementation are separate IDs.
5. **Add new tasks** even outside your own work package. Never present an unknown fact as
   done.
6. Statuses: OFFEN (open), IN_ARBEIT (in progress), IN_PRUEFUNG (in review), BLOCKIERT
   (blocked; needs `Fehlende Voraussetzung` and `Nächster Schritt`), EXTERN (external; needs
   `Rolle`, `Verfahren`, `Erwarteter Beleg`), ERLEDIGT (done), VERSCHOBEN (postponed) and
   VERWORFEN (rejected); the last two need `Begründung` and never count as done.

Field glossary: Priorität = priority, Bereich = area, Abhängigkeiten = dependencies,
Abnahme = acceptance criteria, Stand = current state, Beleg = evidence, Restarbeit =
remaining work, Verantwortlich = owner, Aktualisiert = last updated.

Tools: `make todo-check` (content), `make todo-update` (rewrite the generated overview),
`make todo-diff BASE=dev` (change comparison), `make todo-hook` (optional pre-commit check on
the index; never overwrites private hooks), `make todo-test`. CI runs the job `todo-check`
(workflow `todo`). Whether it is required depends on branch protection (TODO-001e); without
branch protection there is **no server-side enforcement**. Only the generated manifests
`SHA256SUMS` and `HEAL-SHA256SUMS` are exempt from the change comparison; TODO.md contains no
hashes, so there is no cycle.

## Language, README and website

- **English first.** New documents are written in English. Existing German documents have an
  English companion next to them (`NAME.en.md`) where listed in [docs/README.md](docs/README.md);
  when you change one, update both in the same change set, or record the gap in TODO.md.
- **Keep [README.md](README.md) current.** Any change that affects status, features, quick
  start, commands, limitations or the document map updates the README in the same change
  set. The same applies to the status lists on the website (`site/index.html`,
  `site/en/index.html`) and, for design or parameter changes, to the whitepaper
  (`docs/whitepaper/*.md` and `*.tex`, rebuild with `make whitepaper`).

## Way of working

- Before committing: `make todo-check`, the affected tests, and `make v19-e2e` for node changes.
- No push, merge, tag or release without an explicit order from the owner.
- Only isolated test networks, disposable keys and synthetic data.
- New protocol rules only in explicitly activated, genesis-bound research profiles.

---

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
- Neue Dokumente auf Englisch; zu deutschen Dokumenten gibt es `NAME.en.md`. README, Website-Status und Whitepaper im selben Änderungssatz aktuell halten.
