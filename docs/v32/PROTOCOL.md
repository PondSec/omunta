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

# POCC-002 · v32-pocc

Isoliertes, über die Genesis gewähltes Forschungsprofil auf Basis von
`v32-adaptive-q7` (aq7-Regel, Kohorten-Cap, Pflichtreserve). Es bringt Proof of
Continuous Capacity (PoCC) in den Registry-Zustand `s["ocgp"]["pocc"]`
([ocgp/pocc.py](../../src/omunta/ocgp/pocc.py)). Die Geldmenge, Belohnungen und
alle anderen Profile bleiben unverändert. Ohne chiapos startet das Profil nicht.

**Genesis-Felder** (`POCC_FIELDS`, Standard in Klammern): Epochenlänge
`pocc_epoch_rounds` (288 Runden), Antwortfrist `pocc_response_rounds` (1),
Probezeit `pocc_probation_epochs` (180), Verfügbarkeit
`pocc_availability_permille` (980), Gültigkeit `pocc_validity_epochs` (2),
S0 `pocc_s0_bytes` (ein k32-Plot, 0,762 · 32 · 2³² Byte ≈ 97,5 GiB),
B0 `pocc_b0_bps` (5 Mbit/s), `pocc_min_k` (32), `pocc_challenges` (16),
`pocc_min_proofs` (4), Haushaltsdeckel `pocc_unit_cap` (10 Einheiten),
Probe `pocc_probe_lead_seconds`/`pocc_probe_seconds` (4 s/20 s),
`pocc_probe_tolerance_permille` (30), `pocc_genesis_cohort` (1) und
`pocc_probers` (3, ungerade, 1–15; POCC-002a).

**Ticket** (`pocc_ticket`): Ein aufgenommenes Mitglied bindet einen
ML-DSA-Ticketschlüssel, seine Plots `[[Index, k], …]` (k ≥ `pocc_min_k`,
höchstens 64) und eine Uplink-Gruppe. Jede Plot-ID ist
`space_tickets.plot_id(Ticket, Index)` und gehört höchstens einem Mitglied.
Guardian-Schlüssel und Ticketschlüssel signieren
`[Domäne, Chain, Mitglied, Registry-Kopf, Ticket, Plots, Gruppe]`. Ein
Ticketschlüssel darf kein Guardian-Schlüssel und keinem anderen Mitglied
zugeordnet sein. Eine neue Registrierung ersetzt das Ticket und löscht die
Einheitenhistorie. Plots zählen erst ab der nächsten Epoche, also nie für einen
bereits bekannten Beacon.

**Epoche:** Erreicht die zertifizierte Rundenzahl ein Vielfaches von
`pocc_epoch_rounds`, wird die laufende Epoche abgeschlossen und die nächste mit
`Beacon = H(Domäne, Chain, Elternkopf, Epoche)` geöffnet. Je Ticket gilt beim
Abschluss `Einheiten = min(pocc_unit_cap, min(⌊S/S0⌋, ⌊B/B0⌋))`.

**Belege** (`pocc_epoch`, nur für die offene Epoche):

* *Speicher:* Für jeden registrierten Plot chiapos-Beweise zu den
  `pocc_challenges` Beacon-Herausforderungen. Jede Replik prüft sie. Der Plot zählt
  `plot_bytes(k)`, wenn mindestens `pocc_min_proofs` verschiedene Beweise gültig
  sind. Speicherbelege werden nur bis `pocc_response_rounds` Runden nach dem Beacon
  angenommen. Jeder Plot hat je Epoche genau einen Versuch.
* *Bandbreite:* Je Uplink-Gruppe und Epoche genau ein Eintrag `{group, members,
  reports}`. Er nennt alle zählenden Mitglieder der Gruppe. Zugewiesen sind
  k = `pocc_probers` verschiedene Sitze: für j = 0, 1, … der Sitz
  `sortiert(berechtigte Sitze)[H(Domäne, Chain, Beacon, Gruppe, j) mod n]`, bis k
  verschiedene feststehen (bei n < k alle). Jeder Bericht `[Sitz, Gesamtwert, Signatur]`
  stammt von einem zugewiesenen Sitz, jeder Sitz höchstens einmal. Es braucht
  mindestens m = ⌊k/2⌋ + 1 Berichte. Gezählt wird der m-größte Gesamtwert
  (`majority_total`): Ein Wert gilt nur, wenn ihn mindestens m Prüfer erreichen oder
  übertreffen. Eine Minderheit kann ihn also weder anheben noch senken, noch durch
  Schweigen blockieren. Alle Gruppen einer Epoche werden im selben globalen Fenster
  gemessen (4 s Vorlauf, 20 s Fenster). Die gutgeschriebene Summe ist höchstens
  Mehrheitswert · 1000/970, sonst wird anteilig gekürzt.

**Qualifikation:** Zusätzlich zu den v32-adaptive-q7-Bedingungen braucht ein
Mitglied mindestens eine qualifizierte Einheit (`qualified_from_history`): die
größte Zahl c, die in mindestens 98 % der letzten 180 Epochen erreicht wurde,
begrenzt durch die beste der letzten zwei Epochen.

**Verlosung:** Der Qualifikations-Snapshot speichert die Einheiten jedes Kandidaten.
Je Region werden die Kandidaten durch eine gewichtete Ziehung ohne Zurücklegen
geordnet (nur Ganzzahlen, `r = H(Domäne, Chain, Snapshot-Wurzel, Wahl, Region, i) mod W`).
Der Kohorten-Cap nimmt in dieser Reihenfolge den ersten zulässigen Kandidaten.

**Genesis-Kohorte (ROT-001e):** Mit `pocc_genesis_cohort = 1` bilden die
Genesis-Mitglieder eine eigene Kohorte. Ein im ersten Kohortenfenster aufgenommenes
Mitglied wird dadurch nicht von Gründern in Übergangsmandaten blockiert.

Reproduktion: `python -m pytest -q tests/v32/test_pocc_protocol.py`. Was die
Regeln gegen Sybil-Angriffe leisten und was nicht, steht in
[aq7/SYBIL_RESISTANCE.md](aq7/SYBIL_RESISTANCE.md).
