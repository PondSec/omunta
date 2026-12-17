# Testbericht v0.32 (AQ7/PoCC)

## Baseline (Ausgangsstand f33c73a)

Sauberer Worktree, Python 3.13.18, pyca cryptography 50.0.1 (OpenSSL 4.0.2), System-libcrypto
OpenSSL 3.5 über `LD_LIBRARY_PATH=/tmp/openssl35/lib`: **1 700 bestanden, 0 fehlgeschlagen,
1 461,9 s**. Ein erster Lauf ohne OpenSSL 3.5 scheiterte an der Umgebung. Details:
`research/v32/baseline/`.

## Neue Tests (tests/v32, dieser Thread)

| Datei | Tests |
|---|---|
| test_aq7_math.py | 35 |
| test_aq7_profile.py | 14 |
| test_reconfig.py | 12 |
| test_pocc.py | 11 |
| test_heal_vault.py | 7 |
| test_consensus_view.py | 2 |
| test_heal_planner_scale.py (Ergänzung AQ7) | 5 |

## Endstand

Siehe Abschnitt „Endlauf“ unten. Er wird nach dem Merge nach `dev` eingetragen.
