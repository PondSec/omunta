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
`pocc_probers` (3, ungerade, 1–15; POCC-002a) und `pocc_beacon_min_reveals` (1; POCC-002d).

**Ticket** (`pocc_ticket`): Ein aufgenommenes Mitglied bindet einen
ML-DSA-Ticketschlüssel, seine Plots `[[Index, k], …]` (k ≥ `pocc_min_k`,
höchstens 64) und eine Uplink-Gruppe. Jede Plot-ID ist
`space_tickets.plot_id(Ticket, Index)` und gehört höchstens einem Mitglied.
Guardian-Schlüssel und Ticketschlüssel signieren
`[Domäne, Chain, Mitglied, Registry-Kopf, Ticket, Plots, Gruppe]`. Ein
Ticketschlüssel darf kein Guardian-Schlüssel und keinem anderen Mitglied
zugeordnet sein. Eine neue Registrierung ersetzt das Ticket und löscht die
Einheitenhistorie. Ein Ticket, das in Epoche e registriert wird, zählt erst ab
Epoche e + 2: Gruppe und Plots stehen fest, bevor ein Geheimnis für R_{e+2}
aufgedeckt ist, und nie für einen bereits bekannten Beacon (POCC-002d).

**Epoche:** Erreicht die zertifizierte Rundenzahl ein Vielfaches von
`pocc_epoch_rounds`, wird die laufende Epoche e − 1 abgeschlossen und Epoche e geöffnet.

*Commit-Reveal-Wert R_e (POCC-002d):* Ein berechtigter Guardian-Sitz legt sich in
Epoche e − 2 mit `pocc_commit` auf ein 32-Byte-Geheimnis fest
(`c = H(Domäne, Chain, e, Sitz, Geheimnis)`, signiert vom Sitz, je Sitz einmal). In der
ersten Hälfte von Epoche e − 1 deckt er es mit `pocc_reveal` auf; das ist
selbstprüfend, jeder Vorschlagende kann es aufnehmen. Beim Öffnen von e gilt
`R_e = H(Domäne, Chain, e, Geheimnisse nach Sitz sortiert)`, wenn mindestens
`pocc_beacon_min_reveals` aufgedeckt wurden, sonst sichtbar degradiert
`R_e = H(Domäne, Chain, "fallback", R_{e−1}, e)`. Kein Blockinhalt geht in R ein.
Ein Sitz, der festgelegt und nicht aufgedeckt hat, wird gezählt und darf
`pocc_probation_epochs` Epochen lang nicht mehr festlegen.

*Beacon der Herausforderungen:* `Beacon = H(Domäne, Chain, R_e, Elternkopf, e)`. Der
Elternkopf hält die Herausforderungen bis zum Öffnen geheim; die Prüferzuweisung und
die Verlosung nutzen R_e allein. Je Ticket gilt beim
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
  `sortiert(berechtigte Sitze)[H(Domäne, Chain, R_e, Gruppe, j) mod n]`, bis k
  verschiedene feststehen (bei n < k alle). Jeder Bericht `[Sitz, Gesamtwert, Signatur]`
  stammt von einem zugewiesenen Sitz, jeder Sitz höchstens einmal. Es braucht
  mindestens m = ⌊k/2⌋ + 1 Berichte. Gezählt wird der m-größte Gesamtwert
  (`majority_total`): Ein Wert gilt nur, wenn ihn mindestens m Prüfer erreichen oder
  übertreffen. Bei ehrlicher Mehrheit bleibt das Ergebnis im Bereich der ehrlichen
  Meldungen. Innerhalb dieses Bereichs kann eine Minderheit den Wert beeinflussen.
  Die Hochrechnung ungleicher Ströme kann den Durchsatz überschätzen (SYBIL-001).
  Alle Gruppen einer Epoche werden im selben globalen Fenster
  gemessen (4 s Vorlauf, 20 s Fenster). Die gutgeschriebene Summe ist höchstens
  Mehrheitswert · 1000/970, sonst wird anteilig gekürzt.

**Qualifikation:** Zusätzlich zu den v32-adaptive-q7-Bedingungen braucht ein
Mitglied mindestens eine qualifizierte Einheit (`qualified_from_history`): die
größte Zahl c, die in mindestens 98 % der letzten 180 Epochen erreicht wurde,
begrenzt durch die beste der letzten zwei Epochen.

**Verlosung:** Der Qualifikations-Snapshot speichert die Einheiten jedes Kandidaten.
Je Region werden die Kandidaten durch eine gewichtete Ziehung ohne Zurücklegen
geordnet: Efraimidis–Spirakis mit einem eigenen Schlüssel je Kandidat,
`U = H(Domäne, Chain, R, Wahl, Region, Kandidat)` (128 Bit), Ordnung nach
U^(1/w), exakt in Ganzzahlen verglichen (`U_a^w_b · M^w_a > U_b^w_a · M^w_b`). R ist
der Commit-Reveal-Wert der offenen Epoche. Weil jeder Schlüssel nur vom eigenen
Kandidaten abhängt, ändert Hinzufügen oder Weglassen eines Kandidaten die
Reihenfolge der anderen nicht (POCC-002d).
Der Kohorten-Cap nimmt in dieser Reihenfolge den ersten zulässigen Kandidaten.

**Genesis-Kohorte (ROT-001e):** Mit `pocc_genesis_cohort = 1` bilden die
Genesis-Mitglieder eine eigene Kohorte. Ein im ersten Kohortenfenster aufgenommenes
Mitglied wird dadurch nicht von Gründern in Übergangsmandaten blockiert.

Reproduktion: `python -m pytest -q tests/v32/test_pocc_protocol.py`. Was die
Regeln gegen Sybil-Angriffe leisten und was nicht, steht in
[aq7/SYBIL_RESISTANCE.md](aq7/SYBIL_RESISTANCE.md).

## Lokaler PoCC-Betrieb (POCC-002)

Nur Laborschlüssel und einen vertrauenswürdigen lokalen Node verwenden.
Vor jedem Vorgang die aktuelle Antwort von `GET /v1/pocc?cred=ID` als
work.json speichern. Chain, Zulassung und Ledger-Kopf unabhängig prüfen.
Private Dateien bleiben lokal. Das Beispiel setzt ein Plotverzeichnis, eine
Zulassung und eine k18-Testgenesis voraus. Standard-PoCC benötigt k32 und
entsprechend Platz für die Erstellung.

```sh
omunta pocc keygen --ticket-key ticket.key
omunta pocc plot --ticket-key ticket.key --directory plots --index 0 --k 18
omunta pocc register --chain "$CHAIN" --cred "$ID" --work work.json --ticket-key ticket.key --guardian-key guardian.key --group home --plot "0=$PLOT"
omunta pocc prove --chain "$CHAIN" --cred "$ID" --work work.json --beacon "$BEACON" --plot "0=$PLOT"
```

PLOT auf den ausgegebenen Pfad setzen. Für weitere Indizes --plot wiederholen.
Registrierung und Belege getrennt über POST /v1/submit einreichen. Die
Registrierung bindet den aktuellen Kopf. Eine Ersetzung erfordert --replace
und startet die Probezeit neu. Bis zur Zählung des Tickets warten und vor dem
Beweis work.json aktualisieren. Epochen-Beacon unabhängig bestätigen.
Offline zählt die gespeicherte Runde. Die Registry prüft die tatsächliche
Frist bei Aufnahme.

claims.json ordnet jeder zählenden Zulassung der Gruppe die beanspruchte
Rate in ganzen bit/s zu. Jeder zugewiesene Sitz prüft Fenster, noncegebundene
Inhalte, Mitglieder und Forderungen unabhängig. Nur die verifizierten
Nutzdatenbytes dieses Empfängers für die gesamte Gruppe im gemeinsamen Fenster
ohne Vorlauf angeben. Der Befehl rechnet mit der tatsächlichen Prüferzahl hoch
und signiert die Betreiberangabe. Deren Wahrheitsgehalt bleibt vorausgesetzt.

```sh
omunta pocc report --chain "$CHAIN" --cred "$ID" --work work.json --beacon "$BEACON" --seat "$SEAT" --guardian-key guardian.key --claims claims.json --received-bytes "$BYTES" > report.json
omunta pocc combine --chain "$CHAIN" --cred "$ID" --work work.json --beacon "$BEACON" --claims claims.json --report a.json --report b.json --report c.json
```

Verschiedene Berichte derselben Zuweisung sammeln, im Beispiel drei.
Nur die geprüfte kombinierte Nachricht einreichen. Fehlende Meldungen
können die Gutschrift senken.

### Beacon-Betrieb

Für jeden Vorgang eine frische vertrauenswürdige work.json verwenden.
In Epoche E−2 ein Commitment für Epoche E erstellen. JOURNAL bezeichnet
einen neuen privaten Pfad je Chain, Sitz und Ziel. Dieselbe Datei bei
Wiederholungen und Neustarts beibehalten.

```sh
omunta pocc commit --chain "$CHAIN" --cred "$ID" --work work.json --seat "$SEAT" --epoch "$E" --journal "$JOURNAL" --guardian-key guardian.key
omunta pocc reveal --chain "$CHAIN" --cred "$ID" --work work.json --seat "$SEAT" --epoch "$E" --journal "$JOURNAL"
```

Die erste Nachricht einreichen und Aufnahme bestätigen. In der ersten Hälfte
von E−1 die work.json aktualisieren, dann die zweite Nachricht erzeugen und
einreichen. Reveal veröffentlicht das einmalige Geheimnis. Das Journal privat
halten. Veraltete oder gefälschte Aufgaben können den Zeitpunkt falsch angeben.
Vor der Offenlegung die zertifizierte Epoche prüfen. Der Node akzeptiert nur
passende Öffnungen. Der Zurückhaltevorteil bleibt bestehen (POCC-002e).

## SYBIL-002 · Globale Einheitenwahl

`v32-pocc-units` ist nur bei Genesis eines isolierten Netzes wählbar.
Das Profil nutzt AQ7, strikte Abrechnung ohne Toleranz mit Pflicht zur
letzten abgeschlossenen Epoche, 15 Prüfer soweit Sitze verfügbar sind,
positive Verfügbarkeit, einen Plot je Ticket, eine anrechenbare Einheit je
Zulassung und einen Wechsel je Region. Beide V26-Kohortenfelder entfallen,
`pocc_genesis_cohort = 0` ist fest. Die Zulassung samt regionalen Grenzen
bleibt erhalten. Die Anmelderegion beschränkt die Auslosung nicht.
Sitzregionen sind logische Quorumspositionen.

Die Stichtagszeile enthält zusätzlich die qualifizierte Einheitenzahl und
den kanonischen Hash des vollständigen registrierten Tickets oder null ohne
Ticket. Zur Wahl sind genau eine Stichtagseinheit, unverändertes Ticket,
aktuelle Qualifikation, Mitgliedsstatus und abgelaufene Sperrfrist nötig.
Die PoCC-Lotterie nutzt Kette, Loswert der offenen Epoche, Wahlnummer,
die Konstante `global-units` und die ticketgebundene Plot-ID in Hex.
Alle Gewichte sind eins. Die globale Ziehung erfolgt ohne Zurücklegen.
Doppelte Plot-IDs sind ausgeschlossen. Gewählte vor der Übergabe, aktive
Sitzinhaber und Mitglieder in der Sperrfrist dürfen ihr Ticket nicht ersetzen.

Jede Region bietet die erste Vakanz an, sonst den ersten anstehenden
Widerruf, sonst den am längsten besetzten Sitz (bei Gleichstand zählt die
bestehende Poolreihenfolge). Die Sortierung erfolgt nach dieser Kategorie,
dann aufsteigend nach Mandatsbeginn (null bei Vakanzen), dann nach Sitz-ID.
Die Einheiten werden in Losreihenfolge zugeordnet. Bei fehlender Nachfolge
gelten die bisherigen Regeln für Überziehung und sichere Freistellung.
Keine Ersatzvergabe an unqualifizierte Schlüssel. Planhash, Freeze, Seal und
READY der Nachfolgekonfiguration bleiben verbindlich. Alte Profile bleiben
unverändert.

Die Grenze gilt je qualifizierter Einheit. Ein Betreiber kann alle Gewinner
kontrollieren. Laufende Mandate erfordern nicht bei jeder Wahl neue Nachweise.
Die Regel garantiert weder Betreiberunabhängigkeit noch einen unverzerrten
Beacon, dauerhaften physischen Besitz oder Sicherheit im öffentlichen Netz.

Nachlauf mit `python -m pytest -q tests/v32/test_unit_consensus.py`.
