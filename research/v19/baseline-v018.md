# Baseline: the unchanged v0.18 test suite (run during v0.19 integration)

Purpose: establish what the imported v0.18 research code does before any
v0.19 change. These results are **not** evidence for the v0.19 protocol; the
v0.19 code lives in `src/c3t/` and has its own tests (`tests/v19/`).

Environment: Docker `python:3.13-slim-trixie` (OpenSSL 3.5.9), the v0.18
`[research]` extras, **without libsodium** (the Debian apt mirrors were not
reachable from the build sandbox, so `libsodium-dev` could not be installed).
Command: `python -m pytest -q` over `tests/` (v0.18 only).
Full log: [`baseline-v018-pytest.log`](baseline-v018-pytest.log).

**Result: 600 passed, 48 failed, 32 errors in 200 s.**

| File | Failed / errors | Cause (from the log) |
|---|---:|---|
| `tests/test_continuity.py` | 42 failed | libsodium runtime required for sealing/anchoring |
| `tests/test_security.py` | 2 failed, 32 errors | libsodium runtime required (key domains, zeroization, fixtures) |
| `tests/test_process_crash.py` | 4 failed | depends on the same libsodium-backed continuity store |

No failure was caused by ML-DSA/ML-KEM, by the v0.19 code or by the renamed
entry points. With `libsodium-dev` installed (as the original GitLab CI does)
these suites are expected to run; this was not re-verified here.
