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

Alle auf Commit `4b1797c` (Code), Python 3.13, 4 CPUs. ML-DSA braucht OpenSSL ≥ 3.5; die System-OpenSSL des Containers ist 3.0.13, deshalb lief alles mit `LD_LIBRARY_PATH` auf eine OpenSSL 3.5.9 (conda-forge). Protokolle unter `research/heal/acceptance/`.

| Befehl | Ergebnis | Protokoll |
|---|---|---|
| `pytest -q tests/field tests/heal` | 295 passed | `pytest-field-heal.log` |
| `pytest -n 3 -q -rs tests --ignore=tests/field --ignore=tests/heal` | 1038 passed, 0 skipped | `pytest-main.log` |
| `pytest -n 3 -q tests` (alles zusammen) | 1333 passed | – |
| `python tools/field/live.py` | PASS (29 Prozesse, gemeinsamer Wert, Geldmenge erhalten) | `live.log` |
| `PYTHONPATH=src:tests/v19 python tools/heal/return_lab.py` | rc 0, `all_eight_signed: true` | `return_lab.log` |
| `PYTHONPATH=src:tests/v19 python tools/heal/replace_lab.py` | rc 0, 8 neue Schlüssel, Wiedereinspielung ok | `replace_lab.log` |

Vor allen Änderungen (Patch-Stand `b2a6618`): 266 bzw. 1038 passed, live/return/replace bestanden. Eine Regression, die erst `replace_lab` zeigte (Konfigurationsdigest über `MAX_WIRE`), ist behoben und hat einen eigenen Test.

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

<!-- RUNS -->

## 4 · Vergleich der Verfahren

Gleiches Fehlerbudget: jedes erreichbare Doppelquorum muss lesen können, deshalb `c = 2 + b` Kopien je Region. Bytes, analytisch aus `tools/heal/compare.py` (gekürzt, `L` = Snapshot):

| Snapshot L | b | Speicher voll (7 Reg.) | Speicher voll (3 Reg.) | Speicher 5+2 | Wiederherstellung voll | Wiederherstellung 5+2 | Einzelreparatur voll | Einzelreparatur 5+2 (fünf Fragmente) | Einzelreparatur MSR |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 198 720 | 0 | 16 782 080 | 7 192 320 | 3 356 416 | 1 198 720 | 1 198 720 | 1 198 720 | 1 198 720 | 719 232 |
| 4 194 304 | 0 | 58 720 256 | 25 165 824 | 11 744 768 | 4 194 304 | 4 194 560 | 4 194 304 | 4 194 560 | 2 516 736 |
| 4 194 304 | 2 | 117 440 512 | 50 331 648 | 23 489 536 | 4 194 304 | 4 194 560 | 4 194 304 | 4 194 560 | 2 516 736 |
| 67 108 864 | 0 | 939 524 096 | 402 653 184 | 187 905 536 | 67 108 864 | 67 109 120 | 67 108 864 | 67 109 120 | 40 265 472 |

Hinzu kommt in allen Verfahren die Kopie aus der eigenen Region, wenn dort noch ein intakter Halter ist: bei 5+2 und MSR ein Fragment (`128w ≈ L/5`), bei Vollreplikation `L`.

<!-- MEASURED -->

Literatur, getrennt nach Fehlermodell (keine Geschwindigkeits- oder Neuheitsaussage): GeoBFT (byzantinisch innerhalb verfügbarer Cluster), ORION (Ausfall ganzer Cluster, anderes Protokoll), DispersedLedger (asynchrones BFT mit kodierter Blockverteilung, keine Checkpoint-Belegungsregel). Einzelheiten in INTEGRATION.md §9.

## 5 · Bekannte Grenzen

- Snapshotgröße wächst mit den Coin-Datensätzen (jeder mit QC, rund 125 KB) bis zur Grenze `MAX_SNAPSHOT` = 64 MiB. Darüber verweigert der Proposer den Checkpoint.
- Ein Konfigurationswechsel beginnt eine neue Checkpoint-Kette (`previous = null`).
- Kein realer Mehrprozess-Ersatz unter einem v24-Profil; unter `accelerated-test` nur der Labortreiber.
- Ein Journal aus einer alten Sicherung ist lokal nicht erkennbar; Untergrenze und Quarantäne begrenzen nur das Fenster.
- Eine zweite Instanz desselben Schlüssels auf einem anderen Rechner ist technisch nicht ausschließbar; das deckt nur die Fence-Erklärung.
- Linkmeldungen mit Dijkstra nur im Labor; der Daemon nutzt direkte parallele Abrufe.
- Alle Prozessmessungen laufen auf einem Rechner über Loopback. Für WAN-Latenzen zwischen echten Standorten gibt es keine Messung.
- Das System ist nicht Sybil-resistent.

## 6 · Commits und Prüfsummen

| Commit | Inhalt |
|---|---|
| `b2a6618` | Patch unverändert importiert, `PATCHED-SHA256SUMS` vollständig ok |
| `1e6d24b` | A/B/C: Signaturrollen, Fähigkeiten, Bündel, P2P-Holen, Start-Gate |
| `be49916` | Prozessprobe und Korrekturen aus ihr |
| `4b1797c` | Fall 7, Wartungspause, MSR im Audit, Sybil-Schranken, Digest-Korrektur |

`SHA256SUMS` ist mit `python tools/v20/manifest.py write` neu geschrieben. `HEAL-SHA256SUMS` listet die vom Patch berührten und die neuen Heal-Dateien mit ihren aktuellen Prüfsummen. Gegenüber `PATCHED-SHA256SUMS` weichen erwartungsgemäß die im Daemon geänderten Dateien ab (u. a. `snapshot.py`, `daemon.py`, `heal/manifest.py`, `replace_lab.py`).
