# Omunta Heal · Kurze Betriebsanleitung

Gilt für den Branch `dev-quorum`, privates Testnetz, nur Wegwerf-Testdaten. Für Mainnet oder echte Guthaben ist nichts davon freigegeben.

## Einschalten

Das Profil ist standardmäßig aus. Alle Guardians eines Netzes müssen dieselben Werte für `interval` und `budget` verwenden, sonst kommt kein Manifestquorum zustande.

```toml
[heal]
enabled = true
interval = 4          # Checkpoint alle 4 Registerschritte
budget = 0            # b: zusätzliche unzuverlässige Halter je Region (0..2)
audit_seconds = 30    # eigenes Fragment lesen und prüfen
request_timeout = 5.0
repair_rate_mib = 4   # eigenes Budget für Reparaturbytes
resume_quarantine = 30
retain = 2            # mindestens zwei freigegebene Checkpoints bleiben
```

Für die sieben Standorte schreibt `tools/field/sites.py install … --heal` den Abschnitt mit. Ohne `--heal` bleibt die bisherige Konfiguration unverändert. Der Admin-Socket bleibt auf normalen Linux-Hosts aktiv. `node.admin_socket = false` ist nur für Wegwerfversuche in Umgebungen ohne AF_UNIX gedacht. Einen Admin-Ersatz über öffentliches TCP gibt es nicht.

## Zustand prüfen

```bash
curl -s http://127.0.0.1:8645/v1/heal | python -m json.tool
```

| Feld | Bedeutung |
|---|---|
| `heal.latest_step`, `heal.bundles` | neuester freigegebener Checkpoint, Zahl der lokal gehaltenen Bündel |
| `heal.own_fragment_step` | Checkpoint, dessen eigenes Fragment zuletzt geprüft oder repariert wurde |
| `heal.job` | Wiederherstellungsauftrag (`fetching`, `failed`, `staged`, `swapped`, `done`) |
| `signer_init` | `created` (erstes Journal aus Markierung) oder `resume` |
| `gate.state` | `waiting-for-fresh-quorum`, `catching-up`, `open` oder `observer` |
| `signer_blocked`, `signer_locked`, `signer_floor` | Grund der Sperre und Untergrenze nach einer Wiederherstellung |
| `heal.last_repair` | letzte Reparatur des eigenen Fragments: `region-copy`, `msr-halves` oder `rs-five`, mit geholten Bytes |
| `heal.probe_ok`, `heal.probe_fail` | entfernte Leseproben bei anderen Haltern der Region |

## Wartungspause für Checkpoints

Liegt die Datei `heal/hold-checkpoints` im Datenverzeichnis, berechnet der Knoten weiter seine Fakten, schlägt aber keinen Checkpoint vor und signiert keinen mit. Audit, Reparatur und Wiederherstellung laufen weiter. Löschen der Datei hebt die Pause auf. Die Probe nutzt das in Fall 7, damit kein neuerer Checkpoint den absichtlich beschädigten überholt.

## Neuer Guardian

`omunta devnet init`, `tools/field/sites.py init` oder jedes andere Werkzeug, das `keys.write_key(..., "guardian")` nutzt, legt neben `guardian.key` die Markierung `signer.init` an. Beim ersten Start entsteht genau ein Journal, danach ist die Markierung verbraucht. Einen Schlüssel ohne Markierung startet der Daemon als Beobachter.

## Neustart mit intakten Daten (Fall 1)

Einfach neu starten. Das Gate öffnet, sobald eine frische Doppelmehrheit anderer Guardians erreichbar ist, der Ledger aufgeholt hat und das Journal zum zertifizierten Verlauf passt. Im lokalen Versuch dauerte das wenige Sekunden.

## Ledger oder Fragmente verloren, Journal erhalten (Fall 2)

1. Sicherstellen, dass die alte Instanz dauerhaft gestoppt ist und keine Kopie des Schlüssels anderswo läuft.
2. `signer.sqlite3`, `keys/` und die Konfiguration behalten. Das Journal **nie** aus einer Sicherung zurückspielen.
3. Im Datenverzeichnis die Erklärung anlegen (Schlüssel-ID aus `omunta guardian info` oder aus der Schlüsseldatei):

   ```bash
   cat > "$DATA/signer.fence" <<EOF
   {"key_id": "<guardian-key-id>", "old_instance": "permanently-stopped", "by": "<betreiber>", "at": "$(date -u +%FT%TZ)"}
   EOF
   chmod 600 "$DATA/signer.fence"
   ```

4. Den Daemon starten. Er fragt ein frisches Quorum ab, holt fünf Regionen, baut den Ledger isoliert auf, prüft ihn, startet sich selbst neu, holt den Rest nach und öffnet das Gate. `heal.job.state` geht über `fetching` und `staged` auf `swapped` und danach `done`.
5. Nach dem Öffnen gelten eine Untergrenze für Registerstimmen und `resume_quarantine` Sekunden ohne Coin-Stimmen.

Bleibt `gate.state` auf `observer`, steht der Grund in `gate.problems`. Dann nicht manuell eingreifen, sondern den Ersatzweg nutzen.

## Schlüssel oder Journal verloren (Fall 3)

Der Knoten bleibt Beobachter, und das ist gewollt. Rückkehr nur mit einem neuen Schlüssel über den Ersatzweg des verwendeten Profils. Unter `v24-open` und `v24-objective` sind das Dienstqualifikation, Bewerbung, Wahl und Übergabe. Den alten Schlüssel danach vernichten.

## Was nicht zu tun ist

- Kein Journal aus Sicherungen zurückspielen und kein leeres Journal anlegen.
- Kein `signer.init` von Hand für einen schon benutzten Schlüssel anlegen. Der Daemon verweigert das ohnehin, sobald der Schlüssel im zertifizierten Verlauf vorkommt.
- Keine Schwellen, kein Budget und kein Intervall auf einzelnen Knoten abweichend setzen.
- `heal/index.db` darf gelöscht werden, die Bündel unter `heal/bundles/` nicht ohne Grund.

## Lokale Probe

```bash
export PYTHONPATH="$PWD/src"
export LD_LIBRARY_PATH=...   # nur falls die System-OpenSSL älter als 3.5 ist (ML-DSA)
python tools/heal/process_probe.py --pairs 0-1 --cases 1,2,3,4,5,6,7 --out research/heal/process/run
python tools/heal/process_probe.py --all-pairs --cases 1,2,3,4,5,6,7 --first-only 3,4,6 --out research/heal/process/all
```

Die Probe startet 29 lokale Prozesse auf 127.0.0.1 und kontaktiert keine fremden Rechner.
