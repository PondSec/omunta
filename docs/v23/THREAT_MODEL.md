# Bedrohungen und Vertrauensbasis

Das Protokoll setzt für Zulassung eine hinreichend unabhängige föderierte
Wache voraus. Es kennt pseudonyme, zertifizierte Berechtigungen. Die
Unabhängigkeit des dahinterstehenden Betreibers ist ein menschlich
verantwortetes Vertrauensurteil. Selektive Antragsunterdrückung,
verdeckte Allianz, Bestechung, gemeinsame Infrastruktur und ein
geschlossenes Quorum bleiben Bedrohungen. Keine Ausweis- oder
Biometriedaten in die öffentlichen Bewerbungsfelder schreiben.

Ein kompromittiertes früheres Quorum kann für einen isolierten Client
einen falschen Geschichtsverlauf signieren. Die Offlineprüfung in
`ocgp/checkpoint.py` setzt einen unabhängig erhaltenen exakten Digest
eines aktuellen Pakets und eine brauchbare Uhr voraus. Sie verwirft
falsche, zu alte und zukünftige Stände, überprüft die gepinnte Historie
im Paket sowie die Bilanz innerhalb des Snapshots. Die zulässige Altersgrenze
kommt aus dem Genesis-Profil, in Slots multipliziert mit der Rundendauer.
Die Funktion stellt keine eigenen Vertrauensanker bereit, attestiert
keine Vollständigkeit des weltweiten Datenbestands und installiert keinen
Signer. Der öffentliche Bootstrap benutzt weiterhin seine eigenen
Ankerregeln. Sichere operative Aktualisierung dieser Anker steht aus.

Transparente Transaktionen enthalten Beträge und Key-IDs. Frische Adressen
können triviale Wiederverwendung mindern. Mehrfache Eingänge, Betrag,
Zeitpunkt oder Verkehrsmetadaten können Adressen wieder verknüpfen.
Verschlüsselte Memos verbergen den Inhalt, für den sie vorgesehen sind.
Vertrauliche Beträge würden zusätzlich Range- und Erhaltungsbeweise
erfordern, unabhängige Transferentscheidungen brauchen ebenso einen
nachweisbar korrekten Double-Spend-Schutz. Recovery und Auditierbarkeit
müssen bei abgeschirmten Zahlungen separat entworfen werden. Es wurde
kein neues Kryptosystem und kein Identitätsorakel hinzugefügt.

Signaturen verwenden ML-DSA-65. TLS-Authentisierung bindet die Sitzung
an den P2P-Schlüssel. PQ-Vertraulichkeit des Transports setzt einen
tatsächlich ausgehandelten hybriden TLS-Schlüsselaustausch voraus.
Dateien und Sicherungen unterliegen Zugriffs- und Schlüssel-Lifecycle.
Signer-Journale dürfen nach einer Teilnahme nicht zurückgesetzt oder
parallel gestartet werden. Ein Zertifikat aus exakt vollständiger
Historie ist technisch von einer nachträglich kopierten Datenbank zu
unterscheiden. Gegenphasen und unabhängige Betreiber prüfen externe
Audits und Mehrpersonenlabore.

## Experimentelle Vote-Weiterleitung

Mit `[p2p] targeted_votes = true` sendet der Knoten Prepare/Precommit über eine
bestehenden authentisierten Verbindung zum Leader und zu einem separaten
berechtigten Beobachter. Gibt es keinen sicheren lokalen Pfad oder hat die
Queue kein Budget, nutzt der Knoten denselben Flood wie bisher. Commit-
Stimmen, QCs und View-Change-Nachrichten behalten ihre bisherigen Wege und
Signaturprüfungen. Auch die neuen Direktnachrichten werden vom normalen
Konsenshandler geprüft. Ein auf dem Socket angekündigter Sitz ist keine
Autorität, der Zielschlüssel wird aus dem aktuellen Register gelesen.
Ein bestätigtes Enqueue beweist keine Zustellung. Ein ausgefallener
Leader kann weiterhin Zeit bis zum nächsten View kosten. Der
Beobachterpfad ersetzt keine garantierte vollständige Evidenzverteilung.
Das Experiment ist standardmäßig aus.
