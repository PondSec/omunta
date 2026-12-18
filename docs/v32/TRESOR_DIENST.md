# Tresordienst mit getrennten Halterprozessen (VAULT-001b)

Stand: 2026-12-18. Arbeitsstand: [TODO.md](../../TODO.md), VAULT-001b. Code
[src/omunta/v32/vault_service.py](../../src/omunta/v32/vault_service.py), Tests
[tests/v32/test_vault_service.py](../../tests/v32/test_vault_service.py). Nur synthetische Daten und
Wegwerfschlüssel, nur `127.0.0.1`.

Reproduktion: `PYTHONPATH=src python -m pytest -q tests/v32/test_vault_service.py` (6 Tests, ≈ 6 s,
startet je Test sieben Halterprozesse).

## Aufbau

* **Halterprozess** (`python -m omunta.v32.vault_service holder --dir D --region R`): eigener Prozess und
  eigenes Verzeichnis je Halter. Er speichert verschlüsselte Fragmente atomar (temporäre Datei, `fsync`,
  Umbenennen) und nimmt ein Fragment nur an, wenn es die vom Client genannte Merkle-Wurzel trifft. Er
  beantwortet Abruf, Bestandsliste und Speicherproben. Er sieht weder Klartext noch Schlüssel und
  protokolliert nur Ankerpräfix (12 Zeichen), Index und Größe.
* **Client (Wallet-Seite):** verschlüsselt mit ML-KEM-768 und AES-256-GCM, teilt k von n mit Reed-Solomon und
  signiert den Anker mit ML-DSA-65 (alles aus dem v0.31-Labor). Vor dem ersten Versand schreibt er einen
  Katalog mit Upload-Journal und legt den Chiffretext bis zur vollständigen Bestätigung ab.
* **Draht:** TCP, eine Anfrage je Verbindung, Länge + kanonischer JSON-Kopf (`core.codec`) + Länge +
  Nutzdaten, Grenzen 64 KiB Kopf und 64 MiB Nutzdaten. Platzierung: ein Halter je selbst erklärter Region
  (`storage_market.assign`).

## Abgedeckte Abnahmepunkte

| Abnahme | Test | Ergebnis |
|---|---|---|
| Upload, Speicherung in getrennten Prozessen | `test_upload_list_retrieve_audit_across_processes` | sieben Prozesse halten je genau ein Fragment |
| Auflistung (nur eigene, signierte Anker) | dito, zweite Client-Instanz und fremder Besitzer | eigener Anker gefunden, fremder Besitzer sieht nichts |
| Abruf aus beliebigen k Fragmenten | `test_two_holders_down_still_readable_third_fails_cleanly` | zwei Halter aus: lesbar, Status „degraded“ |
| Fehleranzeige | dito, dritter Halter aus | `VaultError: nur 4 von 5 benötigten Fragmenten …`, Status „unavailable“ |
| Integrität | `test_corrupted_fragment_on_disk_is_detected_and_skipped`, `test_holder_rejects_fragment_that_misses_the_root` | beschädigtes Fragment erkannt und übersprungen, Speicherprobe schlägt fehl; falsches Fragment abgewiesen |
| Wiederaufnahme | `test_interrupted_upload_resumes_after_restart` | zwei Halter beim Upload aus; nach Neustart von Wallet und Haltern ohne Neuverschlüsselung vervollständigt |
| Kein Klartext und kein Schlüssel in Logs | `test_no_plaintext_or_key_material_in_holder_files_or_logs` | Klartextmarker, Dateiname, Master, KEM- und DSA-Seed, Papiercode weder in Halterdateien noch in Logs noch im Katalog |

## Grenzen

* **Kein Dienst in `omuntad`.** Die Halter laufen neben dem Node. Ledger, Konsens, Beacon und Vergütung
  sind nicht angebunden. Eine Einbindung in `omuntad` ist eine gemeinsame Änderung und braucht Abstimmung
  (VAULT-001f).
* Reparatur durch Halterwechsel, Zeitlimit für Reparaturen und Abrechnung laufen weiter nur im
  In-Memory-Labor (`research/vault.py`, VAULT-001d).
* Keine Transportverschlüsselung und keine Halterauthentisierung. Die Fragmente sind Ende-zu-Ende verschlüsselt,
  ein Netzbeobachter sieht aber Ankerkennungen und Zugriffsmuster.
* Der Client vertraut seiner lokalen Platzierungsliste. Ohne Ledger kann ein Halter nicht nachweisen, dass er
  zugewiesen wurde.
* Ein Rechner, Loopback. Kein WAN und keine Hardwaremessung.
