# Isoliertes Q7-Testnetz starten (Profil `v28-q7`)

Nur für ein **neu erzeugtes privates Testnetz**. Bestehende Netze werden
nicht migriert; ihr Profil (und damit ihre Quorumsregel) steht in ihrer
Genesis und bleibt unverändert. Alle Schlüssel unten sind lokal erzeugte
Wegwerf-Testschlüssel, keine unabhängigen Betreiber. Keine Mainnet-Freigabe.

## 1. Umgebung

```bash
python3 -m venv .venv-q7
.venv-q7/bin/pip install -c constraints-dev.txt -e '.[test]'
export PYTHONPATH="$PWD/src"
# ML-DSA/ML-KEM: pyca/cryptography 50 oder System-OpenSSL >= 3.5.
# Der historische Legacy-Testteil braucht OpenSSL 3.5 (LD_LIBRARY_PATH).
```

## 2. Genesis und Knotenverzeichnisse

Q7 verlangt genau sieben Regionen mit je vier Sitzen:

```bash
.venv-q7/bin/python -m omunta.cli devnet init --dir /tmp/q7net \
    --sizes 4,4,4,4,4,4,4 --profile v28-q7 --round-seconds 15 \
    --full-nodes 1 --p2p-base 29645 --api-base 28645
```

Jede andere Aufteilung lehnt die Genesis ab („quorum rule q7 needs exactly
7 regions with 4 seats each“). Der Fingerabdruck in der Ausgabe ist die
Chain-ID; das Profil `v28-q7` ist darin enthalten. Prüfen:

```bash
.venv-q7/bin/python -m omunta.cli genesis verify /tmp/q7net/r0-g0/genesis.json
```

Alle weiteren Parameter entsprechen `v26-decentralized` (Emission,
54/46-Aufteilung verfügbar/Reserve, Aufnahme, Kohorten-Cap, Wahlpolitik). Für Laborläufe ohne Dienstvorgeschichte gibt es
`--qualification-min-rounds 0 --qualification-min-tasks 0`; sie sind
genesis-gepinnt und gehören nicht in ein Netz mit echter Qualifikation.

## 3. Starten

Pro Knoten ein Prozess mit eigenem Datenverzeichnis:

```bash
for d in /tmp/q7net/*/; do
  .venv-q7/bin/python -m omunta.node.daemon -c "$d/node.toml" > "$d/node.log" 2>&1 &
done
```

Bei vielen Knoten auf einer Maschine (Anti-Eclipse-Grenze `max_per_ip`)
jedem Knoten eine eigene Loopback-Adresse geben; `tools/v28/process_q7.py`
zeigt das vollständig (28 Guardians, 1 Full Node, TLS-P2P).

## 4. Prüfen

```bash
curl -s http://127.0.0.1:28645/v1/quorum   # quorum_rule q7, min_blocking_keys 8, combined_min_conflict_keys 10
curl -s http://127.0.0.1:28645/v1/status   # step, version, halted
```

Der Explorer zeigt bei Q7 die Regel statt regionaler Schwellen.
Die Bedienoberfläche des Guardians zeigt unter „handover“ den Wartegrund
(`wait`: no-plan, await-freeze, await-seal, await-ready, mit fehlenden
Stimmen bzw. „quorum-capacity-missing“).

## 5. Reproduzierbare Tests

```bash
# Q7-Tests (ca. 20 min, davon 2 Netzläufe ab Genesis à ca. 8 min)
PYTHONPATH=src python -m pytest -q -p no:cacheprovider tests/v28
# vollständige Regression wie im Abschlussbericht
PYTHONPATH=src LD_LIBRARY_PATH=/opt/openssl35/lib python -m pytest -q -p no:cacheprovider tests
# Szenariomatrix auf dem Netzsimulator (Seeds wie im Bericht)
PYTHONPATH=src python tools/v28/netlab.py --jobs 3 v28-q7:17:222 v26-decentralized:17:222 ...
# 28 echte Prozesse
PYTHONPATH=src python tools/v28/process_q7.py --profile v28-q7 --out /tmp/process-q7.json
```

## 6. Was dieses Testnetz nicht ist

Kein WAN-Test, kein Dauertest, keine unabhängigen Betreiber, keine
Sybil-Abwehr. Ein bereits beschlussunfähiges Netz wird nicht automatisch
geheilt: es wartet, bis wieder ein Quorum der zuständigen Konfiguration
erreichbar ist. Es gibt keine Notwahl und keine Aufhebung einer Sperre nach
Zeitablauf.
