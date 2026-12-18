# PAY-001g · v32-service-rotation

Isoliertes, ausdrücklich über die Genesis gewähltes Forschungsprofil auf
Basis von v26-decentralized mit Dual-Quorum. Die Genesis darf den aktiven
Pool nicht überfüllen. Keine Änderung der Geldmenge oder Aufgabenbudgets.

Nach der Abrechnung und Entfernung inaktiver Mitglieder wird in jeder durch
das Aufnahmeintervall I teilbaren zertifizierten Runde bei nicht leerer FIFO
genau ein Mitglied aufgenommen. Bei vollem Pool wechselt das Mitglied mit
kleinstem Paar (letzte Aufnahme, Betreiber-ID) ans Ende der FIFO. Sein
neuer Ablauf ist die Runde des spätesten Wiedereintritts. Die Warteschlange
wächst durch diesen Tausch nicht. Konten und Fehlserien bleiben erhalten.

Für eine akzeptierte Registrierung nach Runde r mit q Einträgen davor ist
die späteste Aufnahme I · (⌊r/I⌋ + q + 1). Eine frühere Ablaufzeit wird
abgelehnt. An jedem Aufnahmetermin bis dahin sinkt die Zahl der Vorgänger um
mindestens eins oder der Betreiber wird aufgenommen. Spätere Registrierungen
und Rückkehrer stehen dahinter. Voraussetzung sind fortlaufende zertifizierte
Runden und kein freiwilliger Austritt. Bei voller Warteschlange oder zu
kurzer maximaler Gültigkeit kann die Registrierung selbst scheitern.
Es folgt keine Garantie einer Zahlung, einer ersten Aufgabe oder einer
Aufnahme in realer Zeit. Die Rotation nach Runden weicht bewusst von der
aufgabenbasierten Simulation ab, damit die Aufnahmefrist überprüfbar bleibt.

Reproduktion mit `python -m pytest -q tests/v32/test_pool_rotation.py`.
Die unabhängige Abrechnung prüft Konten, Mitgliedschaft, FIFO und Fehlserien.
Ein Lauf mit 48 zertifizierten Runden bei vollem Pool prüft die tatsächlichen
Custody-Fragmente und Lieferbelege mit Betreiber- und Guardian-Signaturen.
Bei zwei aktiven Plätzen und zwei Aufgaben pro Runde werden die beiden
Neuankömmlinge nach zwei und vier Runden aufgenommen. Ihre erste Zahlung
folgt nach drei beziehungsweise fünf Runden ab Registrierung. Die vier
Teilnehmer erhalten über den Messzeitraum jeweils 24 vergütete Aufgaben.
Die Messung verwendet vollständige Lieferungen in einem isolierten Labor.

Bei einer Aufgabe und zwei aktiven Plätzen folgt die erste Zahlung im Test
ein bis zwei Runden nach der Aufnahme. Von zwölf Aufgaben pro Betreiber wird
eine Lieferung absichtlich ausgelassen. Diese Aufgabe bleibt unvergütet.
Die nächste erfolgreiche Lieferung setzt die Fehlserie zurück.

Mit einem Aufnahmeintervall von drei Runden, neun übersprungenen Slots und
drei ausgefallenen Lieferungen werden die Neuankömmlinge nach drei und
sechs zertifizierten Runden aufgenommen. Im zweiten 48-Runden-Szenario
erhalten die vier Betreiber 8, 12, 12 und 16 Aufgaben. Bei ungeradem
Intervall fällt der Wechsel der nach Kennung sortierten aktiven Menge
wiederholt auf dieselbe Position im Zuteilungszyklus. Die Aufnahmefrist
bleibt erhalten. Die ungleiche Aufgabenzahl wird unter PAY-001d bearbeitet.

Der Vergleich mit `5b70f2c` umfasst je drei Parametersätze für die sieben
bisherigen kooperativen Profile. Die Sätze variieren Rundendauer, Aufgabenzahl
und Guardian-Gewicht.
