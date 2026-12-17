# BASE-001d · Integrationsprüfung auf dev

Linux x86_64, vier CPU, Python 3.12.14, OpenSSL 3.5.7, cryptography 50.0.0,
pytest 9.0.2, pytest-xdist 3.9.0, chiapos 2.0.12. Private Testnetze und
synthetische Daten. Keine Aussage über WAN oder produktive Sicherheit.

| Stand | bestanden | fehlgeschlagen | Fehler | übersprungen | Sekunden |
|---|---:|---:|---:|---:|---:|
| f0db8da | 1864 | 1 | 0 | 1 | 959,69 |
| Nachlauf ab cdc0cd0 | 1865 | 2 | 2 | 1 | 1094,86 |
| 12a4527 | 1873 | 0 | 0 | 1 | 1077,47 |

Der Nachlauf dient nur der Diagnose. Währenddessen kamen Änderungen hinzu.
Der erste Lauf zeigte die falsche Positionsannahme im v28-Profiltest.
Sieben Heal-Prüfsummen waren unabhängig davon veraltet. Im Nachlauf senkte
der native Plotter das harte und weiche Dateilimit von 16384 auf 600.
Zwei Worker erschöpften ihre Deskriptoren, SQLite und temporäre Verzeichnisse
waren betroffen. Seit 7361736 erstellt ein Kindprozess die Plots und die
Tests prüfen das unveränderte Limit. Auf 12a4527 blieben alle vier Worker
bei 16384. Der Endlauf umfasst alle 1874 gesammelten Fälle.

Einziger Skip war test_real_enospc_on_bounded_tmpfs in tests/v22/test_diskguard.py.
Auch im separaten Benutzer- und Mount-Namensraum konnte das 1-MiB-tmpfs nicht
eingehängt werden. Auf einer isolierten Linux-Testmaschine mit Mount-Rechten
diesen Test einzeln wiederholen. Niemals das Host-Dateisystem füllen.

E2E auf f0db8da und 12a4527 jeweils 30/30 (84 bzw. 88 s). Beim Ausgangslauf
auch PQ-Interop libcrypto zu pyca und zurück erfolgreich. Quellmanifest
12a4527 mit 1805 Dateien geprüft. Kein Mainnet, kein Merge.

## Reproduktion in der Cloud

Im bestehenden Checkout den zu prüfenden Commit mit git rev-parse HEAD festhalten.

~~~bash
set -eo pipefail
cd /workspace/omunta
source /workspace/venv/bin/activate
pip check
make todo-check
python tools/todo/todo_check.py diff --base f0db8da
git diff --check f0db8da HEAD
sha256sum --quiet -c HEAL-SHA256SUMS
d=$(mktemp -d)
git archive HEAD | tar -xf - -C "$d"
python tools/v20/manifest.py verify "$d"
OPENBLAS_NUM_THREADS=1 python -m pytest -n 4 -q tests --junitxml=/tmp/final.xml --durations=10
python tools/v19/e2e_acceptance.py --report /tmp/final-e2e.md
~~~

Die verbindliche Wiederaufnahme steht in [TODO.md](../../TODO.md).
