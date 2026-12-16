# Omunta v0.23 (OCGP) – Fortschritt

Laufend gepflegter Stand des Auftrags „Omunta v0.23: Cooperative Guardian
Protocol (OCGP)“. Jeder Eintrag wird beim Erledigen sofort aktualisiert und
einzeln auf `dev` gepusht.

Status: `ERLEDIGT` · `IN ARBEIT` · `OFFEN` · `NICHT GELAUFEN` · `BLOCKIERT`

Ausgangspunkt: `main` = 5ba86c4 (Merge dev: Omunta v0.22). Branch `dev` neu
von `main` angelegt am 2026-12-16.

## 0. Arbeitsumgebung
| Punkt | Status | Evidenz |
|---|---|---|
| Branch `dev` von `main` angelegt und gepusht | ERLEDIGT | origin/dev = 5ba86c4 |
| Fortschrittsdatei angelegt | ERLEDIGT | diese Datei |

## 2. Ausgangslage prüfen
| Punkt | Status | Evidenz |
|---|---|---|
| Export-Commit 5ba86c4 verifizieren | ERLEDIGT | origin/main = 5ba86c4d1c92…, git archive nach /tmp/v23/export |
| Sauberer Export + volle Regression (856?) | ERLEDIGT | 856 passed in 302 s (git archive 5ba86c4, pip -e .[test,research] -c constraints-dev.txt, OpenSSL 3.5.4), research/v23/baseline-regression-5ba86c4.log; erster Versuch ohne hypothesis: Sammelfehler |
| 30-Schritte-E2E im sauberen Export | ERLEDIGT | 30/30 in 65 s, research/v23/baseline-e2e-5ba86c4.log |
| v21/v22-Dokumente gelesen | OFFEN | |
| MEMBERSHIP.md: evict-Beschreibung korrigieren | ERLEDIGT | 1542182; docs/v22/MEMBERSHIP.md |
| Code-Review registry/quorum/engine/signer/audit/research | IN ARBEIT | registry, quorum, engine, signer, certs, ledger gelesen; audit/research nicht |

## 3. OCGP Rollen und Zulassung
| Punkt | Status | Evidenz |
|---|---|---|
| Profil `v23-cooperative` (Genesis-gepinnt) | ERLEDIGT | params.cooperative(), Genesis-gepinnte OCGP-Felder, 890bb97 |
| Berechtigung (Credential) getrennt von Betriebsschlüsseln | IN ARBEIT | Credential = op-id des ersten Guardian-Schlüssels, Lineage bleibt (ocgp/state.py) |
| AdmissionApplication / Endorsement / AdmissionCertificate | ERLEDIGT | ocgp/messages.py, ocgp/state.py |
| QualificationSnapshot / ElectionPlan | ERLEDIGT | Snapshot bei S_e, Plan bei E_e |
| Dedup pro Antrag/Berechtigung/Prüfersitz | ERLEDIGT | test_ocgp_admission.py |
| Zustände Full Node/Bewerber/Mitglied/Guardian/Ausgeschieden/Pausiert/Entzogen | OFFEN | |
| Begründete Entscheidungen und Ablehnungsgründe | ERLEDIGT (Registry) | Reason-Codes, decisions-Liste; UI offen |
| Aufnahmebegrenzung pro Epoche | ERLEDIGT | admissions_per_election |

## 4. Mathematik
| Punkt | Status | Evidenz |
|---|---|---|
| Quorum-Überschneidung aus echter Geometrie | ERLEDIGT | ocgp/security.py bounds(); Befund: Regionen mit 3 Sitzen → 1-Sitz-Veto |
| Referenzmodell n=3f+1 | ERLEDIGT | test_reference_model n=4..64 |
| Capture-Bound + Gegenbeispiel | ERLEDIGT | capture_series, Gegenbeispiel B=1 → Schwelle nach 6 Wahlen (16 Sitze) |
| Sicherheitsbegriffe getrennt | OFFEN | |

## 5. Rotation
| Punkt | Status | Evidenz |
|---|---|---|
| Round-Robin-Formel implementiert | ERLEDIGT | src/omunta/ocgp/rotation.py, tests/v23/test_ocgp_rotation.py |
| Unabhängige Reproduktion 10.062 Konfigurationen / 460.635 Perioden | ERLEDIGT | sweep(80) = 10.062 / 460.635, exakt reproduziert (test_sweep_reproduces…) |
| Regionale Kohorten | OFFEN | |
| Cluster-Gegenbeispiel M=20,n=4,k=1 | ERLEDIGT | cluster_exposure: 20 % global, Komitee 4/4 bösartig |
| Sichtbarer Halt bei fehlenden Nachfolgern | ERLEDIGT (Registry) | halt + overdue; max_overdue noch nicht durchgesetzt |

## 6. Generationswechsel
| Punkt | Status | Evidenz |
|---|---|---|
| TLA+-Übergangsmodell | OFFEN | Protokoll freeze/seal/handover implementiert, Ledger/Logic ungetestet (siehe HANDOFF.md) |
| Historische Schlüssel / Weak-Subjectivity-Checkpoints | OFFEN | |

## 7. Full-Node-Dienste und Wirtschaft
| Punkt | Status | Evidenz |
|---|---|---|
| Servicezulassung getrennt | OFFEN | |
| Atomgenaue Geldmengenprüfung | OFFEN | |
| Machtneutralität Vergütung/Reserve | OFFEN | |

## 8. Tests
| ID | Status | Evidenz |
|---|---|---|
| A1 | IN ARBEIT | CODE EXPERIMENT – Registry-Ebene: fremde Schlüssel ohne Rechte, Antragswarteschlange begrenzt (test_ocgp_admission); Netzlast offen |
| A2 | IN ARBEIT | CODE EXPERIMENT – Minderheit zertifiziert nicht, Einzelverweigerung blockiert nicht (4 Sitze); Geometrie-Grenzen in test_ocgp_security |
| A3 | IN ARBEIT | CODE EXPERIMENT – Doppelstimmen, Replay, fremde Kette, alter Kopf, Ablauf, Schlüsselwiederverwendung abgewiesen |
| A4 | IN ARBEIT | CODE EXPERIMENT – ohne Quorum kein Zugang, Ablauf sichtbar |
| R1 | OFFEN | |
| R2 | OFFEN | |
| H1 | OFFEN | |
| H2 | OFFEN | |
| E1 | OFFEN | |
| E2 | OFFEN | |
| N1 | OFFEN | |
| P1 | OFFEN | |
| V1 | OFFEN | |
| V2 | OFFEN | |
| V3 | OFFEN | |
| V4 | OFFEN | |
| V5 | OFFEN | |
| V6 | OFFEN | |
| V7 (optional) | OFFEN | |
| V8 (optional) | OFFEN | |

## 9. Dokumente
| Dokument | Status |
|---|---|
| OCGP_PROTOCOL.md | OFFEN |
| MATHEMATICAL_SECURITY.md | OFFEN |
| ADMISSION_AND_ROTATION.md | OFFEN |
| ELECTION_INTEGRITY.md | OFFEN |
| THREAT_MODEL.md | OFFEN |
| TEST_REPORT.md | OFFEN |
| ACCEPTANCE_MATRIX.md | OFFEN |
| KNOWN_LIMITATIONS.md | OFFEN |
| ROADMAP.md | OFFEN |
| README/CHANGELOG | OFFEN |

## 10. Gesamtabschluss (A–F)
| Paket | Status |
|---|---|
| A Konsens/Mitgliedschaft/Recovery/Governance | OFFEN |
| B Wirtschaft/Dienste | OFFEN |
| C Zensur/Datenverfügbarkeit/P2P | OFFEN |
| D Speicher/Performance/Betrieb | OFFEN |
| E Privatsphäre/PQ | OFFEN |
| F Release/Testnachweis | OFFEN |

## Protokoll
- 2026-12-16 14:40 MEZ: `dev` angelegt, Fortschrittsdatei begonnen.
- 2026-12-16 14:58 MEZ: Arbeit auf Wunsch beendet. Übergabe in `docs/v23/HANDOFF.md`.

## Fortsetzung auf dem tatsächlichen Omunta-Branch

- Basis ccf95fe von PondSec/omunta auf dev. origin/main bei
  5ba86c4 blieb der gemeinsame Vorfahr. Historischer C3T-Checkout erhalten.
- c3a3f67 testet echten Knoten- und Signercode in SimNet. Neustartfehler
  beim erneuten Einfügen einer bereits gespeicherten Coin-Entscheidung
  korrigiert, persistenter Zeuge des Precommit-QC ergänzt.
- a61adc7 bringt CLI-Antrag, lokalen Empfehlungsweg, Status-API,
  geldseitigen Replay und streng gepinnte Offline-Checkpoint-Prüfung.
  Sauberer Export 992 bestanden, 1 übersprungen. Konservatives E2E 30/30.
- f848553 enthält die korrigierte endliche Negativkontrolle. Zwei Viererregionen
  haben Schnittschwelle vier.
- 799e72d verknüpft READY mit bekannten offenen Coin-Abhängigkeiten,
  führt ausstehende Seal-Entscheidungen nach und zeigt Wahlstatus in DE/EN.
  Labor- und Release-Nachweise in TEST_REPORT.md. Nicht freigegebene
  Pfade in KNOWN_LIMITATIONS.md und ACCEPTANCE_MATRIX.md.
