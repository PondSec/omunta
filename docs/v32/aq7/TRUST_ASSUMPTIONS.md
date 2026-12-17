# Vertrauensannahmen

| Nr. | Annahme | Wofür nötig | Prüfbar? |
|---|---|---|---|
| A1 | Weniger als 2T − N Sitze sind byzantinisch | Sicherheit (keine widersprüchliche Finalität) | nein; im 30-Jahres-Modell nur mit Wahrscheinlichkeit |
| A2 | Die sieben Regionen sind unabhängig (Betreiber, Netz, Recht) | Nutzen der regionalen Überlappung | nur teilweise (Selbstauskunft, Messungen) |
| A3 | Fehler je Sitz sind höchstens schwach korreliert (ρ ≲ 0,001 bei 25 %) | Dimensionierung | nein; bei ρ = 0,01 trägt keine Größe |
| A4 | Teilweise Synchronität des Netzes | Lebendigkeit | Labor ja, WAN nein |
| A5 | ML-DSA-65 und ML-KEM-768 sind sicher, die Implementierung (OpenSSL) korrekt | alles | extern |
| A6 | Die Prüfer einer Bandbreitenprobe sind mehrheitlich ehrlich | PoCC-Bandbreite | nein |
| A7 | Der Beacon für die Auslosung ist unvorhersehbar und nicht beeinflussbar | Sitzvergabe | teilweise |
| A8 | Ein Angreifer besitzt keinen großen Teil der qualifizierten Kapazität | ökonomische Sicherheit | nein (Untergrenze 0 €) |
| A9 | Guardians halten ihr Sign-once-Journal auf dauerhaftem Speicher | kein Doppelsignieren nach Absturz | lokal getestet |

Es gibt keine zentrale Identitätsprüfung, keine dauerhaften Gründerrechte, kein
Stimmgewicht aus OMT und keine Notfallinstanz. Die 46-%-Reserve ist aufgeschobene
Vergütung und nie Stake.
