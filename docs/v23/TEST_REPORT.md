# Omunta dev · Testbericht

Ausgangspunkt ist PondSec/omunta, Branch dev bei ccf95fe. Gemeinsamer
Vorfahr des dort vorhandenen Stands und origin/main ist
5ba86c4d1c9200137e7aba92ad2b671f04bcf267. Der vorige Arbeitsstand hatte
die Basis mit 856 Tests und 30 Prozessschritten bereits getestet.
Die lokale C3T-Cash-Kopie blieb unangetastet.

| Revision | Prüfung | Ergebnis |
|---|---|---|
| 5ba86c4 | vorheriger v0.23-Ausgangslauf | 856 Tests und 30/30 Prozessschritte, vorliegende Berichte unter research/v23/baseline-* |
| a61adc7e43eb6e46cdd011fc4ca547ed653d97b8 | sauberer Git-Export, gesamte Suite | 992 bestanden, 1 übersprungen in 374,20 s |
| a61adc7e43eb6e46cdd011fc4ca547ed653d97b8 | konservatives Fünf-Prozess-Labor tools/v19/e2e_acceptance.py | 30/30 in 65 s |
| nach a61adc7 | gezielte Suite v23 plus v22 Snapshot-Tests nach Abhängigkeitskorrektur | 147 bestanden in 26,17 s |
| nach a61adc7 | zusätzlicher Seal-Nachholtest in test_ocgp_handover_sim.py | 1 bestanden in 8,16 s |
| f848553 | Bootstrap-Reproduktion N01–N05 und N08 im konservativen v21-Profil | 6/6 geprüft, null DNS-Aufrufe, N08 1500 Meldungen abgewiesen; N07 vorzeitig beendet, da der vorherige Test bereits einen Sitz entfernt hatte |
| f848553 | 64 Guardians, ein Auftrag, nominelles Fenster 65 s | letzte Stichprobe 49 von 65 RPC-Antworten, deren zertifizierter Schritt 0. Kein nachgewiesener gemeinsamer Schritt 2. |
| f848553 | fünf native Prozesse, erste Zulassung, erster Wechsel und Neustart | gemeinsamer Schritt 26, Sitz r0-g0 übernommen, Konfiguration 1, Bilanz erhalten, 67,837 s |
| f6d9ca7 | sechs Prozesse und Chromium in DE/EN, native Bewerbung, Sitzwechsel, Neustart, Dienst-Claim und Zahlung | gemeinsamer Schritt 27, Konfiguration 1, 10.000 Atome abgerufen, 9.999 Atome bezahlt, Bilanz erhalten, 70,967 s |
| 799e72d | zweite volle Regression aus sauberem Export | 993 bestanden, 1 übersprungen in 398,55 s. Der Skip betrifft den begrenzten ENOSPC-Mount ohne Root-Rechte. |
| 799e72d | Wheel und sdist aus isoliertem Export mit uv build --no-sources | gebaut und mit CycloneDX-Inventar und SHA-256 geprüft |
| f6d9ca7 | erneutes Wheel, sdist und CycloneDX-Inventar nach Worker-Korrektur | SHA-256 und lokaler Import aus dem installierten Wheel geprüft |

Python 3.13.5, System-libcrypto OpenSSL 3.5.7, ML-DSA-65 und ML-KEM-768.
Alle Prozessversuche lokal mit getrennten Schlüsseln. Die Regression
benutzt geerbte Python-Abhängigkeiten mit importiertem Quellstand über
PYTHONPATH. Das Python-Paket trägt im Branch noch die Version 0.22.0.
Die Artefakte sind über Commit und Prüfsumme identifiziert.
Die Buildprüfung belegt ein lokales plattformunabhängiges Python-Wheel.
Bitreproduzierbarkeit, getrennte Container- und Hardwarebuilds bleiben offen.

~~~sh
git archive a61adc7 | tar -x -C /pfad/zum/leeren/export
cd /pfad/zum/leeren/export
export PYTHONPATH="$PWD/src"
python -m pytest -q --durations=8
python tools/v19/e2e_acceptance.py --report /pfad/zum/ergebnis.md
~~~

Mit einer Python-Umgebung aus ADMISSION_AND_ROTATION.md ausführen.
Die gezielten Tests werden nicht zur Gesamtzahl addiert. Die beiden
Rohberichte heißen regression-a61adc7.txt und e2e-a61adc7.md.
Der erste Simulationsversuch startete die Bewerbung zu früh. Nach
Bindung an einen gemeinsamen zertifizierten Kopf reproduzierte er einen
SQLite-Eindeutigkeitsfehler beim Replay eines Seal. Die korrigierte
Anwendung gespeicherter Coin-Zeilen und der gezielte
Unterbrechungstest gehören zur abgegebenen Revision. Die erste
regionale Negativkontrolle erwartete bei drei Fehlern einen Konflikt.
Die gemessene Mindestüberschneidung beträgt vier. Der korrigierte
Test simuliert entsprechend vier kontrollierte Sitze.

Der erste Browserlauf auf 799e72d scheiterte mit „inactive custody“.
Die Runtime prüfte das alte Profil im Worker weiter per Namensgleichheit.
Die korrigierte Fassung nutzt die gemeinsame Eigenschaft des Profils.
Der Fragmenttest läuft für beide Profile. Die Browserprüfung auf f6d9ca7
öffnete die geschützte Betreiberansicht per Playwright. Die Oberfläche
zeigt den Wahlstatus. Antrag und Empfehlung wurden während dieses
Tests über CLI und den lokalen Socket eingegeben. Der QR-Wallet-Ablauf
im konservativen Labor und der OCGP-Operatorbrowser sind getrennte Tests.

## Vollständige Gründerablösung

Zusätzlich lief eine Simulation mit vier Gründern, vier unabhängig
erzeugten Mitgliedsschlüsseln und einem Beobachter. Dieselbe Chain
zertifizierte vier aufeinanderfolgende Übergaben. Die Knoten prüften
Version 4, drei nötige Stimmen, keine aktiven Gründersitze, gemeinsamen
zertifizierten Präfix und Erhaltung auf allen neun Knoten. Der gezielte
Test dauerte 12,84 s. Die unabhängigen Schlüssel standen auf demselben
Rechner. Eine vollständige Ablösung in einem realen Mehrpersonennetz
bleibt ein eigener Abnahmepunkt.

~~~sh
python -m pytest -q tests/v23/test_ocgp_handover_sim.py -k all_founder
~~~

Die optionale Direktweiterleitung wurde in zwei Kurzläufen auf 4ca6ca7
geprüft. 32 Guardians mit einem Full Node lieferten bei 30 von 33
Antworten Schritt 2. Bei 64 Guardians blieb der antwortende Teil
wie im Gegenlauf bei Schritt 0. Die beobachteten Grenzen und der
Wiederholungsbefehl stehen in [SCALING.md](SCALING.md).

Der spätere SQLite-Grenztest der neuen Commit-Zeugentabelle begrenzt
nur die Seiten dieser Testdatenbank. Bei SQLITE_FULL blieben Stimme,
Commit-once-Eintrag und gespeichertes Zeugnis unveröffentlicht.
Er ergänzt den übersprungenen echten tmpfs-Mount, ersetzt ihn nicht.

Die getrennte Regression v23, v22 und v19-Disziplin aus dem sauberen
Export 4ca6ca7 ergab 213 bestandene Tests und einen übersprungenen
tmpfs-Mount in 41,14 s. Sie enthält die Prüfung des Leader-/Beobachter-
Paares und des Flood-Ausweichpfads. Die Zahl wird nicht zur vollständigen
Regression addiert.

Der isolierte N07-Lauf aus Export 59211e9 startete mit vier aktiven
Guardians. Die 28 Full Nodes synchronisierten zum festgehaltenen
Zielstand in 6,23 s. Nach dem Abschalten des einen Einstiegspunkts
erreichten alle 28 sowie der beobachtete Guardian Schritt 18.
Der Lauf dauerte 93,2 s. N01–N05 und N08 stammen aus dem
vorherigen Stand f848553. N06 wurde als gezielter Unit-Test geprüft.
Diese Resultate beziehen sich auf das alte Custody-Profil in Omunta.
Der entsprechende Nachweis nach einem echten Guardian-Wechsel steht aus.

~~~sh
python tools/v22/join_lab.py --base 29500 --round-seconds 5 --only-n07 --output /pfad/n07/result.json
~~~

Der saubere Export aac0674 bestand 176 gezielte Tests in 44,70 s
(v23, v21-Dienstpfad, v22-Snapshot und v19-Disziplin). Darin ist der
Offline-Checkpoint-Befehl über einen echten Handover-Präfix geprüft.
Der danach ergänzte SQLITE_FULL-Zeugentest wurde einzeln ausgeführt
und bestanden. Beide vollständigen Regressionen bleiben mit ihrem
getesteten Code-Stand separat angegeben.
