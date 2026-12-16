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
| Zustände Full Node/Bewerber/Mitglied/Guardian/Ausgeschieden/Pausiert/Entzogen | CODE EXPERIMENT | OCGP_PROTOCOL.md, test_ocgp_admission.py, test_ocgp_rotation_registry.py |
| Begründete Entscheidungen und Ablehnungsgründe | CODE EXPERIMENT | Reason-Codes, Status-API und Betreiberansicht. Einreichung und Empfehlung per CLI |
| Aufnahmebegrenzung pro Epoche | ERLEDIGT | admissions_per_election |

## 4. Mathematik
| Punkt | Status | Evidenz |
|---|---|---|
| Quorum-Überschneidung aus echter Geometrie | ERLEDIGT | ocgp/security.py bounds(); Befund: Regionen mit 3 Sitzen → 1-Sitz-Veto |
| Referenzmodell n=3f+1 | ERLEDIGT | test_reference_model n=4..64 |
| Capture-Bound + Gegenbeispiel | ERLEDIGT | capture_series, Gegenbeispiel B=1 → Schwelle nach 6 Wahlen (16 Sitze) |
| Sicherheitsbegriffe getrennt | DOKUMENTIERT | MATHEMATICAL_SECURITY.md |

## 5. Rotation
| Punkt | Status | Evidenz |
|---|---|---|
| Round-Robin-Formel implementiert | ERLEDIGT | src/omunta/ocgp/rotation.py, tests/v23/test_ocgp_rotation.py |
| Unabhängige Reproduktion 10.062 Konfigurationen / 460.635 Perioden | ERLEDIGT | sweep(80) = 10.062 / 460.635, exakt reproduziert (test_sweep_reproduces…) |
| Regionale Kohorten | CODE EXPERIMENT | plan in ocgp/state.py. Gleiche Quoten nur für feste gleichartige Regionen formalisiert. |
| Cluster-Gegenbeispiel M=20,n=4,k=1 | ERLEDIGT | cluster_exposure: 20 % global, Komitee 4/4 bösartig |
| Sichtbarer Halt bei fehlenden Nachfolgern | ERLEDIGT (Registry) | halt + overdue; max_overdue noch nicht durchgesetzt |

## 6. Generationswechsel
| Punkt | Status | Evidenz |
|---|---|---|
| Übergangsmodell | MODELL UND CODE EXPERIMENT | Quorumschnitte endlich geprüft, SimNet und erster nativer Sitzwechsel bestanden. Volle TLA+-Verifikation ausstehend. |
| Historische Schlüssel / Weak-Subjectivity-Checkpoints | CODE EXPERIMENT | Offline-Prüfer mit externem Digest und Altersgrenze, kein automatisierter Vertrauensanker |

## 7. Full-Node-Dienste und Wirtschaft
| Punkt | Status | Evidenz |
|---|---|---|
| Servicezulassung getrennt | MODELL | ECONOMICS.md, zertifizierter kapazitätsbegrenzter Dienstpool noch nicht aktiviert |
| Atomgenaue Geldmengenprüfung | CODE EXPERIMENT | unabhängige Rechnung in der Handover-Simulation und Evidenztest |
| Machtneutralität Vergütung/Reserve | GEPRÜFT IM LABOR | V1 mit signiertem Claim, fester Geometrie und 1 Mio. synthetischen IDs |

## 8–10. Abnahme, Dokumente und Gesamtabschluss

Die ursprünglichen Test-IDs, Abhängigkeiten, Revisionen, Evidenz und
offenen Punkte stehen in ACCEPTANCE_MATRIX.md und TEST_REPORT.md.
Die v0.23-Dokumente sind angelegt. Mehrpersonen-Testnet, öffentliches
Testnet und Mainnet bleiben nach KNOWN_LIMITATIONS.md gesperrt.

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
- f848553. Nativer Sitzwechsel auf 5 Prozessen, gemeinsamer Schritt 26,
  Neustart und Bilanz. Bootstrap N01–N05/N08 bestanden, N07-Aufbau
  wegen bereits fehlender dritter aktiver Stimme korrigiert.
- 4ca6ca7. Optionale Weiterleitung mit authentisiertem Leader,
  getrenntem Beobachter und Flood-Ausweichpfad. Konservative
  Baseline 64 bleibt ohne gemeinsamen Schritt 2.
- a779108 und f6d9ca7. Browserfehler „inactive custody“ auf alte
  Profilprüfung im Worker zurückgeführt. Beide Custody-Profile gezielt
  getestet. Versuchsrunner um separaten Anbieter, Claim und Zahlung ergänzt.
- f6d9ca7. Korrigierter Sechs-Prozess-Lauf mit Chromium und
  Dienstanbieter erfolgreich. Gemeinsamer Schritt 27, Sitzwechsel,
  Neustart, Claim, Zahlung und Bilanz. Rohdaten
  research/v23/handover-service-browser-f6d9ca7.json.
- 799e72d. Zweite Regression aus sauberem Export, 993 bestanden.
  Nur der echte tmpfs-Mount wurde ohne Root übersprungen.
- 4ca6ca7. 213 gezielte Tests bestanden, ein tmpfs-Skip. 32/64-Kurzläufe
  schließen die Freigabe nicht. Rohdaten und SCALING.md.
- 59211e9. N07 isoliert bestanden. 28/28 synchronisierten, waren
  nach Ausfall des einzigen Startkontakts bei Schritt 18.
- aac0674. 176 gezielte Tests aus sauberem Export bestanden.
  Vollständiger Quellstand und Ergebnisdateien lokal auf dev gesichert.
