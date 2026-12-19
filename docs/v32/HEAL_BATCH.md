# HEAL-001d · Entscheidungsstapel im AQ7-Labor

Unter derselben vertrauenswürdigen Genesis und geprüften Epochensicht signieren
alle Sitze die kanonisch nach Coin sortierte Liste von einem bis 4096 Paaren
(Coin-ID, Transaktions-ID) über ihren Digest. Domäne, Chain, Konfiguration,
Epoche, Höhe, Kopf und Anzahl gehören zur Aussage. Der Import prüft jedes Paar,
jede Signatur und AQ7. Eine Teilmenge passt nicht zur ursprünglichen Signatur.

`python -m pytest -qs tests/v32/test_decision_batch.py` misst acht einzeln
signierte Listen gegenüber einer gemeinsamen Liste mit jeweils allen Signaturen.
Kanonische Bytes für Entscheidungen und Signaturen, ohne Transaktionskörper,
Transport und andere Snapshotdaten.

| Sitze | einzeln | gemeinsam |
|---:|---:|---:|
| 28 | 1.486.472 | 186.761 |
| 308 | 16.341.816 | 2.043.679 |

## Manifest aus finalisiertem AQ7-Zustand

`finalized_manifest` liest die verbrauchten Coins und ihre Transaktions-IDs
aus dem Zustand des AQ7-Laborknotens, nachdem dieser die Blöcke und Zahlungen
verifiziert hat. Ein AQ7-Zertifikat bindet Genesis, Konfiguration, Epoche, Höhe, Kopf,
Anzahl und geordnete Digests aller Stapel. Der Prüfer gibt die vollständige
Liste erst nach Prüfung des Quorums aus. Fehlende, doppelte, umsortierte und
veränderte Stapel werden abgewiesen. Ein Test finalisiert eine signierte
Zahlung mit zwei Eingängen und prüft beide Stapel am selben Kopf.

Die Aussage hängt davon ab, dass jeder Signierer das Manifest am gleichen
finalisierten Kopf aus seinem eigenen Zustand ableitet. `verify_payments`
prüft zusätzlich die Besitzersignaturen und den exakten Abgleich aller
Transaktionseingänge mit dem Manifest. Jeder Eingang muss mit einem bereits
geprüften Transaktionsausgang oder einem unabhängig zertifizierten Payout
übereinstimmen. Der Aufrufer liefert diese Payouts für den Checkpoint.
Ein Labortest führt eine Zahlung und die Weitergabe ihres Ausgangs aus.

`finalized_checkpoint` erzeugt einen vollständigen Laborbeleg aus einem
AQ7-Knoten mit verifizierter Blockhistorie. Die Signierer binden den
Snapshot-Zustand, die zur Fortsetzung nötigen Messwerte und die bereits
ausgegebenen Payouts an das Entscheidungsmanifest. `restore_checkpoint`
prüft diesen Beleg mit explizit vorgegebener Chain und Genesis. Der
Empfänger prüft die Epochennachweise, das Checkpoint-Quorum und die
Zahlungskörper samt Payout-Herkunft. Erst danach erhält er eine neue
Laborreplik. Mit einem Datenbankpfad installiert der Import den geprüften
Checkpoint atomar in eine frische SQLite-Datei. Beim Neustart prüft der
Knoten den Checkpoint erneut und spielt spätere zertifizierte Blöcke nach.
Die wiederhergestellte Replik kann aus dem geprüften Zahlungspräfix und
den neuen Blöcken einen Folge-Checkpoint bilden. Der Labortest vergleicht
ihn mit dem Checkpoint eines Knotens, der die gesamte Historie verarbeitet
hat. Ein ungültiger Beleg erzeugt keine Datenbank, und eine bestehende
Datenbank bleibt erhalten.

AQ7 finalisiert Mehrfacheingänge atomar, daher weist dieser Pfad Refund-Coins
ab. Im bestehenden Node belegt eine Einzel-QC die Entscheidung für genau
einen Eingang. Refunds und Belege für Wallets und Peers verwenden diese QCs
weiterhin. Eine AQ7-Manifestunterschrift lässt sich nicht in die einzelnen
Signaturen umwandeln. Für die Integration in `omuntad` bleiben der
Transport vollständiger Belege und der Größenvergleich eines vollständigen
Checkpoints offen.

## SCALE-001h · Transportversuch

Der Rahmenversuch überträgt außerdem native Registry-COMMIT-Zertifikate.
Der Empfänger rekonstruiert 336 Signaturen, prüft sie gegen die Registry-Sicht
und reicht das Ergebnis an `check_qc`. Eine native Ankündigung und ihre Teile
verwenden eine eigene Domäne. Der Versuch läuft über Loopback-TCP mit dem
Peer-Rahmencodec. Die Anbindung an das Routing von `omuntad` bleibt offen.

Je Aussage und Runde hält der Empfänger höchstens zwei gleichzeitige
Abrufe. Eine weitere Quelle erhält erst nach Abschluss oder Abbruch einen
Platz. Die Obergrenze hängt von der Größe zweier Zertifikate ab, auch wenn
mehr Guardians Quellen anbieten.

Im nativen Versuch behält der Empfänger bei Verbindungsverlust die bisher
eingegangenen Teile. Nach erneuter Authentifizierung desselben Angebots
fordert er nur fehlende Teile an. Andere Digests werden als Wiederholung
abgewiesen. Das vollständige Zertifikat wird anschließend geprüft.

`python -m pytest -q tests/v32/test_cert_parts.py` prüft 336 echte Signaturen.
Ein Rahmen mit allen Signaturen scheitert am unveränderten 2-MiB-Limit.
Elf Teile mit je bis zu 32 Einträgen passen einzeln in 256 KiB. Der Empfänger
hält höchstens ceil(Sitze / 32) solcher Bytefolgen zuzüglich Verwaltungsdaten
und temporär dekodierter Signaturen. Der erwartete Digest bindet Konfiguration,
Aussage, Anzahl und alle Teile in Indexreihenfolge. Fremde Teile fallen bei
Abschluss auf. Selbst bei passendem Digest bleibt jede Signatur prüfpflichtig.

Im Labor wählt die aufrufende Schicht die erwartete Aussage und Runde lokal.
Der anbietende Guardian signiert den Digest, die Anzahl und den Kontext der
Übertragung. Je zugelassener Quelle bleibt höchstens eine Rekonstruktion mit
`ceil(Sitze / 32)` Teilen offen. Abbruch und Rundenende geben den Puffer frei.
Ein erneuter Abruf derselben Ankündigung beginnt mit leerem Puffer und prüft
am Ende alle Signaturen des Zertifikats. Der TCP-Labortest verwendet den
Peer-Rahmencodec, unterbricht einen Abruf nach dem ersten Teil und
rekonstruiert 336 Signaturen nach dem Neuverbinden. Jede Antwort passt
unter einen halben Standardrahmen. Die Einbindung in den Daemon und den
vollständigen Ablauf der Peer-Authentifizierung bleibt offen.

## HEAL-001b · Stücknachweise für große Dateien

`omunta.heal.pieces` indexiert Dateien in 256-KiB-Stücken und hält nur
die Hashes im Merkle-Baum. Der Nachweis bindet Dateigröße und Stückindex.
Der Empfänger prüft die exakte Stückgröße und einen logarithmischen Pfad
gegen den erwarteten Root. Im Test ließ sich ein Fragment mit 65 MiB plus
drei Byte stückweise verifizieren, ohne den ganzen Dateiinhalt zu halten.
Das separate Layout bindet sieben Stück-Roots an den Snapshot-Pin. Die
Erzeugung berechnet die Roots und prüft zugleich die Codec-Digests. Der
Layout-Prüfer erlaubt bis zu 256 MiB Snapshotdaten. Der Node verwendet
weiterhin das bisherige Layout mit seiner 64-MiB-Grenze. Der Empfang des
neuen Layouts und der speicherbegrenzte Import bleiben offen.

Der Node verwendet bei jedem Recovery-Versuch dieselbe private SQLite-Datei.
Ein Neuversuch verwirft den zuvor unvollständigen Import samt SQLite-Seitendateien.
Bereits geprüfte Fragmentstücke bleiben im Abrufverzeichnis erhalten. Beim
Abbruch wartet der Node auf den laufenden Datei-Import, bevor er ihn freigibt.

## Speicher beim Ledger-Neustart

Beim SQLite-Replay dekodiert der Node Coin-Entscheidungen in gespeicherter
Reihenfolge einzeln. Nur Entscheidungen, deren Eingangscoin noch fehlt,
werden für weitere Durchläufe gehalten. Der Snapshot-Test vergleicht den
neuen Ledger nach einem Neustart mit der vollständigen Historie und prüft
das unmittelbare Anwenden jedes dekodierten Datensatzes in diesem Fall.
Der Ledger hält weiterhin die bestehenden Coin- und Zertifikatsindizes.

Vor dem unabhängigen SQLite-Replay gibt die Wiederherstellung das erste Ledger-Objekt und das dekodierte Snapshot-Dokument frei. Ein Test prüft die Freigabe und vergleicht weiterhin den Zustand nach dem Replay.

SQLite sortiert zur Wiedergabe nur die Zeilen-IDs nach Sequenz und liest
die jeweiligen Zertifikatsdaten danach einzeln. Der temporäre Sortierbaum
enthält damit keine vollständigen Zertifikate.

Drei Wiederholungen je Stand nutzten dieselbe 17.022.976 Byte große
SQLite-Datei mit 1.024 verketteten Zahlungen und echten ML-DSA-65-Signaturen.
Die früheren und neueren Prozesse erreichten denselben Registry-Kopf und
Coin-Präfix mit erhaltener Geldmenge. Auf diesem x86-64-System mit vier
vCPU sank der Median der Spitzen-RSS von 68.244 KiB auf 67.712 KiB.
Der Median der Wiederanlaufzeit stieg von 1,932 s auf 2,146 s. Die reine
inkrementelle Dekodierung vor der Änderung des Sortierers hatte einen
höheren RSS-Median von 69.656 KiB. Die Messung betrifft das Öffnen einer
lokalen Datei in getrennten Python-Prozessen. Weitere Datenmengen und der
Netzwerkabruf wurden damit nicht gemessen.

Für die Wiederholung erzeugt `python tools/heal/replay_memory.py /tmp/heal-fixture --create 1024` einen neuen Datensatz. Derselbe Aufruf ohne `--create` misst das Öffnen. Mit `PYTHONPATH` auf das jeweilige Checkout-`src`-Verzeichnis verwenden beide Stände denselben Datensatz und das gleiche Messprogramm.

[Einzelmessungen](../../research/v32/heal_replay_memory.json) ·
[Messprogramm](../../tools/heal/replay_memory.py)

## Spitzen-RAM beim Snapshot-Import

Drei Vergleichsläufe je Stand importierten denselben 32.406.505 Byte großen
Legacy-Snapshot mit 1.024 verketteten Zahlungen und echten Signaturen.
Jeder Lauf erzeugte einen frischen Ledger, importierte den Snapshot, öffnete
SQLite erneut und verglich die resultierenden Zustände. Alle Läufe erreichten
denselben Kopf und einen Ledger mit 17.051.648 Byte. Nach der Freigabe des
ersten Ledger-Objekts vor dem Replay sank der Spitzen-RSS im Median von
108.356 auf 90.824 KiB. Die Medianzeit betrug 9,132 bzw. 10,062 s.
Die Messung betrifft den Dateiimport ohne Abruf über das Netzwerk.

Für eine Wiederholung `--include-snapshot` beim Erzeugen des Datensatzes
mitgeben und anschließend je Revision `python tools/heal/replay_memory.py /tmp/heal-fixture --stage /tmp/heal-before.sqlite`
mit frischem Zielpfad und passendem `PYTHONPATH` ausführen.

[Einzelmessungen](../../research/v32/heal_snapshot_import_memory.json)

Bei der Annahme eines neuen Fragments prüft der Node das Limit von 16
parallelen Fragmenten, bevor er einen Platz belegt. Bereits begonnene
Übertragungen können am Limit weiterlaufen.

Die regelmäßige Integritätsprüfung entfernt unvollständige Fragmente
nach 15 Minuten ohne Aktivität. Laufende Schreiboperationen behalten
ihren Platz. Datei und Platz werden zusammen freigegeben, bevor eine
neue Übertragung für dasselbe Fragment beginnen kann.

Beim Neustart entfernt der Node verwaiste Dateien abgebrochener Uploads
aus dem privaten Teilverzeichnis. Bereits geladene Recovery-Stücke im
separaten Abrufverzeichnis bleiben für den Neuversuch verfügbar.

## Schreibaufwand beim nativen Registry-Abruf

Der bestehende Registry-Abruf schreibt neu empfangene Stücke direkt an
ihre Dateiposition. Er synchronisiert das neue Stück vor dem Austausch
der gespeicherten Stückliste. Bei einem 2-MiB-Datensatz mit acht 256-KiB-
Stücken sinkt der rechnerische Schreibaufwand für die sieben
Zwischenstände von 14 MiB auf 1,75 MiB zuzüglich Metadaten.
Die Schlussprüfung und das Regellimit von 2 MiB gelten weiterhin.

Ein Test verändert nach dem ersten Schreibvorgang die Datei auf der
Platte. Der nächste Schreibvorgang berührt das vorangehende Stück
nicht. Nach Neustart fordert der Empfänger das beschädigte Stück
erneut an und rekonstruiert den vollständigen Datensatz.

Sobald die Registry über einen Datensatz hinauskommt, gibt der Node
offene Teilübertragungen zu diesem Schritt samt Dateien frei. Beim
Neustart prüft er den gespeicherten Registry-Cursor, bevor er verbliebene
Fragmente in den Speicher lädt. Diese Bereinigung betrifft auch einen
Wechsel von fragmentiertem Abruf zu regulären Registry-Seiten.

Beim Einlesen der Ablage begrenzt der Node Metadaten und Fragmentdateien
anhand der erwarteten Größe. Er prüft die Stückindizes vor dem Zugriff
und hält je Datensatz höchstens vier konkurrierende Übertragungen. Diese
Grenzen gelten auch nach einem Neustart.

Bei einem Quellenwechsel verlangt der native Registry-Abruf weiterhin
dasselbe Manifest für bereits gespeicherte Teile. Eine abweichende
Stückliste zur selben Prüfsumme verändert den laufenden Abruf nicht.

Die regelmäßige Integritätsprüfung liest ein lokal gehaltenes Fragment
mit begrenztem Puffer. Sie prüft Dateilänge und SHA3-384-Digest. Der
Test erkennt eine Beschädigung der bereits installierten Datei.

Bei der Reparatur aus derselben Region lädt der Node ein Fragment
stückweise in eine vorläufige Datei. Nach einem Verbindungsabbruch
prüft die nächste Quelle vorhandene Stücke anhand des Layouts und
überträgt fehlende Stücke. Die Wiederherstellung installiert erst
nach vollständiger Digest-Prüfung.

Falls keine Reparatur aus derselben Region und keine schnelle
MSR-Reparatur möglich sind, lädt der Node fünf vollständige Fragmente in
Dateien. Er prüft ihre Digests und rekonstruiert ausschließlich das
fehlende Zielfragment. Der Dateicodec verarbeitet dazu schmale Streifen
und prüft vor der Installation den erwarteten Digest. Tests prüfen
Daten- und Paritätsfragmente für beide Codes.

Die schnelle MSR-Reparatur empfängt aus sechs Regionen je ein
Halbfragment und prüft Zielzuordnung, Länge und Digest der Dateien.
Der Codec baut nur das Zielfragment in Streifen auf. Bei einer
beschädigten Hilfsdatei bleibt die bisherige Zieldatei erhalten. Die
Tests vergleichen die Ausgabe bytegenau mit dem Referenzcodec.

Vor der Empfangsbestätigung synchronisiert der Halter das verifizierte
Fragment, installiert es atomar und synchronisiert beide Zielverzeichnisse.
Dasselbe Verfahren gilt für lokal erzeugte Fragmente und Reparaturkopien.
