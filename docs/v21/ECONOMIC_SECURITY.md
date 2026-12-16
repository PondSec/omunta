# Wirtschaftliche Sicherheit

Der Versuch behält 20 C3T je anfänglichem Slot, 300 normative Sekunden,
420420 Slots je Halving, acht Nachkommastellen und höchstens
16.816.799,94534540 C3T. Die Summe folgt aus 420420 mal der Summe der
ganzzahligen Rechtsschübe von 2.000.000.000 Atomen bis null. Verpasste
Slots bleiben aus. Die gesperrte Zunahme ist die Differenz der abgerundeten
46-Prozent-Anteile vor und nach Gutschrift. Die Sperre beträgt mindestens
51840 zertifizierte Runden mit Aufrundung auf den nächsten 288er-Bucket.
105120 Runden verteilen eine Konfiskation linear pro Sitz. Restquoten bleiben
im Pool. Gebühren und Recycling ändern die Emission nicht.

## Vergleich

python research/v21/economics.py erzeugt 21200 Zeilen. Acht Größen,
fünf Nachfragepunkte, fünf Epochen, feste 70/30 und jeweils 35 Kombinationen
aus Gewicht 5/10/20/30/50 und Floor 0 bis 60 in Zehnerschritten für drei
Verfahren. Die Referenz rechnet über aktive Aufgaben. Die Alternativen
verwenden die Rostergröße oder deckeln den Guardian-Anteil auf 80 Prozent.
Die Deckelvariante rundet am oberen Rand ab. Nur die Aufgabenvariante mit beiden Restregeln und
70/30 sind konfigurierbar. Vollständige Lieferung und besetzte Sitze werden
im Vergleich unterstellt. Die CSV trennt zugewiesene Emission und Gebühren.

| Guardian-Gewicht | 4 Guardians, 4 Aufträge | 4 Guardians, 28 Aufträge | 1000 Guardians, 100000 Aufträge |
|---|---:|---:|---:|
|5|83,33 %|41,67 %|4,76 %|
|10|90,91 %|58,82 %|9,09 %|
|20|95,24 %|74,07 %|16,67 %|
|30|96,77 %|81,08 %|23,08 %|
|50|98,04 %|87,72 %|33,33 %|
|Fest|70 %|70 %|70 %|

Tabelle vor Floor. Bei voller großer Nachfrage hebt der 40-Prozent-Floor
alle fünf Varianten auf 40 Prozent. Bei vier Aufträgen von 28 bleibt er
wirkungslos. Im Labor erhalten Guardians im Mittel 4,76190476 C3T pro Sitz
und Full Nodes bei gleichmäßiger Rotation rund 0,03401360 pro Runde.
70/30 ergäbe 0,21428571. Die Rosterbasis ergäbe 0,18518518, ein 80-Prozent-
Deckel 0,14285714. Beide Alternativen erhöhen den Preis einer einzelnen
Lieferung bei knapper Nachfrage. Die Rosterbasis erlaubt zusätzliches
Budgetwachstum durch inaktive Einträge. Das HHI in Millionsteln misst
mittlere Rollenanteile bei gleicher Rotation, keine Eigentümerkonzentration.

Bei 1000/100000 und voller Nachfrage ergeben sich zu Beginn 12000 Atome
je Full Node und rund 2,86 C3T gesperrt nach 51840 Runden. Nach zwei
Halvings fällt diese Projektion unter eine C3T. Vier Aufträge bei 100000
Bewerbern ergeben in 51840 Runden nur zwei garantierte Beobachtungen
unter idealer Rotation. Die Spalte attainable berücksichtigt nur Reserve
und Stichprobe. Sie belegt keine tatsächliche Sicherheit. Die Projektion
nimmt eine konstante Epoche, keine Ausfälle und keine Freigaben vor
Fensterende an. Gebühren von beispielhaft 10000 Atomen je Runde im
Null-Emissionsfall gehen gemäß Register nur an Guardians. Full Nodes
erhalten dann null. Dauerhafte Anreize sind damit widerlegt.

Bei konstantem Bedarf sinkt das erwartete Gewichtseinkommen eines Guardians
mit jedem zusätzlichen Sitz. Ein ablehnendes Quorum kann den eigenen Vorteil
verteidigen. Ein Floor begrenzt nur die Quote. Die erforderliche absolute
Sicherheitsleistung ist unbekannt. Für eine Strategie ist der Vorteil in
vergleichbaren Einheiten der Mehrerlös plus ersparte Kosten minus
Durchsetzungswahrscheinlichkeit mal gefährdete Reserve und abgezinste
verlorene Erträge. Bei unsichtbarer Delegation ist die Wahrscheinlichkeit
null. Bei Zensur kann sie auch für objektives Fehlverhalten gegen null
gehen. Ohne Marktpreis oder gemessene Betriebsangebote sind Strom und
Arbeitszeit nicht in C3T umrechenbar.

**Entscheidung** 20× und 40 Prozent als reproduzierbare Laborreferenz
behalten. 80-Prozent-Deckel als nächsten kontrollierten Vergleich testen.
Keine öffentliche Festlegung. Echte zahlende Nachfrage, Feldkosten und
eine Finanzierung nach Emissionsende fehlen.

## Restatome und alternative Gebührenfinanzierung

Die Ganzzahlstudie in rotation.py betrachtet 51840 vollständige Runden in
einer Epoche ohne ausgelassene Slots, bei gleichbleibender Nachfrage und
unveränderter Gruppe. Anfangs ist die Sperre null. Die erste Runde im
Modell hat bereits Aufgaben. Ein versetzter Start ändert die Namen der
Begünstigten. In Epoche 29 verbleiben drei Atome. Bei vier Guardians und
vier Aufträgen erhalten die Full Nodes zusammen ein Atom. Mit 28 Full Nodes
erhält jeder 1851 oder 1852 Atome. Bei 32 kehrt dieselbe Vierergruppe alle
acht Runden wieder. Der Slot modulo vier ist dann immer gleich. 24 Full
Nodes erhalten null, acht jeweils 6480 Atome. Gleichmäßige Arbeitsverteilung
allein gewährleistet somit kein gleichmäßiges Einkommen.

Die optionale Genesis-Einstellung `--reward-model weighted-cursor` für
v21-custody ändert ausschließlich die Reihenfolge der Restatome für Full
Nodes. Bei N registrierten Schlüsseln und w Aufträgen wiederholt sich das
Zuweisungsfenster nach P = N / ggT(N,w) zertifizierten Runden. In Runde r
ab null beginnt die Verteilung der Reste an Position
(floor(r/P) · (Full-Budget mod w)) mod w der sortierten Gruppe.
Für konstante Budgets und vollständige Lieferungen erhält jedes Mitglied
bei w Besuchen eines Fensters dieselbe Summe. Jedes Mitglied erscheint
in gleich vielen Fenstern eines Zyklus. Über P·w Runden gilt damit
Gleichheit, auch bei überlappenden Gruppen. Im Beispiel erhalten alle
32 jeweils 1620 Atome. Bei einem Budgetwechsel gilt der neue Rest und
derselbe absolute Besuchszähler. Keine Nachzahlung früherer Abweichungen.

Im heutigen Gebührenbetrieb erhalten Full Nodes null. Verteilt man
hypothetisch 10000 Gebührenatome mit derselben Formel bei 1000 Guardians
und 100000 Aufgaben, bleiben nach 40 Prozent Mindestbudget 6000 Atome.
Slotrotation lässt im Beobachtungsfenster 42161 Betreiber ohne Gutschrift,
die alternative Rotation ergibt 3110 oder 3111 Atome je Betreiber.
Bei nur vier Aufträgen bleiben zwei Atome pro Runde und mit der Alternative
ein oder zwei Atome je Betreiber im gesamten Fenster. Das ergibt bei
46 Prozent Abrundung keine Reserve. Eine Gebührenbeteiligung korrigiert
weder zu geringe Nachfrage noch das fehlende Sicherheitsbudget. Sie würde
auch den bisherigen Erlös der Guardians mindern und ist nur simuliert.
Die große Geometrie liegt außerhalb der Laufzeitgrenzen.

Der Gegenversuch `python research/v21/late_epoch.py` reproduziert den
Unterschied direkt im Register. Vier Guardian-Schlüssel und 32 Dienstschlüssel
verwenden in einem Prozess dasselbe Ledger. Die Uhr springt in Epoche 29.
Nach der ersten Runde liefern die Worker 128 Fragmente in 32 Runden mit
echten Signaturen und Quittungen. Alle Dienstschlüssel erfüllen je vier
Aufträge. Bei Slotrotation erhalten acht je vier Atome und 24 null.
Bei weighted-cursor erhalten alle je ein Atom. Der separate Prüfer stimmt
in beiden Fällen nach jedem der 33 Schritte überein. Je Netz sind 99 Atome
vorgesehen, 83 ausgegeben. Die Proberunden verwenden nach der Genesis
nur drei Guardian-Signaturen pro COMMIT. Nicht verdiente Guardian-Anteile
bleiben ungeschöpft. Das Experiment prüft weder Netzlaufzeit noch reale
Betriebsjahre. Die Rohwerte stehen in late_epoch.json.
