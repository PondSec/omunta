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
