# Laboranleitung v0.22 (Dell OptiPlex 3070 / Proxmox)

Diese Anleitung wurde **nicht** auf dem Zielhost ausgeführt. Getestet wurde in einem Cloud-Container (4 vCPU, 15 GiB RAM). Alle Werte für den Dell sind Prognosen bis zum ersten echten Lauf.

## VM

Linux amd64, bis 6 vCPU (Host-CPU), 10–12 GiB fester RAM, 60 GiB VirtIO-SCSI mit Discard/SSD-Emulation. Keine Änderungen an Sophos, Router oder produktiven Diensten; alle Ports nur auf 127.0.0.1, Zugriff per SSH-Tunnel. Nur ein Labor gleichzeitig.

## Freie Kapazität prüfen (vor jedem Start)

```sh
df -h /var/lib/docker
free -g
nproc
```

Mindestens 20 GiB frei für einen Kurztest. Den Dauertest nur mit Prognose aus `STORAGE.md` und Reserve starten.

## 4+28-Labor (Docker, v0.21-Compose mit v0.22-Image)

```sh
docker build -f docker/Dockerfile -t omunta:0.21-lab .   # Compose-Datei referenziert diesen Tag
tools/v21/lab.sh up -d --no-build
tools/v21/lab.sh ps
curl -fsS http://127.0.0.1:8745/v1/status
curl -fsS http://127.0.0.1:8745/v1/network
curl -fsS http://127.0.0.1:8745/v1/rewards/diagnosis
ssh -N -L 8745:127.0.0.1:8745 -L 8750:127.0.0.1:8750 -L 8751:127.0.0.1:8751 -L 8760:127.0.0.1:8760 user@vm
```

Wallets: `tools/v21/lab.sh exec -T wallet cat /var/lib/omunta/wallet-ui.token` (B: `wallet-b`). Neue Genesis mit frischen Wegwerfschlüsseln; nie einen alten Signer zweimal betreiben, keine Datenbankkopie als zweiten Signer starten.

Ressourcenwarnungen: Jeder Knoten hat den Abschnitt `[storage]` (`warn_mib` 2048, `halt_mib` 512, `warn_hours` 24). Unter `halt_mib` freiem Platz signiert ein Guardian keine neuen Stimmen mehr (identische, bereits journalisierte Stimmen dürfen wiederholt werden) und setzt erst ab 125 % von `halt_mib` fort. Status: `echo '{"cmd":"status"}' | socat - UNIX-CONNECT:/var/lib/omunta/admin.sock`.

## Prozesslabor ohne Docker (wie in diesem Bericht)

```sh
python3.13 -m venv .venv && . .venv/bin/activate && pip install -c constraints-dev.txt -e .
python tools/v22/storage_lab.py --minutes 20 --output research/v22/storage-local.json          # 4+28, 15 s
python tools/v22/storage_lab.py --round-seconds 300 --minutes 120 --output research/v22/storage-300s-local.json
python tools/v22/join_lab.py --output research/v22/join-local.json                             # N01–N05, N07, N08
python tools/v22/scale.py --sizes 4 7 10 16 25 32 --window 600 --output research/v22/scale-local.jsonl
```

## Dauertest (sieben Tage, nur bei ausreichender Kapazität)

```sh
mkdir -p ~/soak && nohup python tools/v22/soak_runner.py run --state ~/soak/run1 \
  --api http://127.0.0.1:8745 --data /var/lib/docker --min-free-gib 8 --days 7 > ~/soak/run1.out 2>&1 &
python tools/v22/soak_runner.py report --state ~/soak/run1
```

Der Beobachter startet und stoppt keine Knoten. Nach einem Neustart der VM denselben Befehl erneut ausführen: der Lauf wird fortgesetzt und die Pause als Lücke ausgewiesen. Unter `--min-free-gib` beendet er die Beobachtung (Exitcode 3) und löscht nichts. Der Bericht trennt Softwareversionen, zählt Neustarts, Halts, Abweichungen bei gleicher Höhe und Bilanzfehler. Eine verkürzte Woche wird nicht als Woche gezählt.

Unabhängige Bilanzprüfung während des Laufs: `python tools/v21/accounting.py` gegen die API (siehe `docs/v21/TEST_REPORT.md`).

## Hardwaremessung

`tools/v22/hwbench/README.md`. Das Paket klassifiziert die Maschine (physical / virtual-machine / container / emulated); nur `physical` gilt als Hardwareergebnis.

## Aufräumen

`tools/v21/lab.sh down` stoppt das Labor, Volumes bleiben erhalten. Keine Lastprozesse zurücklassen: `pgrep -fa omunta.node.daemon` muss danach leer sein.
