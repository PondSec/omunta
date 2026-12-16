# Ressourcenbedarf v0.24

Kennzeichnung: **gemessen** = in diesem Container gemessen (4 vCPU Xeon
2,1 GHz, alle Knoten auf einem Host). **hergeleitet** = aus Messungen
mit offengelegter Formel gerechnet. **nicht geprüft** = Zielhardware
nicht verfügbar. Raspberry Pi Zero 2 W, Raspberry Pi 5 und Dell i5-9500
standen nicht zur Verfügung; alle Aussagen über sie sind Projektionen.

## 1. Je Prozess (gemessen, native Matrix, 15-s-Runden)

| Routing | Guardians | Läufe | nachhaltig | s/Schritt (Median) | Schritte nach Warm-up | CPU-Kerne gesamt | CPU je Guardian | RSS MiB je Prozess | Senden KiB/s je Guardian | Empfang KiB/s je Guardian | View-Wechsel | Forks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v24 | 4 | 3 | 3/3 | 15.01 | 16, 16, 16 | 0.03 | 0.006 | 53.8 | 45.2 | 49.4 | 0, 0, 0 | 0 |
| v24 | 7 | 3 | 3/3 | 15.03 | 16, 16, 16 | 0.06 | 0.008 | 58.7 | 115.5 | 116.3 | 0, 0, 0 | 0 |
| v24 | 10 | 3 | 3/3 | 15.03 | 16, 16, 16 | 0.10 | 0.009 | 64.2 | 173.7 | 167.4 | 0, 0, 0 | 0 |
| v24 | 16 | 3 | 3/3 | 15.05 | 16, 16, 16 | 0.21 | 0.012 | 77.3 | 305.0 | 284.6 | 0, 0, 0 | 0 |
| v24 | 25 | 3 | 3/3 | 15.09 | 16, 16, 16 | 0.51 | 0.019 | 99.2 | 550.8 | 509.8 | 0, 0, 0 | 0 |
| v24 | 32 | 1 | 1/1 | 15.18 | 30 | 0.83 | 0.024 | 131.2 | 757.8 | 700.3 | 0 | 0 |

Code-Stand `d7ecefb`. 64 Guardians wurden in der finalen Reihe nicht gemessen (Reihe auf Wunsch abgebrochen, siehe TEST_REPORT.md).

Bei 300-s-Runden (normativ) sinken Bandbreite und CPU je Sekunde etwa
um den Faktor 20, weil die Arbeit je Schritt anfällt (hergeleitet; ein
300-s-Lauf wurde nicht gemessen).

## 2. Speicherwachstum je zertifiziertem Schritt (gemessen)

Kompakt gespeicherte Registry-Zeilen je Schritt
(`research/v24/probe-storage-growth.jsonl`, SimNet mit echten Ledgern,
leeres Netz ohne Zahlungen). Gleich für Guardian und Full Node; Guardians
haben zusätzlich begrenzte Tabellen (`observed_votes` ≤ 8.192 Zeilen,
`registry_service` nur aktueller Schritt, Signer-Journal mit Pruning)
und begrenztes WAL (4 MiB).

| Guardians | Bytes/Schritt | 1 Jahr | 5 Jahre | 10 Jahre | 20 Jahre |
|---|---|---|---|---|---|
| 4 | 23.598 | 2,3 GiB | 11,6 GiB | 23,1 GiB | 46,2 GiB |
| 7 | 40.154 | 3,9 GiB | 19,7 GiB | 39,3 GiB | 78,6 GiB |
| 10 | 56.796 | 5,6 GiB | 27,8 GiB | 55,6 GiB | 111,2 GiB |
| 16 | 89.912 | 8,8 GiB | 44,0 GiB | 88,0 GiB | 176,0 GiB |
| 25 | 147.826 | 14,5 GiB | 72,4 GiB | 144,7 GiB | 289,4 GiB |
| 32 | 186.760 | 18,3 GiB | 91,4 GiB | 182,8 GiB | 365,7 GiB |
| 64 (hergeleitet, linear ×2 von 32) | ≈ 373.500 | ≈ 36,6 GiB | ≈ 183 GiB | ≈ 366 GiB | ≈ 731 GiB |

Jahre = 105.120 Schritte (300 s, ein Schritt je Runde). Zahlungen kommen
hinzu: jede Coin-Entscheidung speichert ein Commit-Zertifikat mit
Quorum-Signaturen; je Eingang etwa Quorumgröße × 3.309 Byte ML-DSA-65 (Quorumgröße bei einer Region ≈ 2n/3)
(hergeleitet: ≈ 73 KB bei 32, ≈ 142 KB bei 64 Guardians je Eingang).
Zahlungslast in Prognosen ist deshalb ein Vielfaches der Leerlaufwerte
und hängt von der unbekannten Nachfrage ab.

Wachstum ist linear in Sitzen × Schritten, weil jedes Zertifikat
Einzelsignaturen trägt (keine PQ-Signaturaggregation).

## 3. Sichere, überprüfbare Begrenzung des Speicherwachstums

Vorhanden und getestet (seit v0.22/v0.23):

- **Snapshot-Knoten:** ein neuer Knoten startet aus einem attestierten
  Snapshot (Quorum-Attestierung über Zustandswurzel, Coin-Entscheidungen
  werden neu verifiziert; `snapshot.py`, `ocgp/checkpoint.py` mit
  gepinntem Digest und Altersgrenze). Er speichert nur Historie ab dem
  Anker und meldet `history_from`; er behauptet nie, Archiv zu sein.
- **Begrenzte Nebentabellen:** WAL-Grenze, `observed_votes`-Deckel,
  `registry_service` nur aktueller Schritt, Signer-Pruning ohne Verlust
  von Commit-once.
- **DiskGuard:** Warnung und sicherer Halt vor vollem Datenträger.

Bewusst **nicht** umgesetzt: Löschen bestehender Historie in einem
laufenden Knoten. Ein Snapshot-Knoten kann widersprüchliche Zertifikate
vor seinem Anker nicht erkennen; deshalb braucht das Netz Archivknoten.
Begrenzung bedeutet daher: Full Nodes auf kleinen Geräten laufen als
Snapshot-Knoten und werden periodisch aus einem neuen attestierten
Snapshot neu aufgesetzt; Archivknoten tragen die volle Historie.

## 4. Zielhardware (nicht geprüft, Projektion)

| Gerät | Rolle | Projektion | Grundlage | messen mit |
|---|---|---|---|---|
| Raspberry Pi Zero 2 W (4× Cortex-A53, 512 MB RAM) | Full Node (Forschung) | RAM ist die Grenze: gemessener RSS je Prozess 54–77 MiB bei ≤ 16 Guardians; bei 32 Guardians 131 MiB (64 nicht gemessen). Speicher: nur als Snapshot-Knoten realistisch (Tabelle 2). | gemessener RSS, Speichertabelle | `tools/v22/hwbench/bench.py --quick` |
| Raspberry Pi 5 (4× Cortex-A76, 4–8 GB) | Guardian | CPU je Guardian gemessen 0,024 Kerne bei 32 Guardians (64 nicht gemessen) und 15-s-Runden auf Xeon; auch bei mehrfach langsamerer Einzelkernleistung unter einem Kern. Speicher bei 64 Guardians ≈ 37 GiB/Jahr ohne Zahlungen → externe SSD nötig. | gemessene CPU, Speichertabelle | `bench.py --minutes 10` |
| Dell OptiPlex i5-9500, 16 GB | Labor mit vielen Knoten | ähnliche Klasse wie dieser Container je Kern; 6 Kerne statt 4 | Vergleich Kernzahl | `bench.py`, `tools/v24/scale_native.py` |

Keine dieser Zeilen ist eine Messung. Erst `hwbench`-Berichte mit
`measurement_kind: physical` ersetzen sie.
