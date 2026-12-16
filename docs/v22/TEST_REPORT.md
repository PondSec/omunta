# Testbericht v0.22 (Omunta)

Umgebung: Cloud-Container, 4 vCPU, 15 GiB RAM, overlay-Dateisystem, Python 3.13, cryptography 50.0.0, OpenSSL 3.5.4 unter `/opt/openssl35` (`LD_LIBRARY_PATH`). Keine Messung auf Dell, Proxmox oder Raspberry Pi. Auf Wunsch wurden nach dem letzten Skalierungslauf keine weiteren Tests gestartet.

## Was ausgeführt wurde

| Prüfung | Stand des Codes | Ergebnis | Beleg |
|---|---|---|---|
| Baseline `dev` 968f000, ganze Suite | vor v0.22 | 697 bestanden, 50 fehlgeschlagen, 43 Fehler, alle durch fehlendes numpy/networkx und System-OpenSSL < 3.5 in der Umgebung. Nach deren Installation bestanden v19–v21 ohne Fehler | Abschnitt 0, PROGRESS.md |
| Ganze Suite `pytest tests` | nach der Umbenennung (3997ba4), Arbeitsverzeichnis | **856 bestanden**, 0 fehlgeschlagen, 307 s | dieser Bericht |
| Neue Tests `tests/v22` | 3997ba4 | in der Suite enthalten: storage 8, diskguard 5 (davon echter ENOSPC auf 1-MiB-tmpfs), fragments 8, migration 3, snapshot 9, bootstrap 8, dynamic_accounts 4, research_models 16, reward_diagnosis 2, safety_halt 3 | `tests/v22/` |
| Speicherlabor 4+28, 15 s, 20 min, drei Läufe (legacy, kompakt, final) | vor der Umbenennung | gleiche Historie −49 %, Laborwachstum −52 % | STORAGE.md, `research/v22/storage-15s-*.json` |
| Beitrittslabor N01–N05 | vor der Umbenennung und vor dem Persistenz-Fix für Meldungen | 5/5 bestanden, 0 DNS-Anfragen, erste Zahlung 0,59 s nach Sync | `research/v22/join-n01-n05-pre-rename.json` |
| Skalierung 4–32 Guardians | nach der Umbenennung | bis 25 stabil (36/36 Schritte, kein Fork), 32 mit 15–16 Schritten | SCALING.md |

## Was nicht ausgeführt wurde (offen)

- Regression aus einem **sauberen Export** (`git archive`) und der 30-Schritte-Prozesslauf `tools/v19/e2e_acceptance.py`. Die 856 Tests liefen im Arbeitsverzeichnis.
- N07 (28 gleichzeitige Beitritte) und N08 (Beweisverteilung mit Peerausfall) sind implementiert (`tools/v22/join_lab.py`), aber nicht gelaufen. G04–G07 stützen sich deshalb auf die bestehenden Unit- und v0.21-Labortests.
- Beitrittslabor nach der Umbenennung und nach dem Persistenz-Fix.
- 300-s-Speicherlauf. Die 300-s-Prognose ist aus der Messung je Schritt hochgerechnet.
- 64 Guardians, vier parallele Aufgaben, Gegenlauf mit geteilter IP, drei Wiederholungen je Größe.
- Hardwarebenchmark (`tools/v22/hwbench`) und Browserläufe mit QR-Zahlung.
- Sieben-Tage-Test. Der Container ist kurzlebig. Runner: `tools/v22/soak_runner.py`.

## Startbefehle

```sh
python3.13 -m venv .venv && . .venv/bin/activate && pip install -c constraints-dev.txt -e .
python -m pytest -q tests                                     # ganze Suite
python tools/v19/e2e_acceptance.py                             # 30 Prozessschritte
python tools/v22/join_lab.py --output research/v22/join.json   # N01–N05, N07, N08
python tools/v22/storage_lab.py --minutes 20 --output research/v22/storage.json
python tools/v22/scale.py --sizes 4 7 10 16 25 32 --window 540 --output research/v22/scale.jsonl
```
