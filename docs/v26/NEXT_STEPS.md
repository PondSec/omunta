# Nächste Schritte

Geordnet nach Abhängigkeit, nicht nach Fertigstellungsgrad.

1. **Engere Langzeitschranken.** Markov-Kette über die Sitzbelegung mit
   k = 1 statt Boole über alle Wahlen; exakte Übergangsmatrix für kleine
   Geometrien, Kopplungsargumente für große.
2. **Aufnahmeseite stärken (Ziel 1).** Kosten pro Identität ohne Kapital
   (Dienstnachweis über längere Zeiträume, gestaffelte Qualifikation),
   Analyse nach Mazorra Roig/Della Penna 2023; Vertrauensgraph-Ansätze
   (Poupko et al. 2019, SumUp, SybilLimit) prüfen, ohne dauerhaften Kern.
3. **Cap-Parameter wählen.** Empfehlung `cap* = max(1, ⌊(mb−1)/3⌋)` mit
   realen Aufnahmeraten testen; Testnet-Messung der Kohortenzahl pro
   Diversitätshorizont.
4. **Recycling-Regel** "Kohorten verurteilter Credentials vom Recycling
   ausschließen" bewerten (ESI_RECONCILIATION §5), inklusive Wirkung auf
   ehrliche Mitglieder derselben Kohorte.
5. **Vorwärtssichere PQ-Signaturen** (XMSS-basierte Konstruktionen) für
   Guardian-Schlüssel nach dem Ausscheiden; Long-Range-Schutz ohne
   vertrauten Checkpoint.
6. **PQ-Zufall** für Sortition: nur wenn ein unverzerrbarer, öffentlich
   prüfbarer Beacon ohne klassische Annahmen existiert (VDF-Kombination
   prüfen; VDFs nach Boneh et al. 2018 sind nicht per se PQ-sicher, je nach
   Konstruktion).
7. **Mehrprozess-Messungen** mit 7, 16, 32 und 64 Guardians auf getrennten
   Maschinen und auf Raspberry-Pi-5-Hardware; Rotation mit realen
   Bewerbern im Prozessnetz.
8. **Plan-Index** für große Pools (pro Kohorte vorsortierte Warteschlangen
   wie im Simulator, `select_capped_fast`) – nur falls Messungen es
   erfordern.
9. **Öffentliches Testnet** erst nach 1, 2, 3, 7 und einer externen
   Prüfung (siehe Antwort 19 in DECENTRALIZATION.md).
