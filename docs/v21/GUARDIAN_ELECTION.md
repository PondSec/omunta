# Auswahl und Amtszeit

Die Forschungsfunktion review prüft alle 8640 Runden den Snapshot aus
Historien, Sitzen und Kopf. Sie schlägt zuerst Besetzungen freier Sitze vor.
Bei freigegebener Kapazität und genügend geeigneten Bewerbern wird andernfalls
die nächste Stufe vorgeschlagen. Das Ergebnis enthält den Eingabehash und
eine nach Teilnahmebeginn und Schlüssel sortierte Liste. Die Reihenfolge
ist deterministisch. Sie bevorzugt alte Einträge und lässt bei Gleichstand
Schlüsselwahl zu. Der Hash ist keine Zertifizierung der gelieferten Historien.

Die GUI speichert Interesse lokal. Keine automatische Kandidatenregistrierung,
Wahl, Rotation oder Aktivierung. Zertifizierte Rücktritte und Inaktivitäts-
entfernungen bleiben verfügbar. Reguläre Inaktivität erzeugt keine Strafe.
Die Haftung für bekannte frühere Stimmen endet dadurch nicht sofort.
Neue Stimmen erfordern belegte Diversität und den sicheren Übergang aus
DYNAMIC_CONSENSUS.md. Auch gültige Bewerbungen können zensiert werden.
