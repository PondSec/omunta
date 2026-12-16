# Architektur und Sicherheitsannahmen v0.22

## Neue und geänderte Bausteine

```
src/omunta/storage.py            verlustfreie kompakte Zeilen (pack/unpack, Bombenschutz, Legacy lesbar)
src/omunta/ledger.py             alle Blobs über storage; WAL-Grenze; Snapshot-Start; history_from
src/omunta/history.py            Historie mit Basis-Offset für Snapshot-Knoten
src/omunta/snapshot.py           attestierte Snapshots (experimentell)
src/omunta/consensus/signer.py   Pause/Resume (DiskGuard), prune_below (nur Lock-Zustand)
src/omunta/consensus/engine.py   prune nach Entscheidung
src/omunta/node/diskguard.py     Speicherwächter
src/omunta/node/chunks.py        Fragmente großer Datensätze, persistenter Spool
src/omunta/node/bootstrap.py     Endpunktmeldungen, Adressbuch, Pakete, Einladungen, Peer-FSM, Nachbarwahl
src/omunta/node/p2p.py           Adressbuch, Key-Pinning, Heartbeats, Outbound-only, Zähler je Nachrichtentyp
src/omunta/node/daemon.py        [storage], [p2p]-Erweiterungen, Admin-Befehle, /v1/network, /v1/metrics
src/omunta/node/custody.py       Lieferjournal und Vergütungsdiagnose
src/omunta/node/api.py           /v1/registry/fragment, /v1/rewards/diagnosis, software/started_unix in /v1/status
src/omunta/audit/dynamic.py      unabhängige Buchhaltung über wechselnde Sitze
src/omunta/research/*            Modelle (nicht aktiviert)
```

Unverändert: Konsensregeln, Quoren, Zertifikatsformat, Emission, Genesis-Daten, Profile. Neue P2P-Nachrichtentypen (`get_chunk`, `chunk`, `endpoint`, `ping`, `pong`) sind additive Laufzeitnachrichten; ältere Knoten verwerfen sie als unbekannt.

## Sicherheitsannahmen

1. **Vertrauenswurzel** bleibt die unabhängig gepinnte Genesis-Fingerprint. Weder DNS, noch Pakete, Einladungen oder Endpunktmeldungen verleihen Rollen oder Vertrauen.
2. **Fehlerbudget** f gemäß Geometrie (n=4: f=1). Sicherheit gilt nur innerhalb des Budgets; Gegenbeispiele jenseits davon sind dokumentiert (G10-Halt, Übergabe bei 4/2).
3. **Signer-Journal** ist dauerhaft und einmalig je Schlüssel. Es wird nie migriert, kopiert, zurückgerollt oder Teil eines Snapshots. Pruning entfernt nur Lock-Zustand bereits entschiedener Instanzen; jede abgegebene Stimme (Commit-once) bleibt.
4. **Speicherpause**: Unter der Halteschwelle werden keine neuen Signaturen abgegeben; identische, bereits journalisierte Stimmen dürfen wiederholt werden. Es entsteht also nie eine Stimme ohne dauerhaften Journaleintrag.
5. **Kompakte Speicherung** ist eine reine Darstellungsänderung: gespeichert wird nur, wenn `unpack(pack(raw)) == raw`. Beschädigte Zeilen werden abgewiesen, nicht repariert.
6. **Fragmente** sind an ein Manifest (Gesamthash, Länge, Fragmenthashes) gebunden; nur vollständig geprüfte Objekte werden dem Ledger übergeben, das sie wie jede Seite verifiziert. Objekte > MAX_WIRE bleiben protokollwidrig.
7. **Snapshots** setzen voraus, dass ein Quorum der aktuellen Konfiguration ehrlich attestiert und der Anker unter einer lokal vertrauten Konfiguration zertifiziert ist. Ein Snapshot-Knoten erkennt keine Konflikte vor seinem Start.
8. **Keine Strafe ohne Beweis**: Konfiszierung nur nach zertifiziertem, unabhängig prüfbarem Doppel-Signatur-Beweis. Fehlende Nachrichten, Diagnosen und Verfügbarkeitsklassen führen nie zu Strafen.
9. **Kein Geheimnis im Log**: Schlüssel und Wallet-Token werden nicht protokolliert; Admin-Befehle nur über den lokalen Unix-Socket.
10. **Labor-Abweichungen** (`allow_loopback`, `max_per_ip` 64 im Speicherlabor) sind auf Testskripte beschränkt und ändern keine öffentlichen Standardwerte.
