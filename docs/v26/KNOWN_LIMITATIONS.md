# Bekannte Grenzen v0.26

1. **Sybil-Resistenz ungelöst (Problem C, Ziel 1).** Der Kohorten-Cap
   begrenzt eine *zeitlich konzentrierte* Gruppe (Satz K1). Eine geduldige
   Gruppe, die ihre Aufnahmen über viele Kohorten verteilt, erhält einen
   Sitzanteil entsprechend ihrem Aufnahmeanteil. Schutz hängt an der
   Aufnahmeprüfung (Quorum-Review, Dienstnachweis), nicht an der Rotation.
2. **Verschiedene Schlüssel, Credentials oder Kohorten sind keine
   verschiedenen Betreiber.** Betreiberkonzentration bleibt UNKNOWN.
3. **Diversitätshorizont (Satz K2).** Mit cap = 1 braucht eine volle
   Erneuerung `n` verschiedene Kohorten; bei 64 Sitzen und W = 2016 sind
   das 63 Wochen Aufnahmehistorie. Bei zu wenigen Kohorten bleiben
   Amtsinhaber als Übergangsmandate (sichtbar, nicht still). Die Genesis
   muss `cohort_seat_cap` passend zur Geometrie setzen (Empfehlung
   `max(1, ⌊(mb−1)/3⌋)`); ein automatischer Wert ist bewusst nicht
   eingebaut.
4. **F2 streng unvereinbar mit der Kohortenbegrenzung** (Gegenbeispiel in
   FAIRNESS_PROOFS §2). Mitglieder großer Kohorten warten länger.
5. **Regionales Quorum.** Die regionale Bedingung blockiert schon mit
   `mb` Sitzen (bei 202 Sitzen 34 statt 68 flach). Bei 16 Sitzen
   verfehlen alle Geometrien die 30-Jahres-Ziele aus Abschnitt 9 auch bei
   10 % zufällig verteilten Angreifern.
6. **Boole-Schranken überschätzen.** 30-Jahres-Werte sind obere Grenzen
   über 157 788 Komitees, die sich zu großen Teilen überlappen. Engere
   Schranken (Markov-Kette über die Sitzbelegung) sind nicht berechnet.
7. **Keine Blockade-/Übernahmewahrscheinlichkeit für koordinierte
   Angreifer.** Für koordinierte Gruppen gibt v0.26 deterministische
   Schranken (K1) und Simulationen, keine Wahrscheinlichkeit.
8. **Simulator ist ein Modell.** `research/rotation26.py` bildet die
   Wahlregeln nach (Gleichheit mit der Konsensfunktion getestet), aber
   nicht Netzwerkverzögerung, Qualifikationsarbeit, Endorsement-Verhalten
   oder Ausfälle realer Knoten. Populationen bis 1 000 000 sind
   synthetische Ankunftsprozesse; Aufnahmen sind auf 16 pro Region und
   Wahl begrenzt, daher erreicht eine Million Credentials erst nach Jahren
   den Pool.
9. **Sortition (Modell C) experimentell.** Kein PQ-VRF, kein
   unverzerrbarer Beacon; der vorhandene Commit-Reveal-Beacon erlaubt
   Verzerrung durch Zurückhalten.
10. **Modell E braucht einen vertrauten Kern** und ist deshalb nicht im
    Konsens.
11. **Keine vorwärtssicheren Signaturen.** Long-Range-Angriffe alter
    Konfigurationen sind für neu startende Knoten ohne Checkpoint nicht
    ausgeschlossen.
12. **ESI-Verdünnung durch Rotation.** Die Jahr-1-Koalitionsreserve der
    v0.25-Rechnung setzt M = n voraus; bei großem Pool liegt
    CONSERVATIVE-ESI für 16 Sitze unter 10 (ESI_RECONCILIATION §3).
13. **Prozessmessungen nur mit 4 Guardians** auf einem Container mit 4
    CPUs; Rotation im echten Prozessnetz nicht gemessen (nur Registry
    und SimNet). Keine Hardwaremessung, keine Raspberry-Pi-Messung.
14. **Plan-Kosten wachsen mit dem Pool.** `plan()` sortiert den ganzen
    Snapshot-Pool je Region pro Wahl; bei sehr großen Pools wäre ein
    Index nötig (SCALING).
