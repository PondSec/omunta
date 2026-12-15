# Übergang mit unabhängigen Coin-Entscheidungen

Ein altes COMMIT für die Mitgliedschaft und ein READY der neuen Gruppe lassen
ein verzögertes COMMIT für Coin A unberücksichtigt. Eine neue Gruppe könnte B
für denselben Input zertifizieren. Ein Registry-Kopf allein reicht daher nicht.

Die untersuchte Alternative friert ein altes Quorum dauerhaft vor der Meldung
ein. Jedes Mitglied gibt alle Locks und Commit-once-Entscheidungen weiter.
Der Schnitt bindet alte und neue Konfiguration, Registry-Kopf, Zustandswurzel,
Coin-Präfix und Beweiswurzel. Neue Mitglieder müssen alle Einschränkungen
importieren. Bei widersprüchlichen Meldungen blockiert der Übergang. Offene
Inputs bleiben offen, Refunds erfordern weiterhin den zertifizierten Konflikt.
Claims, Nonces, Reserven und Recyclingquoten müssten im selben authentifizierten
Zustand übergehen. Keine Seite darf nach Absturz ohne dauerhafte Freigabe starten.

Für zwei alte Quoren der Größe q unter n Sitzen gilt |Schnitt| ≥ 2q−n.
Wenn höchstens f < 2q−n Mitglieder fehlerhaft sind, meldet zumindest ein
ehrliches eingefrorenes Mitglied jede noch mögliche alte Entscheidung oder
verhindert sie durch Nichtsignieren. Das setzt vollständige, dauerhafte Journale,
nicht kompromittierte Schlüssel und Übernahme aller Meldungen voraus.
Zusätzliche regionale Schwellen bleiben verpflichtend und können die zulässige
Menge nur einschränken.

research/v21/transition.py prüft die flache Untergrenze exhaustiv für eine
symmetrisch festgelegte Fehlermenge. Bei 4/1, 7/2, 10/3 und 16/5 bleibt kein
unbeobachteter Schnitt. Bei 4/2 scheitern zwei von 16 Kombinationen, etwa
COMMIT {0,1,2} und Freeze {0,1,3} bei fehlerhaften 0 und 1. Von 15625
Zwei-Input-Meldezuständen blockieren 12816. Das ist ein erheblicher
Fortschrittsverlust. audit/handoff.py prüft echte ML-DSA-Berichte und beide
alten Quoren für isolierte Beispiele 4→7→10→16. Es erzeugt keine Aktivierung.

Die Reihe 4,7,10,16,25,37,55,82,121,181 ist ein Modell. Die Laufzeit begrenzt
Geometrien auf 64. Offen sind ein nicht rücksetzbarer Freeze, Vollständigkeit
des Zustands, konkurrierende Übergänge, Schlüsselkompromittierung, erzwungene
Verfügbarkeit und lückenlose Beweishaftung. Ein fehlender Bericht darf den
Fortschritt stoppen. Es gibt keine Quorumsenkung und keinen Live-Wechsel.
