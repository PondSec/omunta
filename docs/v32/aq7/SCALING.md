# Skalierung 28 … 5 628 Sitze

Alle Signaturen sind vollständige ML-DSA-65-Signaturen (pyca cryptography 50, OpenSSL
4.0.2). Es gibt keinen klassischen Fallback, keine abgeschwächte Kryptografie und keine
vorgetäuschten kompakten Zertifikate. Messrechner: 4 vCPU, Linux x86_64, Python 3.13.18.
Werkzeuge: `tools/v32/scaling.py` und `tools/v32/process_aq7.py`. Rohdaten:
`research/v32/scaling/`.

## Grundgrößen (MEASURED)

Signieren 1,12 ms, Verifizieren 0,19 ms, Signatur 3 309 B, öffentlicher Schlüssel 1 952 B.

## Zertifikate (MEASURED)

| Sitze | T | Zertifikat | passt in 2 MiB | Verifizieren seq. | 4 Prozesse |
|---|---|---|---|---|---|
| 28 | 19 | 126 KB | ja | 4 ms | 22 ms |
| 308 | 206 | 1,37 MB | ja | 37 ms | 44 ms |
| 420 | 281 | 1,86 MB | ja | 58 ms | 52 ms |
| 560 | 374 | 2,48 MB | **nein** | 73 ms | 80 ms |
| 840 | 561 | 3,72 MB | nein | 104 ms | 83 ms |
| 5 628 | 3 753 | 24,9 MB | nein | 854 ms | 515 ms |

Die CPU ist nicht die erste Grenze. Selbst 3 753 Verifikationen dauern unter 1 s.

## Erste Grenzen in der Reihenfolge ihres Auftretens

| Grenze | ab Sitzen | Ursache |
|---|---|---|
| Lieferbelege je Runde | **196** | `delivery_task_bound`: Bei 196 Sitzen passt keine Lieferbestätigung mehr in die Rundengrenze; die Genesis wird abgelehnt („too many delivery receipts“). Schon bei 56 Sitzen sind nur 2, ab 84 nur 1 Aufgabe zulässig. |
| Zertifikat im 2-MiB-Rahmen | 560 (Leiterstufe; genau ab ≈ 316 Signaturen bei vollständigen Sitzsätzen) | MAX_WIRE = 2 MiB |
| Konfiguration (Schlüssel) im Rahmen | 560 | ebenso |
| Kollektor-Upload bei 5 Mbit/s in 60 s | 56 (Modell) | ein Kollektor sendet das ganze Zertifikat an alle |
| All-to-all-Upload bei 5 Mbit/s in 60 s | 2 800 (Modell) | N Stimmen an N Empfänger |

Die erste praktische Grenze ist **die Zahl der Lieferbelege bei 196 Sitzen**, nicht die
Kryptografie. Sie gehört zum Gesamtauftrag (SCALE-001b, SCALE-001f). Die Rahmengrenze ist
SCALE-001h.

## Epochen-Engine (MEASURED, ein Prozess, alle Sitze signieren)

| Sitze | alle signieren | verifizieren und anwenden |
|---|---|---|
| 28 | 0,06 s | 0,02 s |
| 84 | 0,38 s | 0,06 s |
| 196 | 1,37 s | 0,11 s |
| 308 | 2,63 s | 0,23 s |

Bei 308 Sitzen ist das Zertifikat aller Sitze 2,04 MB groß und liegt damit knapp unter dem
Rahmen. Die Engine selbst skaliert also bis 308. Sie läuft aber nicht im Netzwerk-Daemon.

## Echtes Mehrprozess-Netz (MEASURED)

`process_aq7.py` startet 7 · n omuntad-Prozesse plus einen Beobachter auf localhost mit
Profil `v32-adaptive-q7`.

**28 Sitze, Runde 15 s:**

| Phase | Ergebnis |
|---|---|
| Start bis Schritt 3 | 52 s |
| alle aktiv | Fortschritt (6 Schritte in 90 s) |
| h = 7 Ausfälle (Muster 3, 3, 1) | Fortschritt (5 Schritte in 90 s) |
| h + 1 = 8 Ausfälle (3, 3, 2) | Halt, alle auf demselben Schritt |
| ein Sitz zurück (wieder 7 Ausfälle) | **kein Fortschritt in 360 s + 90 s** |
| Übereinstimmung aller Knoten | ja, 16 Schritte identisch |
| CPU je Guardian | 1–4 % eines Kerns, RSS ≈ 103 MB |

Die Toleranz- und die Haltegrenze sind damit im echten Netz bestätigt. Die fehlende
Wiederaufnahme ist ein offener Lebendigkeitsbefund (TODO Q7-003b). Ein Vergleichslauf mit
dem Profil `v28-q7` klärt, ob er AQ7-spezifisch ist (Ergebnis in
`research/v32/scaling/process-q7-28-compare.json`, sobald verfügbar).

**56 Sitze und größer:** Bei 56 Sitzen müssen 57 Prozesse mit je ≈ 100 MB auf 4 vCPU laufen.
Das wurde in diesem Arbeitspaket nicht reproduzierbar durchgeführt und ist offen. Die
höchste **reproduzierbar stabile echte Mehrprozess-Konfiguration ist damit 28 Sitze**.
308 Sitze sind praktisch nicht lauffähig, weil die Lieferbelege ab 196 Sitzen die Genesis
verhindern (s. o.) und weil die Rahmengrenze erreicht ist.

## Modellierte Rundenlast (MODELLED)

Untere Schranken für Finalität bei 5 Mbit/s Upload: all-to-all 0,9 s (28) bis 188 s (5 628),
Gossip 3,3 s bis 1 603 s, Kollektor 16 s bis 674 915 s. Vollständige Tabelle:
research/v32/TABLES.md §5.
