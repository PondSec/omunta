# Mathematische Sicherheitsannahmen

Sei Q die Familie der Signermengen, die die flache und die regionale
Schwelle erreichen. Sind weniger als `min_conflict_keys` Sitze statisch
byzantinisch, schneiden sich zwei Mengen aus Q in einem ehrlichen Sitz.
Ein solcher Sitz muss die Lock- und Commit-once-Regeln einhalten. Bei
einer Region mit vier Sitzen genügen drei Stimmen. Der Schnitt umfasst
mindestens zwei. Zwei eigene Stimmen genügen einem Angreifer zwar immer
noch nicht für ein Zertifikat, können jedoch den Zeugen im Schnitt
kontrollieren. Fortschritt verlangt eine erreichbare ehrliche Menge aus
Q. Bei Geometrien mit zwingender Dreierregion kann genau ein Sitz alle
Zertifikate blockieren. Der Grenzwert `min_blocking_keys` misst diese
Eigenschaft getrennt von der Sicherheitsgrenze.

Für den Freeze schneiden sich das alte Commit-Quorum und das
Berichtsquorum unter derselben Annahme. Der gemeinsame ehrliche
Unterzeichner muss das Zertifikat zu seiner Sperre dauerhaft berichten.
Das schützt den Übergang nur, sofern jeder benötigte Zustand und die
Abhängigkeiten vorliegen und der verifizierte Seal für beide Gruppen
maßgeblich ist. Der endliche Prüfer zählt Mengen und zeigt, wie die Aussage
bei wechselnden Fehlern oder unterschlagenen Berichten scheitern kann.
Er modelliert keine beliebige Folge paralleler HotStuff-Views. Das
positive Netzszenario ersetzt diesen Beweis nicht.
[Ausführbares Modell](../../research/v23/handover_model.py)

Im festen Pool mit M Mitgliedern, n Sitzen und Kohorte k ergeben sich
Startindizes `e*k mod M`. Bei `g = gcd(M,k)` bilden die Startpositionen
einen Zyklus von M/g Wahlen. Weil k ein Teiler von n ist, enthält jedes
aktive Fenster n/g Positionen jeder Restklasse modulo g. Damit ist jedes
Mitglied n/g Perioden im Amt. Die reproduzierte Prüfung umfasst 10.062
Konfigurationen und 460.635 Wahlperioden. Für Regionen mit verschiedenen
Sitz-zu-Pool-Verhältnissen gilt diese Aussage je Region. Beim realen
Planer verändern Pausen, Vakanzen und neue Einträge die Wartezeit.

Sitzsicherheit bewertet die tatsächlich eingesetzte Gruppe. In einem
Pool mit 20 Berechtigungen können vier benachbarte Angreifer in der
ersten Vierergruppe alle Sitze halten. Die globale Quote von 20 %
reicht daher nicht als Garant. Der Capture-Bound pro Wahl lautet
`A_neu <= A_alt − abgehende Angreifer + neu vergebene Sitze + fortbestehende neu kompromittierte Sitze`.
Die Begrenzung neuer Sitze verlangsamt die Übernahme, sofern korrekte
Prüfer nicht fortlaufend getäuscht werden. Zulassungssicherheit beurteilt
die organisatorische Unabhängigkeit, Konsenssicherheit den signierten
Zustand, Zensurresistenz die Aufnahme und wirtschaftliche Sicherheit die
Kapazität und Höhe finanzieller Anreize. Aus Reserve oder Vergütung folgt
keine zusätzliche Stimme.
