# Integrität der Wahl

Für reguläre Wahlen sind `E=20e` und `S=20e-d` verbindlich. Der
Genesis-Parameter d liegt zwischen 1 und 19, Standard ist 4. Das gibt
dem Labor vier zertifizierte Runden Vorlauf. Für längere oder kürzere
Vorlaufzeiten fehlt derzeit ein gemessener Vorteil.

Der Snapshot enthält Epoche, Stichtag, vorherigen Kopf, Schrittnummer,
damalige Konfigurationsversion und die kanonische Poolliste. Die aktuelle
Kette und die qualifikationsrelevante Genesis sind über die Chain-ID
gebunden. Der Digest bindet Kopf und Pool. Der finalisierte Schritt selbst
ist sein authentischer Kontext. Eine zusätzliche externe Snapshot-Datei,
eine frei wählbare Höhe und ein lokaler Mempool können keine Wahlgrundlage
einsetzen. Coin- und Registry-Speichersnapshots sind getrennt.

Der Plan wird aus dem eingefrorenen Pool und dem dann aktuellen Sitzstand
abgeleitet. Spätere Änderungen können einen Kandidaten disqualifizieren.
Spätere Bewerbungen können keinen Platz rückdatieren. Einträge, die im
gleichen Schritt nach Erreichen des Cutoffs zertifiziert werden, warten
bis zur nächsten zulässigen Wahl. Eine alte Konfiguration kann weiterhin
historische Beweise liefern. Ihre Stimmen zählen in einer neuen
Konfiguration nicht. Der Protokollcode erlaubt kein tokenbasiertes
Stimmgewicht, kein Vote-Escrow und kein Quadratic Voting.

Eine separate freie Vorschlagswahl, eine verdeckte Beratungsabstimmung
und ZK-Mitgliedschaft wurden nicht aktiviert. Bei Commit-Reveal kann die
letzte Partei strategisch zurückhalten. Ein ZK-Modell bräuchte Beweise
für die Bindung eines stabilen Geheimnisses an genau eine gültige
Berechtigung, Scope-Trennung, Entzug und PQ-Sicherheit. Beides bleibt
optional. Kein Identitätsdienst wird vorausgesetzt.
