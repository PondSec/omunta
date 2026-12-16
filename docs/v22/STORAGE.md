# Speicher v0.22 – Messung, Optimierung, Prognose

Alle Messungen: Cloud-Container (4 vCPU, overlay-Dateisystem), 4 Guardians + 28 Full Nodes als echte Prozesse, Profil `v21-custody`, 4 Aufgaben je Runde, 15-s-Runden, 20 Minuten (80 zertifizierte Schritte), keine Zahlungen. Werkzeug `tools/v22/storage_lab.py`, Vergleich `tools/v22/storage_compare.py`, Prognose `tools/v22/forecast.py`. **Keine Messung auf dem Dell oder einem Raspberry Pi.**

Getrennt erfasst: tatsächlich belegte Blöcke (`st_blocks`), logische Dateigröße, kumulatives Kernel-Schreibvolumen (`/proc/<pid>/io write_bytes`), Prozess-RSS, SQLite-Tabellen (`dbstat`). Der 4-MiB-Rohdaten-Cache im RAM ist keine SSD-Einsparung und wird nicht gezählt.

## Was geändert wurde

| Maßnahme | Wirkung | Status |
|---|---|---|
| Verlustfreie kompakte Zeilen (`src/omunta/storage.py`): zlib über einen getaggten Binärbaum, Hex-Strings als Rohbytes. Beim Lesen entstehen exakt die kanonischen Bytes; sonst wird die kanonische Form gespeichert | Registry 152,4 → 76,1 KB je Schritt | Laufzeit, Standard |
| WAL-Grenze `journal_size_limit` 4 MiB, passive Checkpoints | WAL bleibt begrenzt | Laufzeit |
| Signer-Journal: Lock-Zustand entschiedener Instanzen löschen (`prune`, `prune_below`); Commit-once-Zeilen bleiben | Signer 13,1 MB → 2,0 MB nach 80 Schritten; ca. 180 → 27,5 KB je Schritt | Laufzeit |
| DiskGuard: Warnung, Prognose, Signaturpause vor Vollbelegung | kein halb geschriebener Zustand bei ENOSPC | Laufzeit |
| Fragmentübertragung für Einzelobjekte > Seitenbudget | Synchronisation großer Datensätze | Laufzeit |
| Migration (`tools/v22/migrate_storage.py`) | Bestand umstellen und zurück | Werkzeug |
| Snapshots | neue Knoten ohne Vollhistorie | Experimentell |

Kein destruktives Pruning, keine Änderung signierter Bytes: Die gleiche geschlossene Historie hat in beiden Formen identische SHA3-Werte je Tabelle (`identical_history: true` in allen Läufen).

## Ergebnis 1 – gleiche geschlossene Historie (80 Schritte)

| Knoten | kanonisch | kompakt | Ersparnis |
|---|---|---|---|
| Guardian `ledger.sqlite3` | 18.534.400 B | 9.383.936 B | 9.150.464 B (49,37 %) |
| Full Node `ledger.sqlite3` | 19.275.776 B | 9.764.864 B | 9.510.912 B (49,34 %) |

## Ergebnis 2 – laufendes Labor, gleiche Last (Fenster 300–1.200 s)

Vorher = v0.21-Speicherform ohne Signer-Pruning (`storage-15s-legacy.json`), nachher = v0.22 (`storage-15s-final.json`). Vergleich in `storage-15s-compare-final.json`.

| Größe | vorher | nachher | Ersparnis |
|---|---|---|---|
| Guardian, belegter Platz je Stunde | 101,0 MB | 34,7 MB | 65,6 % |
| Full Node, belegter Platz je Stunde | 57,8 MB | 29,4 MB | 49,1 % |
| Labor 4+28, belegter Platz je Stunde | 2.022 MB | 963 MB | 52,4 % |
| Guardian, Schreibvolumen je Stunde | 416,9 MB | 298,7 MB | 28,4 % |
| Full Node, Schreibvolumen je Stunde | 272,3 MB | 190,1 MB | 30,2 % |
| Guardian, Belegung nach 80 Schritten | 38,5 MB | 17,7 MB | 54,0 % |
| Full Node, Belegung nach 80 Schritten | 21,7 MB | 11,9 MB | 45,3 % |
| RSS Guardian / Full Node | 136 / 99 MB | 137 / 102 MB | – |

Ein Zwischenlauf (kompakt, noch ohne Signer-Pruning, `storage-15s-compact.json`) ergab 44,9 % weniger Laborwachstum; die zusätzlichen 7,5 Prozentpunkte stammen vom Signer-Pruning.

Das Schreibvolumen sinkt weniger als die Belegung, weil WAL-Rahmen und Checkpoints jede Seite zweimal schreiben. Die früheren Hochrechnungen aus v0.21 (108 MB/h je Guardian, 49 MB/h je Full Node) waren erste Schätzungen; der direkt vergleichbare v0.21-Stand liegt in diesem Labor bei 101 bzw. 58 MB/h.

## Prognose für die 60-GiB-VM

Modell (`research/v22/forecast.json`): Wachstum je zertifiziertem Schritt aus der geschlossenen Historie; `observed_votes` (max. 8.192 Zeilen) und WAL sind begrenzt und gehen als Einmalbetrag ein (kompakt ca. 1,17 GB für das ganze Labor). 12 GiB Reserve für System, Images und Logs, also 48 GiB nutzbar. Ruhiges Netz, keine Zahlungen; Zahlungen erhöhen den Bedarf um ihre Coin-Entscheidungen.

| Runde | Form | Guardian MB/Tag | Full Node MB/Tag | Labor MB/h | Labor MB/Tag | 48 GiB reichen |
|---|---|---|---|---|---|---|
| 15 s | vorher | 1.923 | 888 | 1.356 | 32.543 | 1,5 Tage |
| 15 s | v0.22 | 602 | 443 | 618 | 14.821 | 3,4 Tage |
| 300 s | vorher | 96 | 44 | 68 | 1.627 | 30 Tage |
| 300 s | v0.22 | 30 | 22 | 31 | 741 | **68 Tage** |

Zum Vergleich mit der Vorgabe 48 GiB / 168 h ≈ 293 MiB/h: Ein Sieben-Tage-Test mit 300-s-Runden braucht nach diesem Modell ca. 5,2 GB plus 1,2 GB einmalig und passt mit großer Reserve. Mit 15-s-Runden passt eine Woche nicht (3,4 Tage). Die 300-s-Zahl beruht auf Schritt-Messungen bei 15 s; der 300-s-Kontrolllauf steht in `research/v22/storage-300s.json` (siehe TEST_REPORT.md).

## Grenzen

- Overlay-Dateisystem im Container, nicht ext4 auf SSD; Blockgrößen und Schreibverstärkung des Dell können abweichen.
- Ohne Zahlungslast gemessen. Jede Coin-Entscheidung ist ein zusätzlicher, ebenfalls kompakt gespeicherter Datensatz.
- Die Snapshot-Funktion ist nicht im Daemon aktiviert und spart auf bestehenden Knoten nichts.
