# Protokolländerungen v0.23 → v0.24

Grundsatz: keine Änderung an signierten Konsensformaten, Signaturdomänen,
Quorumschwellen, Emission, 54/46-Aufteilung oder PQ-Primitiven
(ML-DSA-65, ML-KEM-768). Alle neuen Regeln sind genesisfixiert und nur
in neuen Profilen aktiv; bestehende Genesis-Dateien verhalten sich
unverändert.

## Knotenlokal (kein Formatwechsel, mit v0.23-Knoten interoperabel)

| Änderung | Datei | Wirkung | Sicherheit |
|---|---|---|---|
| Commit-Votes an Kollektoren (View-Leader, nächster Registry-Leader, 2 deterministische Backups) statt an alle | `consensus/engine.py` | O(n) statt O(n²) Commit-Votes | Zertifikat unverändert; ein Backup sendet nach `backup_delay`, wenn kein gültiges Fremdzertifikat kam; sonst View-Change wie bisher |
| nur ein Commit-QC je Slot verbreitet, kein Rebroadcast beim Decide | `engine.py` | statt n² großer QCs eins je Schritt | `test_leader_withholding_commit_certificate_is_covered_by_backup_collector`, `test_all_commit_certificates_lost_recovers_by_view_change_without_conflict` |
| Prepare/Precommit-QC ohne Body, Bezug über den Wert | `engine.py` | kleinere Nachrichten | Body wird aus dem bereits verifizierten Vorschlag aufgelöst; fehlt er, wird nichts entschieden |
| NEW-VIEW: leichte Kopie an alle, volle nur an den Leader | `engine.py` | weniger Bytes bei View-Wechseln | Leader bekommt alles Nötige |
| semantische Relay-Deduplizierung (2 Kopien je Slot) | `node/p2p.py` | begrenzt Weiterleitung | 2 statt 1, damit Equivocation-Beweise ankommen (`test_semantic_relay_dedup_keeps_two_copies_for_equivocation`) |
| strukturiertes Gossip (Fanout 4) statt Flooding mit TTL | `p2p.py` | (N−1)·4 statt (N−1)² Frames | Prüfung vor Weiterleitung unverändert |
| Drosselung statt Bann bei Bandbreitenüberschreitung | `node/transport.py` | keine selbstverursachte Partition | Missbrauchsschutz bleibt (Token-Bucket, max. 5 s Wartezeit) |
| Verifikationscache nach Digest (65.536) | `core/pq.py` | jede Signatur einmal geprüft | Schlüssel, Nachricht und Signatur gebunden (`test_verify_cache_binds_key_message_and_signature`) |
| Beobachtungsjournal mit `synchronous=NORMAL` | `ledger.py` | weniger fsync | nur Beobachtungen; Entscheidungen bleiben `FULL` |
| eigene Proposal/Vote/NEW-VIEW/QC-Nachrichten bis zu 3× pro View erneut senden (bei 1/4, 2/4, 3/4 des Timeouts), nur solange die Instanz offen ist | `engine.py` (`RESEND_ROUNDS`) | Fortschritt bei 10 % Verlust (Simulation 40/40 statt 13–22 Schritte) | identische signierte Bytes; Duplikate werden verworfen; ohne Verlust entscheidet die Instanz vor der ersten Wiederholung |
| Gossip-Fanout +2 je fehlender Guardian-Direktverbindung (dünnes Netz → praktisch Flooding, ein ausgefallener Guardian → nur +2 Frames) | `p2p.py` | Fortschritt trotz fehlender Direktverbindungen | mehr Bandbreite nur in diesem Fall (`partial_relays`) |
| Registry-Endpunkte zählen nicht gegen die /16-Gruppengrenze des Adressbuchs | `node/bootstrap.py` | volles Guardian-Netz ab 32 Guardians auf einem Host/Netz | Grenze gilt weiter für Gossip-Adressen |
| Freeze-Berichte/READY gespeichert und abrufbar (`get_ocgp`) | `ledger.py`, `node/logic.py` | Übergabe nach Partition/Neustart | Berichte werden beim Laden erneut verifiziert |

Konfiguration: `[p2p] routing = "v24"` (Standard) oder `"v23"`;
`relay_fanout`, `collector_redundancy`.

## Konsensregeln (nur Profile `v24-open`, `v24-objective`)

| Regel | Feld/Datei |
|---|---|
| offener Service-Pool, Registrierung/Austritt als Registry-Änderung | `ocgp/service.py`, `service_register`, `service_exit` |
| Pool- und Warteschlangengrenzen, Aufnahmetakt, Inaktivität, Registrierungsfenster | `service_pool_max` 1024, `service_queue_max` 256, `service_admit_interval` 1, `service_inactivity` 8, `service_registration_window` 64 |
| Qualifikation aus Service-Datensatz, Verknüpfung per Besitznachweis | `ocgp/state.py` `service_record_ok` |
| Wiederwahlsperre einer Wahl nach Amtsende | `cooldown_until` |
| Räumung nach `max_overdue_elections` nur mit Liveness-Marge | Plan-Feld `vacate` |
| Vergütung im Übergangsmandat | `transitional_reward_percent` (Standard 100); unabhängiger Auditor rechnet jeden Wert nach |
| Aufteilung Guardian/Full Node `split-cursor`: fester Guardian-Anteil, Rest nur für gelieferte Aufgaben, leerer Pool → unausgegeben | `core/rewards.py`, `guardian_floor_percent` 60, Genesis-Option `--guardian-share` |
| Full-Node-Aufgaben je Runde ≤ `delivery_task_bound(Sitze)` | `cli.py` beim Erzeugen der Genesis |
| objektive Aufnahme ohne Empfehlung (nur `v24-objective`, experimentell) | `_objective_admission`, `objective_next` |

## Genesis

- Netzwerkname darf `main` nicht enthalten (alle Profile sind Test- oder
  Forschungsprofile).
- Version 0.24.0. Protokollkennung `OMUNTA/v0.19` unverändert, da sich
  signierte Formate nicht ändern.
