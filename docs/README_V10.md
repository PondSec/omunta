# C³T Cash

**Cryptographic Consistency Consensus — Topological Cash**

**Research Alpha v0.10.0a1 · Distributed State Continuity Engine (DSCE)**

Eigenständiges experimentelles Geldprotokoll. Kein Proof of Work, kein Proof of Stake, keine globale Reihenfolge unabhängiger Zahlungen. Normale PCs und Server; **keine verpflichtende Spezialhardware, kein HSM, kein TPM**. Die neue DSCE-Variante benötigt keine Einweg-Siegelschlüssel und vertraut nicht auf deren Vernichtung.

> **Nur wertlose Research-Coins.** Kein öffentliches, permissionless Mainnet. Die entscheidenden Sicherheitsannahmen und reproduzierten Gegenbeispiele sind dokumentiert. Keine Aussage über Anlagewert oder garantierte Sicherheit. Der bisherige v0.9-Protokollzweig bleibt ausführbar; DSCE ist eine bewusst inkompatible neue Genesis und ein separater Wire-Domain, keine Migration bestehender Coins.

## Die Idee und was sich in v0.10 ändert

Ein Angreifer soll durch das bloße Erzeugen von Netzwerkidentitäten keine Entscheidungsrechte gewinnen. Die Topologie der authentifizierten Vertrauensbeziehungen bestimmt die Zulassung in die Zahlungsgruppen (TAP). Transportrelays können beliebig sein. Wir trennen die Gültigkeitsautorisierung von der dauerhaften, verteilten Entscheidung über die Ausgabe eines Coins.

```mermaid
flowchart TD
  G[Authenticated Genesis] --> M[Serial mint object]
  M --> A[Coin A]
  M --> B[Coin B]
  T[Topological admission / transaction roster] --> W[5 of 7 validity endorsements]
  A --> W
  B --> W
  W --> V[Independent guard group per input]
  V --> Q[5 of 7 durable locks]
  Q --> P[Self-verifying final receipt]
  Q --> R[Independent proof recovery]
```

Jede Transaktion benötigt fünf Gültigkeitsautorisierungen aus ihrer bisherigen Zahlungsgruppe und fünf dauerhaft gespeicherte Signaturen aus einer gesonderten Kontinuitätsgruppe. Die Guardian-Gruppe ist deterministisch aus der Genesis und dem Input-ID abgeleitet. Unabhängige Ausgaben bleiben parallel verarbeitbar. Es gibt keinen weltweiten Blockleader. Es gibt jedoch feste, föderierte Guardian-Gruppen als neue Vertrauensannahme. Bis zu acht getrennte Gruppen mit je sieben Schlüsseln sind konfigurierbar; keine automatische Guardian-Rotation.

Bei 5-aus-7 überschneiden sich zwei Quoren in mindestens drei Identitäten. Solange höchstens zwei Guardian-Identitäten für einen Input jemals widersprüchlich signieren (auch durch spätere Schlüsseldiebstähle oder Rollback), können zwei konkurrierende Transaktionen kein finales Zertifikat erhalten. Selbst sieben gestohlene Schlüssel der separaten Zahlungsgruppe genügen hierfür nicht. Drei kompromittierte Guardian-Identitäten dagegen schon. Die Zahl beliebiger Relay-Identitäten ist für diese Garantie irrelevant.

## Geldpolitik

| Parameter | Referenzwert |
|---|---:|
| Währung | C³T Cash (C³T / ASCII C3T) |
| Initiale Belohnung | 20,00000000 C³T |
| Halving | 420.420 Emissionsrunden |
| Zielintervall | 300 Sekunden |
| Kleinste Einheit | 0,00000001 C³T |
| Genesis-Guthaben / Premine | 0 |
| Erstes Halving bei regelmäßigem Betrieb | 126.126.000 s (ca. 4 Jahre) |
| Maximale kumulierte Emission | **16.816.799,94534540 C³T** |
| Gründer-Sonderrechte | Keine Protokollrolle mit Sonderrechten |

Die Geldmenge ergibt sich aus der ganzzahligen Halving-Kurve. Der Marktpreis ist kein Protokollparameter. Die Belohnungen werden im Lab deterministisch an sieben Test-Adressen der aktuellen Mint-Zahlungsgruppe verteilt; wirtschaftliche Anreize, faire Teilnahme und die langfristige Zeitbasis sind offen. Die Zeitregel ist eine früheste zulässige Zeit, kein verifizierbarer weltweiter Takt.

## Quick start (Linux, Python 3.11+)

```bash
# Linux / Debian oder Ubuntu; libsodium wird fuer die alten Vergleichstests benoetigt
sudo apt-get install -y python3-venv libsodium-dev
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[research]'
c3t policy
make dsce
```

`make dsce` führt die neuen DSCE-Tests, das erschöpfende Quorum-Modell und einen 14-Prozess-TCP-Test aus. `make check`, `make research` und `make smoke` umfassen zusätzlich die früheren Varianten. Getestet auf Linux/Python 3.13; macOS/Windows sind für diese Ausgabe nicht getestet. Der POSIX-Lab-Betrieb ist nicht zur Internetfreigabe vorgesehen.

### Eigenes lokales Research Testnet

```bash
c3t-dsce-lab --dir ./dsce-lab init
# 14 getrennte Prozesse auf Loopback starten (7 Witnesses + 7 Guardians)
for i in $(seq 0 13); do
  c3t-dsce-lab --dir ./dsce-lab node "$i" > "./dsce-lab/node${i}.log" 2>&1 &
done
# sobald die Node-Logs die jeweilige Identitaet melden:
c3t-dsce-lab --dir ./dsce-lab summary
c3t-dsce-lab --dir ./dsce-lab mint
c3t-dsce-lab --dir ./dsce-lab wallets
```

Sende anschließend einen Test-Coin an einen öffentlichen Wallet-Schlüssel aus `wallets`:

```bash
c3t-dsce-lab --dir ./dsce-lab pay --wallet 0 --to PUBLIC_KEY --amount 1
c3t-dsce-lab --dir ./dsce-lab summary
# den tatsaechlichen Genesis-Fingerabdruck aus genesis.pin verwenden
c3t-dsce verify ./dsce-lab/history/verified.json --pin "$(cat ./dsce-lab/genesis.pin)"
```

`status INPUT_ID` fragt einen frischen signierten Zustand ab, `recover INPUT_ID` rekonstruiert ein vorhandenes finales Zertifikat aus Guard-Speicher, `recover-pending INPUT_ID DECISION_HASH` versucht explizit dieselbe bekannte Entscheidung zu vervollständigen. `resume` setzt eine lokal journalisierte Anfrage fort. Keine dieser Operationen löscht Sperren, senkt Quoren oder wählt eigenmächtig eine andere Zahlung aus. Lab-Schlüssel sind lokale unverschlüsselte Test-Secrets; niemals veröffentlichen oder für echte Werte verwenden. Beende die gestarteten Prozesse nach dem Test.

## Ergebnis v0.10

- 42 neue DSCE-Tests bestanden; 147 vorherige Regressionstests im vollständigen Lauf ebenfalls bestanden. Die abschließende neue Suite wurde separat erneut ausgeführt.
- 24.389 Quorum-Paare und Fehlerkonfigurationen, 12.393 abstrakte Lock-Belegungen; keine widersprüchlichen Quoren innerhalb des deklarierten Modells.
- 14 tatsächliche lokale TCP-Prozesse, 19 abrupte Neustarts und vier absichtlich nicht erreichbare Nodes im Integrationstest.
- 100-Identitäten-Test mit 90 bösartigen bzw. nicht kooperativen Identitäten unter expliziter Sitzverteilung; 100-Relay-Bootstrap mit 60 gefälschten, 30 veralteten und 10 aktuellen Präfixen.
- Reproduzierbare Gegenbeispiele: drei kumulativ kompromittierte Guardian-Schlüssel/gleichzeitige Datenbank-Rollbacks; 4:3-Split kann ein Objekt blockieren. **Keine unbedingte Sicherheit bei 90 % kompromittierten Guardians.**

## Dokumentation und nächste Arbeit

| Dokument | Inhalt |
|---|---|
| [DSCE_PROTOCOL](docs/DSCE_PROTOCOL.md) | Aktuelles Format, Sicherheitsmodell, Beweis und Recovery |
| [DSCE_TEST_REPORT](docs/DSCE_TEST_REPORT.md) | Neue ausführbare Messungen, Negativtests und Grenzen |
| [DSCE_ROADMAP](docs/DSCE_ROADMAP.md) | Priorisierte GitLab-Issues und Abnahmekriterien |
| [MONETARY_POLICY](docs/MONETARY_POLICY.md) | Emissionsparameter und ursprüngliche Geldpolitik |
| [PROTOCOL](docs/PROTOCOL.md) | Legacy-v0.9-Protokoll |
| [SECURE_STATE_ENGINE](docs/SECURE_STATE_ENGINE.md) | Legacy-Schlüsselvernichtung und persistenter Signer |
| [ROADMAP](docs/ROADMAP.md) | Früherer Backlog und gemeinsame langfristige Aufgaben |
| [SECURITY](SECURITY.md) | Sicherheitsmeldung, Einsatzgrenzen |
| `research/archive/` | Unveränderte frühere Forschungsarchive bis v0.9 |
| `research/v10/` | Tatsächlich erzeugte neue Testprotokolle und Modelle |

**Die größten offenen Blocker:** Guardian-Mitgliedschaft und langfristige Sicherheit gegen mobile Angreifer, sichere Wiederherstellung aus Konflikt-Splits, unabhängige öffentliche P2P-Kommunikation, formale Verifikation des vollständigen Protokolls, Datenverfügbarkeit und kompakte Proofs, atomare Multi-Input-Transaktionen, Quantenresistenz und Privatsphäre, wirtschaftliche Anreize und unabhängige Audits. Spezielle Hardware darf künftig zusätzliche lokale Härtung liefern, aber keine Teilnahmevoraussetzung sein. Eine Open-Source-Lizenz wurde noch nicht verbindlich gewählt (siehe `LICENSE-DECISION.md`).

## GitLab

Die CI-Definition enthält alte und neue Test-, Modell- und Netzwerkjobs. Sie ist lokal noch nicht auf deiner GitLab-Instanz ausgeführt worden. Keine generierten Schlüssel, Lab-Datenbanken, Tokens oder Backups committen. `SHA256SUMS` prüft die Release-Dateien.
