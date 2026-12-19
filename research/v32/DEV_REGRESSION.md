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

## GitHub-Abnahme · BASE-001b und TODO-001b

Auf `07b4a61` hat GitHub die Jobs `test`, `full`, `image` und `tla`
erfolgreich ausgeführt. Der schnelle Job umfasst v19–v26, v28, v31, Heal
und Field sowie PQ-Interop und die v19-End-to-End-Abnahme. Der ausführliche
Job sammelt unter `tests` die Legacy- und aktuellen Suiten einschließlich
v32 und TODO. Sein Filter lässt ausschließlich v19, v20 und v21 aus, die
im schnellen Job laufen. Beide Jobs installieren `v31-lab`.

Der separate TODO-Workflow war in PR #8 von `dev` nach `main` und beim
Push von `b47f7d4` auf `dev` erfolgreich. Die Selbsttests prüfen zusätzlich
die Merge-Base- und Push-Basis-Auswahl sowie die sichtbare Warnung bei
unbekannter Basis. Der Branchschutz bleibt eine externe Administration.

- [GitHub-Testlauf auf 07b4a61](https://github.com/PondSec/omunta/actions/runs/50266627477)
- [TODO-Workflow in PR #8](https://github.com/PondSec/omunta/actions/runs/50160090130)
- [TODO-Workflow beim Push auf dev](https://github.com/PondSec/omunta/actions/runs/50271693526)

## Zwischenregression nach Genesis- und Skalierungsarbeiten

Der saubere Quellstand `1e00f7c84b040bb820122ff8f92cb4c446450a32`
lief mit Python 3.12 und vier pytest-Workern. Von 2.028 Fällen bestanden
2.027. Der ENOSPC-Test übersprang den Lauf, weil der Host keinen begrenzten
tmpfs-Mount zuließ. Laufzeit 1.180,20 s. Die v19-End-to-End-Abnahme bestand
30 von 30 Schritten in 113 s. Beide Manifeste, TODO-Inhalt und Git-Whitespace
wurden auf derselben Revision geprüft.

Ein früherer Lauf auf `4b30c8a` endete bei 2.001 bestandenen Fällen, einem
Skip und einem fehlerhaften Profiltest. Die feste Testauswahl erkannte das
AQ7-Stapelprofil noch als Dual-Profil. Der übernommene Commit `3d07168`
prüft die Geometrie aller registrierten AQ7-Profile.

## Zwei spätere CI-Fehler

Auf `402fd20` schlug der ausführliche Job beim AQ7-Profiltest fehl.
Die Testliste erwartete zwei Profile und war nach der Aufnahme von
`v32-pocc` veraltet. Die Korrektur nutzt die gemeinsame Profilliste.
Auf `7bb05dc` bestanden anschließend alle vier GitHub-Jobs.

Auf `1fcf81f` erreichte beim Legacy-PoEA-Polling der Nachweis aus Schritt 0
den letzten Knoten vor dem ersten zertifizierten Datensatz. Die lokale
Quarantäne war bereits aktiv, der Ledger noch auf Schritt 0. Der Test
beendete das Warten beim ersten Ereignis. Er wartet nun innerhalb der
bestehenden Frist auf beide Ereignisse und prüft nach dem Neustart weiterhin
sowohl Quarantäne als auch Ledgerhöhe.

- [Profiltest auf 402fd20](https://github.com/PondSec/omunta/actions/runs/50341333873)
- [Grüner Lauf auf 7bb05dc](https://github.com/PondSec/omunta/actions/runs/50343788996)
- [Legacy-Polling auf 1fcf81f](https://github.com/PondSec/omunta/actions/runs/50340377970)

## Zwischenregression nach dem Recovery-Nachlauf

Der archivierte Commit `c3c2c1117da90d0dbd4f2cb6d4be26e861966615`
sammelte 2.063 Fälle im vollständigen pytest-Lauf mit drei Workern.
In 820,72 s bestanden 2.061 Tests. Der tmpfs-ENOSPC-Test übersprang
mangels Mount-Rechten. In
`tests/v32/test_pocc_multiprocess.py::test_global_window_through_the_registry`
erreichte im gemeinsamen Bandbreitenfenster eine von vier Identitäten
hinter demselben Uplink eine Einheit. Der Test erwartete null. Der
spätere Test der aggregierten Rate wurde in diesem Lauf deshalb nicht
ausgeführt. Das Ergebnis ist unter BASE-001i verfolgt.

Auf dem neueren `3a730f5` mit POCC-002a bestanden alle fünf Fälle
derselben Testdatei im gezielten Nachlauf in 63,55 s. Das Ergebnis reicht
für die separate Prüfung dieser Revision. Eine vollständige Regression
unter vergleichbarer Last steht für sie aus.

Die separat ausgeführte v19-Abnahme auf dem archivierten `c3c2c11`
bestand alle 30 Schritte in 84 s. Quellmanifest mit 1.982 Dateien,
Heal- und Forschungsprüfsummen, TODO-Prüfung sowie Git-Whitespace waren
auf diesem Stand gültig.

## Gesamtlauf mit POCC-002a

Auf `50ed506` liefen 2.081 Fälle auf drei Workern in 1.126,34 s.
2.079 waren erfolgreich. Der begrenzte tmpfs konnte weiterhin nicht
eingehängt werden. Ein PoCC-Fall schlug erneut fehl. In
`test_global_window_through_the_registry[inflate-sybil]` erreichte
eine der vier Identitäten eine Einheit. Die anderen beiden Varianten
desselben Tests bestanden. Auch in diesem Lauf stoppte der betroffene
Test vor der Auswertung des aggregierten Durchsatzes.

Ein Median aus drei Meldungen liegt bei höchstens einem fehlerhaften
Prüfer zwischen den beiden ehrlichen Messwerten. Diese Eigenschaft setzt
keine Aufteilung eines gemeinsamen Uplinks auf einzelne Verbindungen
voraus. Für die beobachtete Einzelzuteilung sind Verteilung der
gemessenen Raten, Reserve zur Schwellgrenze und aggregierter Durchsatz
noch getrennt zu erfassen. Der Fehlschlag bleibt offen.

Die v19-End-to-End-Abnahme auf derselben archivierten Revision bestand
alle 30 Schritte in 73 s. TODO, Quellmanifest, Heal- und
Forschungsprüfsummen sowie Git-Whitespace waren gültig.

## BASE-001i / POCC-002a – gezielter Nachlauf nach f6fa30f

Vier konkurrierende CPU-Lastprozesse bei vier CPU-Kernen laut Quota. Vor dem Umbau
bestanden bei getrennten Fenstern nur drei von vier Identitäten. Mit FIFO ohne
Nachholen fielen unter paralleler Last auch ehrliche Teilnehmer aus (A meldete
3,355 / 3,355 / 3,318 Mbit/s). Das erklärt den historischen Fall auf 50ed506 nicht.

Jetzt reserviert jeder Datenblock einmal einen Sendeplatz am gemeinsamen Uplink.
Nach Scheduler-Pausen darf das Relay höchstens 50 ms Zeitguthaben anrechnen. Die
Prüfer nutzen denselben monotonen Zeitursprung. Der Sender hat genug Daten für
die gesamte Sendedauer bei 1,02 B0. Die Tests verwenden 1 s Vorlauf und 5 s Messzeit
wie das Laborwerkzeug. Die Toleranz bleibt 30 ‰. Nachlauf unter CPU-Last mit
`python -m pytest -q -s 'tests/v32/test_pocc_multiprocess.py::test_global_window_through_the_registry[inflate-sybil]'`.

[Messung in bit/s](sybil/inflate-sybil.json). Die erste Meldung je Sybil-Gruppe wurde
mit 20 multipliziert. Bei 3,880 Mbit/s Schwelle lag der höchste C-Median bei
2,536 Mbit/s. A, B1 und B2 erhielten je eine Einheit, alle C und D null. Summe der
unverfälschten Einzelmediane 7,805 Mbit/s, aus den drei Empfängern zusammen rund
8,002 Mbit/s. Die beiden Größen müssen nicht übereinstimmen. Beide werden vor den
Einheiten geprüft. Das ist ein Loopback-Lauf, kein WAN- oder Gesamtsuitenbeleg.

## BASE-001i / POCC-002a – Wiederholung mit kurzem Fenster

[24 Loopback-Messungen](sybil/relay-skew.json), sechs Paare je Vergleich
mit wechselnder Reihenfolge, paralleler Testlast und zwei CPU laut Quota.
In `tools/v32/pocc_multiprocess.py` auf 50ed506 (old) und 23c2f55
(pocc_multiprocess) jeweils
`run(default_scenario(), b0=4000000, lead=0.5, window=2)` ausführen.
Im zweiten Vergleich zweimal 23c2f55 verwenden, dabei nur in einer Variante
in jedem gestarteten Relay die Klasse Bucket aus 50ed506 einsetzen
(old-bucket gegenüber fifo).

Jede Spalte enthält drei hochgerechnete Meldungen zu einer Identität.
Erste Meldung mit 20 multiplizieren und Median bilden. Im alten Code
überschritten zwei von sechs Fenstern 3.880.000 bit/s. In Paar 3 stieg der
C3-Median von 1.941.504 auf 3.919.872 bit/s bei einer physischen Gesamtrate
(Summe aller Einträge geteilt durch drei) von 8.011.776 bit/s.
`python -m pytest -q tests/v32/test_pocc_multiprocess.py -k replay`
prüft beide Zuteilungen. In beiden Reihen mit aktuellem FIFO lag der höchste
überhöhte Median bei 2.211.840 bit/s. Allein der Austausch des Verteilers
hob das Maximum auf 3.870.720, noch unter der Schwelle. Der Wettlauf um
Tokens verstärkt die Ungleichverteilung. Eine alleinige Ursache des
ursprünglichen Fehlers lässt sich daraus nicht ableiten. FIFO steuert den
Laborablauf. Ein echter Sender kann eine Verbindung bevorzugen.

## 2026-12-19 · Registry-Ergebnisse unter paralleler Last

[Empfängerraten und Zuteilungen](sybil/registry-runs.json) aus drei Läufen
von `python -m pytest -qs tests/v32` und einem isolierten Lauf von
`tests/v32/test_pocc_multiprocess.py`. Je Lauf nutzten drei Meldevarianten
dasselbe Messfenster. Alle zwölf Zuteilungen stimmten überein.
A, B1 und B2 erhielten je eine Einheit, C1–C4 und D1–D3 null.
Die physische C-Rate betrug in allen vier Fenstern 8.000.305,67 bit/s.
Die Summen der C-Mediane lagen zwischen 7.992.114 und 8.001.944 bit/s.

Im mittleren Lauf scheiterten die Heal-Prüfsummen und ein k18-Zugriff über
das Dateiende. Die betroffenen Tests bestanden nach den Korrekturen.
Im letzten Lauf bestanden 395 Tests. Während der Tests änderte sich der
Arbeitsbaum. Die Revision bezeichnet den jeweiligen Startstand.
Repositoryweite Regression und WAN-Prüfung bleiben offen.
