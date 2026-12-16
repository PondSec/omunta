# Nächste Schritte nach v0.24

## Zuerst (vor einem Testnet mit Fremden)

1. **Erster echter Mehrpersonenlauf** nach
   [PRIVATE_TESTNET_GUIDE.md](PRIVATE_TESTNET_GUIDE.md): 2 Personen,
   danach ≥ 4, getrennte Rechner und Netze, ein vollständiger
   Guardian-Wechsel, Zahlungen mit wertlosen Coins.
2. **Hardware vor Ort messen**: `tools/v22/hwbench/bench.py` auf
   Pi Zero 2 W (Full Node), Pi 5 (Guardian), i5-9500; die Projektionen in
   [RESOURCE_REQUIREMENTS.md](RESOURCE_REQUIREMENTS.md) ersetzen.
3. **Entscheidung Wirtschaft** (Personenentscheidung, ändert
   Emissionsaufteilung, nicht die Emission): Full-Node-Anteil bei 0,31 %
   lassen oder Gewicht/Aufgabenzahl genesisfixiert anheben.

## Forschung (ungelöst)

| Problem | Stand | Ansatz |
|---|---|---|
| Sybil-resistente Zulassung ohne Identitätsprüfung | ungelöst | Kosten je Identität (Bandbreite, Speicherbeweise, Zeit), soziale Graphen mit begrenztem Vertrauen; keine verspricht Vollständigkeit |
| unverzerrbare Zufallsquelle für Sortition (Konzept C) | ungelöst | Schwellen-VRF/Commit-Reveal unter den Guardians; Abbruch-Bias analysieren |
| Supermehrheits-Veto (Konzept D) | entworfen, nicht implementiert | einmaliges Veto je Bewerbung mit Begründungscode |
| > 64 Guardians | gemessen bis 64, Modell darüber | Aggregation oder Komitees je Instanz; bei PQ-Signaturen ohne Aggregation bleibt O(n) Signaturen je Zertifikat |
| Paketverlust ≥ 10 % | kein Fortschritt in der Simulation | adaptive Timeouts, Pull für fehlende Votes |
| Speicher über Jahre | lineares Wachstum | regelmäßige attestierte Checkpoints, Archivknoten getrennt von Pruned-Knoten |
| NAT | nicht gelöst | Relays mit Ende-zu-Ende-Authentisierung |

## Technisch

- formale Prüfung der Kollektor- und Backup-Regel (TLA+ oder ähnliches);
- Auditor für beliebige `transitional_reward_percent`;
- reproduzierbarer Release-Build, SBOM, Signatur der Artefakte;
- Messung über mehrere Hosts (Latenz, Uhrabweichung).
