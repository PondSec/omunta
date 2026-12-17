# Abschlussbericht · Omunta v0.28 Q7 (Blockaderesistenz, sicherer Guardian-Wechsel)

Stand: 2026-12-17. Sprache der Bewertung: **bestanden**, **teilweise**,
**fehlgeschlagen**, **ungeprüft**.

## 1. Rahmen

| Punkt | Wert |
|---|---|
| Repository | `pondsec/omunta` |
| Worktree | `/home/user/omunta-dev-q7` (bleibt erhalten) |
| Branch | `dev-q7` (auf GitHub gepusht, nach späterer Freigabe; kein Merge, kein PR) |
| Basis | `1faf85a90d9336bdfe362164e1dc391f9a71d36f` = `origin/dev` (v0.26) |
| HEAD | siehe Commit-Liste in Abschnitt 10 (letzter Commit enthält diesen Bericht) |
| dev, dev-quorum, main | unverändert, nicht ausgecheckt, nicht beschrieben |

**Abweichung vom Auftrag:** Ein lokaler Branch `dev` existierte in diesem
Container nicht (frischer Klon). Basis ist daher der aktuelle Remote-Stand
`origin/dev` = `1faf85a`. Der Recovery-Thread nennt als Basis von dev-quorum
`cc9536c`; das ist ein Vorfahre von `1faf85a` (28 Commits älter).

**Push:** Der ursprüngliche Auftrag verbot Pushes. Nach der späteren Anweisung,
in allen Threads direkt auf GitHub zu pushen, liegt `dev-q7` jetzt auch auf
GitHub. Merges sowie Änderungen an dev, dev-quorum und main blieben
ausgeschlossen.

Umgebung: Python 3.13 venv `/tmp/q7venv`, pyca `cryptography` 50; für das
ML-DSA-Legacy-Paket wurde OpenSSL 3.5.4 (SHA-256 geprüft) nach
`/tmp/openssl35` gebaut und über `LD_LIBRARY_PATH` eingebunden. Ohne OpenSSL
3.5 scheitern 300 Legacy-Tests bereits auf der Basis (Umgebung, nicht Code).

## 2. Ergebnis in Kürze

Q7 ist als eigenständiges, versionsgebundenes Testnetzprofil `v28-q7`
implementiert. Die Regel `sum(s) >= 19 and sum(max(0, x - 1) for x in sorted(s)[:5]) >= 8`
ist an Genesis (Profil im Fingerabdruck), Geometrie-Digest, Konfigurations-
digest, signierte Nachrichten und Snapshots gebunden. Alle anderen Profile
behalten Bytes und Hashes. Es gibt eine Implementierung (`omunta.core.quorum`),
keine Ausweichregel, keine Timeout-Absenkung. Die geforderten Zahlen wurden
mit der echten Implementierung und einem unabhängigen Referenzprüfer exakt
reproduziert. Guardian-Wechsel mit offener Zahlung funktioniert unter Q7 bei
2+2+2, 2+2+2+1, 4+4 und 4+4+1 Ausfällen; bei 3+3+2 und 2+2+2+2 wartet das
Netz sicher mit konkretem Wartegrund. Ein echter Mehrprozesslauf mit 28
Guardian-Daemons bestätigt Fortschritt bei 2+2+2 und 2+2+2+1 und sicheres
Anhalten bei Score 7.

## 3. Umsetzung

| Bereich | Datei(en) | Inhalt |
|---|---|---|
| Regel | `core/quorum.py` | `Geometry.rule` (`dual`/`q7`), `q7_accept`, `q7_score`, exakte Kennzahlen, `accepts_counts`, `unsupported()`, Digest `OMUNTA/v0.28/geometry` nur für Q7 |
| Profil | `core/params.py` | `v28-q7` (v26-Parameter, nur Regel neu), `Params.quorum_rule` |
| Genesis | `core/genesis.py` | Geometrie mit Regel; Q7 nur bei genau 7 × 4 |
| Konfiguration | `core/certs.py` | `ConfigView.wire()` + `"quorum": "q7"`; regelneutrale Fehlermeldungen |
| Snapshot | `snapshot.py` | Konfigurationszeilen mit Regel; alle Konfigurationen müssen Genesis-Geometrie und -Regel haben |
| Aufnahme | `core/registry.py` | Tag-Limit bleibt Dual-Wert (5) |
| Audit/Ökonomie | `audit/*.py`, `econ/*.py`, `ocgp/security.py`, `ocgp/state.py` | Profil zugelassen, regelabhängige Kennzahlen, „nicht unterstützt“ statt falscher Regionalwerte |
| Diagnose | `ocgp/transition.py`, `node/operator_ui.py`, `explorer/static/app.js` | Wartegrund (no-plan, await-freeze, await-seal, await-ready, handover-refused), Kapazitätsdiagnose, Anzeige der Q7-Regel |
| Tests | `tests/v28/` | 59 Tests |
| Labore | `tools/v28/` | Netzmatrix, 28-Prozess-Test, Recovery-Sonde, B+-Prüfung |
| Doku | `docs/v028/Q7.md`, `RECOVERY-INTEGRATION.md`, `TESTNETZ.md`, `docs/v19/PROTOCOL.md` §6, `CHANGELOG.md` | |

Unverändert: 54/46, Emission, Admission, Kohorten-Cap (genesis-gepinnt 1),
Wahlpolitik, Timeouts, Freeze/Seal/READY/Handover-Ablauf, Signaturprüfung.

## 4. Mathematische Nachweise (Details in `docs/v028/Q7.md`)

Unabhängiger Referenzprüfer `tests/v28/q7_reference.py` bewertet über alle 21
Fünfergruppen statt über die Sortierung und teilt keinen Code mit
`core/quorum.py`.

| Aussage | Ergebnis | Status |
|---|---|---|
| 330 sortierte Profile, 78.125 Vektoren, Gewichtssumme 2^28 | exakt | bestanden |
| Abgleich mit `Q7-Pruefvektoren.json` (alle 330 Profile) | identisch | bestanden |
| Blockade bei 6/7/8/9 fehlenden Sitzen: Q7 0 / 0 / 1.722.000 / 5.974.640 | exakt | bestanden |
| Altregel 7.560 / 136.080 / 1.026.900 / 4.281.200 | exakt | bestanden |
| Jede Kombination von 7 fehlenden Sitzen ist verkraftbar (Q7) | Beweis + Vollaufzählung | bestanden |
| 3+3+1+1: Altregel ja, Q7 nein | geprüft | bestanden |
| Schnitt zweier Q7-Quoren ≥ 10 Sitze und in ≥ 3 Regionen ≥ 2 | Beweis + 840 × 840 minimale Paare | bestanden |
| Kennzahlen Q7: min. Konflikt 10, min. Blockade 8, max. Nicht-Quorum 20, min. Quorum 19 | exakt | bestanden |
| Schnittabdeckung Labor 4.2 (10: 4.278.246, 11: 16.248.708; keine neue Gruppe bis 11) | nachgerechnet | bestanden |
| Grenze acht (Gegenbeispiel) | geprüft | bestanden |

Grenzen: kein vollständiger BFT-Beweis für Q7 (TLA+-Modell v0.19 nicht neu
gerechnet), Sitzzahlen sind keine Betreiberzahlen, statische Verfügbarkeit
ist kein Fortschrittsnachweis.

## 5. Tests und Ergebnisse

### 5.1 Regression

| Lauf | Ergebnis | Laufzeit |
|---|---|---|
| Basis `1faf85a` (Export, OpenSSL 3.5) | 1294 bestanden, 0 fehlgeschlagen, 0 übersprungen | 562 s |
| dev-q7 (Stand `75277a3`, Export) | 1353 bestanden (1294 bestehende + 59 neue), 0 fehlgeschlagen, 0 übersprungen | 1579 s (davon 943 s die zwei Netztests in `tests/v28/test_q7_network.py`) |

Befehl:
```
PYTHONPATH=src LD_LIBRARY_PATH=/tmp/openssl35/lib python -m pytest -q -p no:cacheprovider tests
```

### 5.2 Q7-Tests (`tests/v28`, 59 Tests)

| Datei | Tests | Inhalt |
|---|---|---|
| `test_q7_math.py` | 25 | alle Zahlen aus Abschnitt 4 |
| `test_q7_profile.py` | 18 | Bindung an Genesis/Digest/Konfiguration, unbekannte Profile und Regeln abgelehnt, Default-Bytes unverändert, Q7-Signaturmengen unter Dual und umgekehrt abgelehnt, Duplikate/fremde/nicht berechtigte Sitze/falsche Schlüssel |
| `test_q7_handover_signed.py` | 11 | signierter Guardian-Wechsel mit offener Zwei-Input-Zahlung auf persistenten SQLite-Ledgern; Fälle 2+2+2, 2+2+2+1, 4+4, 4+4+1 (erfolgreich), 3+3+2, 2+2+2+2 (Warten), READY nur der neuen Konfiguration, Rückkehrer, zweiter Wechsel, widersprüchlicher Alt-Commit jenseits der Fehlergrenze → SafetyHalt |
| `test_q7_recovery_rules.py` | 3 | Recovery-relevante Regeln: Zustandsattestierung, ältere Datensätze, Offline-Checkpoint-Prüfer |
| `test_q7_network.py` | 2 | Simulator ab Genesis: v28-q7 Seed 17 „2+2+2“ (Fortschritt), Seed 25 „3+3+2“ (sicheres Warten) |

### 5.3 Netzsimulationen ab Genesis (SimNet, 28 Guardians, offene Zahlung)

Je Lauf: Ausfälle ab Runde 1, Zahlung mit zwei Inputs offen über den Wechsel,
Ersatzwahl, Freeze/Seal/READY/Handover. Ergebnisdateien
`research/v28/netlab/*.json`.

| Profil | Seed | Szenario | Ausfall | Wechsel | Zahlung | Eindeutig | Bemerkung |
|---|---:|---|---:|---|---|---|---|
| v28-q7 | 29 | sauber | 0 | ja (16,0 s virt.) | bezahlt | ja | |
| v28-q7 | 17 | 2+2+2 | 6 | ja (64,5 s) | bezahlt | ja | |
| v28-q7 | 31 | 2+2+2 | 6 | ja (64,5 s) | bezahlt | ja | zweiter Seed |
| v28-q7 | 21 | 2+2+2+1 | 7 | ja (64,5 s) | bezahlt | ja | |
| v28-q7 | 22 | 4+4 | 8 | ja (49,25 s) | bezahlt | ja | |
| v28-q7 | 24 | 4+4+1 | 9 | ja (67,5 s) | bezahlt | ja | |
| v28-q7 | 25 | 3+3+2 | 8 | nein | offen | ja | Warten: Score 7 < 8, `quorum-capacity-missing` |
| v28-q7 | 26 | 2+2+2+2 | 8 | nein | offen | ja | Warten: Score 7 < 8 |
| v28-q7 | 23 | Partition 14/14 + späte Nachrichten (12.298) | 6 | ja nach Heilung | bezahlt | ja | während Partition kein Fortschritt auf beiden Seiten |
| v28-q7 | 27 | Nachfolger fällt vor Freeze aus | 7 | ja (107 s) | bezahlt | ja | |
| v28-q7 | 28 | Nachfolger fällt nach Freeze aus | 7 | ja (107 s) | bezahlt | ja | wartete `await-ready`, dann Rückkehr |
| v26-decentralized | 17 | 2+2+2 | 6 | nein | offen | ja | Kontrolle: Altregel wartet (Region auf 4, braucht 5) |
| v26-decentralized | 22 | 4+4 | 8 | ja (49,5 s) | bezahlt | ja | Kontrolle |

In allen Läufen: Bilanz erhalten, keine zwei Finalisierungen, Audit
bestanden (wo Wechsel), Rückkehrer erhält keinen Sitz zurück. Status:
**bestanden**.

### 5.4 Mehrprozesstest (`tools/v28/process_q7.py`, echte Prozesse)

29 Prozesse (28 `omuntad` + Full Node), eigene Schlüssel, SQLite und
Loopback-Adressen, TLS-P2P, Runde 15 s.

| Phase | v28-q7 Fortschritt (Schritte) | Altregel (Kontrolle) |
|---|---|---|
| alle aktiv | 5 | 5 |
| 2+2+2 aus | 5 | 0 (Region mit 2 < lokal 3) |
| 2+2+2+1 aus | 4 | 0 |
| 2+2+2+1+1 aus (Score 7) | 0, alle Knoten auf gleichem Kopf | 0, gleicher Kopf |
| r4-g0 zurück | 4–5, Fortschritt wieder aufgenommen | 0 (2+2+2+1 reicht unter Altregel nicht) |

Alle lebenden Knoten stimmen in allen 26 zertifizierten Schritten überein.
Dieser Test zeigt **tatsächlichen Konsensfortschritt**, aber keinen
Guardian-Wechsel (der läuft im Simulator, 5.3) und kein WAN.

### 5.5 Statische Verfügbarkeit vs. tatsächlicher Fortschritt

| Nachweis | Art |
|---|---|
| Blockadezahlen, „7 fehlende verkraftbar“, `capacity_diagnosis` | statisch |
| `test_q7_handover_signed.py` | signierte Nachrichten, Ledger-Übergänge, kein Netz |
| Netzsimulationen 5.3, Mehrprozesstest 5.4 | tatsächlicher Fortschritt |

### 5.6 B+

B+ ist in der Basis nicht vorhanden (keine Implementierung in `1faf85a`).
Nur die mitgelieferten Banddaten wurden gesondert geprüft
(`tools/v28/bplus_check.cpp`, `research/v28/bplus/bplus-check.txt`):
k = 8 blockiert höchstens 43 von 44; k = 9 blockiert alle ersten 44 in
81.823 Fällen, aber in keinem alle 197; k = 10 blockiert alle. Das bestätigt
27 für den alten und 30 für den 197er-Plan auf Bandebene. Das Phasen-/
Abschnittsargument wurde nicht unabhängig geprüft. Status: **teilweise**
(Datenprüfung), Implementierung **ungeprüft** (nicht vorhanden).

## 6. Recovery-Integration

In dev-q7 wurde keine parallele Recovery gebaut. Plan und API in
`docs/v028/RECOVERY-INTEGRATION.md`. Sonde gegen den Recovery-Patch
(`tools/v28/recovery_probe.py`, Ergebnis `research/v28/recovery-probe.json`):
der Patch lässt sich auf dev-q7 sauber anwenden; `Vault.check` ist
regelneutral (ok). Drei Lücken für dev-quorum: `snapshot.expand_configs`
lehnt Q7-Konfigurationszeilen ab, `heal.geometry.plan` und
`heal.rejoin.ReturnQueue.poll` nutzen `geo.local` (bei Q7 „nicht
unterstützt“). Diese Stellen müssen beim Zusammenführen auf
`Geometry.satisfied`/`accepts_counts` umgestellt werden.

Integrationsreihenfolge (Vorschlag): dev-quorum fertigstellen, dann dev-q7
auf den neuen Stand bringen (Merge durch Menschen), drei Lücken schließen,
`tests/v28` und die Recovery-Tests gemeinsam laufen lassen, Netzmatrix
wiederholen.

## 7. Bewertung je Bereich

| Bereich | Status |
|---|---|
| Q7-Regel, eine Implementierung | bestanden |
| Profilbindung (Genesis, Digest, Konfiguration, Nachrichten, Snapshot) | bestanden |
| Default-Profile unverändert (Bytes/Hashes) | bestanden |
| Mathematik (unabhängig) | bestanden |
| Signierte Positiv-/Negativtests beider Profile | bestanden |
| Guardian-Wechsel 2+2+2, 2+2+2+1, 4+4, 4+4+1 | bestanden |
| Sicheres Warten 3+3+2, 2+2+2+2 mit Wartegrund | bestanden |
| Partition 14/14, späte Nachrichten | bestanden (Simulator) |
| Nachfolgerausfall vor/nach Freeze | bestanden (Simulator) |
| Offene Zwei-Input-Zahlung über den Wechsel | bestanden |
| Mehrprozesstest | bestanden für Konsensfortschritt; Guardian-Wechsel im Mehrprozessbetrieb ungeprüft |
| Recovery-Integration | teilweise (Plan, Sonde; drei Lücken offen) |
| B+ | teilweise / ungeprüft (nicht in Basis) |
| Volle Regression | bestanden (1353/1353) |
| WAN, Mainnet, Sybil-Resistenz, Selbstheilung | ungeprüft, keine Aussage |

## 8. Offene Probleme und Risiken

1. **Widersprüchlicher Alt-Commit jenseits der Fehlergrenze:** Ein
   Commit-Zertifikat der alten Konfiguration für einen widersprüchlichen Wert
   wird von `_apply_coin` übernommen, solange die Münze unverbraucht ist
   (Verhalten der Basis v0.26). Ein späterer Commit der neuen Konfiguration
   löst `SafetyHalt` aus, zwei Finalisierungen entstehen nicht. Setzt mehr
   als die Fehlergrenze byzantinischer Sitze voraus. Nicht geändert, da es
   bestehendes Verhalten ist; sollte separat bewertet werden.
2. **Kohortenparameter in Tests:** Die Tests nutzen `cohort_rounds=1` und
   Qualifikationsminima 0, weil die Genesis-Kohorte 0 sonst die Ersatzwahl
   im kurzen Testlauf blockiert. Das Profil selbst behält die v26-Werte.
3. **Kohorten-Cap:** `recommended_cap(min_blocking)` ergäbe unter Q7 2 statt
   1; nicht angewandt, der Cap bleibt genesis-gepinnt 1.
4. **Kein BFT-Gesamtbeweis für Q7**; nur Schnittgarantien (Abschnitt 4).
5. **Recovery-Lücken** (Abschnitt 6) bis zur Integration.
6. **Kein WAN-Test**, kein Mehrprozess-Guardian-Wechsel.
7. Stand von dev-quorum nach dem Patch war nicht einsehbar.

## 9. Startanleitung und reproduzierbare Befehle

Siehe `docs/v028/TESTNETZ.md`. Kurzform:

```
PYTHONPATH=src python -m pytest -q -p no:cacheprovider tests/v28
PYTHONPATH=src python tools/v28/netlab.py --jobs 3 --out /tmp/netlab v28-q7:17:222 v28-q7:25:332
PYTHONPATH=src python tools/v28/process_q7.py --profile v28-q7 --out /tmp/process-q7.json
```

Erzeugte Schlüssel, Datenbanken und Laborbäume liegen in `/tmp` und nicht im
Repository.

## 10. Commit-Liste (dev-q7, älteste zuerst)

| Commit | Beschreibung |
|---|---|
| `dc17118` | v0.28 quorum: Q7 rule as a selectable geometry rule (7 x 4 seats only) |
| `7a768ce` | v0.28 profile v28-q7: bind the Q7 rule to genesis, config digest and snapshots |
| `6ffa139` | v0.28 diagnostics: rule-aware analysis and concrete transition wait reasons |
| `fd9054e` | v0.28 explorer: show the Q7 rule instead of dual-floor thresholds |
| `6e57903` | v0.28 snapshot: place the genesis-geometry check after the trust set |
| `b55652d` | v0.28 quorum: Geometry.accepts_counts for analysis over count vectors |
| `3f5f880` | tests/v28: exact Q7 geometry checks against an independent 21-group reference |
| `af7acf1` | tests/v28: profile binding of v28-q7 and signature-level negatives |
| `40d7f5e` | tests/v28: signed guardian change with an open payment on persistent ledgers |
| `9206b15` | v0.28 network and process labs for Q7, recovery integration probe |
| `de8db52` | docs/v028: Q7 proof with limits, recovery integration plan |
| `d556b62` | docs: v28-q7 testnet guide, protocol section 6 and changelog; B+ research check |
| `fc39e6d` | research/v28: netlab matrix results (13 runs) and recovery integration probe |
| `75277a3` | research/v28: 28-guardian multi-process runs (v28-q7 and dual control) |
| (letzter) | docs/v028: Abschlussbericht, SHA256SUMS neu erzeugt |

## 11. Geänderte Dateien

| Datei | + | − |
|---|---:|---:|
| `CHANGELOG.md` | 7 | 0 |
| `docs/v028/Q7.md` | 144 | 0 |
| `docs/v028/RECOVERY-INTEGRATION.md` | 106 | 0 |
| `docs/v028/TESTNETZ.md` | 86 | 0 |
| `docs/v19/PROTOCOL.md` | 12 | 0 |
| `research/v28/bplus/bplus-check.txt` | 4 | 0 |
| `research/v28/bplus/expanded.txt` | 197 | 0 |
| `research/v28/bplus/maps.txt` | 44 | 0 |
| `research/v28/netlab/summary.jsonl` | 13 | 0 |
| `research/v28/netlab/v26-decentralized-17-222.json` | 66 | 0 |
| `research/v28/netlab/v26-decentralized-22-44.json` | 49 | 0 |
| `research/v28/netlab/v28-q7-17-222.json` | 49 | 0 |
| `research/v28/netlab/v28-q7-21-2221.json` | 49 | 0 |
| `research/v28/netlab/v28-q7-22-44.json` | 49 | 0 |
| `research/v28/netlab/v28-q7-23-split.json` | 92 | 0 |
| `research/v28/netlab/v28-q7-24-441.json` | 49 | 0 |
| `research/v28/netlab/v28-q7-25-332.json` | 67 | 0 |
| `research/v28/netlab/v28-q7-26-2222.json` | 67 | 0 |
| `research/v28/netlab/v28-q7-27-succ-before.json` | 69 | 0 |
| `research/v28/netlab/v28-q7-28-succ-after.json` | 77 | 0 |
| `research/v28/netlab/v28-q7-29-clean.json` | 48 | 0 |
| `research/v28/netlab/v28-q7-31-222.json` | 49 | 0 |
| `research/v28/process-q7.json` | 95 | 0 |
| `research/v28/process-v26-control.json` | 95 | 0 |
| `research/v28/recovery-probe.json` | 30 | 0 |
| `src/omunta/audit/accounting.py` | 1 | 1 |
| `src/omunta/audit/cooperative.py` | 2 | 2 |
| `src/omunta/audit/reserve.py` | 1 | 1 |
| `src/omunta/core/certs.py` | 10 | 5 |
| `src/omunta/core/genesis.py` | 5 | 2 |
| `src/omunta/core/params.py` | 15 | 5 |
| `src/omunta/core/quorum.py` | 163 | 7 |
| `src/omunta/core/registry.py` | 7 | 3 |
| `src/omunta/econ/concentration.py` | 6 | 6 |
| `src/omunta/econ/decentralization.py` | 3 | 1 |
| `src/omunta/explorer/static/app.js` | 4 | 2 |
| `src/omunta/node/operator_ui.py` | 17 | 1 |
| `src/omunta/ocgp/security.py` | 3 | 3 |
| `src/omunta/ocgp/state.py` | 2 | 2 |
| `src/omunta/ocgp/transition.py` | 110 | 0 |
| `src/omunta/snapshot.py` | 14 | 3 |
| `tests/v28/conftest.py` | 7 | 0 |
| `tests/v28/fixtures/Q7-Pruefvektoren.json` | 7922 | 0 |
| `tests/v28/q7_lab.py` | 115 | 0 |
| `tests/v28/q7_netlab.py` | 273 | 0 |
| `tests/v28/q7_reference.py` | 51 | 0 |
| `tests/v28/test_q7_handover_signed.py` | 264 | 0 |
| `tests/v28/test_q7_math.py` | 240 | 0 |
| `tests/v28/test_q7_network.py` | 23 | 0 |
| `tests/v28/test_q7_profile.py` | 252 | 0 |
| `tests/v28/test_q7_recovery_rules.py` | 139 | 0 |
| `tools/v28/bplus_check.cpp` | 71 | 0 |
| `tools/v28/netlab.py` | 66 | 0 |
| `tools/v28/process_q7.py` | 214 | 0 |
| `tools/v28/recovery_probe.py` | 101 | 0 |
| `docs/v028/ABSCHLUSSBERICHT.md` | neu | |
| `SHA256SUMS` | neu erzeugt | |
