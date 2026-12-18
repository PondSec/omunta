# Baseline before the changes (BASE-001a)

*English version of [BASELINE.md](BASELINE.md). If the two differ, the German file is the reference.*

State: 2026-12-17, commit `c8bac69` (`origin/dev`, identical content to `main` after PR #7).

| Item | Value |
|---|---|
| Platform | Linux x86_64 (Ubuntu 24.04 container), 4 CPUs, 15 GiB RAM |
| Python | 3.13.18 (venv `/tmp/ov`) |
| System OpenSSL | 3.0.13 (too old for the legacy package `omunta_legacy`, which needs libcrypto ≥ 3.5) |
| PQ backend | pyca `cryptography` 50.0.1 with OpenSSL 4.0.3 (`classical_fallback: False`) |
| Packages | `pip install -e '.[test]' pytest-xdist`, without numpy/scipy/networkx/chiapos |
| Command | `python -m pytest -q -n 3 -p no:cacheprovider tests -rs --junitxml=…` |
| Run time | 15 min 01 s (wall), 19 min 21 s user |

## Result

| Category | Count |
|---|---:|
| passed | 1,237 |
| failed | 165 |
| errors (setup/collection) | 266 |
| skipped | 1 (`tests/v31/test_space_tickets.py`, chiapos missing) |
| aborted | 0 |
| not started | 2 modules (collection errors `tests/v31/test_storage_market.py`, `tests/v31/test_vault.py`: numpy missing) |

## Causes (all environment, no code regression shown)

| Cause | Cases | Affected suites |
|---|---:|---|
| `OpenSSL 3.5+ (3.x) required, no fallback` (legacy package uses the system libcrypto) | 264 errors + 36 failures | `tests/test_*.py` (v0.9–v0.18) |
| `No module named 'numpy'` | 129 failures + 2 collection errors | `tests/v26` (85), `tests/test_resilience.py` (46), `tests/v31` |

The current suites v19–v25, v28, heal and field ran completely green. Follow-up run with OpenSSL 3.5.4 and research
dependencies: see [TEST_REPORT_V32.en.md](TEST_REPORT_V32.en.md).
