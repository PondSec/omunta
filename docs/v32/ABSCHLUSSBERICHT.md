# Abschlussbericht: TODO.md und Gesamtauftrag (Arbeitsstand 2026-12-17)

Laufender Arbeitsstand: **[TODO.md](../../TODO.md)** (maßgeblich). Dieser Bericht ist eine Momentaufnahme.

## 1. Rahmen

| Punkt | Wert |
|---|---|
| Repository | `pondsec/omunta` |
| Ausgangsstand | `dev` = `c8bac69` (Inhalt identisch mit `main` nach PR #7); enthält Q7 (v0.28), Heal (Checkpoint-Recovery), Tresor v0.31 und die burnfreie Tresorabrechnung (`8893af4`) gemeinsam |
| Arbeitszweig | `dev-todo` (lokal), Commits `919574b`, `37071bd`, `d706b08`, `64ef94d`, `32e839b` und ein abschließender Dokumentationscommit |
| Push, Merge, Tag | keine (Vorgabe des Auftrags); Sicherung als Git-Bundle in den Projektdateien |
| Abgrenzung | Q7-001, Q7-002, Q7-003 und POCC-001 bearbeitet der Thread „Build v0.32 Adaptive Q7 und PoCC“ auf `dev-adaptive-q7`; hier nur als IN_ARBEIT geführt und nicht angefasst |

## 2. Ergebnis

1. **Verbindliche Übersicht:** [TODO.md](../../TODO.md) mit 76 Einträgen (stabile IDs, Unterpunkte, Pflichtfelder,
   Änderungsprotokoll, Wiederaufnahme). Prüfer [tools/todo/todo_check.py](../../tools/todo/todo_check.py) (nur
   Standardbibliothek) mit Inhalts-, Generier- und Änderungsprüfung; Make-Ziele, optionaler Pre-Commit-Check auf
   dem Index, CI-Workflow `todo` (Job `todo-check`), Regeln in CLAUDE.md, AGENTS.md, CONTRIBUTING.md, Links in
   README, ROADMAP, RELEASE_CHECKLIST und PR-Vorlage. 30 Positiv- und Negativtests.
   **Durchsetzung derzeit nur lokal.** In CI erst nach einem Push, verpflichtend erst mit Branchschutz (TODO-001e, extern).
2. **Größenlimits (SCALE-001):** mit echten ML-DSA-65-Nachrichten bestätigt: 5/2/1/1/0/0 zulässige Lieferaufgaben
   bei 28/56/84/140/196/308 Sitzen. Neu: Ab ≈ 316 Sitzen passt kein vollständiges Zertifikat in einen 2-MiB-Rahmen.
   Heal-Planer exakt und effizient (Beweis, Referenzvergleich; 7 × 44 in 2 ms statt 45^7 Schritten).
   Formatentwurf für begrenzte Belege. [SKALIERUNG.md](SKALIERUNG.md)
3. **Vergütung (PAY-001):** Rollen und Anspruchsgründe beschrieben. Die Qualifikation ist nur bis 2.073 (4 Aufgaben je Runde)
   bzw. 4.147 (8) aktive Mitglieder in 180 Tagen erreichbar. Neu: Bei vollem Pool ist die Wartezeit Neuer unbeschränkt.
   Ein Rotationsprototyp belegt im Modell eine beschränkte Wartezeit mit atomgenauer Aufteilung. Die Grenze bei großen
   Teilnehmerzahlen ist das Arbeitsvolumen, nicht die Planung. [VERGUETUNG.md](VERGUETUNG.md)
4. **Neuer P0-Befund (HEAL-001d):** Jeder ausgegebene Coin steht mit eigenem Zertifikat im Snapshot. Nach höchstens
   532 (28 Sitze) bzw. 49 (308 Sitze) Coin-Entscheidungen erreicht der Snapshot 64 MiB, danach verweigert der Proposer
   Checkpoints. Heal ist zudem fest auf 7 × 4. [HEAL_UND_TRESOR_BESTAND.md](HEAL_UND_TRESOR_BESTAND.md)
5. **Geld (ECON-001):** Standardwerte per Test belegt. Erhaltung über die erste Halving-Grenze und über einen Neustart
   per Replay getestet: kein Burn, nicht verdiente Anteile bleiben unissued.
6. **Rotation (ROT-001a):** 307 Wochen Aufnahmehistorie bei 308 Sitzen bestätigt; Alternativen mit K1-Schranke.
   [ROTATION_HORIZONT.md](ROTATION_HORIZONT.md)
7. **Freigabe (RELEASE-001):** prüfbare Kriterien je Stufe, Fragenkataloge für externe Sicherheitsprüfung und
   Rechtsberatung, Statusentwurf für Omunta.org (nicht veröffentlicht), eCash-Schnittstellen. [FREIGABE.md](FREIGABE.md)

## 3. Statuszahlen (aus TODO.md erzeugt)

| | OFFEN | IN_ARBEIT | IN_PRUEFUNG | EXTERN | ERLEDIGT | VERSCHOBEN | Summe |
|---|---:|---:|---:|---:|---:|---:|---:|
| P0 | 9 | 13 | 8 | 0 | 11 | 0 | 41 |
| alle | 26 | 17 | 11 | 8 | 13 | 1 | 76 |

Erledigte P0-Punkte: TODO-001a, TODO-001d, BASE-001a, BASE-001c, BASE-001d, SCALE-001a, SCALE-001b, SCALE-001c,
PAY-001c, ECON-001a, HEAL-001a. Kein Sammelpunkt (BASE-001, SCALE-001, PAY-001, HEAL-001, ECON-001, ROT-001) ist
vollständig erledigt.

## 4. Tests

Auf Code-Stand `32e839b`: **1.775 bestanden, 0 fehlgeschlagen, 1 übersprungen** (chiapos), e2e **30/30**,
Quellmanifest, Heal-Prüfsummen, `git diff --check` und TODO-Prüfung OK. Nicht ausgeführt: TLA+, Docker-Interop
und Images, GitHub-Actions. Baseline vorher: 1.237 bestanden, 431 Ausfälle, alle durch die Umgebung
(OpenSSL < 3.5, numpy fehlte). Einzelheiten: [research/v32/TEST_REPORT_V32.md](../../research/v32/TEST_REPORT_V32.md).

**Größte real gemessene Netzgröße in diesem Auftrag:** 4 Guardian-Prozesse plus Full Nodes (e2e) und SimNet-Läufe
mit 28 Guardians in der Testsuite. Der historische 28-Daemon-Prozesslauf (v0.28) wurde nicht wiederholt.
Größere Zahlen in diesem Bericht sind Modelle oder Größenmessungen einzelner Nachrichten, keine Netzläufe.

## 5. Verbleibende technische Grenzen (Auswahl)

- Keine Geometrie über 64 Sitze. Lieferbelege, Zertifikate und Snapshots sind für große Geometrien zu groß (SCALE-001f/h, HEAL-001d).
- Vergütung: Qualifikation bei großen Pools unerreichbar, Neue können bei vollem Pool verhungern (PAY-001g).
- Heal nur 7 × 4, Snapshot ≤ 64 MiB, alte Sicherung lokal nicht erkennbar, Zweitinstanz nicht ausschließbar.
- Keine Sybil-Resistenz. Schlüssel, Regionen und Kohorten zählen keine Menschen (SYBIL-001).
- Keine vorwärtssicheren Signaturen (ROT-001d).

## 6. Externe Aufgaben

TODO-001e Branchschutz · BASE-001e GitLab-CI und arm64 · PERF-001b Hardwaremessungen · PERF-001c privater Lauf
mit 2/4 Teilnehmern · PERF-001d 7-/30-Tage-Läufe · RELEASE-001d Sicherheitsprüfung · RELEASE-001e Recht und
Datenschutz · RELEASE-001f Lizenz.

## 7. Freigabestatus

Lokales Labor: freigegeben für Forschung. Privates Testnetz, öffentliches Testnetz, Mainnet: **nicht freigegeben**
(Kriterien in [FREIGABE.md](FREIGABE.md)).

## 8. Reproduktion

```sh
python3 -m venv /tmp/ov && /tmp/ov/bin/pip install -e '.[test,research]' pytest-xdist
make todo-check && make todo-test
PYTHONPATH=src python tools/v32/scale_limits.py
PYTHONPATH=src python tools/v32/pay_qualification.py
PYTHONPATH=src python tools/v32/pay_rotation_scale.py
python tools/v32/rot_horizon.py
LD_LIBRARY_PATH=/tmp/openssl35/lib /tmp/ov/bin/python -m pytest -q -n 4 tests   # OpenSSL 3.5 siehe TODO.md, Wiederaufnahme
python tools/v19/e2e_acceptance.py --report e2e-acceptance.md
```
