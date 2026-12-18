# Omunta Heal · Status, Messwerte und Testprotokolle (Branch dev-quorum)

Stand 17. Dezember 2026 · Omunta 0.24.0 · Protokollname `OMUNTA/v0.19` unverändert · privates Testnetz, nur Wegwerf-Testdaten · nichts gepusht, kein Mainnet, keine fremden Rechner kontaktiert

Integration und Annahmen: [INTEGRATION.md](INTEGRATION.md). Bedienung: [BETRIEB.md](BETRIEB.md). Rohdaten: `research/heal/`.

## 1 · Übersicht

| Bereich | Implementiert | Lokal nachgewiesen | Nur simuliert / Labor | Offen |
|---|---|---|---|---|
| Profil `[heal]`, standardmäßig aus | ja | ja (Hello ohne Profil unverändert, Unit-Test) | – | – |
| Versionierte Fähigkeitsaushandlung `info.caps` (`heal/2`) | ja | ja (Unit-Test, 29 Prozesse) | – | – |
| `MAX_WIRE` und kanonischer Codec unverändert | ja | ja (alle Tests) | – | – |
| Getrennte Signaturrollen, typisierte domänengetrennte Nachrichten, dauerhafte Regeln | ja (`sign_checkpoint`, `sign_storage_receipt`, `sign_links`) | ja (Unit-Tests inkl. Neustart) | – | – |
| Kanonische Manifeste (gleicher Pin bei anderer Signaturauswahl und Coin-Reihenfolge) | ja | ja (Unit-Test, Prozesslauf) | – | – |
| Replizierte Bündel (Manifest, Zertifikat, Pin, Konfiguration, Quittungen) | ja | ja (Full Node hält alle Bündel, Index neu aufgebaut) | – | bündelübergreifende Konfigurationskette |
| Aktualität nur aus frischem authentifiziertem Quorum | ja | ja (Unit-Test, Fall 2 und 4) | – | – |
| Feste Geometrie 7×4 (19 Stimmen, 5 Regionen à 3, 5 von 7, `c ≥ 2+b`) | ja | ja | – | andere Geometrien |
| Unvollständige Checkpoints zurückhalten, sichere Aufbewahrung | ja | ja (Unit-Tests, Prozesslauf) | – | – |
| Zeitgebundene Quittungen, Leseproben | ja (TTL 1 h, entfernte Stückprobe) | ja (Fall 7: `probe_ok`/`probe_fail`) | – | – |
| Netz- und Dateiarbeit außerhalb Ledger-Lock und Eventloop | ja (`to_thread`, Snapshot-Kopie nur im Tick) | ja (Zahlungen während der Wiederherstellung) | – | – |
| Begrenzte Queues, Timeouts, Backpressure, eigenes Reparaturbudget | ja (Priorität 2, 1 MiB/64 je Verbindung, Token-Bucket) | ja (Unit-Test, Prozesslauf) | – | – |
| Authentifizierte P2P-Übertragung in Stücken, mehrere Quellen, Failover, parallel je Region | ja | ja (Unit-Test Failover, Fall 2 und 4) | Dijkstra-Vergleich nur im Labor | Routing im Daemon |
| MSR-Teilblockreparatur über das Netz | ja (Audit: Region → MSR → fünf) | ja (Fall 7, Unit-Test) | – | – |
| Sicherer Startpfad: Init-Markierung, gesperrter Signer, Gate, Fence, Untergrenze, Quarantäne | ja | ja (Unit-Tests, Fall 1–4) | – | Journal aus alter Sicherung ist lokal nicht erkennbar |
| Isolierte Staging-Wiederherstellung, Neustart, Vergleich, idempotenter Tausch | ja | ja (Fall 2 und 4, inkl. Absturz während des Holens) | – | – |
| Ersatz folgt dem Profil | ja (`replacement_path`) | ja (Unit-Test; `replace_lab` unter `accelerated-test`) | Labortreiber | realer Mehrprozess-Ersatz unter `v24-open`/`v24-objective` |
| Sybil-Schranken | Tests und Tabelle | ja (`tests/field/test_sybil_bounds.py`) | – | keine Sybil-Resistenz behauptet |
| Vergleich Vollreplikation / 5+2 / MSR | `tools/heal/compare.py` | Reparaturbytes in Fall 7 gemessen | Tabelle analytisch | – |
| Sieben echte Standorte | startfertig (`sites.py install --heal`) | – | – | Betrieb auf verteilten Rechnern |

## 2 · Abnahmebefehle (§4)

Alle auf dem Endstand `82ce450` (Code), Python 3.13, 4 CPUs. ML-DSA braucht OpenSSL ≥ 3.5; die System-OpenSSL des Containers ist 3.0.13, deshalb lief alles mit `LD_LIBRARY_PATH` auf eine OpenSSL 3.5.9 (conda-forge). Protokolle unter `research/heal/acceptance/`.

| Befehl | Ergebnis | Protokoll |
|---|---|---|
| `pytest -q tests/field tests/heal` | 297 passed | `pytest-field-heal.log` |
| `pytest -n 3 -q -rs tests --ignore=tests/field --ignore=tests/heal` | 1038 passed, 0 skipped | `pytest-main.log` |
| `pytest -n 3 -q tests` (alles zusammen) | 1335 passed | – |
| `python tools/field/live.py` | Auf dem Endstand 3 von 4 Läufen PASS. Lauf 1 brach direkt nach der Rückkehr der Knoten an der Sofortprüfung `conserved` ab (ein Knoten war noch beim Nachholen); die drei Wiederholungen bestanden. Das Heal-Profil ist in diesem Werkzeug aus. Vorher auf `4b1797c`: PASS | `live-run1-fail.log`, `live-run2..4.log` |
| `PYTHONPATH=src:tests/v19 python tools/heal/return_lab.py` | rc 0, `all_eight_signed: true` | `return_lab.log` |
| `PYTHONPATH=src:tests/v19 python tools/heal/replace_lab.py` | rc 0, 8 neue Schlüssel, Wiedereinspielung ok | `replace_lab.log` |

Vor allen Änderungen (Patch-Stand `b2a6618`): 266 bzw. 1038 passed, live/return/replace bestanden. `live.py` wurde nicht verändert; ob seine Sofortprüfung schon vor dem Patch gelegentlich fehlschlägt, ist nicht untersucht. Eine Regression, die erst `replace_lab` zeigte (Konfigurationsdigest über `MAX_WIRE`), ist behoben und hat einen eigenen Test.

## 3 · Reale Mehrprozesstests

Werkzeug: `tools/heal/process_probe.py`. Jeder Lauf startet 29 echte Daemon-Prozesse (7 Regionen × 4 Guardians + 1 Full Node) auf 127.0.0.1 mit TLS 1.3 und ML-DSA-65, Profil `accelerated-test` aus `omunta devnet init`. Das sind lokale Prozesse auf einem Rechner, keine verteilten Hosts und keine Simulation. „WAN-Bytes“ sind die von den Knoten gezählten P2P-Bytes (alle Verbindungen laufen über Loopback). Zwei Zahlungsströme (a→b, b→a) laufen ohne Pause über die Wallet-CLI gegen den Full Node; Latenz ist Absenden bis `finalized`.

Fälle:

1. Zwei Regionen (8 Guardians) gestoppt, Daten intakt, Neustart. Gate muss mit frischem Quorum öffnen.
2. Zwei Regionen verlieren Ledger und Fragmente, Journal und Fence bleiben. Wiederherstellung aus fünf anderen Regionen über P2P, Staging, Neustart, Nachholen, volle Redundanz.
3. Journal verloren bzw. leer: Sitz bleibt gesperrt, keine Zertifikate mit dem alten Sitz.
4. Wie 2, aber mit langsamen Quellen und einem Absturz mitten im Holen; zusätzlich gelöschter Index bei einem Halter.
5. Neun andere Guardians gestoppt: eine Zahlung braucht die Stimmen aller acht zurückgekehrten.
6. Negativkontrolle: drei Regionen je zwei Guardians weg, das Netz muss blockieren und danach aufholen.
7. Eine ganze Region verliert ihr Fragment des neuesten Checkpoints (Knoten laufen weiter), dazu ein Guardian einer zweiten Region. Das Audit muss reparieren; Methode und Bytes werden gemessen.

Ablauf: erst ein Regionspaar mit allen Fällen, dann alle 21 Paare. Fälle 3, 4 und 6 hängen nicht vom Paar ab und laufen nur beim ersten Paar.

Die Wiederholungsprobe wertet Fall 4 nur als Unterbrechung einer Wiederherstellung, wenn der betroffene Prozess schon einen Checkpoint ausgewählt hat. In Fall 6 schlägt der Paarlauf fehl, wenn während des Quorumverlusts ein weiterer Schritt finalisiert.

### 3.1 Lauf A: alle 21 Paare (`research/heal/process/all-pairs/`)

Commit `eaef3a40545a576b9b945f1172a3e076ac4ad467` · Version 0.24.0 · Profil accelerated-test (devnet init)  
Topologie: 7 regions x 4 guardians + 1 full node, local processes on 127.0.0.1, TLS 1.3 + ML-DSA-65  
Art: local-processes (not distributed hosts, not simulation)  
Hardware: 4 CPUs, x86_64, Linux-6.18.44-fc-v2771-x86_64-with-glibc2.39, Python 3.13.18  
Ergebnis: **20 von 21 Paaren PASS**

| Paar | Ergebnis | F1 Neustart→Gate offen s | F2 Holen s (max) | F2 Staging s (max) | F2 Neustart→Gate s | F2 →volle Redundanz s | F2 →Ledgerübereinstimmung s | F2 geholt MB je Knoten | F5 Signaturen | F7 Reparaturen | WAN gesamt GB |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0-1 | PASS | 11.49 | 6.99 | 17.24 | 29.69 | 36.57 | 44.00 | 7.50 | 19 | msr-halves ×1, region-copy ×4 | 38.19 |
| 0-2 | PASS | 9.77 | 2.92 | 24.84 | 31.31 | 33.50 | 45.11 | 6.21 | 19 | msr-halves ×2, region-copy ×3 | 24.56 |
| 0-3 | PASS | 10.21 | 2.31 | 12.64 | 19.42 | 21.45 | 34.64 | 1.96 | 19 | msr-halves ×4, region-copy ×1 | 17.24 |
| 0-4 | PASS | 8.59 | 5.29 | 14.06 | 25.86 | 30.04 | 75.30 | 5.40 | 19 | msr-halves ×1, region-copy ×4 (not-repaired) | 37.79 |
| 0-5 | FAIL {'common_step': 37, 'values': 1, 'supply_views': 2, 'conserved': True, 'nodes':  | 9.62 | 3.58 | 18.85 | 26.18 | 29.34 | 41.80 | 5.65 | 19 | msr-halves ×4, region-copy ×1 | – |
| 0-6 | PASS | 11.02 | 7.34 | 17.88 | 28.87 | 43.71 | 52.18 | 6.21 | 19 | msr-halves ×2, region-copy ×3 | 29.43 |
| 1-2 | PASS | 13.93 | 7.66 | 14.99 | 28.24 | 33.33 | 41.19 | 4.35 | 19 | msr-halves ×1, region-copy ×4 | 22.56 |
| 1-3 | PASS | 8.97 | 2.10 | 12.74 | 23.65 | 27.70 | 35.09 | 2.94 | 19 | msr-halves ×2, region-copy ×3 | 21.02 |
| 1-4 | PASS | 12.42 | 3.76 | 14.21 | 26.80 | 31.31 | 45.28 | 4.46 | 19 | msr-halves ×4, region-copy ×1 | 25.83 |
| 1-5 | PASS | 9.31 | 5.54 | 13.61 | 32.37 | 32.85 | 52.46 | 3.70 | 19 | msr-halves ×3, region-copy ×2 | 24.76 |
| 1-6 | PASS | 11.97 | 7.21 | 14.78 | 24.44 | 31.60 | 42.26 | 6.03 | 19 | msr-halves ×3, region-copy ×2 | 27.90 |
| 2-3 | PASS | 10.30 | 2.46 | 13.13 | 23.49 | 28.06 | 42.18 | 4.38 | 19 | msr-halves ×1, region-copy ×4 | 21.64 |
| 2-4 | PASS | 14.30 | 4.29 | 14.94 | 28.41 | 31.39 | 70.28 | 4.83 | 19 | msr-halves ×1, region-copy ×2, rs-five ×2 (not-repaired) | 45.11 |
| 2-5 | PASS | 13.55 | 6.15 | 17.05 | 28.45 | 33.52 | 57.61 | 5.92 | 19 | msr-halves ×3, region-copy ×2 | 30.79 |
| 2-6 | PASS | 9.84 | 3.84 | 19.37 | 28.25 | 38.20 | 44.11 | 3.81 | 19 | msr-halves ×2, region-copy ×3 | 20.65 |
| 3-4 | PASS | 10.32 | 2.46 | 13.12 | 26.17 | 30.23 | 51.38 | 5.14 | 19 | msr-halves ×2, region-copy ×2, rs-five ×1 (not-repaired) | 35.15 |
| 3-5 | PASS | 11.42 | 1.91 | 11.36 | 24.96 | 29.88 | 40.88 | 4.57 | 19 | msr-halves ×1, region-copy ×4 | 25.16 |
| 3-6 | PASS | 11.13 | 1.50 | 12.38 | 20.61 | 24.66 | 47.45 | 3.51 | 19 | region-copy ×3, rs-five ×2 | 15.79 |
| 4-5 | PASS | 11.70 | 2.90 | 9.13 | 23.02 | 33.92 | 68.87 | 4.68 | 19 | region-copy ×4, rs-five ×1 (not-repaired) | 37.36 |
| 4-6 | PASS | 12.71 | 1.53 | 11.75 | 22.16 | 22.30 | 39.36 | 4.24 | 19 | msr-halves ×2, region-copy ×3 | 22.50 |
| 5-6 | PASS | 11.87 | 5.20 | 15.20 | 26.05 | 28.09 | 55.05 | 4.88 | 19 | msr-halves ×2, region-copy ×3 (not-repaired) | 38.56 |

| Fall | Phase | Zahlungen | ok | Fehlerquote | p50 s | p95 s | p99 s | max. Lücke s |
|---|---|---|---|---|---|---|---|---|
| 0 | before | 158 | 158 | 0.00 | 3.45 | 9.55 | 15.73 | 16.01 |
| None | setup | 42 | 42 | 0.00 | 2.04 | 3.11 | 3.13 | 1.54 |
| 1 | outage | 114 | 112 | 0.02 | 2.96 | 18.96 | 34.62 | 33.47 |
| 1 | restart | 288 | 287 | 0.00 | 3.75 | 10.14 | 16.08 | 12.32 |
| 1 | returned | 111 | 111 | 0.00 | 4.07 | 8.95 | 10.55 | 8.12 |
| 2 | outage | 108 | 105 | 0.03 | 4.48 | 16.41 | 31.60 | 32.32 |
| 2 | restoring | 303 | 281 | 0.07 | 5.11 | 14.93 | 39.07 | 45.08 |
| 2 | returned | 92 | 80 | 0.13 | 4.38 | 15.97 | 36.88 | 29.50 |
| 3 | journal-loss | 24 | 16 | 0.33 | 4.35 | 66.39 | 66.39 | 47.87 |
| 4 | disturbed-restore | 7 | 7 | 0.00 | 7.62 | 12.41 | 12.41 | 12.41 |
| 4 | returned | 4 | 4 | 0.00 | 5.68 | 13.02 | 13.02 | 10.75 |
| 5 | nine-stopped | 31 | 24 | 0.23 | 8.28 | 16.04 | 22.13 | 8.28 |
| 5 | recover | 134 | 120 | 0.10 | 5.63 | 13.62 | 24.43 | 64.38 |
| 6 | lifted | 3 | 3 | 0.00 | 3.44 | 5.20 | 5.20 | 5.20 |
| 7 | done | 36 | 36 | 0.00 | 4.37 | 7.16 | 12.37 | 3.74 |
| 7 | fragment-loss | 361 | 355 | 0.02 | 5.30 | 9.78 | 15.40 | 11.00 |

Fehlerursachen (Zählung über alle Paare):

- Fall 1, outage: 2× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`
- Fall 1, restart: 1× `not finalised within 120 s`
- Fall 2, outage: 3× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`
- Fall 2, restoring: 22× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`
- Fall 2, returned: 12× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`
- Fall 3, journal-loss: 8× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`
- Fall 5, nine-stopped: 7× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`
- Fall 5, recover: 14× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`
- Fall 7, fragment-loss: 6× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`

Ledgerübereinstimmung am Ende: 21 von 21 Paaren mit genau einem Zustandswert über alle 29 Knoten und erhaltener Geldmenge.


**Paar 0-5** scheiterte nur an der Schlussprüfung der Probe: Registerwert und Geldmenge stimmten auf allen 29 Knoten überein, aber die 29 nacheinander gelesenen `issued`-Werte überspannten einen Registerschritt (die Emission erhöht `issued` jeden Schritt). Die Probe liest den Wert jetzt erneut (Commit `9485599`). Wiederholung von 0-5 mit derselben Codebasis: **PASS** (`research/heal/process/pair-05-rerun/`):

| Paar | Ergebnis | F1 Neustart→Gate offen s | F2 Holen s (max) | F2 Staging s (max) | F2 Neustart→Gate s | F2 →volle Redundanz s | F2 →Ledgerübereinstimmung s | F2 geholt MB je Knoten | F5 Signaturen | F7 Reparaturen | WAN gesamt GB |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0-5 | PASS | 14.75 | 6.58 | 17.80 | 29.82 | 33.92 | 62.24 | 5.94 | 19 | msr-halves ×1, region-copy ×4 | 32.94 |

**Fall 7 in Lauf A:** In 16 von 21 Paaren reparierten alle fünf beschädigten Knoten. In fünf Paaren (0-4, 2-4, 3-4, 4-5, 5-6) nicht alle innerhalb von 90 s. Die Protokolle zeigten zwei Ursachen. (1) Vorschläge, die schon signiert waren, wurden trotz Wartungspause noch freigegeben und überholten den beschädigten Checkpoint (Messproblem der Probe). (2) **Echter Fehler:** Kamen Freigaben in anderer Reihenfolge an (z. B. 80, dann 76), löschte `Store.gc` frisch gespeicherte Fragmente eines neueren Checkpoints, dessen Bündel noch unterwegs war, als „unreferenzierte Reste“. Danach scheiterten Audits mit „weniger als fünf Fragmenttypen“. Behoben in `82ce450`: unreferenzierte Verzeichnisse werden erst nach 15 Minuten entfernt (Regressionstest). Die Probe wartet nun, bis die neueste Freigabe 20 s stabil ist.

### 3.2 Lauf B: Nachprüfung der Korrekturen auf `82ce450` (`research/heal/process/verify-fixes/`)

Die drei auffälligen Paare mit den Fällen 1, 2, 5 und 7:

Commit `82ce4509fcdc917e55f873da269f93c93f05d594` · Version 0.24.0 · Profil accelerated-test (devnet init)  
Topologie: 7 regions x 4 guardians + 1 full node, local processes on 127.0.0.1, TLS 1.3 + ML-DSA-65  
Art: local-processes (not distributed hosts, not simulation)  
Hardware: 4 CPUs, x86_64, Linux-6.18.44-fc-v2771-x86_64-with-glibc2.39, Python 3.13.18  
Ergebnis: **3 von 3 Paaren PASS**

| Paar | Ergebnis | F1 Neustart→Gate offen s | F2 Holen s (max) | F2 Staging s (max) | F2 Neustart→Gate s | F2 →volle Redundanz s | F2 →Ledgerübereinstimmung s | F2 geholt MB je Knoten | F5 Signaturen | F7 Reparaturen | WAN gesamt GB |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0-4 | PASS | 10.55 | 1.65 | 11.81 | 23.85 | 28.70 | 40.60 | 4.75 | 19 | msr-halves ×4, region-copy ×1 | 22.26 |
| 2-4 | PASS | 12.65 | 6.15 | 16.50 | 27.36 | 33.52 | 47.68 | 5.48 | 19 | msr-halves ×1, region-copy ×4 | 26.46 |
| 5-6 | PASS | 11.66 | 4.63 | 15.03 | 28.07 | 35.55 | 54.05 | 3.96 | 19 | msr-halves ×4, region-copy ×1 | 27.50 |

| Fall | Phase | Zahlungen | ok | Fehlerquote | p50 s | p95 s | p99 s | max. Lücke s |
|---|---|---|---|---|---|---|---|---|
| 0 | before | 25 | 25 | 0.00 | 3.48 | 4.27 | 4.44 | 3.56 |
| None | setup | 6 | 6 | 0.00 | 2.03 | 2.52 | 2.52 | 0.05 |
| 1 | outage | 54 | 20 | 0.63 | 2.95 | 63.25 | 63.25 | 49.42 |
| 1 | restart | 34 | 33 | 0.03 | 3.08 | 9.22 | 30.20 | 22.87 |
| 1 | returned | 13 | 13 | 0.00 | 3.30 | 16.34 | 16.34 | 16.34 |
| 2 | outage | 4 | 4 | 0.00 | 5.73 | 17.06 | 17.06 | 17.06 |
| 2 | restoring | 41 | 41 | 0.00 | 4.53 | 17.20 | 63.47 | 63.47 |
| 2 | returned | 9 | 9 | 0.00 | 5.34 | 8.52 | 8.52 | 7.17 |
| 5 | nine-stopped | 5 | 5 | 0.00 | 7.78 | 13.06 | 13.06 | 4.53 |
| 5 | recover | 21 | 21 | 0.00 | 4.66 | 9.96 | 11.36 | 8.16 |
| 7 | done | 8 | 8 | 0.00 | 4.03 | 5.86 | 5.86 | 2.96 |
| 7 | fragment-loss | 57 | 57 | 0.00 | 4.13 | 6.24 | 11.39 | 4.73 |

Fehlerursachen (Zählung über alle Paare):

- Fall 1, outage: 34× `s failed: error: insufficient verified funds in at most 8 coins (atomic multi-input limit)`
- Fall 1, restart: 1× `not finalised within 120 s`

Ledgerübereinstimmung am Ende: 3 von 3 Paaren mit genau einem Zustandswert über alle 29 Knoten und erhaltener Geldmenge.


### 3.3 Vorlauf: erster 21-Paar-Versuch (`research/heal/process/all-pairs-attempt1-failed/`)

Auf `4b1797c` blieb Paar 0-1 nach Fall 6 stehen („timeout waiting for released checkpoint“): Neu gestartete Guardians leiteten den Vorgänger aus leeren Speicherfakten ab, die Manifest-Linien spalteten sich dauerhaft, kein Manifestquorum mehr (23× „manifest quorum not reached“). Behoben in `eaef3a4` (Vorgänger nur aus freigegebenen Bündeln, Regressionstest). Lauf A lief auf diesem Stand.

### 3.4 Lesart der Zahlungswerte

Fehler sind fast ausschließlich `insufficient verified funds in at most 8 coins`: Jede Test-Wallet hat eine Münzkette, und solange die vorige Zahlung noch nicht final ist, hat sie kein prüfbares Guthaben. Das ist eine Abweisung im Client, keine verlorene oder doppelte Zahlung. Echte Ausfälle („not finalised within 120 s“) gab es einmal (Fall 1). „Max. Lücke“ ist der größte Abstand zwischen zwei Finalisierungen derselben Wallet innerhalb einer Phase. Fall 6 (Blockade) zeigt erwartungsgemäß kaum Zahlungen.

Einordnung: Alle Zeiten stammen aus 29 Prozessen auf 4 CPUs über Loopback, mit beschleunigtem Profil. Sie sind keine Vorhersage für sieben echte Standorte.


### 3.4 Prozessprobe mit verschärften Kriterien

Auf `1ebadf8` liefen 28 Guardians und ein Full Node mit TLS über Loopback
im Profil `accelerated-test`. In Fall 4 wurden acht Ledger samt lokaler
Fragmente entfernt. Ein Halter baute den Index neu auf, ein weiterer wurde
gedrosselt, und ein restaurierender Guardian wurde während des Abrufs
seines ausgewählten Checkpoints neu gestartet. Alle acht Jobs wurden in
31,27 s als fertig gemeldet. Die unmittelbare Stichprobe zur Geldmenge meldete zusammengefasst
`conserved: false`. Betroffene Knoten und Ursache sind in diesem Lauf
offen geblieben.

In Fall 6 fiel das Quorum aus. Während des 40-s-Messfensters blieb die
Registry auf Schritt 15. Nach der Wiederaufnahme erreichte sie Schritt 17
in 16,30 s. Zum Abschluss stimmten alle 29 Ledger bei Schritt 31 und der
Geldmenge überein. Gemessen wurden zwei Fälle des Paars 0–1.

Neuere Läufe erfassen für jede Abweichung den Knoten, die Differenz in Atomen und die einzelnen Summanden. Die Kennzahlen einer Stichprobe werden aus denselben Antworten berechnet.

[Rohdaten](../../research/v32/heal_recovery_quorum_1ebadf8.jsonl)

Auf `b48e95a` dauerte Fall 4 35,27 s bis zu acht abgeschlossenen Jobs.
Direkt danach lag die lokale Bilanz aller acht restaurierten Knoten
um 30.000 Atome über der ausgegebenen Menge. Auf den übrigen 21 Knoten
trat die Abweichung bei dieser Stichprobe nicht auf. Bei Schritt 20 waren
wieder alle 29 Bilanzen ausgeglichen und der zertifizierte Wert identisch.

[Diagnoselauf](../../research/v32/heal_recovery_supply_b48e95a.jsonl)

Der Registry-Pfad kann Gebühren einer bereits zertifizierten Zahlung
übernehmen, während der zugehörige Coin-Datensatz beim Empfänger noch
fehlt. Der gezielte Test reproduzierte eine lokale Abweichung genau in Höhe
der Gebühr. Registry-Seiten führen die darin eingebetteten Coin-Zertifikate
jetzt dem vorhandenen verifizierenden Coin-Import zu. Sind Eingangsdaten
noch unbekannt, übernimmt sie der begrenzte persistente Abrufpuffer. Der
Test prüft den vollständigen Empfangsweg und einen Neustart vor Eintreffen
des fehlenden Eltern-Datensatzes.

Auf `630917e` meldete ein restaurierter Guardian nach Fall 4 noch eine
vorübergehende Bilanzabweichung von 60.000 Atomen. Bei Schritt 20 waren
alle 29 Bilanzen wieder ausgeglichen. Der Abruf über fragmentierte
Registry-Datensätze verwendet nun ebenfalls den verifizierenden
Coin-Import. Ein gezielter Test erzwingt beide Übertragungswege und
prüft die Wallet-Gutschrift und Geldmenge nach Neustart.

[Diagnoselauf nach der ersten Korrektur](../../research/v32/heal_recovery_supply_630917e.jsonl)

Auf `6b0a41d` stellte dieselbe Störprobe acht Ledger in 31,65 s wieder
her. Direkt nach der Rückkehr und bei der Abschlussmessung meldeten alle
29 Knoten ausgeglichene Bilanzen und denselben zertifizierten Verlauf.
Die Messung umfasst ein Regionspaar.

[Diagnoselauf mit beiden Importpfaden](../../research/v32/heal_recovery_supply_6b0a41d.jsonl)

Auf `1190b32` reparierten in Fall 7 alle fünf betroffenen Knoten ihre
Fragmente. Zwei verwendeten die dateibasierte Kopie aus derselben Region
und drei die MSR-Halbstücke. Die erfassten Datentransfers lagen je Reparatur
bei 390.272 bzw. 1.170.816 Byte. Am Ende stimmten alle 29 Knoten in
zertifiziertem Verlauf und Geldmengenbilanz überein.

[Rohdaten zu Fall 7](../../research/v32/heal_fragment_repair_1190b32.jsonl)

Fall 7 bewertet den Paarlauf nur nach bestätigter Reparatur aller fünf
beschädigten Halter. Die Variante `--case7-helper-outage` hält eine
weitere Region während des Abrufs offline und verlangt mindestens eine
beobachtete Fünf-Fragmente-Reparatur. Danach kehren alle Halter vor
dem abschließenden Zustandsvergleich zurück.

Auf `036c7e6` wurden fünf beschädigte Halter in 8,29 s repariert.
Drei nutzten die dateibasierte Regionskopie und zwei die dateibasierte
MSR-Reparatur. In der Variante mit zusätzlichem Helferausfall auf
`977c45f` dauerte die Reparatur aller fünf Halter 16,66 s. Drei
benutzten den Fünf-Fragmente-Pfad und zwei die Regionskopie. Der
erfasste Datenverkehr je Reparatur umfasst auch vorherige Abrufversuche.
Nach beiden Läufen stimmten alle 29 Knoten in zertifiziertem Verlauf
und Geldmengenbilanz überein.

[MSR-Probe](../../research/v32/heal_fragment_msr_036c7e6.jsonl) ·
[Fünf-Fragmente-Probe](../../research/v32/heal_fragment_five_977c45f.jsonl)

## 4 · Vergleich der Verfahren

Gleiches Fehlerbudget: jedes erreichbare Doppelquorum muss lesen können, deshalb `c = 2 + b` Kopien je Region. Bytes, analytisch aus `tools/heal/compare.py` (gekürzt, `L` = Snapshot):

| Snapshot L | b | Speicher voll (7 Reg.) | Speicher voll (3 Reg.) | Speicher 5+2 | Wiederherstellung voll | Wiederherstellung 5+2 | Einzelreparatur voll | Einzelreparatur 5+2 (fünf Fragmente) | Einzelreparatur MSR |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 198 720 | 0 | 16 782 080 | 7 192 320 | 3 356 416 | 1 198 720 | 1 198 720 | 1 198 720 | 1 198 720 | 719 232 |
| 4 194 304 | 0 | 58 720 256 | 25 165 824 | 11 744 768 | 4 194 304 | 4 194 560 | 4 194 304 | 4 194 560 | 2 516 736 |
| 4 194 304 | 2 | 117 440 512 | 50 331 648 | 23 489 536 | 4 194 304 | 4 194 560 | 4 194 304 | 4 194 560 | 2 516 736 |
| 67 108 864 | 0 | 939 524 096 | 402 653 184 | 187 905 536 | 67 108 864 | 67 109 120 | 67 108 864 | 67 109 120 | 40 265 472 |

Hinzu kommt in allen Verfahren die Kopie aus der eigenen Region, wenn dort noch ein intakter Halter ist: bei 5+2 und MSR ein Fragment (`128w ≈ L/5`), bei Vollreplikation `L`.

Gemessen in Fall 7 (echte Prozesse, Bytes, die der reparierende Knoten geholt hat; je Checkpoint ist `L` = 5 Fragmente):

| Lauf | `region-copy` (1 Fragment, ≈ 0,2 L) | `msr-halves` (6 Hälften, ≈ 0,6 L) | `rs-five` (5 Fragmente, ≈ 1,0 L) |
|---|---|---|---|
| A, 21 Paare | 39 Reparaturen, 1,06–2,92 MB | 31 Reparaturen, 4,11–8,76 MB | 2 Reparaturen, 7,98 MB |
| B, 3 Paare | 6 Reparaturen, 1,65–1,96 MB | 9 Reparaturen, 4,95–5,87 MB | – |
| 0-5 Wiederholung | 4 Reparaturen, 2,37 MB | 1 Reparatur, 7,12 MB | – |

Für denselben Checkpoint ist das Verhältnis MSR zu Regionskopie genau 3 (z. B. 7 123 200 zu 2 374 400 Byte), wie berechnet. Die Snapshotgröße unterscheidet sich je Paar und Zeitpunkt, deshalb die Spannen. Die erste Reparatur einer komplett beschädigten Region nutzt MSR, die übrigen Knoten der Region kopieren danach vom reparierten Nachbarn.

Literatur, getrennt nach Fehlermodell (keine Geschwindigkeits- oder Neuheitsaussage): GeoBFT (byzantinisch innerhalb verfügbarer Cluster), ORION (Ausfall ganzer Cluster, anderes Protokoll), DispersedLedger (asynchrones BFT mit kodierter Blockverteilung, keine Checkpoint-Belegungsregel). Einzelheiten in INTEGRATION.md §9.

## 5 · Bekannte Grenzen

- Snapshotgröße wächst mit den Coin-Datensätzen (jeder mit QC, rund 125 KB) bis zur Grenze `MAX_SNAPSHOT` = 64 MiB. Darüber verweigert der Proposer den Checkpoint.
- Ein Konfigurationswechsel beginnt eine neue Checkpoint-Kette (`previous = null`).
- Kein realer Mehrprozess-Ersatz unter einem v24-Profil; unter `accelerated-test` nur der Labortreiber.
- Ein Journal aus einer alten Sicherung ist lokal nicht erkennbar; Untergrenze und Quarantäne begrenzen nur das Fenster.
- Eine zweite Instanz desselben Schlüssels auf einem anderen Rechner ist technisch nicht ausschließbar; das deckt nur die Fence-Erklärung.
- Linkmeldungen mit Dijkstra nur im Labor; der Daemon nutzt direkte parallele Abrufe.
- Lauf A (21 Paare) lief vor der `gc`-Korrektur `82ce450`. Auf dem Endstand wurden die drei betroffenen Paare wiederholt (alle PASS), nicht alle 21. Ein vollständiger Wiederholungslauf dauert etwa 100 Minuten: `python tools/heal/process_probe.py --all-pairs --cases 1,2,3,4,5,6,7 --first-only 3,4,6 --out …`.
- Alle Prozessmessungen laufen auf einem Rechner über Loopback. Für WAN-Latenzen zwischen echten Standorten gibt es keine Messung.
- Das System ist nicht Sybil-resistent.

## 6 · Commits und Prüfsummen

| Commit | Inhalt |
|---|---|
| `b2a6618` | Patch unverändert importiert, `PATCHED-SHA256SUMS` vollständig ok |
| `1e6d24b` | A/B/C: Signaturrollen, Fähigkeiten, Bündel, P2P-Holen, Start-Gate |
| `be49916` | Prozessprobe und Korrekturen aus ihr |
| `4b1797c` | Fall 7, Wartungspause, MSR im Audit, Sybil-Schranken, Digest-Korrektur |
| `eaef3a4` | Vorgänger nur aus freigegebenen Bündeln (Fehler aus dem ersten 21-Paar-Versuch) |
| `9485599` | Probe: Schlussprüfung der Geldmenge erneut lesen |
| `82ce450` | `gc` behält frische Fragmente bei Freigaben in anderer Reihenfolge; Probe wartet auf stabile Freigabe |
| letzter Commit | Dokumentation, Messdaten, Prüfsummen |

`SHA256SUMS` ist mit `python tools/v20/manifest.py write` neu geschrieben. `HEAL-SHA256SUMS` listet die vom Patch berührten und die neuen Heal-Dateien mit ihren aktuellen Prüfsummen. Gegenüber `PATCHED-SHA256SUMS` (20 Dateien) weichen genau vier bewusst geänderte Dateien ab: `src/omunta/snapshot.py`, `src/omunta/node/daemon.py`, `tools/field/sites.py` und `tools/heal/replace_lab.py`. Die übrigen 16 sind unverändert. Prüfen: `sha256sum -c HEAL-SHA256SUMS` und `python tools/v20/manifest.py verify` (letzteres in einem sauberen Export ohne `.git`).
