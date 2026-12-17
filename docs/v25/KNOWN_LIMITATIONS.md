# Bekannte Einschränkungen v0.25

## Sicherheit und Modell

1. **Kein garantierter wirtschaftlicher Sicherheitswert.** ESI_GUARANTEED
   = C/G = 0. Alles Positive hängt von A1–A4 ab
   ([MATHEMATICAL_MODEL.md](MATHEMATICAL_MODEL.md)).
2. **Koalition mit Quorum:** Ab `max_non_quorum + 1` Sitzen (bzw. ab der
   flachen oder regionalen Schwelle) kann eine Koalition Beweise zensieren
   und Fristen verstreichen lassen, sobald die Registry weiterläuft. Die
   Reserve bietet dann keinen Schutz. Das entspricht den Grenzen aus
   Budish/Lewis-Pye/Roughgarden für das teilweise synchrone Modell.
3. **Liveness-Schwelle niedrig:** Bei 16 Sitzen in 4 Regionen stoppen 4
   Sitze den Fortschritt ([GUARDIAN_CONCENTRATION.md](GUARDIAN_CONCENTRATION.md)).
4. **V < 0,8 bei regionalen Geometrien:** Rückfluss über den
   Recycling-Pool an behaltene Angreifersitze; beweisbare Untergrenze 5/8
   (16 Sitze) bis 17/32 (64 Sitze). Nicht gemessen, nur hergeleitet.
5. **Frisch rotierte Sitze sind fast ungedeckt:** Reserve entsteht erst
   aus Vergütung im Amt. Der konservative R nimmt die kleinsten Beträge
   und kann bei Generationenwechseln nahe 0 liegen.
6. **Deterministische FIFO-Rotation ist planbar:** Eine im Block
   eintretende Gruppe kann zeitweise alle Sitze halten (gemessen,
   Registry-Ebene). Nicht behoben, weil eine Änderung der Auswahlstrategie
   ausdrücklich nicht unbemerkt erfolgen darf.
7. **Sybil-Resistenz und Betreiberunabhängigkeit** sind ungelöst; die
   Reserve belegt keine unabhängigen Betreiber.
8. **Long-Range-Angriffe** mit Schlüsseln, deren Reserve abgelaufen ist,
   sind wirtschaftlich nicht abgeschreckt.
9. **Nur Equivocation/Commit-Konflikte sind sanktionierbar.** Ungültige
   Zertifizierungen, falsche Leistungsnachweise und Mandatsverstöße werden
   abgelehnt, aber nicht bestraft; es gibt kein Beweisformat dafür.
10. **Karenz und 8-Beweise-Ausnahme** der Zensurregel verkürzen die
    nutzbare Beweisfrist; bei vielen gleichzeitigen Beweisen dauert die
    Aufnahme ⌈|B|/8⌉ Runden.
11. **Bindung epochenweise:** Reserve, die innerhalb einer Epoche
    entsteht, deckt erst die nächste Epoche.

## Messungen

12. Alle Sanktionsversuche liefen in **einer** Geometrie ([4]), auf
    **einem** Host, in SimNet (ein Prozess, simulierte Latenz und Verluste),
    mit beschleunigten Fristen und synthetischem Beweis.
13. Gemeinsame systematische Fehler (Code, Host, Netzmodell) sind durch
    die Konfidenzgrenze nicht abgedeckt.
14. Serie 1 hatte 12 Fehlschläge durch einen Harness-Fehler; Serie 2 nutzt
    je Gruppe neue Seeds, teilt aber 126 Seed-Zahlen mit anderen Gruppen
    von Serie 1.
15. V wurde nur für einen Angreifer gemessen (immer 1).
16. Echte Prozesse liefen nur 120 s mit 4 Guardians + 1 Full Node auf
    einem Host; keine Messung über mehrere Hosts oder echte WAN-Strecken.
17. Keine Messung auf Raspberry Pi oder anderer schwacher Hardware in
    v0.25; der Mehraufwand ist auf dem Container gemessen.
18. 100 und 202 Guardians sind nur analytisch (`MAX_SEATS = 64`).

## Wirtschaft

19. Gebührenszenarien sind Annahmen, keine Prognosen. Ohne Gebühren fällt
    die Reserve 180 Tage nach der letzten Emission auf 0.
20. Die Langzeitsimulation verteilt die Reserve gleichmäßig auf Sitze,
    modelliert keine Verurteilungen im Hauptlauf und keine
    Nachfragerückkopplung.
21. Konzentration durch lange Bindung und unterschiedliche Kosten ist
    nicht gemessen.

## Technik

22. `recent` hält nur 64 geschlossene Verpflichtungen; ältere sind nur
    über den Akkumulator und den Replay der zertifizierten Schritte
    prüfbar.
23. Mit beschleunigten Parametern (Sperrfrist < L + W) treten viele
    verzögerte Freigaben auf; das ist erwartetes Verhalten, aber nicht
    repräsentativ für normative Netze.
24. Der Explorer zeigt den eingebetteten Laborbericht; ein Netz braucht
    eine eigene Messreihe mit Scope `this-network`, um OBSERVED-Status zu
    erreichen. Ein Werkzeug, das eine solche Messung in einem laufenden
    Mehrpersonennetz durchführt, fehlt.
