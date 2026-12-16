# Skalierung v0.22: Warum 32 Guardians scheitern

Messung: `tools/v22/scale.py --sizes 4 7 10 16 25 32 --window 540 --ip distinct --tasks 1`, ein frisches Netz je Größe, streng nacheinander. 15-s-Runden, eine Full Node, eigene 127.x-Adresse je Prozess. Cloud-Container mit **4 vCPU**, 15 GiB RAM. Rohdaten: `research/v22/scale-distinct.jsonl` (nach der Umbenennung), `scale-pre-rename-distinct.jsonl` (4 und 7 vor der Umbenennung, gleiche Werte).

| Guardians | Schritte (min/max) nach 540 s | Forks | CPU-Kerne belegt | Auslastung | Verbindungen min/Ø | Signaturprüfung s je Guardian | max. Loop-Lag s | verworfene Sendungen | View-Wechsel | erster gemeinsamer Schritt 2 |
|---|---|---|---|---|---|---|---|---|---|---|
| 4 | 36/36 | 0 | 0,04 | 1 % | 4/4 | 0,18 | 0,03 | 0 | 0 | 30 s |
| 7 | 36/36 | 0 | 0,10 | 3 % | 7/7 | 0,40 | 0,13 | 0 | 0 | 30 s |
| 10 | 36/36 | 0 | 0,25 | 6 % | 10/10 | 0,81 | 0,42 | 0 | 0 | 30 s |
| 16 | 36/36 | 0 | 0,92 | 23 % | 16/16 | 1,75 | 1,14 | 0 | 0 | 32 s |
| 25 | 36/36 | 0 | 2,33 | 58 % | 16/21,8 | 3,00 | 2,53 | 6 | 0 | 46 s |
| 32 | **15/16** | 0 | 3,88 | **97 %** | 16/24 | 3,67 | **3,99** | **199.877** | **627** | 56 s |

Jeweils ein Lauf je Größe. Das Ziel „drei Läufe mit je ≥ 30 Schritten" ist damit **nicht** erfüllt. Bis 25 Guardians liefen alle Prozesse mit identischem Kopf und ohne View-Wechsel.

## Ursache bei 32

1. **CPU-Sättigung des Testhosts**: 33 Prozesse auf 4 vCPU, 97 % Auslastung. Der Event-Loop-Lag steigt auf 4 s. Damit laufen Leader-Timeouts ab und es kommt zu 627 View-Wechseln. Der Fortschritt sinkt von 36 auf 15–16 Schritte, aber es entsteht kein Fork und keine Sicherheitsverletzung.
2. **Duplikatflut**: Bei 32 Guardians sind 95,5 % der empfangenen Stimmen Duplikate (1.532.769 von 1.604.233), bei `newview` 94,8 %. Jede Stimme wird von jedem Peer weitergeleitet, die Last wächst also quadratisch. Die Sendewarteschlangen verwerfen 199.877 Nachrichten (Backpressure greift).
3. Die Signaturprüfung selbst ist nicht der Engpass (3,7 s CPU je Guardian in 540 s). Bereits geprüfte, exakt gleiche Nachrichten werden dedupliziert.
4. Nach Codeanalyse blockiert der v0.21-Aufbau mit einer gemeinsamen Loopback-IP zusätzlich Verbindungen über das öffentliche Limit von 8 je IP. Das ist eine Hypothese und wurde nicht gemessen: Der geplante Gegenlauf mit geteilter IP entfiel auf Wunsch. In den Läufen hier hatte jeder Prozess eine eigene Adresse.

Es handelt sich also um Hostkapazität plus quadratische Weiterleitung, nicht um einen Konsensstillstand. Quoren und Zeitlimits wurden nicht verändert.

## Nächste Schritte (nicht umgesetzt)

- Stimmen nicht fluten, sondern direkt an den Leader bzw. das Quorum senden und nur QCs weiterleiten (O(n) statt O(n²)).
- Priorisierte Warteschlangen: `proposal`/`qc` vor `vote` vor `newview`.
- Messung auf dem Dell (6 vCPU) und mit mehreren Hosts; 64 Guardians und vier parallele Aufgaben stehen noch aus.
