# Erster Beitritt ohne DNS-Pflicht (v0.22)

Status: **Laufzeitfunktion** (in `src/omunta/node/bootstrap.py` und `src/omunta/node/p2p.py`). Ohne Änderung an Konsens, Quoren oder Genesis.

## Vier getrennte Fragen

| Frage | Quelle | Wird nie daraus abgeleitet |
|---|---|---|
| Wohin kann ich mich verbinden? (Discovery) | Einladung, Paket, signierte Endpunktmeldungen, Adressbuch | Rolle, Stimmrecht |
| Wer hat zuletzt geantwortet? (Erreichbarkeit) | lokale Messung (`ok`, `fails`, `rtt`) | Vertrauen in Zustand |
| Wer ist das wirklich? (Authentisierung) | P2P-Schlüssel im TLS-gebundenen Handshake, erwartete Key-ID wird erzwungen (`key_mismatch`) | Guardian-Status |
| Wer darf abstimmen? (Stimmgewalt) | ausschließlich der lokal zertifizierte Registry-Zustand | Endpunktmeldung, Paket, DNS |

Die gepinnte Genesis-Fingerprint bleibt die einzige Vertrauenswurzel. Ein in einem Paket mitgelieferter Schlüssel ist nie seine eigene Vertrauenswurzel.

## Bausteine

- **Endpunktmeldung** (`announce`/`check_announcement`): `{key, host, port, seq, issued, expires}`, signiert mit dem P2P-Schlüssel, an die Chain gebunden. Laufzeit Standard 6 h, höchstens 7 Tage. Kein Rollenfeld. Adressregeln wie im bisherigen P2P (keine privaten/Loopback-Adressen außer im Labor mit `allow_loopback`). Neuere `seq` ersetzt ältere und entfernt die alte Adresse; abgelaufene oder Meldungen abgelöster (retired) Schlüssel werden verworfen. Weiterleitung einmal je (key, seq).
- **Adressbuch** (`AddressBook`, `peers.json` + `peers.json.good`): atomar ersetzt (tmp + fsync + rename). `.good` wird nur nach einer erfolgreichen authentisierten Verbindung aktualisiert und ist der Rückfall, wenn die aktuelle Datei beschädigt ist oder keine Adresse mehr antwortet. Meldungen werden samt Signatur gespeichert, damit `seq` und Ablauf einen Neustart überstehen.
- **Bootstrap-Paket** (`omunta-bootstrap-v1`): Chain, Konfigurationsversion und Digest, optional ein zertifizierter Referenzdatensatz, bis zu 64 signierte Endpunktmeldungen. Status: `verified` (Referenz unter lokal vertrauter Konfiguration geprüft), `unconfirmed` (wird nie als sicherer aktueller Zustand angezeigt), `invalid-reference`. Endpunkte sind in beiden Fällen nur Verbindungsversuche.
- **Einladung** (`omunta-invite:` + base64url(zlib(json))): bis zu 8 Einträge `[IP, Port, Key-ID]`, typisch < 400 Zeichen, passt in einen QR-Code. Keine Signatur nötig: die Key-ID wird beim Handshake erzwungen.
- **Peer-Zustandsautomat** (`PeerState`): idle → connecting → handshake → exchange → syncing → ready, sowie stale/backoff. Heartbeat (ping/pong) nach 10 s Ruhe, Sitzung gilt nach 40 s ohne Rahmen als tot. Backoff exponentiell (Basis 2 s, max. 300 s) mit Jitter.
- **Nachbarauswahl** (`choose`): lokal gemessene Zuverlässigkeit und Latenz, keine Selbstauskunft; ein Ziel je /16-Gruppe (IPv4) bzw. Präfixgruppe, Vielfalt über Quellen, 25 % Erkundung, höchstens 50 % der Slots auf Guardian-Endpunkte.
- **Outbound-only** (`listen = false`): Knoten ohne eingehenden Port. Kommunikation über ausgehende Sitzungen, Antworten auf derselben Sitzung.

## Bedienung

```
# Einladung eines laufenden Knotens erzeugen (Admin-Socket, lokal)
echo '{"cmd":"export_bootstrap"}' | socat - UNIX-CONNECT:DATA/admin.sock
# Kontakt importieren: Einladung, Paket (JSON) oder host:port[/kid]
echo '{"cmd":"add_peer","addr":"omunta-invite:..."}' | socat - UNIX-CONNECT:DATA/admin.sock
# Zustand
curl -s http://127.0.0.1:API/v1/network
```

`node.toml`, Abschnitt `[p2p]`: `invites = ["omunta-invite:..."]`, `package = "pfad/zum/paket.json"`, `listen = true|false`, `source_host`, `allow_loopback` (nur Labor).

`/v1/network` meldet `status` (`ok` oder `no-reachable-entry-point` mit deutschem Hinweis), bekannte und verifizierte Adressen, ein-/ausgehende Verbindungen, Quelle des Bootstraps und ob das Adressbuch von der Platte geladen wurde.

## Abnahme N01–N08

Echte Prozesse, siehe `tools/v22/join_lab.py`. N01–N05 bestanden (`research/v22/join-n01-n05-pre-rename.json`), N07 und N08 sind implementiert, aber nicht gelaufen. Simuliert ist: NAT = Knoten ohne Listen-Socket; getrennte Hosts = getrennte 127.x/16-Loopback-Adressen mit `source_host`. Echte Netzwerk-Namespaces standen im Container nicht zur Verfügung. DNS wird in den Beitrittsprozessen per `sitecustomize`-Hook blockiert und jede Anfrage protokolliert.

N06 (veraltetes Paket, abgelöster Schlüssel, einseitige Peersicht) ist als Unit-Test in `tests/v22/test_bootstrap.py` abgedeckt: falsche Chain wird abgewiesen, ein Paket ohne prüfbare Referenz bleibt `unconfirmed`, Meldungen abgelöster Schlüssel werden verworfen, und eine Meldung verleiht nie Guardian-Rechte.

## Ausfall der ursprünglichen Guardians

Bootstrap-Endpunkt weg ≠ Stimmrecht weg ≠ Quorum weg:
- Fällt ein Einstiegspunkt aus, nutzt der Knoten gelernte Adressen aus dem Adressbuch (N03, N07).
- Ein Guardian verliert sein Stimmrecht nur durch zertifizierten Registry-Wechsel (retire/evict), nie durch Unerreichbarkeit.
- Fällt mehr als das Fehlerbudget aus, stoppt der Fortschritt sichtbar; Quoren werden nicht abgesenkt. Ein vollständiger Ersatz aller ursprünglichen Guardians ist im konservativen Profil nicht automatisch möglich (siehe MEMBERSHIP.md).
