# Omunta v0.32 – Ergebnistabellen

Automatisch erzeugt von `tools/v32/report.py` aus den Rohdaten in `research/v32/`. Nicht von Hand bearbeiten.

## 1. AQ7-Parameter (COMPUTED, tools/v32/aq7_math.py)

| n | N | T | F | d | h | r | min. Blockade | min. Quorum | max. Nicht-Quorum | 2T−N | h ≥ F | d ungerade |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4 | 28 | 19 | 8 | 3 | 7 | 2 | 8 | 19 | 20 | 10 | nein | ja |
| 8 | 56 | 38 | 16 | 7 | 17 | 2 | 18 | 38 | 38 | 20 | ja | ja |
| 12 | 84 | 57 | 25 | 11 | 27 | 2 | 28 | 57 | 56 | 30 | ja | ja |
| 20 | 140 | 94 | 42 | 17 | 42 | 4 | 43 | 94 | 97 | 48 | ja | ja |
| 28 | 196 | 131 | 58 | 24 | 59 | 5 | 60 | 131 | 136 | 66 | ja | nein |
| 44 | 308 | 206 | 92 | 37 | 92 | 8 | 93 | 206 | 215 | 104 | ja | ja |
| 60 | 420 | 281 | 126 | 51 | 127 | 10 | 128 | 281 | 292 | 142 | ja | ja |
| 80 | 560 | 374 | 168 | 68 | 169 | 13 | 170 | 374 | 390 | 188 | ja | nein |
| 116 | 812 | 542 | 243 | 98 | 244 | 19 | 245 | 542 | 567 | 272 | ja | nein |
| 120 | 840 | 561 | 252 | 101 | 252 | 20 | 253 | 561 | 587 | 282 | ja | ja |
| 764 | 5348 | 3566 | 1604 | 642 | 1604 | 123 | 1605 | 3566 | 3743 | 1784 | ja | nein |
| 772 | 5404 | 3603 | 1621 | 649 | 1622 | 124 | 1623 | 3603 | 3781 | 1802 | ja | ja |
| 804 | 5628 | 3753 | 1688 | 676 | 1689 | 129 | 1690 | 3753 | 3938 | 1878 | ja | nein |

### Erschöpfende Prüfung über alle Zählvektoren

| n | N | Toleranz | min. Blockade | Formel | min. Quorum | Formel | max. Nicht-Quorum | Formel | Monotonie-Verletzungen |
|---|---|---|---|---|---|---|---|---|---|
| 4 | 28 | 7 | 8 | 8 | 19 | 19 | 20 | 20 | 0 |
| 8 | 56 | 17 | 18 | 18 | 38 | 38 | 38 | 38 | 0 |
| 12 | 84 | 27 | 28 | 28 | 57 | 57 | 56 | 56 | 0 |
| 16 | 112 | 34 | 35 | 35 | 75 | 75 | 77 | 77 | 0 |
| 20 | 140 | 42 | 43 | 43 | 94 | 94 | 97 | 97 | 0 |

### Geordnete Sitzvektoren (Produktion gegen 21-Gruppen-Referenz)

| n | Vektoren | Abweichungen | Permutationsverletzungen |
|---|---|---|---|
| 4 | 78125 | 0 | 0 |
| 8 | 4782969 | 0 | 0 |

Q7-Kompatibilität bei n=4: 78125 Vektoren, 0 Abweichungen zur v0.28-Regel.

Q7-Maximalität (Brute Force): 840 minimale Q7-Vektoren, 0 verletzende Paare, 0 kompatible Nicht-Q7-Vektoren.

### Maximalität für allgemeines n

| n | d | d ungerade | h | Budget 5d−h−1 | kompatible Nicht-AQ7-Profile | AQ7 eindeutig maximal |
|---|---|---|---|---|---|---|
| 4 | 3 | ja | 7 | 7 | 0 | ja |
| 8 | 7 | ja | 17 | 17 | 0 | ja |
| 12 | 11 | ja | 27 | 27 | 0 | ja |
| 16 | 14 | nein | 34 | 35 | 1537 | nein |
| 20 | 17 | ja | 42 | 42 | 0 | ja |

## 2. Risikobasierte Dimensionierung (COMPUTED, tools/v32/sizing.py)

157788 Wahlen in 30 Jahren. Union-Bound über alle Wahlen; gültig für jede Abhängigkeit zwischen Wahlen. Werte: kleinste stabile Sitzzahl pro Region n (N = 7n), ab der das Risiko für alle größeren untersuchten n unter der Schranke bleibt. „–“ heißt: im untersuchten Bereich n ≤ 804 nicht erreichbar.

| Fehleranteil f | 30-Jahres-Schranke ε | log10 Budget je Wahl | Schnitt-Garantie n (N) | Blockade n (N) | kontrolliertes Quorum n (N) |
|---|---|---|---|---|---|
| 1/100 | 1/100 | -7.20 | 4 (28) | 4 (28) | 4 (28) |
| 1/100 | 1/1000 | -8.20 | 4 (28) | 4 (28) | 4 (28) |
| 1/100 | 1/10000 | -9.20 | 4 (28) | 4 (28) | 4 (28) |
| 1/100 | 1/100000 | -10.20 | 4 (28) | 8 (56) | 4 (28) |
| 1/20 | 1/100 | -7.20 | 8 (56) | 8 (56) | 4 (28) |
| 1/20 | 1/1000 | -8.20 | 8 (56) | 8 (56) | 4 (28) |
| 1/20 | 1/10000 | -9.20 | 8 (56) | 8 (56) | 4 (28) |
| 1/20 | 1/100000 | -10.20 | 8 (56) | 8 (56) | 4 (28) |
| 1/10 | 1/100 | -7.20 | 12 (84) | 12 (84) | 4 (28) |
| 1/10 | 1/1000 | -8.20 | 12 (84) | 12 (84) | 4 (28) |
| 1/10 | 1/10000 | -9.20 | 12 (84) | 16 (112) | 4 (28) |
| 1/10 | 1/100000 | -10.20 | 16 (112) | 16 (112) | 4 (28) |
| 3/20 | 1/100 | -7.20 | 20 (140) | 20 (140) | 4 (28) |
| 3/20 | 1/1000 | -8.20 | 24 (168) | 24 (168) | 4 (28) |
| 3/20 | 1/10000 | -9.20 | 24 (168) | 28 (196) | 4 (28) |
| 3/20 | 1/100000 | -10.20 | 28 (196) | 28 (196) | 8 (56) |
| 1/5 | 1/100 | -7.20 | 44 (308) | 44 (308) | 4 (28) |
| 1/5 | 1/1000 | -8.20 | 48 (336) | 52 (364) | 8 (56) |
| 1/5 | 1/10000 | -9.20 | 56 (392) | 56 (392) | 8 (56) |
| 1/5 | 1/100000 | -10.20 | 60 (420) | 64 (448) | 8 (56) |
| 1/4 | 1/100 | -7.20 | 116 (812) | 116 (812) | 8 (56) |
| 1/4 | 1/1000 | -8.20 | 132 (924) | 136 (952) | 8 (56) |
| 1/4 | 1/10000 | -9.20 | 152 (1064) | 152 (1064) | 8 (56) |
| 1/4 | 1/100000 | -10.20 | 168 (1176) | 172 (1204) | 8 (56) |
| 3/10 | 1/100 | -7.20 | 764 (5348) | 772 (5404) | 8 (56) |
| 3/10 | 1/1000 | -8.20 | – | – | 8 (56) |
| 3/10 | 1/10000 | -9.20 | – | – | 12 (84) |
| 3/10 | 1/100000 | -10.20 | – | – | 12 (84) |
| 33/100 | 1/100 | -7.20 | – | – | 12 (84) |
| 33/100 | 1/1000 | -8.20 | – | – | 12 (84) |
| 33/100 | 1/10000 | -9.20 | – | – | 12 (84) |
| 33/100 | 1/100000 | -10.20 | – | – | 16 (112) |

### Prüfung der Hypothesentabelle (ε = 1 %)

| f | Hypothese N | n | erfüllt | auch n−4 erfüllt (nicht minimal) | log10 P(Schnittverlust) |
|---|---|---|---|---|---|
| 0.10 | 84 | 12 | ja | nein | -9.65 |
| 0.15 | 140 | 20 | ja | nein | -7.93 |
| 0.20 | 308 | 44 | ja | nein | -7.96 |
| 0.25 | 840 | 120 | ja | ja | -7.77 |
| 0.30 | 5628 | 804 | ja | ja | -7.59 |

### Korrelierte Ausfälle (Beta-Binomial, ε = 1 %)

| f | ρ | stabiles n | log10 Grenzwert P(Anteil ≥ 1/3) |
|---|---|---|---|
| 1/10 | 0.0 | 12 | – |
| 1/5 | 0.0 | 44 | – |
| 1/4 | 0.0 | 116 | – |
| 1/10 | 0.001 | 12 | -66.74 |
| 1/5 | 0.001 | 44 | -20.38 |
| 1/4 | 0.001 | 128 | -8.32 |
| 1/10 | 0.01 | 12 | -7.74 |
| 1/5 | 0.01 | 72 | -2.84 |
| 1/4 | 0.01 | – | -1.48 |
| 1/10 | 0.05 | 24 | -2.25 |
| 1/5 | 0.05 | – | -1.08 |
| 1/4 | 0.05 | – | -0.71 |

### Betreiberblöcke (k Sitze je Betreiber, ε = 1 %)

| f | Sitze je Betreiber | erstes ausreichendes n |
|---|---|---|
| 1/10 | 1 | 12 |
| 1/5 | 1 | 44 |
| 1/10 | 2 | 20 |
| 1/5 | 2 | 84 |
| 1/10 | 4 | 40 |
| 1/5 | 4 | 168 |
| 1/10 | 8 | 80 |
| 1/5 | 8 | 336 |

### Endlicher Kandidatenpool (hypergeometrisch, ε = 1 %)

| f | Pool | stabiles n | max. n |
|---|---|---|---|
| 1/10 | 100 | 4 | 12 |
| 1/5 | 100 | 12 | 12 |
| 1/4 | 100 | 12 | 12 |
| 3/10 | 100 | 12 | 12 |
| 1/10 | 500 | 8 | 68 |
| 1/5 | 500 | 24 | 68 |
| 1/4 | 500 | 44 | 68 |
| 3/10 | 500 | 64 | 68 |
| 1/10 | 1000 | 8 | 140 |
| 1/5 | 1000 | 32 | 140 |
| 1/4 | 1000 | 68 | 140 |
| 3/10 | 1000 | 120 | 140 |
| 1/10 | 5000 | 12 | 712 |
| 1/5 | 5000 | 36 | 712 |
| 1/4 | 5000 | 96 | 712 |
| 3/10 | 5000 | 360 | 712 |
| 1/10 | 10000 | 12 | 1428 |
| 1/5 | 10000 | 40 | 1428 |
| 1/4 | 10000 | 104 | 1428 |
| 3/10 | 10000 | 488 | 1428 |
| 1/10 | 50000 | 12 | 7140 |
| 1/5 | 50000 | 44 | 7140 |
| 1/4 | 50000 | 116 | 7140 |
| 3/10 | 50000 | 692 | 7140 |
| 1/10 | 100000 | 12 | 14284 |
| 1/5 | 100000 | 44 | 14284 |
| 1/4 | 100000 | 116 | 14284 |
| 3/10 | 100000 | 728 | 14284 |
| 1/10 | 1000000 | 12 | 142856 |
| 1/5 | 1000000 | 44 | 142856 |
| 1/4 | 1000000 | 116 | 142856 |
| 3/10 | 1000000 | 764 | 142856 |

### Numerische Stabilität

| N | f | Schwelle | log10 exakt | max. Abweichung |
|---|---|---|---|---|
| 84 | 1/10 | 30 | -9.645256616 | 0.000000000000012 |
| 308 | 1/5 | 104 | -7.959845724 | 0.000000000000134 |
| 840 | 1/4 | 282 | -7.772655365 | 0.000000000000168 |
| 5628 | 3/10 | 1878 | -7.592824273 | 0.000000000000633 |

## 3. Ökonomisches Modell (tools/v32/economics.py)

Beweisbare monetäre Untergrenze: 0 € (PROVEN). OMT-Preis: UNKNOWN.

PoCC-Kompatibilität: k=32-Plot ≈ 97.5 GiB > S0 = 64 GiB → kompatibel: nein.

| Teilnehmer (ASSUMED) | n (MODELLED) | Guardians | ehrliche Einheiten | tolerierter f (ε=1 %) | Angreifer-Einheiten f=0,25 | Qualifikation € mittel f=0,25 (MODELLED) | laufend €/Monat f=0,25 |
|---|---|---|---|---|---|---|---|
| 100 | 12 | 84 | 205 | 1/10 | 68 | 2490 | 421 |
| 500 | 60 | 420 | 1025 | 1/5 | 342 | 12452 | 2106 |
| 1000 | 120 | 840 | 2050 | 1/4 | 683 | 24904 | 4212 |
| 5000 | 120 | 840 | 10250 | 1/4 | 3417 | 124519 | 21058 |
| 10000 | 120 | 840 | 20500 | 1/4 | 6833 | 249039 | 42115 |
| 50000 | 120 | 840 | 102500 | 1/4 | 34167 | 1245193 | 210576 |
| 100000 | 120 | 840 | 205000 | 1/4 | 68333 | 2490386 | 421152 |
| 500000 | 120 | 840 | 1025000 | 1/4 | 341667 | 12451932 | 2105760 |
| 1000000 | 120 | 840 | 2050000 | 1/4 | 683333 | 24903863 | 4211520 |

### Emission (PROVEN, aus den Protokollkonstanten)

| Jahr | Emission OMT | davon Guardian sofort | Reserve gebunden |
|---|---|---|---|
| 1 | 2103840 | 1262304 | 580660 |
| 2 | 2103840 | 1262304 | 580660 |
| 5 | 1051920 | 631152 | 290330 |
| 10 | 525960 | 315576 | 145165 |
| 20 | 130402 | 78242 | 35991 |
| 30 | 16436 | 9862 | 4536 |

Summe 30 Jahre: 16718672 OMT.

## 4. Auswahlverfahren A–F (SIMULATED, tools/v32/selection.py, Seed 3207, 1500 Wahlen)

A FIFO · B Kohorten-Cap · C uniform · D kapazitätsgewichtet · E PoCC+Kohorte · F PoCC+Kohorte+AQ7

### Nur Haushalte

| Verfahren | Wartezeit Ø | Wartezeit max | Amtszeit Ø | Gini | max. Sitzanteil einer Entität | Wahlen mit Blockadegröße | Gründer ersetzt nach Wahl | nie gesetzt | Guardians am Ende |
|---|---|---|---|---|---|---|---|---|---|
| A | 167.88 | 368 | 4.0 | 0.538 | 0.0357 | 0 | 105 | 581 | 28 |
| B | 170.64 | 375 | 4.11 | 0.5401 | 0.0357 | 0 | 51 | 585 | 28 |
| C | 308.6 | 1317 | 28.0 | 0.7398 | 0.0357 | 0 | 364 | 1932 | 28 |
| D | 289.54 | 1383 | 28.0 | 0.7581 | 0.0357 | 0 | 196 | 1968 | 28 |
| E | 145.19 | 1285 | 4.19 | 0.6037 | 0.0357 | 0 | 100 | 709 | 28 |
| F | 149.48 | 1407 | 42.96 | 0.5654 | 0.0357 | 0 | 100 | 660 | 308 |

### Mit professionellen Betreibern

| Verfahren | Wartezeit Ø | Wartezeit max | Amtszeit Ø | Gini | max. Sitzanteil einer Entität | Wahlen mit Blockadegröße | Gründer ersetzt nach Wahl | nie gesetzt | Guardians am Ende |
|---|---|---|---|---|---|---|---|---|---|
| A | 216.4 | 473 | 4.0 | 0.6541 | 0.1429 | 0 | 101 | 1221 | 28 |
| B | 223.83 | 488 | 4.11 | 0.6535 | 0.0357 | 0 | 51 | 1229 | 28 |
| C | 321.32 | 1328 | 28.0 | 0.8035 | 0.1071 | 0 | 224 | 3142 | 28 |
| D | 287.23 | 1366 | 28.0 | 0.8951 | 0.1429 | 0 | 112 | 3245 | 28 |
| E | 163.98 | 1186 | 4.19 | 0.7788 | 0.0357 | 0 | 95 | 1484 | 28 |
| F | 179.54 | 1391 | 42.99 | 0.6265 | 0.0536 | 0 | 95 | 1414 | 308 |

## 5. Skalierung (MEASURED, tools/v32/scaling.py)

ML-DSA-65: Signieren 1.117 ms, Verifizieren 0.188 ms, Signatur 3309 B, Schlüssel 1952 B, Backend OpenSSL 4.0.2 25 Aug 2026, klassischer Fallback: False. CPUs: 4.

### Finalitätszertifikate (T vollständige ML-DSA-65-Signaturen)

| N | T | Zertifikat B | passt in 2-MiB-Frame | Konfiguration B | passt | Signieren T s | Verifizieren seq. s | Verifizieren 4 Prozesse s |
|---|---|---|---|---|---|---|---|---|
| 28 | 19 | 126016 | ja | 109620 | ja | 0.017 | 0.004 | 0.022 |
| 56 | 38 | 252010 | ja | 219240 | ja | 0.038 | 0.007 | 0.012 |
| 84 | 57 | 378004 | ja | 328860 | ja | 0.063 | 0.011 | 0.016 |
| 140 | 94 | 623384 | ja | 548140 | ja | 0.111 | 0.017 | 0.022 |
| 196 | 131 | 868777 | ja | 767436 | ja | 0.153 | 0.025 | 0.030 |
| 252 | 169 | 1120803 | ja | 986732 | ja | 0.183 | 0.032 | 0.034 |
| 308 | 206 | 1366196 | ja | 1206028 | ja | 0.209 | 0.037 | 0.044 |
| 420 | 281 | 1863615 | ja | 1644620 | ja | 0.293 | 0.058 | 0.052 |
| 560 | 374 | 2480414 | nein | 2192860 | nein | 0.401 | 0.073 | 0.080 |
| 840 | 561 | 3720645 | nein | 3289340 | nein | 0.593 | 0.104 | 0.083 |
| 1120 | 747 | 4954290 | nein | 4385940 | nein | 0.790 | 0.140 | 0.087 |
| 2800 | 1867 | 12383530 | nein | 10966500 | nein | 2.203 | 0.354 | 0.223 |
| 5628 | 3753 | 24893840 | nein | 22043776 | nein | 4.622 | 0.854 | 0.515 |

### Epochen-Engine (Block + Zertifikat aller Sitze, ein Prozess)

| N | Signierer | Zertifikat B | alle signieren s | verifizieren+anwenden s |
|---|---|---|---|---|
| 28 | 28 | 185669 | 0.061 | 0.019 |
| 56 | 56 | 371337 | 0.232 | 0.049 |
| 84 | 84 | 557019 | 0.378 | 0.062 |
| 140 | 140 | 928411 | 0.710 | 0.076 |
| 196 | 196 | 1299803 | 1.373 | 0.111 |
| 252 | 252 | 1671195 | 2.011 | 0.193 |
| 308 | 308 | 2042587 | 2.625 | 0.232 |

### Modellierte Rundenlast (MODELLED, 5 Mbit/s Upload)

| N | Delivery-Tasks je Runde | Upload je Guardian B (all-to-all) | Finalität ≥ s all-to-all | Gossip | Kollektor | QC passt in Frame |
|---|---|---|---|---|---|---|
| 28 | 5 | 555498 | 0.9 | 3.3 | 16.5 | ja |
| 56 | 2 | 1131570 | 1.8 | 6.5 | 66.9 | ja |
| 84 | 1 | 1707642 | 2.8 | 14.6 | 151.4 | ja |
| 140 | 1 | 2859786 | 4.7 | 24.1 | 417.9 | ja |
| 196 | 0 | 4011930 | 6.5 | 33.6 | 816.8 | ja |
| 252 | 0 | 5164074 | 8.4 | 43.3 | 1356.2 | ja |
| 308 | 0 | 6316218 | 10.3 | 52.8 | 2021.8 | ja |
| 420 | 0 | 8620506 | 14.0 | 72.0 | 3763.7 | ja |
| 560 | 0 | 11500866 | 18.7 | 127.8 | 6682.7 | nein |
| 840 | 0 | 17261586 | 28.1 | 191.7 | 15044.1 | nein |
| 1120 | 0 | 23022306 | 37.5 | 255.2 | 26716.5 | nein |
| 2800 | 0 | 57586626 | 93.7 | 637.9 | 167012.7 | nein |
| 5628 | 0 | 115769898 | 188.4 | 1602.7 | 674915.1 | nein |

Erste Grenzen (Guardians): a2a_5mbit_over_60s = 2800, collector_5mbit_over_60s = 56, config_frame = 560, delivery = 196, qc_frame = 560

### Mehrprozess-Netz 28 Guardians (process-aq7-28.json, MEASURED)

Prozesse 29, Rundenzeit 15 s, Start bis Schritt 3: 52.4 s, Fortschritt alle aktiv: True, bei Toleranz h: True, Halt bei h+1: True, Wiederaufnahme: False (nach – s), Übereinstimmung aller Schritte: True (16 Schritte).

| Phase | Prozesse | min. Schritt | max. Schritt | Fortschritt min / s bis Resume | CPU-Anteil Ø | RSS KiB Ø |
|---|---|---|---|---|---|---|
| all up | 29 | 9 | 9 | 6 | 0.0365 | 103482 |
| settle tolerance h=7 | 22 | 11 | 11 | 2 | 0.0412 | 104575 |
| 7 down [3, 3, 1, 0, 0, 0, 0] | 22 | 16 | 16 | 5 | 0.0325 | 105074 |
| settle h+1 | 21 | 16 | 16 | 0 | 0.0199 | 105199 |
| 8 down [3, 3, 2, 0, 0, 0, 0] | 21 | 16 | 16 | 0 | 0.0147 | 105217 |
| settle restart | 22 | 16 | 16 | 0 | 0.0137 | 103078 |
| one seat back | 22 | 16 | 16 | 0 | 0.017 | 103450 |

