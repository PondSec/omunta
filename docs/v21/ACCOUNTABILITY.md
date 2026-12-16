# Beweis und Haftung

Eine Einzelbeobachtung braucht keine Zulassung. Ein vollständiger Beweis enthält
zwei verbotene signierte Aussagen. Beide müssen Chain, ursprüngliche
Signaturdomäne, Schlüssel, historisch aktive Konfiguration sowie den passenden
Konflikttyp erfüllen. Registry-Beweise prüfen zusätzlich die historischen
Parent-Daten. Bei Coin-Stimmen bleibt der Gültigkeitsumfang auf die signierte
Instanz und den historischen Konfigurationskontext begrenzt. Ein unvollständiger
lokaler Coin-Index ist kein Beweis gegen einen Unterzeichner.

Lokale Vermutung führt zu keiner Veröffentlichung. Ein geprüfter Beweis gelangt
in SQLite und die Warteschlange. Die ID ist unabhängig von Übermittler,
Reihenfolge und zufälligen Signaturbytes. Erst der zertifizierte Registerübergang
sperrt die bekannte Linie und bucht die noch gesperrte Reserve einmal in den Pool.
Eine abgelaufene Reserve lässt sich nicht nachträglich einziehen. Unbekannte
Ersatzidentitäten sind ein offenes Problem. Widersprüchliche echte
Finalitätszertifikate stoppen den betroffenen Entscheidungsbereich.

test_delayed_evidence_after_retirement_and_censorship prüft eine ältere
Doppelstimme nach zertifiziertem Rücktritt, 1500 Meldungen ohne Beleg, Neustart
des Beobachters, Nachlieferung an einen zuvor unwissenden Peer und einmalige
Konfiskation. Die Meldungen sind lokale Testeingaben, keine 1500 physischen
Peers. Zwei byzantinische von vier Guardians überschreiten die Annahme. Der
Beweis bleibt mathematisch prüfbar, seine Zustellung und Durchsetzung können
scheitern. Keine neue Strafe bei fehlendem Quorum.

Die zusätzliche Tabelle observed_votes indexiert unter v20 und v21 das erste
geprüfte Original pro Schlüssel, Objekt, Schritt, Phase und View. COMMITs bilden
über Views eine einzige Konfliktklasse. Nach jeweils 64 Einträgen verbleiben
höchstens 8192, dazwischen höchstens 8255. Auch über Neustarts bleiben damit
die drei getesteten Phasen vergleichbar. Die Beweisobjekte und zertifizierten
Registry-Daten werden separat erhalten. Der begrenzte Beobachtungspuffer ist
kein Langzeitarchiv aller jemals abgegebenen Stimmen.
