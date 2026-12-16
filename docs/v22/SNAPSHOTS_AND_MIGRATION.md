# Snapshots, Archivmodus und Migration (v0.22)

## Snapshots – Status: experimentell (Bibliothek + Tests, kein CLI, nicht im Daemon aktiviert)

Implementierung: `src/omunta/snapshot.py`, Einbindung in `Ledger(..., snapshot=..., trusted_configs=...)`.
Tests: `tests/v22/test_snapshot.py` (9 Fälle).

Ein Snapshot bei Registry-Schritt N wird nur angenommen, wenn alle Regeln gelten (Wortlaut im Modulkopf):

1. Genesis unabhängig gepinnt, erste Konfiguration im Snapshot = Genesis-Konfiguration.
2. Ankerdatensatz (Schritt N-1) trägt ein COMMIT-Zertifikat unter einer **lokal bereits vertrauten** Konfiguration. Genesis ist immer vertraut; spätere Konfigurationen nur, wenn ihr Digest ausdrücklich übergeben wird. Sonst Ablehnung, denn Signaturen einer alten Gruppe beweisen nicht die neueste Mitgliedschaft (Kompromittierung historischer Schlüssel).
3. Ein Quorum der für N zuständigen Konfiguration signiert eine Zustandsattestierung über (Chain, N, Kopf, Registry-Zustandswurzel, Digest der Registry-Coins, Digest der Konfigurationsliste).
4. Der wiederhergestellte Zustand reproduziert Wurzel, Kopf, Version und alle Registry-Invarianten einschließlich Geldmengenerhaltung.
5. Jede Coin-Entscheidung wird als ursprünglicher zertifizierter Datensatz mitgeliefert, beim Import erneut geprüft und angewendet. Offene Multi-Input-Zahlungen, Rückerstattungen und Commit-once-Ergebnisse werden rekonstruiert, nicht geglaubt (Test: offene Zahlung zum Sicherungszeitpunkt, späterer Konflikt, Rückerstattung nach Wiederherstellung).
6. Verifizierte Beweise reisen als selbstprüfende Beweise.

Ein Registry-Checkpoint allein beweist keine vollständige Coin-Historie; deshalb Regel 5.

**Grenzen eines Snapshot-Knotens:** keine Registry-Datensätze vor N-1, daher kann er widersprüchliche Finalitätszertifikate für ältere Schritte nicht erkennen (`unverifiable-historical-certificate` im Log) und diese Historie nicht ausliefern. Er meldet `history_from` und gibt sich nie als Archiv aus. Import nur in ein leeres Datenverzeichnis. Signer-Journale sind nie Teil eines Snapshots.

## Archivmodus und Pruning

Es gibt **kein destruktives Pruning** bestehender Knoten. Jeder bestehende Knoten bleibt Vollarchiv. Ein Snapshot-Knoten ist eine bewusst neu angelegte, als solche gekennzeichnete Installation. Bereinigt werden nur Daten, die nachweislich nicht mehr gebraucht werden:

- Signer-Journal: Lock-Zustand (`state`, inkl. `high_body` ≈ 72 KB je Schritt) entschiedener Instanzen wird gelöscht (`prune`, `prune_below`). Commit-once-Zeilen (`votes`) bleiben vollständig erhalten. Test: `test_prune_keeps_commit_once_and_votes`.
- WAL: `journal_size_limit` 4 MiB und passive Checkpoints.

## Migration bestehender Datenbanken – Status: Werkzeug, manuell

`tools/v22/migrate_storage.py` (Tests: `tests/v22/test_migration.py`):

```
python tools/v22/migrate_storage.py manifest DATA/ledger.sqlite3      # SHA3 je Zeile über die kanonischen Bytes
python tools/v22/migrate_storage.py compact  DATA/ledger.sqlite3 [--limit N] [--vacuum]
python tools/v22/migrate_storage.py legacy   DATA/ledger.sqlite3      # Rückweg
```

- Nur auf gestoppten Knoten oder isolierten Kopien. Verweigert Datenbanken mit aktivem WAL und jede `signer*`-Datei (Signer-Zustand wird nie migriert, kopiert oder zurückgerollt).
- Jede Zeile in eigener kurzer Transaktion: Ein Abbruch hinterlässt eine gemischte Datenbank, die der Knoten normal liest; Fortsetzen oder Rückweg sind jederzeit möglich.
- Manifest vorher/nachher beweist, dass kein signiertes Byte verändert wurde. Beschädigte kompakte Zeilen werden erkannt.
- Neue Knoten schreiben automatisch kompakt. Alte Zeilen bleiben lesbar. `OMUNTA_STORAGE=legacy` schaltet das Packen ab.
