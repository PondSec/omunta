# Protokolländerungen v0.25

Grundsatz: Alle Konsensänderungen sind auf das **neue, isolierte Profil
`v25-secure`** beschränkt. Bestehende Profile (`v23-cooperative`,
`v24-open`, `v24-objective` und ältere) verhalten sich byte-identisch;
ihre Genesis-Fingerprints ändern sich nicht, weil die neuen Felder nur für
`v25-secure` auf den Draht gehen.
Beleg: `tests/v25/test_compat.py` spielt eine mit dem unveränderten
Ausgangsstand (`cc9536c`) aufgezeichnete v24-open-Historie
(`tests/v25/fixtures/v24-open-history.json`) ab und vergleicht jeden
State-Root; `test_old_profiles_have_no_reserve_book`.

## Konsens (nur `v25-secure`)

| Änderung | Datei | Wirkung |
|---|---|---|
| Profil `v25-secure` = `v24-open` + Verpflichtungen | `core/params.py` | in `PROFILES`, `COOP_PROFILES`, `V24_PROFILES`, `V25_PROFILES` |
| Parameter `obligation_rounds` (L), `evidence_window` (W) | `core/params.py` | Standard 288/288, gültig 1 … `LOCK_ROUNDS`; nur in `v25-secure` erlaubt |
| beschleunigte Labornetze dürfen `lock_rounds` verkürzen | `core/params.py` | nur `v25-secure` mit `round_seconds < 300`; normative Netze behalten 51.840 |
| Zustand `s["reserve"]` (open, bound, recent ≤ 64, acc, counters) | `core/reserve.py`, `core/registry.py` | Teil des State-Roots |
| Rundenschritt: `finalize` → Reifung nur bis `locked − bound` → … → `on_round` | `core/registry.py` | Freigabe erst nach Sperrfrist **und** allen Beweisfristen |
| Handover bindet das neue Mandat sofort | `ocgp/state.py` | `reserve.on_activation` nach Sitzübernahme |
| Bann schließt Verpflichtungen als `confiscated` | `core/registry.py::_ban` | danach unveränderte Beschlagnahme der ganzen gesperrten Reserve |
| Invarianten | `core/reserve.py::check` | Index, Atom- und Anzahlerhaltung, `bound ≤ locked`, keine offenen Einträge Gebannter, begrenzte Historie |

Unverändert: Quoren, Geometrie, Sitzvergabe, Rotation, Zulassung, Emission,
54/46-Aufteilung, Sperrfrist (normativ), No-Mercy-Beweisformat,
Zensurregel, Nachrichtenformate, Signaturen.

## Nicht-Konsens

| Änderung | Datei |
|---|---|
| ESI, Clopper-Pearson, Konzentrationsanalyse | `econ/esi.py`, `econ/stats.py`, `econ/concentration.py` |
| Sicherheitsansicht, eingebetteter Laborbericht | `econ/view.py`, `econ/data/sanction-report.json` |
| `GET /v1/economics?gain=<Atome>` (≤ 17 Ziffern) | `node/api.py`; Explorer-Proxy erlaubt `economics` |
| begrenzte Wirtschaftshistorie (512 Punkte, je L Runden bzw. stündlich; beim Replay neu aufgebaut) | `ledger.py` |
| unabhängige Nachrechnung der Verpflichtungen | `audit/reserve.py`; `audit/dynamic.py` (Freigabeschleife ausgelagert, Verhalten gleich), `audit/accounting.py`, `audit/cooperative.py` akzeptieren `v25-secure` |
| CLI `--obligation-rounds`, `--evidence-window`, `--lock-rounds` | `cli.py` |
| Explorer-Bereich „Economic Security“ (DE/EN, hell/dunkel) | `explorer/static/*` |
| ESI-Statusbegründung „no complete measurement for this network“ | `econ/esi.py` |
| Version 0.25.0 | `pyproject.toml`, `src/omunta/__init__.py` |

## Antwort von `/v1/economics` (Auszug)

```
reserve:       locked, unallocated, obligation_bound, pending_release, finalized_release,
               confiscated, recycling_pool, recycled, total_earned, available,
               epoch, epoch_end, deadline_current, obligation_counters, exclusive_binding
security:      status, green, target, reasons, inputs {C, R, G, min_conflict},
               results {MODEL, OBSERVED, CONSERVATIVE, GUARANTEED} je mit value/display/P/V/missing,
               coverage, recapture, conditional_guarantee, measurement {statistics, scope,
               period, git_revision, data_quality}, categories_note
concentration: Quorumprofil, Mandate, HHI, Tags (selbstdeklariert), note
history:       ≤ 200 Punkte
obligations:   ≤ 128 Einträge (offen und zuletzt geschlossen)
```

## Migration

Keine Migration bestehender Netze: Ein Netz wechselt nicht nachträglich
das Profil. `v25-secure` ist nur für neue Testnetze gedacht. Bestehende
Datenbanken von v24-Profilen werden unverändert gelesen und abgespielt
(Migrationsprüfung = `test_compat.py`).
