# Eignung

In v21-custody zählen zertifizierte Runden Zuweisungen und angenommene
Lieferungen getrennt. Der Nenner zählt keine fehlende Nachfrage als Fehlschlag.
Bei null Aufträgen ist die Quote unbekannt. In der Anzeige markieren 2016
und 8640 Runden nominell Tag 7 und 30. Das begrenzte Laborroster rotiert von
Anfang an mit gleicher Priorität. Eine gestaffelte Freigabe ist noch ausstehend.
Die Auswertung verlangt mindestens 100 Aufträge, 95 Prozent Erfolg, 51840
Runden und eine selbst verdiente gesperrte C3T als vorläufiges Studienziel.
Weder diese Schwelle noch die lokalen Einstellungen ändern Konsensrechte.

audit/election.py prüft in der getrennten Studie 180 eindeutige Tagesfenster
mit mindestens 90 Prozent beobachteten Runden, mindestens 98 Prozent
Verfügbarkeit, Opt-in, Synchronisation, Vertrauenspfad, Wartungsende und
fehlender Verurteilung. Die Tagesdaten müssen von außen geliefert werden.
Alte Fenster fallen heraus. Eine fehlende Stelle löscht keine Geschichte.
Die Verfügbarkeit kann derzeit nicht unabhängig zertifiziert werden.
Die Laufzeit verweigert daher die Freigabe. Beispiele für die Grenzen des
Reserveziels stehen in ECONOMIC_SECURITY.md.

## Gemessene Zuweisungen

tools/v21/accounting.py rekonstruiert aus dem zertifizierten Verlauf ab
Genesis auch die Zuweisungen und Lieferungen für jeden Betreiber, prüft die
Zähler nach jedem Schritt und gibt die letzten 180 vollständigen Fenster
sowie ein mögliches angebrochenes Fenster aus. Der Schlüssel ist der
nullbasierte Index von jeweils 288 zertifizierten Runden. Das Labor beschleunigt
die Uhr. Diese Fenster belegen keine realen Kalendertage oder Erreichbarkeit.

coverage.json enthält 1546 Schritte mit 1543 Runden. 28 Full Nodes erhielten
je 220 oder 221 Aufgaben. 6060 von 6168 wurden zertifiziert, rund 98,25 Prozent.
Der kleinste Einzelwert lag bei 96,82 Prozent. Im letzten Teilfenster waren
beim gestaffelten Neustart zeitweise nur vier Guardians und ein Full Node
aktiv. 81 von 412 Lieferungen fehlen dort. In vier vorherigen vollständigen
Fenstern gelangen jeweils 1152 von 1152. Keine qualifizierte Aufnahme folgt
daraus. Die Mindestdauer wurde verfehlt und Verfügbarkeit bleibt unbekannt.
