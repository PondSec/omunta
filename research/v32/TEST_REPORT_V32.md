# Testbericht v0.32-Arbeitsliste (BASE-001d)

Stand: 2026-12-17. **Gemessener Code-Stand: Commit `32e839b`** auf Branch `dev-todo`. Spätere Commits
ändern nur `TODO.md`, `docs/v32/`, `research/v32/` und die Manifeste (keine Code- oder Testdatei).

| Prüfung | Befehl | Ergebnis |
|---|---|---|
| Gesamtsuite | `LD_LIBRARY_PATH=/tmp/openssl35/lib python -m pytest -q -n 4 -p no:cacheprovider tests` | **1.775 bestanden, 0 fehlgeschlagen, 0 Fehler, 1 übersprungen**, 0 abgebrochen, 0 nicht gestartet; 14 min 36 s |
| übersprungen | `tests/v31/test_space_tickets.py` | chiapos nicht installiert (optionale Abhängigkeit `.[v31-lab]`) |
| e2e-Abnahme | `python tools/v19/e2e_acceptance.py --report …` | **30/30** in 81 s ([e2e-acceptance.md](e2e-acceptance.md)) |
| Quellmanifest | `git archive HEAD \| tar -x -C /tmp/export && python tools/v20/manifest.py verify /tmp/export` | OK, 1.735 Dateien |
| Heal-Prüfsummen | `sha256sum -c HEAL-SHA256SUMS` | OK (Zeile `src/omunta/heal/geometry.py` bewusst neu, SCALE-001c) |
| Leerzeichen | `git diff --check origin/dev..HEAD` | OK |
| TODO | `make todo-check`, `tools/todo/todo_check.py diff --base origin/dev` | OK |
| nicht gelaufen | `make v19-tla` (Java/TLC nicht installiert), `make v19-interop` und Images (kein Docker), GitHub-Actions (kein Push) | ungeprüft in diesem Auftrag |

Umgebung: Linux x86_64 (Ubuntu 24.04 Container), 4 CPU, 15 GiB RAM, Python 3.13.18,
pyca `cryptography` 50.0.1 (OpenSSL 4.0.3) für `omunta`, OpenSSL 3.5.4 (selbst gebaut, SHA-256 der Quelle
geprüft) als libcrypto für `omunta_legacy` und das libcrypto-Backend, numpy 2.x, scipy, networkx, pytest-xdist.

Vergleich zur Baseline ([BASELINE.md](BASELINE.md)): 1.237 → 1.775 bestanden. Die Differenz besteht aus
den 431 umgebungsbedingten Ausfällen der Baseline (jetzt grün), zwei zuvor nicht gesammelten v31-Modulen
und 80 neuen Tests (30 in `tests/todo`, 50 in `tests/v32`). Der einmalige Fehlschlag aus dem Nachlauf
(BASE-001f) trat nicht erneut auf.
