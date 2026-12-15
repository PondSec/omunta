# C³T Cash

**Cryptographic Consistency Consensus — Topological Cash**

Ein experimentelles, eigenständiges digitales Geldprotokoll mit objektbezogener Finalität, topologischer Zulassung und kurzlebigen kryptografischen Siegelschlüsseln. Kein Proof of Work. Kein Proof of Stake. Keine globale Reihenfolge unabhängiger Zahlungen.

> **Research Alpha v0.8.0a1 — ausschließlich wertlose Test-Coins.** Dieses Repository enthält einen ausführbaren Python-Referenzkern und lokale TCP-Node-Prozesse. Es ist kein sicheres Mainnet, kein Investmentprodukt, kein öffentliches permissionless P2P-Netz und noch nicht quantenresistent. Es gibt keine Garantie gegen 90 % kompromittierte Zeugen. Alle Sicherheitsannahmen und reproduzierten Gegenbeispiele sind Teil der Spezifikation.

## Die Idee

Die Größe einer Sybil-Region soll nicht automatisch deren Entscheidungsgewalt erhöhen. Ein offenes Transportnetz verteilt selbstverifizierbare Daten; ein separater Vertrauensgraph kontrolliert die Zulassung begrenzter Zeugenpositionen. Für jeden Coin existiert genau ein autorisierter Nachfolger. Emissionen werden über ein separates, serielles Mint-Objekt abgewickelt. Verschiedene Coins müssen sich nicht auf eine gemeinsame zeitliche Reihenfolge einigen.

```mermaid
flowchart TD
  A[Authentic Genesis] --> M[Mint object: certified emissions]
  M --> C1[Coin A]
  M --> C2[Coin B]
  M --> M2[Next mint object]
  C1 --> D1[Transfer or split]
  C2 --> D2[Independent transfer]
  C2 -->|Alternative successor| R[Authorized witness handoff]
  T[Topological admission proof] --> R
  Q[Prepare + commit + irreversible seal] --> D1
  Q --> D2
  Q --> R
  Q --> M2
```

Die zwei Kanten aus Coin B sind **konkurrierende Alternativen**, nicht zwei gleichzeitig erlaubte Nachfolger. Verifizierer akzeptieren nur gültige, versiegelte Entscheidungen.

## Geldpolitik

| Parameter | Festgelegter Referenzwert |
|---|---:|
| Währung | C³T Cash (C³T / ASCII C3T) |
| Initiale Belohnung | 20,00000000 C³T |
| Halving | alle 420.420 Emissionsrunden |
| Zielintervall | 300 Sekunden |
| Kleinste Einheit | 0,00000001 C³T |
| Genesis-Guthaben / Premine | 0 |
| Erste Halving-Dauer bei regulärem Betrieb | 126.126.000 s (ca. 4 Jahre) |
| Maximale kumulierte Emission | **16.816.799,94534540 C³T** |
| Gründer-Sonderrechte | keine Protokollrolle mit Sonderrechten |

Die maximale Emission ist das Ergebnis der ganzzahligen Halving-Regeln, nicht eine separate frei wählbare Zielzahl. Der Marktpreis ist kein Protokollparameter. Im Alpha werden Belohnungen deterministisch an sieben aktuelle Test-Zeugen-Zahlungsadressen verteilt; dies ist kein finaler wirtschaftlicher Anreizmechanismus. Die Zeitregel ist eine früheste zulässige Zeit, kein verifizierbarer globaler Takt. Siehe [Geldpolitik](docs/MONETARY_POLICY.md).

## Was implementiert ist

- SHA3-256, strikt begrenzte kanonische Nachrichten, getrennte Signaturdomänen, echte Ed25519-Signaturen.
- Authentifizierter Genesis-Hash, Geldmengenprüfung, single-input Coin-Transfers mit Split, separater Mint-Zustand.
- 5-aus-7 Prepare-/Commit-Zertifikate und unabhängige 5-aus-7 Siegel-Zertifikate; persistente Sperren und zertifizierte Rundenwechsel.
- TAP: fünf signierte, knotendisjunkte Vertrauenspfade und alte Finalität für den Austausch einer Zeugenposition; Coin- und Mint-Handoff.
- Nativer RAM-Siegelschlüssel: libsodium Guard Pages, verpflichtendes `mlock`, explizite Zeroization mit nativer Nullprüfung, nicht rekonstruierbar aus einem Master-Seed.
- SQLite-Outbox: Signatur und Commit-Nachweis vor Schlüsselvernichtung sichern; nach erfolgreichem Wipe freigeben, idempotent wieder ausliefern; niemals verlorene Schlüssel neu erzeugen.
- Loopback-TCP-Lab: sieben Zeugen, drei Relays, manueller Controller mit Genesis, Mint, Pay, Status, Journal-Recovery und Proof-Export.
- Historische und aktuelle Experimente, Testprotokolle, Gegenbeispiele und GitLab-CI-Konfiguration.

**Nicht implementiert:** automatisch permissionless Mitgliedschaft, hardwaregestütztes Anti-Rollback, persistente nicht-exportierbare aktive Siegelschlüssel, autonome BFT-Netzwerkliveness, Internet-P2P, atomare Multi-Input-Transaktionen, produktive Gebühren/Anreize, PQ-Signaturen, Privatsphäre, skalierbare kompakte Historie. Diese Punkte sind nicht bloß Optimierungen.

## Quick start (Linux, Python 3.11+)

Getestet: Linux / Python 3.13, libsodium, cryptography 46.0.4. macOS ist ein Zielsystem, hier nicht getestet. Windows ist für dieses POSIX-Referenzlabor nicht unterstützt.

```bash
# Debian / Ubuntu; andere Distributionen entsprechend
sudo apt-get update
sudo apt-get install -y python3-venv libsodium-dev
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[research]'
c3t policy
c3t doctor
c3t demo --output demo-results.json
pytest -q
python tools/model_check.py
python tools/graph_stress.py
python tools/lab_smoke.py
```

`c3t doctor` prüft die lokale native Speicheroperation, nicht das vollständige Sicherheitsmodell. `c3t demo` startet zehn tatsächliche lokale Prozesse, prägt wertlose Test-Coins, beendet zwei Zeugen vor dem Aufbau der neuen Coin-Schlüssel und führt eine Zahlung aus. Mehrere lokale Prozesse sind keine unabhängigen Sicherheitsdomänen. Ohne Installation funktioniert auch `PYTHONPATH=src python -m c3t_cash.cli demo`.

## Eigenes lokales Research Testnet

```bash
c3t-lab --dir ./lab init
# Bash: alle Prozesse dauerhaft laufen lassen, nicht suspendieren oder snapshotten.
for i in {0..9}; do c3t-lab --dir ./lab node "$i" > "./lab/node$i.log" 2>&1 & done
# Sobald alle Nodes gestartet sind:
c3t-lab --dir ./lab genesis
c3t-lab --dir ./lab mint
c3t-lab --dir ./lab wallets
c3t-lab --dir ./lab summary
# Einen Public Key aus der Wallet-Liste einsetzen:
c3t-lab --dir ./lab pay --wallet 0 --to PUBLIC_KEY_HEX --amount 1
c3t-lab --dir ./lab publish
# Bei abgebrochener Zahlung niemals einen neuen Konflikt erzeugen:
c3t-lab --dir ./lab recover
```

Nach erfolgreicher Genesis ist `lab/genesis.pin` der vertrauenswürdige Ursprung des Labs. `lab/proof.json` enthält öffentliche Nachweise; private Wallet-/Identity-Dateien, Tokens und Datenbanken gehören niemals ins Repo. Der Controller ist kein Finalitäts-Administrator, aber ein zentraler **Lab-Koordinator** für Requests und Datenverfügbarkeit. Stoppen mehrerer Zeugen zerstört ihre noch aktiven flüchtigen Siegelschlüssel; das Lab kann dadurch dauerhaft blockieren. Siehe [Testnet-Anleitung](docs/TESTNET.md).

## Repository

```text
src/c3t_cash/      Referenzkern, Kryptografie, Ledger, Witness, RPC, CLI
 tests/           Regressionen, native Keys, Crash- und Integrationsprüfungen
 tools/           Modellprüfung, Graph-Stresstest, manuelles TCP-Lab
 research/        Neue Belege und unveränderte frühere Archive
 docs/            Spezifikation, Threat Model, Schlüsselmanagement, Roadmap
 .gitlab-ci.yml   CI-Vorschlag für Linux-Runner
```

| Dokument | Inhalt |
|---|---|
| [Protokoll](docs/PROTOCOL.md) | Nachrichten, Zustände, Finalität, Handoff, Recovery |
| [Security Model](docs/SECURITY_MODEL.md) | Annahmen, Beweisargumente und harte Grenzen |
| [Key Erasure](docs/KEY_ERASURE.md) | Native Implementierung, Crash-Fenster, HSM-Plan |
| [Geldpolitik](docs/MONETARY_POLICY.md) | Exakte Emission, Halving und Anreizprobleme |
| [Testnet](docs/TESTNET.md) | Installation, Bedienung und Betriebsgrenzen |
| [Testbericht](docs/TEST_REPORT.md) | Ausgeführte Tests und reproduzierte Angriffe |
| [Roadmap](docs/ROADMAP.md) | Priorisierte Issues und überprüfbare Freigabekriterien |
| [Forschungshistorie](docs/HISTORY.md) | Ausgangsidee und Evolution v0.1–v0.8 |
| [Quellen](docs/SOURCES.md) | Primärliteratur und Standards |

## Sicherheitsgrenze

Sieben Zeugenpositionen, Quorum fünf, höchstens zwei adversariell kontrollierte Positionen pro relevanter Instanz. 90 von 100 Transport-/Netzwerkidentitäten dürfen bösartig sein, **wenn sie nicht mehr als zwei relevante Zeugenpositionen kontrollieren** und die ehrlichen Zeugen erreichbar sind. Drei kontrollierte Sitze können zwei konfliktäre Zertifikate erzeugen. Das ist experimentell demonstriert, kein versteckter Sonderfall. Topologie und signierte Pfade begrenzen Einfluss nur unter einer expliziten Annahme über echte Vertrauenskanten. Kryptografie kann unabhängige menschliche Betreiber nicht automatisch erkennen.

## Projektstatus und Lizenz

Die Bezeichnung ist ein Forschungsprojektname, keine wissenschaftliche Neuheitsbehauptung. Unabhängige Reviews, reproduzierbare Builds, formale Verifikation und öffentliche Testnet-Freigabe stehen aus. Eine endgültige Open-Source-Lizenz wurde noch nicht vom Projektinhaber festgelegt; siehe [LICENSE-DECISION.md](LICENSE-DECISION.md). Für den Beginn ein privates GitLab-Repository verwenden und keine realen Geldwerte zusagen.
