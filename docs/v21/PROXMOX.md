# Privates 32-Knoten-Labor

OptiPlex 3070 SFF, i5-9500, 16 GB. Als Versuch eine Linux-amd64-VM mit
6 vCPU, Host-CPU, 10–12 GiB festem RAM, 60 GiB VirtIO-SCSI-Disk, SSD-Trim
und Docker Compose v2 mit Volume-Unterverzeichnissen verwenden. Platz für
Proxmox und Host-Cache lassen. 60 GiB sind ein Startwert für Kurztests.
Für Dauerbetrieb frühzeitig mehr Platz bereitstellen. Keine produktiven Keys.

```sh
docker build -f docker/Dockerfile -t c3t-cash:0.21-lab .
tools/v21/lab.sh config -q
tools/v21/lab.sh up -d --no-build
tools/v21/lab.sh ps
tools/v21/lab.sh logs --tail 20 full0
curl -fsS http://127.0.0.1:8745/v1/rewards
tools/v21/lab.sh exec -T wallet cat /var/lib/c3t/wallet-ui.token
tools/v21/lab.sh exec -T wallet-b cat /var/lib/c3t/wallet-ui.token
```

Das Projekt c3t-v21-lab hat sein eigenes Volume. Der Wrapper setzt die Ports
für alle Aufrufe. Die vier Guardians und 28 Full Nodes arbeiten mit 15 Sekunden.
Wallets und Explorer lesen full0. Das v20-Labor behält seine eigenen Ports und
sein eigenes Volume. Auf der Ziel-VM nur ein Labor gleichzeitig betreiben.

```sh
ssh -N -L 8745:127.0.0.1:8745 -L 8750:127.0.0.1:8750 -L 8751:127.0.0.1:8751 -L 8760:127.0.0.1:8760 user@vm
```

Wallet A unter http://127.0.0.1:8750/#token=… und B unter Port 8751 öffnen.
Die jeweilige Adresse aus Receive verwenden. Im Explorer unter
http://127.0.0.1:8760/#/rewards die zertifizierten Lieferungen kontrollieren.
Nach einer Rotation mit verfügbarem Guthaben auf full0 auf der VM ausführen.

```sh
OP=$(curl -fsS http://127.0.0.1:8745/v1/rewards | python3 -c 'import json,sys; print(json.load(sys.stdin)["local_operator"])')
curl -fsS "http://127.0.0.1:8745/v1/guardian/$OP"
tools/v21/lab.sh exec -T full0 c3t guardian claim --keys /var/lib/c3t/keys --operator "$OP" --to "$WALLET_A"
tools/v21/lab.sh exec -T r0-g0 c3t guardian claim --keys /var/lib/c3t/keys --to "$WALLET_A" --amount 5
```

WALLET_A vorher auf die eigene Testadresse setzen. Nach Bestätigung 1,25
Test-C3T aus A an B senden und die Transaktions-ID im Explorer prüfen.

```sh
tools/v21/lab.sh restart full0 wallet-b
tools/v21/lab.sh stop
tools/v21/lab.sh start
df -h
docker system df
```

Keine Löschoption für Volumes verwenden. Bei Neustarts auf einen neuen
zertifizierten Schritt warten. Die lokale Operatoroberfläche ist im
Compose-Netz absichtlich nicht veröffentlicht. Verwaltung über die lokale
CLI oder den [nativen Aufbau](OPERATOR_GUIDE.md).
