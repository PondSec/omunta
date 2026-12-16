# C³T Cash v0.21.0 · Ergebnisbericht vom 16. Dezember 2026

**Entscheidung** Das private Forschungsnetz kann weiter getestet werden.
Für öffentliche Teilnahme und wirtschaftlich relevante Guthaben fehlen
wesentliche Voraussetzungen. Die Rohdaten liegen in [research/v21](../../research/v21/).
Die [Abnahmematrix](ACCEPTANCE_MATRIX.md) trennt fehlende Originalquellen,
frühere Befunde und neue Anforderungen.

## Ergebnisse und offene Punkte

1. **Was wurde umgesetzt?** Eine getrennte Genesis für zugewiesene
   Archivfragmente, direkte Lieferung, signierte Quittungen, zertifizierte
   Gutschriften und ein eigenständiges Kontrollprogramm. Hinzu kommen lokale
   Betreiberverwaltung, Wallet-Sprachwahl, Offline-Einzelclaims und ein
   Käuferexperiment mit echten Testcoins.
2. **Welche früheren Lücken wurden geschlossen?** Der kombinierte Refund-Fall
   mit 48 Inputs und zwei Neustarts, die Persistenz von Abhängigkeiten und
   Originalstimmen, der Prozesslauf mit gleichzeitigem Guardian-Neustart und
   der Import einer einzeln autorisierten Auszahlung wurden praktisch geprüft.
   Bei SQLite-Schreibfehlern wird der neue Registerzustand nicht vorzeitig sichtbar.
3. **Was bleibt offen?** Große Einzelobjekte können den Sync-Cursor blockieren.
   Der Prüfer unterstützt statische Sitze. Nicht alle Texte sind übersetzt.
   Offene bezahlte Aufnahme, unvoreingenommene Zuteilung, echte Nachfrage,
   Schlüsselwechsel, lückenlose Übergabe von Sperren und Langzeitversuche
   fehlen. Die ursprünglich erwähnten 23 IDs sind in den verfügbaren
   Quellen nicht enthalten. Sie wurden nicht durch andere Testnummern ersetzt.
4. **Tests.** 790 bestanden, 0 fehlgeschlagen, 0 übersprungen in 350,95 s im sauberen Export a290342. Der gezielte Lauf v0.19–v0.21 mit 109 Tests
   ist darin enthalten. Der erneute Prozesslauf im Export bestand 30/30 Schritte in 68 s, der frühere in
   72 s. Die separaten Skalierungstests mit 32 und 64 Guardians verfehlten
   ihre Ziele. Sie gehen nicht in die pytest-Zahl ein.
5. **Dauerbetrieb.** Das v0.20-Labor wurde von 15.12. 22:57:28 bis
   16.12. 05:23:57 UTC beobachtet. 489 Stichproben über 6 h 26 min 29,57 s,
   Schritte 134 bis 1680, größte Lücke 54,64 s, kein beobachteter Halt,
   API-Fehler oder lokaler Bilanzfehler. Keine durchgehende Überwachung
   danach. Die v0.21-Zahlungsläufe waren getrennt. Keine Betriebswoche.
6. **Ressourcen.** Gemessen über 644 Sekunden, RSS am Ende / Spitze in
   MiB und mittlere CPU in Prozent eines Kerns. Guardian 121,29 / 129,80
   und 4,047 %, Full Node 76,71 / 76,78 und 1,343 %, Wallet 47,79 / 72,39
   und 0,045 %, Explorer 35,26 / 36,96 und 0,012 %. Keine garantierten
   Mindestwerte. Einzelheiten in [PERFORMANCE.md](PERFORMANCE.md).
7. **Durchsatz.** 24 Zahlungen in drei Gruppen von acht unabhängigen
   Inputs. 1,070 TPS während der Zahlungsfenster, 0,377 TPS inklusive
   Einrichtung, Claims und Neustart. Keine Sättigungsmessung.
8. **Finalität.** Die QR-Zahlung von 1,25 Test-C3T erreichte nach 1,224 s
   die beobachtete Node-Finalität. Nach dem Wiederanlauf blieb sie final.
   Ein Einzelwert erlaubt keine Aussage über das 95. Perzentil.
9. **Verdienst der Full Nodes.** Die Genesis legt Dienstschlüssel,
   Aufgabenlimit, Gewicht und Untergrenze fest. Nur fristgerechte
   Lieferungen mit beiden Quoren erhalten bei Zertifizierung ihre Quote.
   Fehlende Anteile bleiben ungeschöpft. Der verdiente Anteil wird kumulativ
   54/46 aufgeteilt. Erst der zertifizierte Claim erzeugt einen Wallet-Coin.
   1546 Schritte mit 6168 Aufgaben und 6060 Lieferungen wurden nachgerechnet.
10. **Kopien.** Ein kopiertes Prüfergebnis verdient null. Ein fremder Beleg
    ist nicht wiederverwendbar. Wer eine Kopie tatsächlich unter dem
    zugeteilten Schlüssel liefert, kann verdienen. Der Käuferlauf zahlte
    einem unregistrierten Anbieter für 4096 rekonstruierte Bytes 42 Atome
    aus bestehendem Guthaben. Delegation bleibt möglich.
11. **1500 zusätzliche Identitäten.** Ohne zusätzliche Rechte entsteht
    kein zusätzlicher Anteil. Bei unterschiedsloser Zulassung neben 1000
    ehrlichen Betreibern bekämen die 1500 Schlüssel 60 Prozent des gleich
    verteilten Dienstbudgets. Gegen irrtümlich zugelassene Aliase bietet
    das Roster keinen Nachweis gemeinsamer Kontrolle.
12. **Ein einzelner Beobachter.** Zwei verbotene signierte Aussagen samt
    historischem Kontext genügen für einen nachprüfbaren Beweis. Im
    Fünf-Prozess-Test erfolgte genau eine Verurteilung, beobachtet an
    allen Knoten nach spätestens 567,1 ms. Isolation oder ein zensierendes
    Quorum kann die Durchsetzung verhindern.
13. **Unbelegte Vorwürfe.** 1500 Einreichungen erhielten HTTP 422.
    Kein offener Beweis und keine Strafe auf den fünf Knoten. Nur
    verifizierte Beweise gelangen in die Weiterleitung. Schweigen und
    Ausfall allein führen zu keinem Reserveeinzug.
14. **Automatischer Beitritt.** Nein. Das System misst Aufträge und
    Lieferungen unabhängig von freien Sitzen. Das Interesse wird lokal
    gespeichert. Eine unabhängige Verfügbarkeitsbescheinigung fehlt.
15. **Wachstum.** Kein sicherer Live-Wechsel nachgewiesen. Separate
    Netze mit 4, 7, 10, 16 und 25 Guardians erreichten das Messziel.
    Der Übergang 4→7→10→16 wurde nur in der isolierten Prüfung signierter
    Übergabeberichte untersucht. Alte Coin-Entscheidungen dürfen nicht
    durch eine neue Gruppe verloren gehen.
16. **Proxmox.** Das 4+28-Labor mit zwei Wallets und Explorer lief in
    der Cloud. Die Ziel-VM auf dem i5-9500 wurde nicht vermessen.
    60 GiB sind bei den beobachteten Schreibraten nur für kurze Versuche
    vertretbar. Keine bestätigte Eignung für dauerhaften Betrieb.
17. **Parameter.** 20×/40 % als Vergleichsbasis behalten. Bei vier
    Guardians und vier Aufträgen gehen 95,24 % an Guardians, gegenüber
    74,07 % bei 28 Aufträgen und 70 % bei festem Budget. Für neue
    Testnetze die Restatomregel weighted-cursor vergleichen. Sie beseitigt
    die gemessene periodische Benachteiligung bei konstantem Budget.
    Der Floor garantiert keine absolute wirtschaftliche Sicherheit.
    Nach Emissionsende beträgt der Full-Node-Anteil derzeit null.
18. **Mathematische Aussagen.** Die endliche Summe der rechtsgeschobenen
    Emission begrenzt die Ausgabe auf 16.816.799,94534540 C3T. Die
    kumulative Rundungsdifferenz erhält den 46-Prozent-Anteil. Zwei
    q-Quoren unter n Sitzen schneiden sich in mindestens 2q−n Sitzen.
    Die gleichmäßige Restverteilung gilt unter den Voraussetzungen in
    [ECONOMIC_SECURITY.md](ECONOMIC_SECURITY.md). Bei gleicher beobachtbarer
    Antwort ist die physische Herkunft ohne weitere Annahmen unentscheidbar.
19. **Experimentelle Aussagen.** Recovery, Latenzen, Ressourcenwerte,
    Lieferquoten und Benutzerabläufe gelten für die gemessenen Szenarien.
    Der endliche Übergangstest prüfte unter anderem 19.079.424 Schnitte
    bei 16 Sitzen. Bei zwei fehlerhaften von vier Sitzen fanden sich zwei
    Gegenbeispiele unter 16 Schnitten. Kein vollständiger Beweis für
    asynchronen Betrieb mit wechselnden Gruppen.
20. **Mainnet-Hindernisse.** Fehlende dezentrale Zulassung, externe
    Nachfrage und Langzeitfinanzierung, Risiken durch gemeinsame Betreiber,
    Zensur, kompromittierte historische Schlüssel, unvollständige
    Synchronisation und unbewiesene Übergänge schließen eine Freigabe aus.

## Start und Reproduktion

[Proxmox und Compose](PROXMOX.md) beschreibt das 32-Knoten-Netz.
[Operator](OPERATOR_GUIDE.md) beschreibt die native Installation und
[Wallet](WALLET.md) die beiden Auszahlungswege. Keine alten Volumes löschen.
Für ein separates Testnetz ein frisches Verzeichnis benutzen. Die folgenden
Befehle laufen im Projektstamm mit aktivierter Python-Umgebung, Chromium
unter /usr/bin/chromium und freien lokalen Ports. Prozesslabore einzeln
starten. customer_lab und gossip_lab verwenden dieselben Ports.

```sh
out=$(mktemp -d)
python -m pytest -q --durations=8
python tools/v19/e2e_acceptance.py --report "$out/acceptance.md"
python tools/v21/language_lab.py
python tools/v21/operator_lab.py
python tools/v21/operator_lab.py --offline
python tools/v21/operator_lab.py --offline --model weighted-cursor
python tools/v21/customer_lab.py
python tools/v21/gossip_lab.py
python tools/v21/traffic.py --batches 3 --output "$out/payments.jsonl"
python research/v21/proofs.py
python research/v21/late_epoch.py
python research/v21/transition.py
python research/v21/rotation.py > "$out/rotation.csv"
cmp "$out/rotation.csv" research/v21/rotation.csv
cp research/v21/economics.py "$out/"
python "$out/economics.py"
cmp "$out/economics.csv" research/v21/economics.csv
cmp "$out/identities.csv" research/v21/identities.csv
python tools/v21/report.py
python tools/v21/scale.py --sizes 4 7 10 16 25
python tools/v21/scale.py --sizes 32 --timeout 120
python tools/v21/scale.py --sizes 32 64 --sparse --timeout 100
```

Die letzten zwei Lastversuche nur mit ausreichender Kapazität durchführen.
Die aktuelle Version misst parallel und vergleicht den zertifizierten Wert
des zweiten Schritts. Die früheren seriellen Messungen liegen unverändert bei.
report.py wertet die abgelegten Rohdaten aus. Für neue Compose-Messungen
die Dienste zuerst wie in PROXMOX.md starten. CHAIN unabhängig aus der
eigenen Genesis festlegen. Der Browserlauf erstellt zwei Wallets und
startet Dienste neu. Nur auf frischen, entbehrlichen Laborvolumes ausführen.

```sh
python tools/v21/accounting.py "$CHAIN"
python tools/v20/measure.py --compose docker/compose.v21.yml --output "$out/start.json"
python tools/v20/browser_lab.py --compose docker/compose.v21.yml --api http://127.0.0.1:8745 \
  --wallet-a http://127.0.0.1:8750 --wallet-b http://127.0.0.1:8751 \
  --explorer http://127.0.0.1:8760 --output "$out/browser.json"
python tools/v20/measure.py --compose docker/compose.v21.yml --output "$out/end.json"
```

Für den archivierten Laborstand benötigt die Nachrechnung zusätzlich
das frühere Datenvolume. Mit dem ursprünglichen Fingerprint und Kopf
`--steps 1546 --head 3762e65be8f1c6437e523c259a01028f961d89f203e5ff10f6c42744a9d67d56`
verwenden. Der Quellstand enthält keine privaten Testschlüssel oder
laufenden SQLite-Dateien.

### Getrennte Sieben-Tage-Versuche

Zuerst Speicherbedarf und Alarmierung prüfen. Für den ersten Befehl muss
das Compose-Labor laufen. Der zweite startet ein eigenes 4+1-Netz mit
temporärem Datenverzeichnis und schreibt eine neue Datei. Beide brechen bei
Prozessende ab. Die Dauer ist ein Sollwert, tatsächliche Laufzeit und
Ausfälle anhand der Zeitstempel prüfen.

```sh
python tools/v20/soak.py --project c3t-v21-lab --api http://127.0.0.1:8745 \
  --minutes 10080 --output "$out/week.jsonl"
python tools/v21/traffic.py --duration 604800 --pause 60 --output "$out/traffic-week.jsonl"
```

## Abschlussprüfung

Bei der ersten Regression führte das Zeichen ² im Betrag zu einem
unerwarteten ValueError. Nach Reproduktion wurde die Grammatik auf
ASCII-Ziffern eingeschränkt. Ein weiterer Lauf zeigte ein 3,02-s-Timeout
im historischen RPC. Die Wiederverwendung authentifizierter Präfixe
kontrolliert nun die gespeicherten Bytes. Änderungen an Commit-Signaturen
werden erneut geprüft. Die Quoren blieben unverändert.

Der Gegenversuch zur Annahme gleichmäßiger Belohnung fand 24 dauerhaft
unbezahlte von 32 Full Nodes bei einem Atom für vier Aufgaben in einer
festen Epoche. Die alternative Verteilung ist nur per neuer Genesis
aktivierbar. Der kontrollierte Käuferlauf zeigt außerdem, dass auch ein
Anbieter mit bloßem Zugriff auf ein anderes Archiv bezahlt werden kann.
Diese Ergebnisse schränken die Aussagekraft erfolgreicher Funktionstests ein.

### Quellstand kontrollieren

Die externe Prüfsummendatei neben das Quellarchiv legen. Vor dem Installieren
oder Testen in ein neues Verzeichnis entpacken und alle Dateien prüfen.
Die Prüfsumme schützt vor Übertragungsfehlern. Sie ist keine Signatur.

```sh
sha256sum -c c3t-cash-0.21.0-source.tar.gz.sha256
dest=$(mktemp -d)
tar -xzf c3t-cash-0.21.0-source.tar.gz -C "$dest"
python3 "$dest/tools/v20/manifest.py" verify "$dest"
```
