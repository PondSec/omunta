# Übergabe v0.23 (OCGP) – Stand 2026-12-16, 14:58 MEZ

> Historische Übergabe zu ccf95fe. Die weitere Arbeit und die tatsächlichen
> Prüfergebnisse stehen in [PROGRESS.md](PROGRESS.md) und [TEST_REPORT.md](TEST_REPORT.md).
Branch `dev`. Fortschrittstabelle: `docs/v23/PROGRESS.md`. Diese Datei sagt,
wo genau weitergemacht werden muss.

## Umgebung
- `pip install -e '.[test,research]' -c constraints-dev.txt` (das Extra `dev` gibt es nicht).
- Tests nur mit PQ-OpenSSL: `LD_LIBRARY_PATH=/opt/openssl35/lib python -m pytest -q tests/v23`.
- Ausgangsstand 5ba86c4: sauberer Export 856 passed, E2E 30/30 (`research/v23/baseline-*`).
- Letzter Lauf: `tests/v23 tests/v20 tests/v21` 174 passed. Die volle Regression (856+) wurde
  nach den v0.23-Änderungen **nicht** wiederholt.

## Fertig und getestet
| Teil | Code | Tests |
|---|---|---|
| Rotation (Round-Robin, Sweep 10.062 / 460.635, Cluster-Gegenbeispiel) | `ocgp/rotation.py`, `tools/v23/rotation_sweep.py` | `test_ocgp_rotation.py` |
| Quorum-Schranken aus Dual-Floor-Geometrie, Capture-Reihe | `ocgp/security.py` | `test_ocgp_security.py` |
| Profil `v23-cooperative` (Genesis-gepinnte OCGP-Parameter) | `core/params.py` (`cooperative()`) | indirekt |
| Signierte Nachrichten mit eigener Domain | `ocgp/messages.py` | indirekt |
| Registry-Zustandsmaschine: apply, admit, decline, member (pause/resume/withdraw/rotate-key), revoke, Snapshot bei S_e=20e−d, Plan bei E_e, freeze, seal, handover | `ocgp/state.py`, Anbindung in `core/registry.py` | `test_ocgp_admission.py` (A1–A4), `test_ocgp_rotation_registry.py` (R1, R2, V2, V4, Gründer-Ablösung) |
| Signer: dauerhafter Coin-Vote-Freeze, OCGP-Signaturen nur mit eigener Domain | `consensus/signer.py` | `test_ocgp_signer.py` |
| Engine: Stimmen anderer Konfiguration werden beim Versionswechsel verworfen | `consensus/engine.py` | nur Regression |
| Doku-Korrektur evict (nicht strafend) | `docs/v22/MEMBERSHIP.md` | – |

## Geschrieben, aber NICHT getestet (nächster Schritt)
- `ledger.py`: automatische Vorschläge freeze → seal → handover (`ocgp_change`, `_seal_change`),
  Freeze-Claims (`freeze_claims`), `add_freeze_report`, `add_endorsement`, Durchsetzung der
  übertragenen Coin-Bedingungen in `validate`/`proposal`/`wanted`, Anwendung übertragener
  Commit-QCs nach dem Seal (`_after_ocgp`).
- `node/logic.py`: `_freeze_duty`, `endorse`, Nachrichten `freeze_report`/`endorsement`.
- **Nächste Aufgabe:** Test mit `omunta.sim.SimNet` und echten `NodeLogic`-Knoten:
  4 Gründer + 1 neues Mitglied (das Mitglied läuft als Knoten mit eigenem Guardian-Schlüssel),
  Zulassung per `endorse`, Zahlung, die während des Freeze offen ist, dann Übergabe bei Runde 20
  und Prüfung, dass die Zahlung nur mit dem übertragenen Wert final wird (H1).
  Ebenfalls prüfen: P2P-Frame-Grenze für große `freeze_report`-Nachrichten (`node/p2p.py`).

## Sicherheitsargument der Übergabe (Kurzfassung, noch nicht in docs/v23)
freeze (alte Konfiguration v zertifiziert) → jede ehrliche Wache friert Coin-Stimmen unter v
dauerhaft ein und meldet danach signiert ihre höchsten Prepare-QCs offener Coin-Instanzen und
alle Coin-Commit-QCs unter v → seal (v zertifiziert) enthält Meldungen eines Dual-Floor-Quorums
von v und pro Instanz das höchste nachgewiesene Zertifikat → handover (READY der neuen
Konfiguration) tauscht Sitze. Zwei Quoren von v schneiden sich bei F < min_conflict_keys in
einer ehrlichen Wache, also enthält der Seal jeden Wert, der unter v final sein konnte
(HotStuff-Lemma). Neue Wachen stimmen für übertragene Instanzen nur für diesen Wert.
Grenzen: höchstens 4096 offene Bedingungen; ohne Quorum alter Meldungen bleibt die Übergabe
sichtbar stehen; während Freeze/Seal ruhen Coin-Zahlungen.

## Offene Designentscheidungen (dokumentieren)
- Fehlende Nachfolger: Plan entfällt, Wache bleibt als `overdue` sichtbar markiert;
  `max_overdue_elections` wird noch nicht durchgesetzt (kein automatisches Ablaufen).
- `qualification_min_tasks` muss 0 sein: Nicht-Roster-Knoten haben keine zertifizierte Diensthistorie.
- Befund: Regionen mit 3 Sitzen geben einem einzelnen Sitz ein Veto (`test_region_of_three…`).
- Aktive Wachen können ihren Schlüssel nur über eine Übergabe wechseln.

## Noch komplett offen
TLA+-Übergangsmodell, historische Schlüssel/Weak-Subjectivity-Checkpoints, Tests H1/H2/E1/E2/N1/P1,
V1/V3/V5/V6, Wirtschaft/Servicezulassung, Vote-Weiterleitung (32/64 Guardians), API/GUI für
Bewerbung und Wahlstatus, alle Dokumente in docs/v23 außer PROGRESS/HANDOFF, README/CHANGELOG,
Release-Gate, deutscher Abschlussbericht, volle Regression nach den Änderungen.
