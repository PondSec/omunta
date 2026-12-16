# Hardwareversuche

Gemessen wurde Linux amd64 in der Cloud mit vier CPU-Kernen als cgroup-Quote
und 32 GiB Speicherlimit. Zwei private Docker-Labore sowie zeitweise Regression,
Chromium und separate Prozessgruppen teilten diese Umgebung. Das bildet die
Proxmox-Zielmaschine nicht exakt ab. Die angegebenen RSS-Werte sind weder
Mindestgrößen noch vollständiger VM-Verbrauch. Hinzu kommen Page-Cache,
Docker, TLS und SQLite-WAL.

| Gerät | Sinnvoller nächster Test | Offenes Risiko |
|---|---|---|
| Pi Zero 2 W 512 MB | 64-Bit-Linux ohne Desktop, einzelner Full Node, kleine Peerzahl, USB-Speicher | Speicher beim Replay und SD-Verschleiß |
| Pi 4 | SSD, Kühlung und Langzeit-Sync messen | Signaturen und IO-Latenz |
| Pi 5 | Guardian einzeln mit stabiler Netzversorgung und SSD testen | thermische Begrenzung |
| Linux arm64 | natives 64-Bit-Image mit beiden PQ-Selbsttests | andere Providerleistung |
| Apple Silicon | native CLI und getrennt Linux-VM messen | Virtualisierungsaufwand |
| i5-9500 | VM gemäß PROXMOX.md | Hostreserve und Plattenwachstum |

Keine dieser physischen Plattformen wurde in diesem Lauf vermessen.
Auf schwacher Hardware die Aufholrate begrenzen und gleichzeitig die
Konsenswarteschlange beobachten. Nie zur Entlastung auf Signaturprüfung verzichten.
