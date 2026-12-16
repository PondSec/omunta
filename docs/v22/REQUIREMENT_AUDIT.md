# Anforderungsaudit v0.22

Statusbegriffe: **Laufzeit** = im Daemon aktiv und mit echten Prozessen oder Integrationstests geprüft. **Laufzeit (Unit)** = aktiver Code, nur mit Unit-/Integrationstests geprüft. **Werkzeug** = eigenständiges Programm, nicht Teil des Daemons. **Experimentell** = Code vorhanden, nicht aktiviert. **Modell** = Forschungsmodell, nie als Laufzeitfunktion zu werten. **Gesperrt** = bewusst deaktiviert. **Offen** = nicht erfüllt.

Befehle: Tests `LD_LIBRARY_PATH=/opt/openssl35/lib python -m pytest -q <datei>` (OpenSSL ≥ 3.5 für ältere Module nötig). Rohdaten unter `research/v22/`. Ergebnisse dieser Tabelle stammen aus diesem Zweig; der Gesamtlauf steht in `TEST_REPORT.md`.

## 1. Originale Abnahmematrix (23 IDs, Wortlaut aus dem v0.20-Auftrag)

| ID | Erwartung (Original) | Prüfung / Testdatei | Ergebnis | Grenze | Status |
|---|---|---|---|---|---|
| A01 | Kopierte Antwort/Merkle-Öffnung auf andere Zuweisung: keine Gutschrift, keine Punkte | `tests/v20/test_audit_evidence_payout.py::test_clean_audit_accepts_copied_result_and_never_credits_it`, `research/v21/proofs.json` | bestanden: kopiertes Ergebnis wird angenommen, aber nie vergütet (`payable 0`) | Kopie ist bei sauberen Daten nicht erkennbar, deshalb keine Vergütung für Audits überhaupt | Laufzeit (Unit) |
| A02 | Neu signiert / nur Salt, Nonce, Auftragsnummer geändert: individuelle Bindung geprüft | `src/omunta/audit/assignments.py` (`commitment`, Bindung an Aufgabe und Schlüssel), `tests/v21/test_network.py::test_disjoint_fragments_ack_quorum_replay_restart` | bestanden für Custody-Fragmente: Quittung ist an Kopf, Schritt, Operator, Index und Fragment-Digest gebunden | Bei Audits ohne Vergütung irrelevant | Laufzeit (Unit) |
| A03 | Offenlegung vorzeitig/verspätet/ohne Commitment/andere Wurzel: kein Anspruch, keine Strafe | `assignments.commitment/root_from_opening`, `registry._round` (nur Quittungen desselben Slots) | bestanden: Lieferung außerhalb des Slots wird abgewiesen, keine Strafe | – | Laufzeit (Unit) |
| A04 | Überlappende Kontrollbereiche: gemeinsame Teilresultate zulässig, kein doppelter Anspruch | `assignments.assignments(overlap_percent)`, `registry._round` („unique sorted full delivery recipients") | bestanden | – | Laufzeit (Unit) |
| A05 | Pauschal „alles gültig": Annahmeraten und Kosten gemessen, im konservativen Profil keine Vergütung/Aufstieg | `research/v21/proofs.json` (`clean_match true`, `payable 0`, CPU-Kosten), `tests/v20/...::test_clean_audit...` | bestanden: Raten trifft alle sauberen Ergebnisse, daher keine Vergütung | – | Laufzeit (Unit) |
| A06 | 1.500 Schlüssel eines Betreibers: Mehrarbeit, Verdrängung, Ertrag, Erkennungsgrenzen | `tests/v20/test_weighted_rewards.py::test_floor_and_aliases_do_not_create_new_economic_rights`, `research/v22/models.json` (aliases) | Modell: 1.500 Rechte → 98,2 % der Zuweisungen; nicht zugelassene Aliase erhalten nichts | Physische Unabhängigkeit nicht erkennbar | Laufzeit (Roster) + Modell |
| G01 | 1 oder 1.500 Identitäten melden denselben unbewiesenen Vorwurf: null Wirkung | `tests/v19/test_byzantine_sim.py::test_million_accusations_without_proof_do_nothing`, `tools/v21/gossip_lab.py`, N08 (`tools/v22/join_lab.py`) | bestanden: 1.500 × HTTP 422, keine Weiterleitung, keine Markierung | – | Laufzeit |
| G02 | Falsche Signatur, fremdes Netz, falscher historischer Schlüssel, legitimer View-Wechsel: keine Weiterleitung/Strafe | `tests/v19/test_discipline.py::test_view_change_votes_are_not_fraud`, `test_evidence_from_unknown_key_rejected`, `tests/v19/test_tamper_fuzz.py::test_evidence_*` | bestanden | – | Laufzeit (Unit) |
| G03 | Historischer Kontext fehlt, später geliefert: erst lokal offen, dann Prüfung und Weiterleitung | `node/logic.py` `deferred_evidence`, `tests/v21/test_network.py::test_delayed_evidence_after_retirement_and_censorship` | bestanden | – | Laufzeit (Unit) |
| G04 | Ein Prüfer, zwei gültige widersprüchliche COMMITs: sofortige Prüfung und Verbreitung | `tests/v19/test_byzantine_sim.py::test_equivocation_detected_gossiped_and_convicted`, `tools/v21/gossip_lab.py`, N08 | bestanden (Unit, v0.21-Labor); N08 implementiert, nicht gelaufen | – | Laufzeit |
| G05 | Wiederholt, vertauscht, Neustart: eine Identität, max. eine Sanktion | `ledger.add_evidence` (Dedup über Beweis-ID), N08 (wiederholter Beweis mit neuer Signatur nach Zertifizierung) | bestanden (Unit, Dedup); N08-Prozesslauf nicht gelaufen | – | Laufzeit (Unit) |
| G06 | Ungeprüfte Vorabmeldung, später Reconnect: echter Beweis wird nachgereicht | N08: Beweis bei gestoppten Guardians eingereicht, nach Rückkehr per `get_evidence`-Sync nachgeliefert | Logik vorhanden; N08-Prozesslauf nicht gelaufen | – | Offen (Prozesstest) |
| G07 | Gültiger Beweis ohne Quorum: kein ungeprüfter Wechsel, keine Quorumsenkung, persistente Evidenz | N08: 2 von 4 Guardians gestoppt, Schritt bleibt stehen, Beweis bleibt `pending_local`, übersteht Neustart | implementiert, nicht gelaufen; bisher `tests/v21/test_network.py::test_delayed_evidence_after_retirement_and_censorship` | – | Offen (Prozesstest) |
| G08 | Fehlende Daten, Partition, defekter Index, abweichende Bilanz: Diagnose ohne Schuldzuweisung | `/v1/rewards/diagnosis` (`tests/v22/test_reward_diagnosis.py`), `/v1/network`, Verfügbarkeitsklassen (Modell) | teilweise: Diagnose für Vergütung und Netz, keine öffentliche Markierung | Verfügbarkeitsklassen nur Modell | Laufzeit + Modell |
| G09 | Beweis von unregistrierter Full Node ohne Wallet: gleicher Prüfpfad, kein Bonus | `/v1/submit` ohne Identität; `tools/v21/gossip_lab.py` | bestanden: Einreichung ist identitätslos | – | Laufzeit |
| G10 | Zwei gültige widersprüchliche Finalitätszertifikate: persistenter Safety Halt, auch nach Neustart | `tests/v22/test_safety_halt.py` (Registry und Coin, Neustart, ungültiger Rivale hält nicht an) | bestanden | Test auf Ledger-Ebene, nicht im Prozesslabor | Laufzeit (Unit) |
| M01 | Qualifikation bei belegten Sitzen, später frei: keine zweite Wartefrist, zertifizierte Aktivierung | `tests/v21/test_election.py::test_qualification_without_seat_and_expiration` | nur Modell/isoliert: Aktivierung neuer Guardians in v20+-Profilen gesperrt | siehe MEMBERSHIP.md | Gesperrt / Modell |
| M02 | Konfigurationswechsel während Multi-Input-Zahlung: keine widersprüchlichen Ausgaben, Geldmenge erhalten | `tests/v19/test_payments_sim.py::test_multi_input_atomic_and_refund_on_conflict`, `tests/v22/test_snapshot.py::test_open_payment_later_conflict_refunds_after_restore`, `tests/v22/test_dynamic_accounts.py` (retire) | teilweise: für retire/evict und Snapshot-Grenze bestanden | kein Live-Ausbau | Laufzeit (Unit) |
| W01 | Zwei Nodes zahlen gleichzeitig an dieselbe Wallet aus, Neustart: beide Claims genau einmal | `tests/v20/test_audit_evidence_payout.py::test_scheduled_claim_requires_signed_policy_and_reconciles_after_reboot`, Nonce-Regel `tests/v19/test_registry.py::test_claim_converts_credit_atomically_and_nonce_blocks_replay` | bestanden (Unit) | Kein neuer Prozesslauf in v0.22 | Laufzeit (Unit) |
| W02 | Geänderte Zieldatei, falsche Chain, abgelaufene Autorisierung, gesperrtes Guthaben: keine Auszahlung | `test_scheduled_claim_requires_signed_policy...`, `tests/v19/test_registry.py::test_claim_cannot_exceed_available_or_use_guardian_key`, `tests/v21/test_network.py::test_offline_claim_exact_binding_restart_and_finality` | bestanden (Unit) | – | Laufzeit (Unit) |
| S01 | Fehlende frühe Coin-Entscheidung trotz gleichem Registry-Head: Reparatur oder explizit unvollständig | `tests/v20/test_stabilization.py::test_first_lexicographic_coin_is_found_after_47_decisions_and_restart`, `coin_sync.global_completeness = unknown` | bestanden | – | Laufzeit (Unit) |
| S02 | 32 große Registry-Einträge von 16 Guardians: jede Nachricht ≤ MAX_WIRE, lückenlos | `tests/v20/test_stabilization.py::test_registry_pages_use_exact_wire_budget_including_envelope`, neu: `tests/v22/test_fragments.py` (Einzelobjekte > Seitenbudget in Fragmenten, Wiederaufnahme, Peerwechsel, ungültige Fragmente) | bestanden | Objekte > MAX_WIRE bleiben protokollwidrig (`protocol-invalid`) | Laufzeit (Unit) |
| S03 | Gleichzeitiger Neustart aller Guardians: alle verdienten Ansprüche genau einmal | `tests/v19/test_restart_sim.py::test_full_restart_keeps_balances_and_continues`, `tests/test_continuity.py::test_all_seven_restart_and_continue_mint_and_pay` | bestanden | – | Laufzeit (Unit) |

## 2. Neue Netzwerkfälle N01–N08

| ID | Ergebnis | Beleg | Simuliert |
|---|---|---|---|
| N01–N05 | 5/5 bestanden (vor Umbenennung) | `research/v22/join-n01-n05-pre-rename.json` | NAT = kein Listen-Socket; Hosts = getrennte 127.x/16 |
| N07, N08 | implementiert, nicht gelaufen | `tools/v22/join_lab.py` | – |
| N06 | bestanden | `tests/v22/test_bootstrap.py::test_n06_*` | Unit |

## 3. Zusatzanforderungen (Abschnitte 1–9)

| Nr | Anforderung | Umsetzung | Test | Ergebnis | Grenze | Status |
|---|---|---|---|---|---|---|
| 1 | Offene Full-Node-Teilnahme ohne Genesis-Roster, ökonomische Sybil-Resistenz | `research/participation.py` | `test_open_participation_join_earn_claim_exit_conserves` | Modell erhält Geldmenge; Aliase eines Kapitalstarken nicht verhinderbar | Kapazität verdrängt Ehrliche | Modell |
| 2 | Unverzerrte, öffentlich prüfbare Zuweisung | `research/beacon.py` | `test_assignment_is_deterministic_and_verifiable`, `test_single_withholder_bias_is_bounded`, `test_fairness_*` | Bias je Zurückhaltendem gemessen; gemischter Modus begrenzt Starvation auf 15 Slots | kein VDF/Schwellen-Beacon | Modell |
| 3 | Unabhängige Verfügbarkeitsprüfung, Schweigen ≠ Erfolg | `research/availability.py`, `/v1/rewards/diagnosis` | `test_availability_classes`, `test_silence_is_never_success...`, `test_reward_diagnosis.py` | Klassen getrennt; Diagnose live | unabhängige Beobachter nicht implementiert | Modell + Laufzeit (Diagnose) |
| 4 | Betreiberunabhängigkeit, 1.500 Rechte | `research/aliases.py` | `test_alias_concentration_matches_admission_rights` | 98,2 % Konzentration | nicht kryptografisch lösbar | Modell |
| 5 | Zensurresistenz, keine Konfiszierung wegen Schweigens, Grenzen eines korrupten Quorums | `research/censorship.py`; Laufzeit unverändert (Konfiszierung nur nach Beweis) | `test_censorship_bounds_and_blocking_set` | Quittungen bis 29,7 % auslassbar ohne Inklusionsregel | Regel nur Modell | Modell |
| 6 | Wirtschaft nach der Emission in allen Halving-Epochen | `research/economics.py` | `test_economics_cap_epochs_and_zero_issuance_after_epoch_30` | Cap exakt, ab Epoche 31 keine Emission | Gebührennachfrage unbekannt | Modell |
| 7 | Buchhaltung über wechselnde Konfigurationen, Rotation, Lineage, Snapshots, offene Zahlungen | `audit/dynamic.py`, `snapshot.py` | `test_dynamic_accounts.py`, `test_snapshot.py` | bestanden | Live-Ausbau gesperrt, daher nicht live prüfbar | Werkzeug / Experimentell |
| 8 | Hardware-Benchmarkpaket | `tools/v22/hwbench/` | Lauf in dieser Umgebung → als VM/Container klassifiziert | keine echte Pi-/Dell-Messung | Werkzeug |
| 9 | Vollständiges Anforderungsaudit | diese Datei | – | – | – | – |

## 4. Abschnitte des v0.22-Auftrags

| Abschnitt | Ergebnis | Status |
|---|---|---|
| 1 Speicher | kompakte Zeilen, WAL-Grenze, Signer-Pruning, Fragmente, DiskGuard (echtes ENOSPC auf 1-MiB-tmpfs), Migration, Snapshots; Messungen in `STORAGE.md` | Laufzeit (Speicher, Guard, Fragmente), Werkzeug (Migration), Experimentell (Snapshots) |
| 2 Bootstrap | `BOOTSTRAP.md` | Laufzeit |
| 3 Skalierung | `SCALING.md`: bis 25 stabil, 32 durch CPU-Sättigung und Duplikatflut gebremst | teilweise |
| 4 Übergabe | `MEMBERSHIP.md` | Gesperrt / Modell / Werkzeug |
| 5 Wirtschaft/Bedienung | `RESEARCH_MODELS.md`, `UNCONFIRMED_ASSIGNMENTS.md`, Diagnose-API DE/EN | Modell + Laufzeit |
| 6 Proxmox/Dauerbetrieb | kein Zielhost verfügbar; kein Sieben-Tage-Test (Container ist kurzlebig) | Offen |

## 5. Offene v0.21-Befunde

| ID | v0.21 | v0.22 |
|---|---|---|
| C03 | keine Rekonstruktion übergroßer Einzelobjekte | Fragmentübertragung für Objekte > Seitenbudget bis MAX_WIRE (`test_fragments.py`) |
| D03 | begrenzte Historie | Signer-Pruning ohne Verlust von Commit-once |
| G03 | keine wechselnden Sitze | Buchhaltung über retire/evict/rotate/Snapshot |
| H03 | keine manipulationssichere Zufallsquelle | Beacon-Modell mit gemessenem Bias, nicht aktiviert |
| O02 | 6060/6168, keine unabhängige Verfügbarkeit | 108 Fälle aufgeschlüsselt, Diagnose je Runde |
| P03 | kein Live-Wechsel | unverändert gesperrt |
| Q03 | Detailtexte teilweise englisch | Diagnose- und Netzwerktexte DE/EN |
| R02 | 32/64 verfehlt | Ursache gemessen (CPU 97 %, 95 % Duplikate), 64 offen |
| R03 | keine Betriebswoche | weiterhin offen |
