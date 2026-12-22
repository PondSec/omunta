# Q7 und verteilte Checkpoint-Recovery · Integrationsvorbereitung

Stand 2026-12-17. Branch `dev-q7` (Basis `1faf85a`). Die verteilte
Checkpoint-Recovery wird parallel auf `dev-quorum` gebaut; sie ist **nicht**
Teil von dev-q7, und in dev-q7 wurde keine parallele Recovery implementiert.
Grundlage dieser Analyse ist das Begleitpaket des Recovery-Auftrags
(`omunta-integration.patch`, 18 neue Dateien, Änderungen an `snapshot.py`
und `node/daemon.py`, Basis laut Paket `8f34976`, laut Statusmeldung des
Recovery-Threads dev-quorum ab `cc9536c`). Den aktuellen Stand von
dev-quorum (eigene Commits nach dem Patch) konnte ich nicht einsehen, er
liegt nicht im Remote. Alle Aussagen über heal-Code beziehen sich auf den
Patch, nicht auf den Endstand von dev-quorum.

## 1. Was dev-q7 bereitstellt (stabile API)

| Aufruf | Zweck | Hinweis |
|---|---|---|
| `Params.quorum_rule` | `"q7"` für Profil `v28-q7`, sonst `"dual"` | einzige Quelle der Regel |
| `geometry(regions, rule)` / `Geometry(regions, rule)` | Geometrie mit Regel | `rule` nur aus verifiziertem Kontext (Genesis, vertrauenswürdige Konfiguration) |
| `Geometry.satisfied(signers)` | **die** Quorumsentscheidung (beide Regeln) | Signaturen vorher mit `certs.check_sigs` prüfen |
| `Geometry.accepts_counts(counts)` | Entscheidung auf Regionszählungen (Reihenfolge = Geometrie) | für Analysen, die Zählvektoren aufzählen |
| `Geometry.capacity(eligible)` / `ConfigView.capacity()` | statische Verfügbarkeit | kein Fortschrittsnachweis |
| `Geometry.min_blocking_keys()`, `min_conflict_keys(bad_limit)`, `min_quorum_size()`, `max_non_quorum()` | exakte Kennzahlen, regelabhängig | Q7: 8, 10, 19, 20 |
| `Geometry.flat` | 19 (globale Untergrenze, beide Regeln) | |
| `Geometry.regional`, `Geometry.local` | nur Dual; bei Q7 `Reject("… nicht unterstützt …")` | absichtlich, damit keine falschen Zahlen entstehen |
| `ConfigView.wire()` | bei Q7 zusätzliches Feld `"quorum": "q7"` | Teil des Konfigurationsdigests |
| `snapshot.config_from_wire(w)` | akzeptiert `version geometry keys eligible` oder zusätzlich `quorum` (≠ `dual`) | |
| `snapshot.verify(...)` | erste Konfiguration = Genesis, alle Konfigurationen mit Genesis-Geometrie und -Regel | |
| `ocgp.transition.quorum_diagnosis(cfg, seats)`, `capacity_diagnosis(cfg, reachable)`, `transition_wait(reg, …)` | lesende Diagnose, Wartegrund | entscheidet nichts |

## 2. Gefundene Überschneidungen (Probe `tools/v28/recovery_probe.py`)

Ausgeführt in einer Wegwerfkopie: dev-q7-Arbeitsstand + unverändert
angewandter Recovery-Patch (`git apply --check` sauber, kein Fuzz).
Ergebnis: 1 ok, 3 Lücken.

| Stelle (Patch) | Befund mit Q7 | Erforderliche Änderung auf dev-quorum |
|---|---|---|
| `snapshot.expand_configs` (kompaktes Format `omunta-snapshot-keytable-v1`) | **Lücke**: verlangt exakt `version geometry keys eligible` je Zeile, eine Q7-Zeile hat zusätzlich `quorum` → `Reject("config row")` | Zeilenfelder wie `config_from_wire` prüfen: optional `quorum` ≠ `dual`. `compact_configs` übernimmt das Feld bereits über `dict(row, …)`; Kanonizitätsprüfung bleibt. |
| `heal/geometry.py::plan` | **Lücke**: liest `geo.local`, `geo.regional` → `nicht unterstützt` | Zustandsraum über Regionszählungen statt (Summe, Regionen): für 7 × 4 alle `online`-Vektoren (5^7) aufzählen und `geo.accepts_counts(online)` verwenden; Lesbarkeit je Region wie bisher. Dual-Ergebnis muss unverändert bleiben (Vergleichstest). |
| `heal/rejoin.py::ReturnQueue.poll` (Priorität) | **Lücke**: Bewertung über `geometry.local[i]` | Regelneutral bewerten, z. B. Gewinn an `q7_score` bzw. an erreichten lokalen Schwellen je Rückkehrer; die Entscheidung `geometry.satisfied(active)` ist bereits regelbewusst. |
| `heal/service.py::CheckpointStore.check` | ok: `self.geo.satisfied(check_sigs(self.cfg, sigs, statement(body)))`; der Manifest-Body bindet `config` = Digest | keine Änderung für die Regel. Siehe aber Abschnitt 3 (historische Konfiguration). |
| `heal/service.py::CheckpointStore.__init__` | ok: verlangt `sizes == (4,)*7` | passt zu Q7 |
| `tools/heal/placement.py`, `tests/heal/test_heal.py` (`>= 19 … >= 3 … >= 5`) | Forschungs- und Testcode mit fest kodierter Altregel | für Q7 parametrisieren oder ausdrücklich als Dual-Studie kennzeichnen; nicht löschen |
| `snapshot.verify` (Patch-Hunk) | ok: dev-q7 platziert seine Zusatzprüfung hinter `trust = …`, der Patch-Hunk passt unverändert | bei manueller Zusammenführung beide Prüfungen behalten |
| `node/daemon.py` (`admin_socket`) | keine Überschneidung | – |
| `SHA256SUMS` | beide Branches erzeugen sie neu | nach dem Merge einmal neu erzeugen (`python tools/v20/manifest.py write`) |

## 3. Pflichtregeln für die Zusammenführung

1. **Historische Konfiguration**: Ein wiederhergestellter Checkpoint wird mit
   der Konfiguration geprüft, die sein Manifest bzw. sein Anker-Zertifikat
   nennt (`reg.config(version)` / Digest aus dem verifizierten Verlauf), nie
   mit der aktuellen und nie mit einer vom Peer gelieferten Regel. `Vault`
   ist im Patch an genau eine Konfiguration gebunden; nach einem
   Guardian-Wechsel braucht es je Manifest die Konfiguration seiner Version
   (Abstammung über Handover-Zertifikate: altes Commit + READY des neuen).
2. **Keine Rücksetzung neuerer Finalität**: Ein korrekt signierter, aber
   älterer Checkpoint (kleinerer Schritt oder ältere Konfiguration) darf
   einen lokal bereits finalen neueren Stand nicht ersetzen. Die Probe in
   `tests/v28/test_q7_recovery_rules.py` prüft das für den vorhandenen
   Snapshot-Pfad (`snapshot.verify`/`restore` nur in leeren Ledger,
   `verify_checkpoint` mit Altersgrenze und unabhängigem Pin).
3. **Regel aus Genesis**: `config_from_wire` liest `quorum` nur als Behauptung;
   maßgeblich ist der Vergleich mit der Genesis-Konfiguration bzw. einem
   vertrauenswürdigen Digest. Ein Manifest, das eine Q7-Konfiguration als
   Dual ausgibt (oder umgekehrt), hat einen anderen Digest und scheitert.
4. **Keine Schwellenabsenkung** im Recovery-Pfad: kein Dual-ODER-Q7, keine
   „5 von 7 Regionen mit je 3“-Kurzschlüsse im Code, nur `satisfied`.
5. **Fragmentregel ≠ Quorumsregel**: „5 von 7 Fragmenttypen“ und
   „2+b Halter je Region“ sind Speicherregeln. Q7 ändert sie nicht.

## 4. Betroffene Pfade

`src/omunta/core/quorum.py`, `core/certs.py`, `core/genesis.py`,
`core/params.py`, `snapshot.py`, `ocgp/checkpoint.py` (unverändert, nutzt
`config_from_wire` + `snapshot.verify`), `ocgp/transition.py` (neu),
`node/operator_ui.py`; im Recovery-Patch `snapshot.py`,
`heal/geometry.py`, `heal/rejoin.py`, `heal/service.py`,
`tools/heal/placement.py`, `tests/heal/test_heal.py`.

## 5. Spätere gemeinsame Tests (noch nicht ausführbar, ausstehend)

| Test | Inhalt | Status |
|---|---|---|
| R1 | Kompakter Snapshot mit Q7-Konfigurationen: export → expand → verify → restore, Digest unverändert | ausstehend (Lücke expand_configs) |
| R2 | `heal.geometry.plan` Dual-Ergebnisse unverändert, Q7-Ergebnisse gegen Vollaufzählung | ausstehend |
| R3 | Manifest einer Q7-Konfiguration mit 2+2+2 fehlenden Signaturen akzeptiert, 2+2+2+2 abgelehnt, Dual-Zwilling abgelehnt | ausstehend (Vault-Fixture) |
| R4 | Wiederherstellung über einen Q7-Guardian-Wechsel: Manifest Version 0 und Version 1 je mit eigener Konfiguration | ausstehend |
| R5 | Veralteter, korrekt signierter Checkpoint gegen neueren finalen Stand: keine Rücksetzung | für den vorhandenen Snapshot-Pfad in dev-q7 getestet; für heal ausstehend |
| R6 | Rückkehrer-Priorität (`ReturnQueue`) unter Q7 | ausstehend |
| R7 | 21-Regionspaar-Prozesslauf des Recovery-Auftrags mit Profil v28-q7 statt Dual | ausstehend |

Keiner dieser Punkte ist in dev-q7 als bestanden gezählt.

**Stand nach der Zusammenführung auf dev (2026-12-17):** Die drei Lücken sind
geschlossen. `snapshot.expand_configs` akzeptiert dieselben Zeilenformen wie
`config_from_wire`. `heal.geometry.plan` nutzt für Q7 die Vollaufzählung über
`accepts_counts` (`plan_counts`), der Dual-Pfad bleibt unverändert.
`ReturnQueue.poll` priorisiert unter Q7 nach Zuwachs von `q7_score`, unter Dual
wie bisher. Tests in `tests/v28/test_q7_heal_integration.py`: R1, R2, R3 und R6
bestanden, außerdem der Dual-Vergleich `plan == plan_counts`. R4 (Wiederherstellung
über einen Q7-Wechsel mit Manifesten je Version), R5 für den heal-Pfad und R7
(Prozesslauf) sind weiter ausstehend. Neuer Befund aus R2: Unter Q7 reichen
2 Kopien je Region nicht mehr für 5 lesbare Fragmenttypen im schlechtesten
Fall, 3 Kopien schon (2+2+2-Ausfälle sind unter Q7 zulässig).
`tools/heal/placement.py` ist weiterhin eine Dual-Studie.

## 6. Integrationsplan für dev-quorum (nicht ausgeführt)

1. dev-q7 auf das dann aktuelle dev bringen (Basis prüfen; dev-q7 hängt an
   `1faf85a`, dev-quorum laut Status an `cc9536c`, einem Vorgänger).
2. dev-quorum zuerst mit dev (v0.25/v0.26) zusammenführen und dessen
   Regression grün machen, danach dev-q7 einbeziehen.
3. Die drei Lücken aus Abschnitt 2 auf dev-quorum schließen, jeweils mit
   Dual-Vergleichstest (keine Änderung der Dual-Ergebnisse).
4. R1–R7 ergänzen und laufen lassen, danach vollständige Regression
   beider Teile (`tests/v28`, `tests/heal`, `tests/field`, Altbestand).
5. `SHA256SUMS` neu erzeugen.
