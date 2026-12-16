# v0.22 – Fortschrittsprotokoll

Ausgangsstand: `dev` = `968f000` (GitHub, geprüft am 2026-12-16). Arbeitszweig `claude/project-thread-6w06ao`, Draft-PR #3 gegen `dev`.
Ein früherer Codex-Lauf (Commit `eb0ed45`) wurde nie gepusht und ist hier nicht enthalten; seine Zahlen sind nur Hinweise und wurden nicht übernommen.

Umgebung: Cloud-Container (keine reale Hardware, kein Proxmox, kein Raspberry Pi), Python 3.13, cryptography 50.0.0 (ML-DSA-65),
OpenSSL 3.5.4 unter `/opt/openssl35` für die älteren Forschungsmodule.

## Stand je Abschnitt

| Abschnitt | Stand | Commit(s) |
|---|---|---|
| 0 Baseline | 968f000: 697 bestanden, 50 fehlgeschlagen, 43 Fehler – alle durch fehlendes numpy/networkx und System-OpenSSL < 3.5 in der Umgebung, nicht im Code | – |
| 1 Speicher | kompakte verlustfreie Zeilen, WAL-Grenze, Signer-Pruning, Fragmentübertragung, Snapshots, Migration, DiskGuard mit echtem ENOSPC auf tmpfs | 320bc6b … de5fb6c |
| 2 Bootstrap | signierte Endpunktmeldungen, Adressbuch, Pakete, IP-Einladungen, Heartbeats, Outbound-only, N01–N05 mit echten Prozessen | 0a48d77 … 2e9247f |
| 3 Skalierung | Metriken (/v1/metrics), Skalierungslabor | 0b12bd2, ced2475 |
| 4 Übergabe/Buchhaltung | unabhängige Buchhaltung über Retire/Evict/Rotation/Snapshot | d3243dd |
| 5 Wirtschaft/Forschung | Beacon, Verfügbarkeit, Zensur, offene Teilnahme, Aliase, Post-Emission (Modelle) | ee9ada1, f6f0962 |
| 6 Hardware | Benchmarkpaket mit Erkennung realer Hardware vs. VM/Emulation | f6a0f25 |

Laufende und offene Punkte stehen in `REQUIREMENT_AUDIT.md`.

## Weitere Schritte (16.12.2026)

| Thema | Stand | Commit(s) |
|---|---|---|
| Speicher-Endstand | Laborwachstum −52 %, Signer-Journal 13,1 → 2,0 MB, Prognose 300 s: 68 statt 30 Tage auf 48 GiB | b93e660, 5b0e8c8, 1cb33e1 |
| Diagnose | `/v1/rewards/diagnosis` DE/EN, 108er-Analyse | 0e0760f, 34f8025 |
| G10 | persistenter Safety Halt getestet | 04a0613 |
| Dauertest | `tools/v22/soak_runner.py`, LAB.md | 7e3c565, 982c0a3 |
| Umbenennung | Omunta: Logos, Paket `omunta`, Einheit OMT, Protokoll `OMUNTA/v0.19`; Repo auf GitHub `PondSec/omunta` | a4ddc53 … 3997ba4 |
| Skalierung | 4–25 stabil, 32: CPU 97 %, 95 % Duplikate | 37a66f5, 78c1fef |
| Abschluss | auf Wunsch keine weiteren Tests nach dem 32er-Lauf | – |
