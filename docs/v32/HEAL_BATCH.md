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

`finalized_manifest` leitet die Coin- und Transaktions-IDs aus den Ausgaben
des AQ7-Laborknotens ab, nachdem dieser die Blöcke und Zahlungen verifiziert
hat. Ein AQ7-Zertifikat bindet Genesis, Konfiguration, Epoche, Höhe, Kopf,
Anzahl und geordnete Digests aller Stapel. Der Prüfer gibt die vollständige
Liste erst nach Prüfung des Quorums aus. Fehlende, doppelte, umsortierte und
veränderte Stapel werden abgewiesen. Ein Test finalisiert eine signierte
Zahlung mit zwei Eingängen und prüft beide Stapel am selben Kopf.

Die Aussage hängt davon ab, dass jeder Signierer das Manifest am gleichen
finalisierten Kopf aus seinem eigenen Zustand ableitet. Die Prüfung umfasst
die signierte Projektion. Für den Import sind außerdem die Transaktionskörper
und ihre Abhängigkeiten zu prüfen. AQ7 finalisiert Mehrfacheingänge atomar.
Für die Importanbindung an den bestehenden Node stehen die Refund-Regel und
die Weiterleitung von Einzel-QCs separat zur Klärung an.

## SCALE-001h · Transportversuch

`python -m pytest -q tests/v32/test_cert_parts.py` prüft 336 echte Signaturen.
Ein Rahmen mit allen Signaturen scheitert am unveränderten 2-MiB-Limit.
Elf Teile mit je bis zu 32 Einträgen passen einzeln in 256 KiB. Der Empfänger
hält höchstens ceil(Sitze / 32) solcher Bytefolgen zuzüglich Verwaltungsdaten
und temporär dekodierter Signaturen. Der erwartete Digest bindet Konfiguration,
Aussage, Anzahl und alle Teile in Indexreihenfolge. Fremde Teile fallen bei
Abschluss auf. Selbst bei passendem Digest bleibt jede Signatur prüfpflichtig.

Die aufrufende Schicht muss die vertrauenswürdige Aussage und den Digest
festlegen, je Quelle und Runde nur eine Rekonstruktion zulassen, beim Timeout
abort() aufrufen und nach Neustart alle Teile erneut anfordern. Diese
Netzwerksteuerung ist noch nicht in omuntad eingebaut.
