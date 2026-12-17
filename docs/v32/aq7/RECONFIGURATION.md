# Adaptive Rekonfiguration

## Leiter

28 → 56 → 84 → 140 → 196 → 308 → 420 → 560 → 840 Sitze (n = 4, 8, 12, 20, 28, 44, 60, 80,
120). Erlaubt sind nur benachbarte Stufen, in beide Richtungen.

## Deterministischer Regler (`src/omunta/v32/controller.py`)

Jeder Full Node berechnet die Entscheidung selbst aus zertifizierten Messdatensätzen
(je Periode: qualifizierte Kandidaten je Region und ein Digest der Kandidatenliste).
Ein Vorschlag mit abweichender Entscheidung ist ungültig.

| Parameter | Standard | Wirkung |
|---|---|---|
| `pool_factor` | 2 | Wachstum nur, wenn jede Region ≥ 2 · n_neu qualifizierte Kandidaten hat |
| `k_up` | 3 | so viele aufeinanderfolgende Perioden muss Wachstum tragbar sein |
| `k_down` | 6 (≥ k_up) | so viele Perioden muss die aktuelle Stufe unfüllbar sein, bevor geschrumpft wird |
| `min_periods` | 6 | Mindestabstand zwischen zwei Änderungen (Hysterese) |
| `floor_n` | 4 | Sicherheitsuntergrenze, die nie unterschritten wird |

Ein Timeout, ein kurzer Einbruch oder fehlende Stimmen lösen nie ein Schrumpfen aus. Unter
der Untergrenze wartet das Profil mit der Begründung `wait` und dem Grund im Klartext.
Eine Notfallinstanz gibt es nicht.

## Übergang (`src/omunta/v32/epochs.py`)

1. **Vorschlag**: neue Konfiguration aus Regler-Entscheidung, Beacon und Sitzplanung.
   Beim Wachstum bleiben alle Amtsinhaber. Beim Schrumpfen gehen die mit der längsten
   Amtszeit. Der Vorschlag enthält Zustandswurzel, Reservewurzel und alte
   Konfigurations-ID.
2. **COMMIT** durch ein Quorum der *alten* Konfiguration. Danach finalisiert die alte
   Epoche keine Blöcke mehr (eingefrorene Epoche).
3. **READY** durch ein Quorum der *neuen* Konfiguration über denselben Vorschlag.
4. Das **Übergangszertifikat** (Vorschlag, COMMIT, READY) wird an die Linie angehängt.
   `verify_lineage` prüft jede Kette ab der Genesis unabhängig.

## Sicherheitseigenschaften (getestet in `tests/v32/test_reconfig.py`)

| Eigenschaft | Test |
|---|---|
| Wachstum 28 → 56 → 84 mit unabhängiger Linienprüfung | `test_growth_28_56_84_with_independent_lineage_check` |
| Hysterese, keine spontane Änderung | `test_hysteresis_and_no_spontaneous_change` |
| Schrumpfen nur nach bestätigten Perioden, nie unter die Untergrenze | `test_shrink_only_after_confirmed_periods_and_never_below_floor` |
| Fehlendes READY: Warten mit Grund, Blöcke eingefroren | `test_missing_ready_waits_with_reason_and_blocks_are_frozen` |
| Konkurrierender Nachfolger wird von ehrlichen Journalen abgelehnt | `test_competing_successor_refused_by_honest_journals` |
| Doppelsignatur über der Schranke: SafetyHalt mit Beleg | `test_equivocation_beyond_bound_halts_with_evidence` |
| Kein Zurückrollen auf ältere Konfiguration | `test_no_rollback_to_an_older_configuration` |
| Manipulierte Entscheidung oder Zustandswurzel abgelehnt | `test_tampered_decision_or_state_root_refused` |
| Offene Mehr-Input-Transaktion über den Übergang | `test_open_multi_input_transaction_across_reconfiguration` |
| Absturz und Neustart, verifizierter Log-Replay | `test_crash_and_restart_replays_verified_log` |
| Snapshot-Wiederherstellung während des Übergangs | `test_snapshot_restore_during_reconfiguration` |
| Reserve übersteht Schrumpfen, genau einmal freigegeben | `test_reserve_survives_shrink_and_is_released_exactly_once` |

Das Journal (SQLite, `synchronous=FULL`) speichert jede Signatur vor dem Versand.
Ein Guardian signiert je Höhe nur einen Block, je Epoche nur einen COMMIT und je
Vorschlag nur ein READY.

## Was fehlt

* **omuntad kennt den Übergang noch nicht** (TODO Q7-003a). Alles oben läuft in der
  Laborengine mit echten ML-DSA-65-Signaturen und SQLite-Journalen, aber nicht im
  Netzwerk-Daemon.
* Im echten 28er-Netz lief der Konsens nach einem Halt nicht wieder an (Q7-003b,
  SCALING.md).
* Messdatensätze kommen im Labor aus dem PoCC-Register. Wie sie in einem offenen Netz
  zertifiziert werden, ist offen (POCC.md).
