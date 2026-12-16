# Abnahme-Matrix v0.24

Labels: **IG** implementiert und getestet · **IU** implementiert, noch
ungetestet · **SIM** simuliert · **MATH** mathematisch hergeleitet ·
**EXP** experimentell · **OFFEN** ungelöst · **HW** aufgrund fehlender
Hardware nicht geprüft.

Code-Stand der Messungen und Tests: `d7ecefb` (danach nur
Dokumentation). Volle Regression: 1038 bestanden (412,9 s) auf d7ecefb.

## Arbeitspakete v0.24

| # | Paket | Label | Evidenz | Offen |
|---|---|---|---|---|
| 1 | Abnahmematrix | IG | dieses Dokument, Zuordnung der offenen v0.23-Punkte unten | – |
| 2 | Skalierung 4/7/10/16/25/32/64, ≥ 3 Wiederholungen | IG (ein Host) | [SCALING.md](SCALING.md), `research/v24/final-matrix-v24.jsonl`: 4/7/10/16/25 Guardians je 3 Läufe und 32 Guardians 1 Lauf, 16/16 nachhaltig bei ca. 15,0 s/Schritt, 0 View-Wechsel; 32 (Wdh. 2–3) und 64 auf Wunsch abgebrochen, offen | Messung über mehrere Hosts/Netze |
| 2a | 128/256 Guardians | MATH | Wire-Größenmodell (Probe-Tabelle bis 64 in SCALING.md); Probe 128/256 nicht durchgeführt | `MAX_SEATS` bleibt 64; nativ nicht lauffähig (Genesis > 2 MiB) |
| 2b | Ausfall eines Guardians unter Last | OFFEN | `research/v24/final-failure.jsonl`: nicht gemessen (Reihe abgebrochen), offen | – |
| 2c | Paketverlust | SIM | `research/v24/loss-compare.json`: 10 % → 40/40 Schritte in 3/3 Seeds, 20 % → 1–30 | reale verlustbehaftete Strecken |
| 3 | offener Full-Node-Service-Pool | IG | `test_service_pool.py` (7 Tests), `test_open_participation.py`, GUI-Check | Feldlauf mit Fremden |
| 4 | Amtszeiten und Rotation | IG | `test_guardian_rotation.py` (9 Tests, Auditor auf 3 Generationen und Übergangsmandat) | realer Mehrgenerationenlauf mit unabhängigen Betreibern |
| 5 | dezentrale Zulassung | EXP/OFFEN | `research/v24/admission-compare.json` (Konzepte A–D), `v24-objective` | Sybil-resistente Zulassung ohne Identitätsprüfung ungelöst |
| 6 | Recovery, N01–N08 nach Guardian-Wechsel | IG | `test_recovery.py` (6 Tests), `research/v24/join-v24-handover.json` (N01–N05, N07, N08 nach echtem Wechsel auf caad882; Wiederholung auf d7ecefb abgebrochen; N06 als Unit-Test) | – |
| 7 | Wirtschaft, unabhängige Prüfung, 10–100k Teilnehmer | IG + SIM | Auditor `audit/cooperative.py` für `split-cursor` und jedes `transitional_reward_percent`; `research/v24/economics.json` | Gebühren/Nachfrage nicht modelliert |
| 8 | Hardware Pi Zero 2 W, Pi 5, i5-9500 | HW (Projektion) | [RESOURCE_REQUIREMENTS.md](RESOURCE_REQUIREMENTS.md), Containermessung | Messung auf echter Hardware |
| 8a | Speicherprognose 1/5/10/20 Jahre, sichere Wachstumsgrenze | MATH | RESOURCE_REQUIREMENTS.md, `probe-storage-growth.jsonl` | Checkpoints/Pruning über Jahre |
| 9 | GUI DE/EN ohne Terminal | IG (auf caad882) | `tools/v24/gui_check.py` → `research/v24/gui-check.json`, Screenshots `research/v24/gui/` | Nutzertest mit Laien |
| 10 | privates Testnet, Trennung Testnet/Mainnet | IG | [PRIVATE_TESTNET_GUIDE.md](PRIVATE_TESTNET_GUIDE.md), `test_testnet_genesis_cannot_claim_a_mainnet_name`; keine Guthabenübernahme vorgesehen | erster echter Mehrpersonenlauf |
| 11 | Abschlussprüfung auf finalem Commit | IG | [TEST_REPORT.md](TEST_REPORT.md) | – |

## Unveränderliche Ziele

| Ziel | Stand | Evidenz |
|---|---|---|
| kein PoW, kein PoS, kein käufliches oder vermögensabhängiges Stimmgewicht | IG | Quorum je Sitz; Service-Konten nie `active`; `test_many_identities_create_no_extra_emission_and_no_vote` |
| keine dauerhaften Gründerprivilegien | IG | Gründer rotieren aus (`test_three_full_generations_…`) |
| keine zentrale Zulassungsinstanz / Identitätsprüfung | IG (offener Pool), OFFEN (Sybil) | Registrierung als Registry-Änderung; Guardian-Zulassung braucht weiter Empfehlungen oder das experimentelle Objektivprofil |
| PQ-Kryptografie | IG | ML-DSA-65, ML-KEM-768 unverändert |
| 54/46 | IG | `reserve_part`, Ganzzahlsimulation: Sperre je Konto exakt |
| keine unkontrollierte Schöpfung, keine ungewollte Vernichtung | IG | `issued + unissued == scheduled`, Auditor |
| Sicherheit nicht durch kleinere Quoren | IG | Quorumsregeln unverändert; Optimierungen betreffen nur Verteilung |
| kein öffentliches Netz gestartet, keine Testnet→Mainnet-Übernahme | eingehalten | nur lokale Labore; Mainnet-Name in Test-Genesis abgewiesen |
| keine vollständige Sybil-Resistenz behauptet | eingehalten | KNOWN_LIMITATIONS.md |

## Offene Punkte aus v0.23

| ID (v0.23) | v0.23 offen | v0.24 |
|---|---|---|
| A1 | 1 Mio. Schlüssel unter echter Last | OFFEN; Pool/Warteschlange begrenzt (1.024/256), Simulation bis 100k |
| A4 | fairer Beitritt trotz Leader-Zensur | teilweise: Registrierung über jeden Leader, Ablauf nach Fenster; Zensur durch alle Leader OFFEN |
| R1 | erzwungene Amtszeit, Mehrgenerationenlauf | IG (Registry/SimNet): bindende Amtszeit, Sperre, Räumung mit Marge; realer Lauf OFFEN |
| R2 | Ablauf/Wiederaufnahme blockierter Fälle | IG: `test_resume_after_halt_…`, `test_late_handover_…` |
| H1 | Race/Partition beim Übergang | IG: gespeicherte Freeze-Berichte/READY mit Pull (`test_pull_recovers_…`, Negativkontrolle) |
| E1 | dynamische Dienstzulassung, Bilanz aller Wechsel | IG: Auditor auf offenem Pool, 3 Generationen, Übergangsmandat |
| N1 | N01–N08 nach realem Guardian-Wechsel | IG (N06 Unit-Test) |
| P1 | volle Matrix, 64-Stabilität | IG auf einem Host: 4/7/10/16/25 Guardians je 3 Läufe und 32 Guardians 1 Lauf, 16/16 nachhaltig bei ca. 15,0 s/Schritt, 0 View-Wechsel; 32 (Wdh. 2–3) und 64 auf Wunsch abgebrochen, offen |
| V5 | Generation unter unabhängigen Betreibern | OFFEN (Testnet-Leitfaden Stufe 3) |
| D (v22) | Pi/Dell physisch, 7 Tage | HW |
