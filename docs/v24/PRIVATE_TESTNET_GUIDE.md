# Privates Mehrpersonen-Testnet v0.24 – Leitfaden

Status: **vorbereitet, nicht mit echten unabhängigen Personen durchgeführt.**
Alle Schritte wurden auf einem Rechner mit getrennten Prozessen,
Datenverzeichnissen und Loopback-Adressen geprüft (siehe
[TEST_REPORT.md](TEST_REPORT.md)). Testcoins haben keinen Wert. Es gibt
keine Übernahme von Testnet-Guthaben in ein künftiges Mainnet: jede
Genesis hat einen eigenen Fingerprint, jede Signatur bindet diesen
Fingerprint, und eine Test-Genesis darf keinen Netzwerknamen mit `main`
tragen (`core/genesis.py`, Test `test_testnet_genesis_cannot_claim_a_mainnet_name`).

Kein öffentliches Netzwerk starten. Nur eingeladene Personen, Adressen
werden außerhalb des Netzes ausgetauscht.

## Rollen

| Rolle | braucht | bekommt |
|---|---|---|
| Gründer (2, später ≥ 4) | Linux/macOS, Python 3.11+, feste IP oder Tunnel, Guardian-, Payout- und P2P-Schlüssel | Guardian-Sitz in der Genesis, **befristet** (bindende Amtszeit, Rotation) |
| Full Node | gleiches Paket, kein Kapital | Service-Pool-Platz, Service-Vergütung (54 % sofort, 46 % gesperrt) |
| Bewerber | Full Node mit erfülltem Service-Nachweis, neue Guardian-Schlüssel in eigenem Ordner | Guardian-Sitz nur über Zustimmung und zertifizierte Übergabe |

Ein Gründerprivileg gibt es nicht: Gründersitze unterliegen derselben
Amtszeit, demselben Cooldown und derselben Ablösung wie alle anderen.

## Teil A – Gründer

### A1. Schlüssel lokal erzeugen (jede Person für sich)

```sh
pip install omunta-0.24.0-py3-none-any.whl
omunta keygen --dir ~/omunta/keys          # guardian.key, payout.key, p2p.key (0600)
omunta genesis declare --keys ~/omunta/keys --network omunta-testnet-<name> \
    --seat r0-g0 --region r0 --label <pseudonym> --endpoint <ip>:9645 > decl-g0.json
```

Nur die Deklaration (öffentliche Schlüssel + Besitznachweise) wird
geteilt. Private Schlüssel verlassen nie den Rechner.

### A2. Genesis zusammenstellen (eine Person, alle prüfen)

```sh
omunta genesis assemble --network omunta-testnet-<name> --profile v24-open \
    --round-seconds 300 decl-*.json -o genesis.json
omunta genesis verify genesis.json        # Fingerprint, Quorum, premine 0, founder_allocation 0
```

Jede Person führt `genesis verify` selbst aus und vergleicht den
Fingerprint **über einen zweiten Kanal** (Telefon, persönlich).
`--round-seconds 300` ist normativ; kürzere Runden kennzeichnen ein
beschleunigtes Labor (Wallet und Explorer warnen).

Mit 2 Gründern toleriert die Geometrie keinen byzantinischen Sitz:
`genesis assemble` lehnt das ab. Mindestens 4 Sitze sind nötig. Für die
erste Phase mit 2 Personen betreibt jede Person 2 Sitze auf **getrennten
Rechnern**; das ist ausdrücklich keine unabhängige Betreiberverteilung
und wird in der Statusanzeige als Labor geführt. Sobald 4 Personen dabei
sind, wird über Bewerbung und Übergabe rotiert (Teil C).

### A3. Knoten starten

```toml
# ~/omunta/node.toml
[node]
data_dir = "/home/<user>/omunta"
genesis = "genesis.json"
fingerprint = "<fingerprint>"
name = "<pseudonym>"
operator_port = 8750          # Bedienoberfläche nur auf 127.0.0.1

[p2p]
listen_host = "0.0.0.0"
listen_port = 9645
bootstrap = ["<ip-anderer-gründer>:9645"]

[api]
listen_host = "127.0.0.1"
listen_port = 8645
```

```sh
omuntad -c ~/omunta/node.toml
```

Die Bedienoberfläche öffnet man mit dem Token aus
`~/omunta/operator.token` unter `http://127.0.0.1:8750/#token=…`
(entfernt per `ssh -L 8750:127.0.0.1:8750`). Alles weitere geht ohne
Terminal: Teilnahme, Auszahlung, Service-Pool, Amtszeit, Übergabe,
Bewerbungen und Zustimmungen (Deutsch/Englisch umschaltbar).

## Teil B – Teilnehmer mit Full Node (ohne Kapital)

1. Paket installieren, Genesis-Datei und Fingerprint vom Gründer
   bekommen, Fingerprint über zweiten Kanal bestätigen.
2. `omunta service keygen --dir ~/omunta/keys` (service.key, payout.key).
3. `node.toml` wie oben, ohne Guardian-Schlüssel, `operator_port` setzen.
4. Knoten starten, warten bis „Zertifizierte Schritte“ steigt.
5. In der Oberfläche **„Für Service-Pool anmelden“**. Status:
   „Wartet auf Aufnahme“ → „Aktiv im Pool“. Wer mehr als
   `service_inactivity` (8) zugewiesene Aufgaben hintereinander
   verpasst, wird inaktiv gesetzt und muss sich neu anmelden.
6. Vergütung: 54 % abrufbar, 46 % gesperrt bis zur Fälligkeit. Weitere
   Identitäten erhöhen die Gesamtemission nicht; sie teilen sich
   dieselben Aufgaben (siehe [ECONOMIC_ANALYSIS.md](ECONOMIC_ANALYSIS.md)).

Service-Rechte geben **nie** eine Guardian-Stimme.

## Teil C – Bewerbung und Guardian-Wechsel

1. Wenn die Oberfläche „Erfüllt Service-Nachweis: Ja“ zeigt, legt die
   Person einen **neuen** Schlüsselordner für den Guardian an
   (`omunta keygen --dir ~/omunta-guardian/keys`) und startet dafür einen
   zweiten Knoten mit eigenem Datenverzeichnis.
2. In dessen Oberfläche **„Als Guardian bewerben“**, Region, Pseudonym
   und den lokalen Ordner mit `service.key` des Full Nodes angeben. Der
   Service-Schlüssel signiert nur den Verknüpfungsnachweis; er wird nicht
   hochgeladen.
3. Amtierende Guardians sehen die Bewerbung unter
   „Guardian-Bewerbungen“ und stimmen mit „Zustimmen“ oder „Ablehnen“
   (Begründungscode) zu.
4. Zur nächsten Wahl (alle 20 Runden) wird geplant, eingefroren,
   versiegelt und übergeben. Die Oberfläche zeigt die Phase, gesammelte
   Übergabeberichte und READY-Signaturen. Fehlende Berichte werden nach
   Unterbrechungen automatisch bei Peers abgefragt.
5. Ablauf-Prüfliste für den ersten echten Wechsel:
   - [ ] alle Knoten zeigen dieselbe Version (`version` + 1)
   - [ ] der neue Guardian zeigt Rolle „guardian“
   - [ ] Zahlung mit Testcoins vor, während und nach der Übergabe
   - [ ] ein Neustart des neuen Guardians übernimmt die Rolle wieder
   - [ ] Bilanz `supply.conserved = true` auf allen Knoten

## Teil D – Ablaufplan

| Phase | Personen | Ziel | Abbruchkriterium |
|---|---|---|---|
| 1 | 2 Gründer, je 2 Sitze, 1–2 Full Nodes | Synchronisation, Zahlungen, Neustarts | Fork, `conserved=false`, Sicherheitsstopp |
| 2 | 4 Gründer, ≥ 3 Full Nodes | erste Bewerbung und vollständige Übergabe | Übergabe hängt > 3 Wahlperioden |
| 3 | ≥ 4 Guardians, ≥ 6 Full Nodes | mehrere Generationen, Gründer rotieren aus | Übergangsmandat ohne Nachfolger > `max_overdue_elections` |

Bei jedem Abbruch: Knoten stoppen, Logs und `GET /v1/status` sichern,
nichts reparieren, sondern berichten.

## Was dieser Leitfaden nicht leistet

- keine Sybil-Resistenz: viele Identitäten einer Person bleiben
  unerkennbar (siehe [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md));
- kein NAT-Traversal ohne Weiterleitung oder Tunnel;
- keine externe Sicherheitsprüfung.
