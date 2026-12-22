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

## Übergabe im laufenden Register (Q7-003a)

Ein neues isoliertes Netz muss in der Genesis ausdrücklich `v32-aq7-live`
wählen. Die Regeln bestehender Netze mit `v32-adaptive-q7` und PoCC bleiben
erhalten. Das Live-Profil nutzt den obigen Controller und die signierte
Zulassung des kooperativen Registers. Jede Wahl zählt die berechtigten
Amtsinhaber und qualifizierten Bewerber vom Stichtag. Der Knoten speichert
höchstens sechs aufeinanderfolgende Messungen. Bei einer Lücke beginnt
das Messfenster neu. Bewerber müssen zur Wahl weiterhin qualifiziert sein.
Beim Wachstum bleiben die Amtsinhaber. Die globale Kohortengrenze gilt für
die Nachfolger, jede Region muss vollständig besetzt werden. Beim Schrumpfen
bleiben die jüngsten Mandate. Eine laufende Recycling-Tranche oder eine
Gutschrift auf einem wegfallenden Sitz verhindert den Wechsel.

Drei aufeinanderfolgende Registereinträge bilden die Übergabe. Das alte
Quorum bestätigt zuerst den Besetzungsplan und das Einfrieren der
Zahlungen, danach die Bindungen offener Zahlungen. Das neue Quorum
signiert READY für die genaue Nachfolgekonfiguration und den Vorgänger.
Das alte Quorum bestätigt die Übergabe samt READY-Zertifikat. Jeder
Unterzeichner speichert seine READY-Erklärung vor dem Versand im Journal.
Die Wiedergabe prüft beide Quoren mit den jeweiligen Schlüsseln. Die
erste Emissionsrunde prüft die Dienstnachweise gegen die Konfiguration,
die sie signiert hat. Zum Laden eines Checkpoints muss für jeden
Geometriewechsel ein separat vertrauenswürdiger Konfigurationsdigest
vorliegen. Der Checkpoint selbst kann dieses Vertrauen nicht herstellen.

`/v1/consensus` zeigt Entscheidung, Messreihe, Phase und Sperrgrund.
Das Beleglimit blockiert derzeit Wachstum auf 196 oder mehr Sitze. Die
Leiter bis 840 gehört zum Controllermodell. Für das Netz fehlen noch
der Transport größerer Belege und Zertifikate sowie unabhängige WAN-Tests.

### Reproduktion

```sh
python -m pytest -q tests/v32/test_live_aq7.py tests/v32/test_resize_journal.py tests/v32/test_resize_replay.py
python tools/v32/process_resize.py
```

Die Prozessprobe nutzt Einmalschlüssel, Loopback und eine beschleunigte,
signierte Zulassungshistorie ohne Mindestaufgaben und mit Ein-Runden-Kohorten.
Sie startet am Wahl-Checkpoint, beendet während des Wechsels einen Guardian
abrupt und spielt die folgenden vier Einträge auf jedem Ledger nach.
Die Zulassungsparameter sind nur für diesen Versuch gedacht.
