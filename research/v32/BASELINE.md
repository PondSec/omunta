# Baseline vor den Änderungen (BASE-001a)

Stand: 2026-12-17, Commit `c8bac69` (`origin/dev`, identischer Inhalt wie `main` nach PR #7).

| Punkt | Wert |
|---|---|
| Plattform | Linux x86_64 (Ubuntu 24.04 Container), 4 CPU, 15 GiB RAM |
| Python | 3.13.18 (venv `/tmp/ov`) |
| System-OpenSSL | 3.0.13 (zu alt für das Legacy-Paket `omunta_legacy`, das libcrypto ≥ 3.5 verlangt) |
| PQ-Backend | pyca `cryptography` 50.0.1 mit OpenSSL 4.0.3 (`classical_fallback: False`) |
| Pakete | `pip install -e '.[test]' pytest-xdist`, ohne numpy/scipy/networkx/chiapos |
| Befehl | `python -m pytest -q -n 3 -p no:cacheprovider tests -rs --junitxml=…` |
| Laufzeit | 15 min 01 s (wall), 19 min 21 s user |

## Ergebnis

| Kategorie | Anzahl |
|---|---:|
| bestanden | 1.237 |
| fehlgeschlagen | 165 |
| Fehler (Setup/Collection) | 266 |
| übersprungen | 1 (`tests/v31/test_space_tickets.py`, chiapos fehlt) |
| abgebrochen | 0 |
| nicht gestartet | 2 Module (Collection-Fehler `tests/v31/test_storage_market.py`, `tests/v31/test_vault.py`: numpy fehlt) |

## Ursachen (alle Umgebung, keine Code-Regression nachgewiesen)

| Ursache | Fälle | betroffene Suiten |
|---|---:|---|
| `OpenSSL 3.5+ (3.x) required, no fallback` (Legacy-Paket nutzt System-libcrypto) | 264 Fehler + 36 Fehlschläge | `tests/test_*.py` (v0.9–v0.18) |
| `No module named 'numpy'` | 129 Fehlschläge + 2 Collection-Fehler | `tests/v26` (85), `tests/test_resilience.py` (46), `tests/v31` |

Die aktuellen Suiten v19–v25, v28, heal, field liefen vollständig grün.
Nachlauf mit OpenSSL 3.5.4 und Forschungsabhängigkeiten: siehe [TEST_REPORT_V32.md](TEST_REPORT_V32.md).
