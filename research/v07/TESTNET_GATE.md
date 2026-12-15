# Freigabekriterien fuer das erste echte Research Testnet

Alle Coins bleiben wertlos, keine Handelsintegration und kein Mainnet-Genesis-Schlüssel. Der erste Aufbau darf eine vom Initiator veröffentlichte Test-Genesis verwenden, mit sieben bewusst konfigurierten Positionen. Mehrere Container auf einem Host sind für Fehlersimulation geeignet, keine sieben unabhängigen Fehlerdomänen. Keine Versprechen vollständiger Permissionlessness.

## Vor Integration

1. Verbindliches Threat Model festschreiben, v0.7-Bausteine nicht als fertige Spezifikation ausgeben.
2. Bestehende Ledger-Validierung und v0.7 Rundenwechsel, Siegel, Handoff, TAP und Emission in einer einzigen Zustandsmaschine integrieren. Besondere Tests: konkurrierender Spend/Handoff, unvollständige Übergabe, offline Besitzer, erneute Ausgabe, mehrere Inputs. Für das erste Testnet Multi-Input-Merge ggf. deaktivieren.
3. Kanonisches, strikt begrenztes Wire-Format, Hash-Domänen, Signaturkontext, Replay-Schutz. Testnet/Mainnet-Domänen trennen.
4. Für Entwicklung klassische Signaturen ausdrücklich als Testmodus; für produktive Architektur standardisierte PQ-Signaturen und Schlüssel-Lifecycle separat benchmarken. Kein Mainnet mit Ed25519-only.
5. Durable Write-before-sign, Crash-Recovery, keine Datenbank-Rollback-Akzeptanz. Das historische Siegel kann im ersten Testnet simuliert werden; keine Aussage über reale Löschung. HSM/Forward Security getrennt validieren.
6. Echte P2P-Discovery, gegenseitige Authentisierung, Gossip, direkte Witness-Links, Bandbreiten-/Queue-Limits, Sync, Datenverfügbarkeit, minimaler Wallet-CLI. Kein notwendiger einzelner Seed oder API-Server. Initiale Test-Peer-Listen sind ausdrücklich erlaubt.
7. Emission mit kleiner Testmenge und externem Test-Epochenlimit; echte Zeitbasis, Vergütung, Gebühren und Mainnet-Parameter bleiben gesonderte Forschungsfragen.

## Erste Netztests

- Sieben getrennte Witness-Prozesse, drei Relay-Prozesse, zwei Wallets.
- 100 Nodes/90 bösartige Transportidentitäten bei höchstens zwei kompromittierten relevanten Positionen.
- Separat 3 kompromittierte Positionen als erwarteter Gegenangriff.
- Cluster-Grenzen, fehlende Pakete, verspätete Nachrichten, Replay, falscher Genesis-Hash, widersprüchliche Vorschläge, Witness-Neustarts, Storage-Rollback, Crash zwischen Seal-Operationen, absichtlich zurückgehaltene Daten.
- Messung: Finalitätslatenz, Verfügbarkeit, korrekte Fehlermeldung bei Partition, Speicherkosten je Coin, Bandbreite, Datenlast der Herkunftsnachweise, Wiederherstellung nach Rundenwechsel.
- Keine Behauptung, dass ein Simulator bereits ein Testnet ersetzt.

## Mainnet-Stopper

Unabhängige Genesis-Fehlerdomänen, dauerhafte Sybil-/Admission-Annahmen, vollständige formale Sicherheits- und Liveness-Prüfung, tatsächliche historische Schlüsselsicherheit, produktive Zeit-/Emissions-/Incentive-Regeln, sichere Bootstrap- und Datenverfügbarkeitsmechanismen, integrierte Ledger-Invarianten und externe unabhängige Sicherheitsreviews. Ein vollständig offener Witness-Beitritt ohne zusätzliche Vertrauens- oder Ressourcenannahmen ist weiterhin nicht gelöst. Ein Research Testnet ist ausdrücklich kein Nachweis einer sichereren Bitcoin-Alternative.
