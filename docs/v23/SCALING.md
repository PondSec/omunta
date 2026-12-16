# Kontrollierte Kurzläufe mit 32 und 64 Guardians

Die Testumgebung begrenzt die CPU per cgroup auf vier Kerne. Native
Prozesse in getrennten Loopback-Gruppen, OpenSSL 3.5.7, eine Aufgabe,
15 Sekunden pro Slot, nominell 65 Sekunden je Lauf. Die Stichproben
nutzen RPC. Ausbleibende Antworten werden getrennt gezählt. Der Ablauf
schließt die Testprozesse auch bei Abbruch. Die gemessenen Antworten
belegen keine vollständige Historie aller Teilnehmer.

| Code | Routing | Guardians + Full Node | Antworten am Ende | Schritt der antwortenden Prozesse | maximaler Loop-Lag s |
|---|---|---:|---:|---:|---:|
| f848553 | Flood | 64 + 1 | 49 | 0 | 6,903 |
| 4ca6ca7 | Leader und Beobachter, optional | 32 + 1 | 30 | 2 | 8,397 |
| 4ca6ca7 | Leader und Beobachter, optional | 64 + 1 | 49 | 0 | 4,224 |

In keinem der drei Fälle wurde gemeinsamer Schritt 2 aller Teilnehmer
innerhalb des Messfensters beobachtet. Wo RPC antwortete, wurden keine
verschiedenen Köpfe auf gleicher Höhe gesehen. Die Ausgangsdaten für
kleinere Größen und den vorherigen 32er-Langlauf stehen in
[SCALING.md für v0.22](../v22/SCALING.md). Für 32 gibt es in diesem
Checkpoint keinen A/B-Kurzlauf mit identischer Last und Flood. Eine
kleinere Loop-Lag-Beobachtung bei 64 ist kein Beleg dafür, dass der
Engpass behoben wurde. Prepare und Precommit können bei direktem Pfad
weniger Broadcasts erzeugen. Commit, QC und NewView bleiben die
wesentlichen Verbraucher und wurden bewusst nicht umgebaut.
Drei Wiederholungen mit Zahlungsverkehr, vier Aufträgen wo zulässig,
Beobachtung aller Ledger und Ausfällen bleiben offen.

~~~sh
python tools/v22/scale.py --base 25300 --sizes 64 --tasks 1 --window 65 \
  --output /pfad/scale64-baseline.jsonl
python tools/v22/scale.py --base 25700 --sizes 32 64 --tasks 1 --window 65 \
  --targeted-votes --output /pfad/scale-targeted.jsonl
~~~

Verifizierte Rohdaten stehen in research/v23/scale64-baseline-f848553.jsonl
und research/v23/scale-targeted-4ca6ca7.jsonl. Der Cloud-Host ist keine
Messung auf dem i5-9500 oder Raspberry Pi. Die vorhandenen v0.22-Werkzeuge
für Zielhardware und Dauerlauf stehen weiter in tools/v22/hwbench und
tools/v22/soak_runner.py.
