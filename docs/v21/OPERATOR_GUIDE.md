# Schnellstart

Aus dem Repository mit Python 3.13 und einem funktionsfähigen ML-DSA- und
ML-KEM-Anbieter. Ein frisches Laborverzeichnis verwenden.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -c constraints-dev.txt -e '.[test,research]' playwright
c3t devnet init --dir devnet-v21 --profile v21-custody --sizes 4 --full-nodes 1 --round-seconds 15
```

Für die optionale Oberfläche in devnet-v21/full0/node.toml unter [node]
den Eintrag `operator_port = 8755` ergänzen. Standardmäßig ist sie aus.
Die fünf Prozesse in getrennten Terminals mit aktivierter Umgebung starten.

```sh
c3td -c devnet-v21/r0-g0/node.toml
c3td -c devnet-v21/r0-g1/node.toml
c3td -c devnet-v21/r0-g2/node.toml
c3td -c devnet-v21/r0-g3/node.toml
c3td -c devnet-v21/full0/node.toml
```

Über http://127.0.0.1:8755/#token=… mit dem Wert aus
devnet-v21/full0/operator.token anmelden. Token vertraulich behandeln. Nach
Neustart gilt ein neuer Wert. Bei Fernzugriff denselben Port per SSH tunneln.
Die Oberfläche dient der Dienstteilnahme, lokalem Guardian-Interesse,
Auszahlungsplanung und Historie. Stoppen mit Ctrl+C und denselben Konfigurationen
erneut starten. Freiwilliges Abschalten der Lieferungen beendet keine schon
eingereichten Belege. Der Zuteilungsnenner bleibt im festgelegten Roster.

```sh
c3t rewards status --api http://127.0.0.1:18649
c3t payout status --data-dir devnet-v21/full0
```

Für das integrierte Netz mit zwei Wallets siehe [PROXMOX.md](PROXMOX.md).

Für die experimentelle Restatomverteilung eine separate Genesis erzeugen.
Das Verzeichnis muss neu sein. Die Ports sind vom obigen Aufbau getrennt.

```sh
c3t devnet init --dir devnet-cursor --profile v21-custody --sizes 4 \
  --full-nodes 4 --round-seconds 15 --reward-model weighted-cursor \
  --guardian-weight 20 --guardian-floor 40 --full-task-limit 4 \
  --api-base 28510 --p2p-base 28500
```

Alle erzeugten node.toml wie oben mit c3td starten. Die API von full0 liegt
dann auf 28514. Für den direkten Vergleich in einem neuen Verzeichnis
`--reward-model weighted` bzw. `--reward-model fixed-70-30` verwenden.
Ein Wechsel über vorhandenen Datenbanken wird nicht unterstützt.
Die Operatoranzeige trennt bezahlte Atome der letzten Runde, eigene
Gutschriften, Sperren, offene Aufgaben und die lokale Prozesslast.
CPU-Sekunden sind kumuliert. Die Datenbankgröße umfasst Ledger und
Signer inklusive WAL und SHM. Auszahlungen siehe [Wallet](WALLET.md).
