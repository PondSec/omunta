# Test report v0.32 work list (BASE-001d)

*English version of [TEST_REPORT_V32.md](TEST_REPORT_V32.md). If the two differ, the German file is the reference.*

State: 2026-12-17. **Measured code state: commit `32e839b`** on branch `dev-todo`. Later commits only change
`TODO.md`, `docs/v32/`, `research/v32/` and the manifests (no code or test file).

| Check | Command | Result |
|---|---|---|
| Full suite | `LD_LIBRARY_PATH=/tmp/openssl35/lib python -m pytest -q -n 4 -p no:cacheprovider tests` | **1,775 passed, 0 failed, 0 errors, 1 skipped**, 0 aborted, 0 not started; 14 min 36 s |
| skipped | `tests/v31/test_space_tickets.py` | chiapos not installed (optional dependency `.[v31-lab]`) |
| e2e acceptance | `python tools/v19/e2e_acceptance.py --report …` | **30/30** in 81 s ([e2e-acceptance.md](e2e-acceptance.md)) |
| Source manifest | `git archive HEAD \| tar -x -C /tmp/export && python tools/v20/manifest.py verify /tmp/export` | OK, 1,735 files |
| Heal checksums | `sha256sum -c HEAL-SHA256SUMS` | OK (line `src/omunta/heal/geometry.py` deliberately new, SCALE-001c) |
| Whitespace | `git diff --check origin/dev..HEAD` | OK |
| TODO | `make todo-check`, `tools/todo/todo_check.py diff --base origin/dev` | OK |
| not run | `make v19-tla` (Java/TLC not installed), `make v19-interop` and images (no Docker), GitHub Actions (no push) | unchecked in this assignment |

Environment: Linux x86_64 (Ubuntu 24.04 container), 4 CPUs, 15 GiB RAM, Python 3.13.18, pyca `cryptography` 50.0.1
(OpenSSL 4.0.3) for `omunta`, OpenSSL 3.5.4 (self-built, SHA-256 of the source checked) as libcrypto for
`omunta_legacy` and the libcrypto backend, numpy 2.x, scipy, networkx, pytest-xdist.

Comparison with the baseline ([BASELINE.md](BASELINE.md)): 1,237 → 1,775 passed. The difference consists of the 431
environment-related failures of the baseline (now green), two previously uncollected v31 modules and 80 new tests (30
in `tests/todo`, 50 in `tests/v32`). The one-off failure from the follow-up run (BASE-001f) did not recur.
