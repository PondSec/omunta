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
