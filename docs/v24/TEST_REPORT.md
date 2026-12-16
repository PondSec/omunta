# Testbericht v0.24

Code-Stand der Prüfungen: `d7ecefb` (danach nur Dokumentation und Messdaten).
Umgebung: Cloud-Container, 4 vCPU, Python-venv, libcrypto OpenSSL 3.5.

| Revision | Prüfung | Ergebnis |
|---|---|---|
| b77a711 | Ausgangsregression | 1001 bestanden (`research/v24/regression-b77a711.txt`) |
| caad882 | volle Regression | 1038 bestanden |
| caad882 | Join-Lab N01–N08 nach echtem Guardian-Wechsel (`v24-open`, 8-s-Runden) | N01–N05, N07, N08 bestanden, Wechsel in 145 s (`research/v24/join-v24-handover.json`) |
| caad882 | GUI-Check DE/EN in Chromium | bestanden (`research/v24/gui-check.json`) |
| d7ecefb | volle Regression | **1038 bestanden in 412,9 s** |
| d7ecefb | v19 + v23 + v24 Suiten (nach Resend-Änderung) | 250 bestanden |
| d7ecefb | Verlustsimulation 0/3/5/10/20 %, 7 Guardians, 3 Seeds | 10 %: 40/40 Schritte in allen Seeds; 20 %: 1–30 (`research/v24/loss-compare.json`) |
| d7ecefb | Ökonomie-Simulation 10–100k Teilnehmer, exakte Jahresrechnung | Erhaltung und 54/46 exakt (`research/v24/economics.json`) |
| d7ecefb | native Matrix 4/7/10/16/25 ×3, 32 ×1 | 16/16 nachhaltig, ≈ 15,0 s/Schritt, 0 View-Wechsel, 0 Forks (`research/v24/native-matrix-v24-d7ecefb.jsonl`) |

## Nicht durchgeführt (auf Wunsch abgebrochen)

- native Matrix: 32 Guardians Wiederholung 2–3, 64 Guardians ×3, v23-Vergleich 32/64, Ausfallszenario 32/64;
- Join-Lab und GUI-Check auf `d7ecefb` (letzter erfolgreicher Lauf auf `caad882`);
- 128/256-Probe (nur Größenmodell in SCALING.md);
- Hardwaremessung (keine Zielhardware);
- Release-Paket (Bundle, Archiv, Checksummen): `sh tools/v24/package_release.sh <ziel>`.

Nachholen siehe SCALING.md Abschnitt 3.
