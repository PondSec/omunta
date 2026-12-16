# Omunta Cooperative Guardian Protocol

Das isolierte Genesis-Profil `v23-cooperative` bindet alle Parameter in den
Chain-Fingerabdruck. Normale Full Nodes können synchronisieren und Beweise
einreichen. Eine Bewerbung bringt einen pseudonymen Governance-Schlüssel,
einen Auszahlungs- und einen Transportschlüssel mit jeweils eigener
Besitzsignatur. Die App bindet den aktuellen Registry-Kopf, die Epoche und
eine Ablaufzahl zertifizierter Runden. Für Erfahrungsdaten und freiwillige
Erklärungen sind Digest-Felder vorgesehen. Der Digest beweist deren Inhalt
oder Bewertung für sich allein nicht.

Der Registry-Zustand unterscheidet Bewerbungen, wartende Mitglieder, aktive
Mandate, Pausierte, Zurückgezogene, Widerrufene und wegen belegten Betrugs
ausgeschlossene Schlüssel. Die Berechtigungs-ID bleibt bei einer Rotation
des Schlüssels eines wartenden Mitglieds gleich. Die Historie haftet am
Betreiber. Unterschriften benutzen die jeweilige Domain unter
`OMUNTA/v0.23-cooperative`. Stimmen sind aktuell autorisierten Sitzen
zugeordnet. Antrags- und Entscheidungslisten haben feste Grenzen.

Eine Empfehlung bindet Antrag, Credential, Zweck, Grund, Ablauf und
Konfigurationsdigest. Ein einzelner Sitz zählt in einem Zertifikat einmal.
Eine Quorumempfehlung wird als Änderung vorgeschlagen und erst mit
Registry-COMMIT verbindlich. Hierfür gelten die tatsächlichen flachen und
regionalen Mindestquoren. Bewerbungen können auslaufen oder erneut
gestellt werden, ohne aus der bloßen Existenz eines neuen Schlüssels ein
Mandat zu erzeugen. Erfolgsquote und tatsächliche Betreiberunabhängigkeit
werden derzeit nicht als protokollfeste Datenquelle nachgewiesen.

Der Stand bei Runde `20e − d` bildet die Grundlage der Wahl. Der Plan entsteht
bei Runde `20e`. Eine Änderung im selben Schritt wie die Erreichung des
Stichtags wird nach dem Stichtag gerechnet. Die aktive Signierkonfiguration
bleibt für alle konsensrelevanten Schritte maßgeblich. Als planbare
Reihenfolge dienen in jeder Region Wartezeit und zertifizierte Aufnahmefolge.
Vakanzen und anstehende Widerrufe kommen vor der regulären Kohorte.

Die alte Konfiguration zertifiziert den Freeze des Plans. Ein alter Signer
stoppt neue Coin-Stimmen dauerhaft für diese Version, ehe er den Bericht
signiert. Die Wache speichert das Precommit-Zertifikat zusammen mit der
Commit-Stimme, auch wenn sie das Prepare-Zertifikat lokal nicht empfangen
hat. Der Seal sammelt die Aussagen eines Quorums. Übertragene
Coin-Zertifikate werden gegen historischen Schlüsselstand, Input-Digest,
Transaktionswert und Signatur geprüft. Commit-Zertifikate werden
eingebucht, offene Werte beschränken nachfolgende Vorschläge. Der
Handover-Schritt bindet das READY-Quorum der neuen Konfiguration und den
COMMIT der alten. Erst die Anwendung dieses Schritts verändert die
Signierberechtigung.

Der Netzpfad ist experimentell. Ein zu großer Bericht wird vollständig
zurückgehalten. Ein zu großer Seal hat einen lokalen Blocker. Mehrere
Nachrichten und persistentes Nachladen von Freeze-Berichten fehlen. Bei
unvollständiger Sicht kann der Fortschritt stehenbleiben. Die alten
Quorumgrenzen gelten auch dann. Der fehlende Nachfolger wird im Zustand
angezeigt. Das im Profil vorhandene Ablaufbudget der Mandate wird bisher
nicht vollständig durchgesetzt. [Freigabegrenzen](KNOWN_LIMITATIONS.md)
