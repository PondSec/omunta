# Verteilung und Grenzen

Ein Beobachter kann direkt über POST /v1/submit ein signiertes
evidence-Objekt einreichen. Ein Relay prüft die Originale selbst. Fehlender
Kontext löst Synchronisation aus. Höchstens 32 aufgeschobene Prüfungen bleiben
im Speicher. Beim Neustart können sie erneut angefordert werden. Nur geprüfte
Belege gehen in den persistenten Speicher. Aufholseiten verwenden höchstens vier
Beweise innerhalb des kanonischen 2-MiB-Rahmens. Bei einer Lücke verhindert der
blockierte Cursor das Vortäuschen eines vollständigen Abrufs.

Verbindungen begrenzen Frames, Bytevolumen und getrennt Beweis- und
Liefernachrichten. Das globale Lieferlimit beträgt 96 Nachrichten/s mit
Startbudget 192, je Verbindung 12/s mit Startbudget 24. Vorab verifizierte
identische Empfangsbelege sparen erneute Signaturprüfungen. Direkte Fragmente
werden vom Empfänger verarbeitet. Alte Belege können keinen neuen Auftrag
erfüllen. Die Prioritätswarteschlange reserviert Raum für Konsens.

Der lokale Zeitwert in proofs.json umfasst Prüfung, Ablage und zweite Prüfung
ohne Netzlaufzeit. Das Verfahren kann Zustellung gegen vollständige Isolation
oder Quorumzensur nicht erzwingen. Langzeitmessungen mit externen Netzen,
Nachrichtenverlust und mehreren unabhängigen Betreibern fehlen.

## Prozesslauf mit fünf Knoten

`python tools/v21/gossip_lab.py` startet ein eigenes 4+1-Netz mit
Wegwerfschlüsseln. Der einzige einreichende Full Node wies 1500 ungedeckte
HTTP-Einreichungen in 1,444 s mit Status 422 zurück. Kein Prozess meldete
danach einen offenen oder zertifizierten Beweis. Ein verbotener Doppel-COMMIT
mit zwei echten Testsignaturen war nach 9,7 ms lokal und spätestens nach
263,3 ms bei allen Guardians sichtbar. Alle fünf meldeten innerhalb von
567,1 ms dieselbe Verurteilung über 227160493 gesperrte Atome. Erneutes
Signieren und Einreichen erzeugte auch nach einem weiteren Schritt keine
zweite Belastung. Alle fünf lokalen Geldbilanzen stimmten. Die Zeiten sind
Beobachtungsgrenzen bei sequenziellen Abfragen und ca. 250 ms Pause.
Ein einzelner lokaler Versuch, keine simulierte WAN-Verteilung und keine
1500 unabhängigen TCP-Peers. Rohdaten in research/v21/gossip.json.
