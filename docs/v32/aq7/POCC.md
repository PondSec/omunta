# Proof of Continuous Capacity (PoCC)

**Status:** isoliertes Forschungsprofil `v32-pocc-lab` (`src/omunta/v32/pocc.py`).
Kein Genesis-Profil, kein Node kann es aktivieren.

## Idee

Eine Kandidatur für einen Guardian-Sitz setzt **gleichzeitig gebundenen Speicher und
Upload-Kapazität** voraus, die über eine Probezeit fortlaufend nachgewiesen werden.
Es gibt kein OMT-Pfand und kein Stimmgewicht. Jede qualifizierte Einheit ist ein
Losschein, ein daraus gezogener Sitz ist ein gleichwertiger Sitz.

## Parameter (alle konfigurierbar, `PoCCParams`)

| Parameter | Standard |
|---|---|
| S0 (Speicher je Einheit) | 64 GiB |
| B0 (Upload je Einheit) | 5 Mbit/s |
| Verfügbarkeit | 98 % (980 ‰) über das Probezeitfenster |
| Probezeit | 180 Epochen |
| Gültigkeit eines Belegs | 2 Epochen |
| kleinste Plotgröße | k ≥ 32 (v0.31-Untergrenze) |
| Herausforderungen je Epoche | 16, mindestens 4 Beweise je Plot |
| Bandbreitenprobe | gleichzeitig je Uplink-Gruppe: 4 s Vorlauf, 20 s Messfenster, 15 MB je Einheit |
| Toleranz der Probe | 30 ‰ auf die Gruppensumme (Überanspruch höchstens 3,1 %) |
| OMT-Pfand | keines |

## Kapazität

C(S, B) = min(⌊S/S0⌋, ⌊B/B0⌋). Nicht-Verstärkung (Satz P1 in
[MATHEMATICAL_PROOFS.md](MATHEMATICAL_PROOFS.md)): Das Aufteilen auf mehrere Schlüssel
bringt nie mehr Einheiten.

## Was zählt

* **Speicher S**: nur chiapos-Proof-of-Space-Plots, deren Plot-ID an den Ticket-Schlüssel
  des Teilnehmers gebunden ist (v0.31 Space Tickets). Jede Plot-ID zählt je Epoche genau
  einmal (globaler Index). Plots unter k = 32 zählen nicht.
* **Plotbindung im Register (POCC-001, 2026-12-18):** Registriert ein Teilnehmer seinen
  Ticket-Schlüssel (`Registry.register(pid, region, ticket_pub)`), zählt ein Speicherbeleg nur,
  wenn er den Plotindex trägt und die Plot-ID genau `space_tickets.plot_id(ticket_pub, index)`
  ist. Ein fremder oder frei erfundener Plot-ID-Beleg zählt nicht und begründet **keine**
  Eigentümerschaft. Vorher galt „wer zuerst meldet, besitzt“. Hätte die vorgelagerte
  Beweisprüfung einen fremden Beleg durchgelassen, hätte ein Teilnehmer den Plot eines anderen
  dauerhaft blockieren können
  (`test_registered_ticket_key_binds_plot_ids_and_prevents_squatting`). Teilnehmer ohne
  registrierten Schlüssel behalten das alte Verhalten.
* **Bandbreite B**: nur Upload, der in einem *gleichzeitigen* Probefenster gemessen wurde.
  Alle Teilnehmer, die dieselbe Uplink-Gruppe angeben, werden im selben Fenster geprüft.
  Die gemessene Summe wird anteilig verteilt, sodass ein Anschluss nicht nacheinander
  mehrfach vorgezeigt werden kann. Je Teilnehmer und Epoche zählt höchstens eine Probe.
* **Tresorspeicher zählt nicht.** Speicherbelege über selbst gelieferte Daten sind billig
  herzustellen (Self-Dealing, docs/v31/SYBIL_UND_SPEICHER.md) und damit keine
  Sybil-Ressource. Tresor- und Dienstleistung werden aufgezeichnet, aber nicht gezählt
  (`test_vault_storage_and_service_are_recorded_but_not_counted`).

## Befund: 64 GiB ist mit echtem Proof-of-Space nicht vereinbar

Ein unkomprimierter k = 32-Plot ist nach dem v0.31-Modell 0,762 · 32 · 2^32 Byte ≈ 97,5 GiB
groß. In S0 = 64 GiB passt also kein einziger zulässiger Plot (`compatibility()`:
`compatible = False`, `test_64_gib_is_incompatible_with_the_k32_floor`). Die Optionen sind:

1. S0 ≥ 97,5 GiB (eine k = 32-Einheit) oder ein Vielfaches davon,
2. kleinere k zulassen. Das ist eine Sicherheitsentscheidung, denn kleine Plots lassen sich
   schneller neu erzeugen und schwächen den Beleg der fortlaufenden Speicherung,
3. ein anderes Speicherbeweisverfahren (PoRep/PoSt mit langsamer Kodierung).

Diese Entscheidung ist **nicht** getroffen. Die Standardwerte bleiben bewusst unverändert,
damit der Widerspruch sichtbar bleibt.

## Bandbreitenprobe gemessen (POCC-001, 2026-12-18)

Werkzeug [tools/v32/pocc_probe.py](../../../tools/v32/pocc_probe.py), Daten
[research/v32/pocc_probe.json](../../../research/v32/pocc_probe.json), Tests
[tests/v32/test_pocc_probe.py](../../../tests/v32/test_pocc_probe.py). Kennzeichnung: **gemessen über
echtes TCP auf Loopback, Uplink emuliert** (gemeinsamer Token-Bucket für alle Prover eines
Prozesses, 30 Mbit/s). Der Prüfer sendet allen Provern gleichzeitig eine frische Nonce. Eine Antwort zählt
nur, wenn alle Bytes im Fenster eintreffen und SHAKE-256(Domäne | Nonce | Prover) entsprechen. Vorberechnen ist
damit nicht möglich.

| Probe | Prover | gleichzeitig bestanden | nacheinander bestanden | Grenze `⌊U·T/(8·Bytes)⌋` |
|---|---:|---:|---:|---:|
| 1,75 MiB in 5 s (v0.30/v0.31) | 9 | 9 | – | 10 |
| | 10 | 6 | – | 10 |
| | 11 | 0 | – | 10 |
| | 14 | 0 | 14 | 10 |
| 3,125 MB in 5 s (B0 = 5 Mbit/s) | 5 | 5 | – | 6 |
| | 6 | 1 | – | 6 |
| | 7 | 0 | – | 6 |
| | 10 | 0 | 10 | 6 |

Befunde:

1. **Die Gleichzeitigkeit trägt die Schranke.** Nacheinander bestehen alle 14 bzw. 10 Prover hinter
   einem Uplink. Gleichzeitig bestehen nie mehr als `⌊U·T/(8·Bytes)⌋`. Bei fairer Aufteilung des
   Uplinks scheitern bei Überlast sogar alle.
2. **Genau an der Grenze scheitern ehrliche Prover.** Mit 10 von 10 möglichen Probes bestehen nur 6,
   mit 6 von 6 nur 1. Ein einzelner Prover braucht 0,51 s statt rechnerisch 0,49 s (Nonce-Laufzeit,
   Verbindungsaufbau, Bucket-Granularität). Eine Toleranz ist nötig, etwa Fenster × 1,1 oder 90 % der
   Bytes. Das ist eine Parameterentscheidung und bleibt offen.
3. **Die v0.31-Probe belegt B0 nicht.** 1,75 MiB in 5 s sind 2,94 Mbit/s und damit weniger als
   B0 = 5 Mbit/s. Für B0 braucht ein 5-s-Fenster 3,125 MB, das 20-s-Fenster aus `PoCCParams` 12,5 MB
   je Einheit und Epoche. `per_ticket_overhead_limit` aus v0.31 gilt deshalb nur für 2,94 Mbit/s je Ticket.
4. **Kosten der Probe:** Bei täglicher Epoche und `probe_seconds = 20` fallen je Einheit 12,5 MB Upload
   pro Tag an, rund 375 MB im Monat. Die Prüfung (Erzeugen und Vergleichen des Erwartungswerts) kostete
   lokal 18 ms je 3,125 MB, also rund 0,07 s CPU je 12,5-MB-Probe. Ein Prüfer mit 1 Gbit/s Download kann
   in einem 20-s-Fenster höchstens 200 Einheiten gleichzeitig prüfen, das sind 864.000 Einheitenproben am
   Tag. Der Download des Prüfers begrenzt also die Größe einer Uplink-Gruppe, die in einem Fenster
   geprüft werden muss.

Weiter offen: Die Messung belegt nur die Mechanik auf einem Rechner. Ehrliche Prüfer bleiben eine
**Annahme**. Ein Prover kann mit Helfern an anderen Anschlüssen antworten (Auslagern der Upload-Arbeit).
Die Probe misst den Pfad zum Prüfer, nicht den Anschluss des Teilnehmers.

## Gewählte Probe: Vorlauf und Messfenster (POCC-001, 2026-12-18)

Auftrag des Eigentümers: die beste Toleranz und Probengröße suchen und verwenden. Verglichen wurden zwei
Verfahren mit derselben Emulation (Loopback, RTT 20–600 ms, TCP-Slow-Start mit 10 Segmenten Startfenster,
Uplink genau n · B0, n = 1 und 4). Werkzeuge
[pocc_probe_tolerance.py](../../../tools/v32/pocc_probe_tolerance.py) und
[pocc_probe_window.py](../../../tools/v32/pocc_probe_window.py), Daten
[pocc_probe_tolerance.json](../../../research/v32/pocc_probe_tolerance.json) und
[pocc_probe_window.json](../../../research/v32/pocc_probe_window.json).

**Verfahren 1, Frist ab Nonce (bisher):** Alle Bytes müssen bis T + g eintreffen. Der gemessene Aufschlag
bis zum letzten Byte beträgt im ungünstigsten Fall 3,1 s (T = 10 s), 3,4 s (20 s) und 3,6 s (30 s), vor
allem durch Slow Start bei hoher RTT. Eine Frist, die alle ehrlichen Prover durchlässt, erlaubt einem
schwächeren Uplink einen **Überanspruch von g/T: 31 %, 17 % bzw. 12 %**.

**Verfahren 2, Vorlauf und Messfenster (gewählt):** Der Prüfer zählt nur Bytes, die im Fenster
[t0 + 4 s, t0 + 24 s] **ankommen**. Gutgeschrieben werden 8 · Bytes / 20 s. Der Vorlauf nimmt RTT und
Slow Start auf. Die Ankunftsrate ist durch den Engpass-Uplink begrenzt, deshalb bringt der Vorlauf keinen
Überanspruch.

| Szenario | Ergebnis |
|---|---|
| ein Prover, RTT 20–600 ms | 99,1–99,2 % von B0 gutgeschrieben, unabhängig von der RTT |
| vier Prover hinter 4 · B0 | Gruppensumme 97,9–97,9 % des Uplinks; einzelne Flüsse 88–107 % (ungleiche Aufteilung) |
| acht Identitäten hinter 4 · B0 (Sybil) | je 44–54 % von B0, Summe 97,8 % des Uplinks: keine Einheit |
| vier Identitäten wechseln sich auf 2 · B0 ab | je 21–58 % von B0: keine Einheit |
| größte Summe aller Gutschriften / Uplink | 0,992 |

**Gewählte Parameter (`PoCCParams`, nur Laborprofil `v32-pocc-lab`):** `probe_lead_seconds = 4`,
`probe_seconds = 20`, `probe_tolerance_permille = 30`, Probengröße `probe_bytes = B0 · 24 s / 8 = 15 MB`
je Einheit und Epoche (450 MB im Monat).

* **Toleranz je Gruppe statt je Mitglied:** Flüsse hinter einem Uplink teilen ihn ungleich. Einzelne
  ehrliche Flüsse lagen bei 88 %, die Gruppensumme nie unter 97,9 %. Die Registry vergleicht deshalb die
  Summe der Ansprüche mit `total · 1000 / (1000 − 30)` und teilt bei Überschreitung anteilig.
* **30 ‰:** Der gemessene größte Fehlbetrag einer ehrlichen Gruppe beträgt 2,1 %. 30 ‰ lassen etwa einen
  Prozentpunkt Reserve und begrenzen den Überanspruch auf 1000/970 − 1 = **3,1 %** statt 17 % bei
  Verfahren 1 mit gleichem Fenster.
* **4 s Vorlauf:** Der größte gemessene Aufschlag bis zum vollen Durchsatz (RTT 600 ms) war 3,6 s.
* **20 s Fenster:** Beibehalten. Ein längeres Fenster senkt im gewählten Verfahren keinen Überanspruch, kostet
  aber linear mehr Verkehr und Prüferzeit. Ein kürzeres vergrößert den relativen Randfehler eines Chunks.

Grenzen: Nur auf Loopback mit emulierter RTT und emuliertem Slow Start gemessen. Verlust, Bufferbloat und
echte Staukontrolle (CUBIC, BBR) sind nicht abgebildet. Vor einem Einsatz ist eine WAN-Messung nötig
(PERF-001c). Ehrliche Prüfer bleiben eine Annahme.

## Was bewiesen, gemessen, modelliert und angenommen ist

| Aussage | Kennzeichnung |
|---|---|
| Nicht-Verstärkung durch Aufteilen | PROVEN |
| Plot zählt nur einmal, für einen Eigentümer | getestet |
| Gleichzeitige Probe vervielfacht einen Uplink nicht | getestet, über TCP gemessen (emulierter Uplink) |
| Plotgröße k = 32 ≈ 97,5 GiB | MODELLED (v0.31-Formel) |
| Ehrliche Prüfer der Bandbreitenprobe | **ASSUMED** |
| Qualifikationswahrscheinlichkeit eines ehrlichen Teilnehmers | MODELLED (`honest_qualification_probability`) |
| Zwei Einheiten gehören zwei Menschen | **nicht** behauptet |

Bandbreite ist eine Messung durch zugewiesene Prüfer und kein kryptografischer Beweis.
Ein vertrauensloser Bandbreitenbeweis ist ein offenes Forschungsproblem.

## Tests

`tests/v32/test_pocc.py` (12 Tests, Hypothesis und echte chiapos-Plots). Ohne chiapos wird nur der
Plot-Test übersprungen, nicht mehr das ganze Modul:
Kapazitätsformel, 64-GiB-Befund, Nicht-Verstärkung, exklusive Plotbindung, geteilter
Uplink, Tresor nicht gezählt, k unter Untergrenze, Probezeit, Verfügbarkeit und Ablauf,
Reglermessung aus dem PoCC-Register, an Tickets gebundene echte Plots, Plotbindung an den registrierten Ticket-Schlüssel,
Modell der Qualifikationswahrscheinlichkeit.

## Im Protokollpfad (POCC-002)

Das Laborprofil ist seit dem 18.12.2026 als genesis-gebundenes Profil `v32-pocc` in den Registry-Zustand
übernommen: Plots prüft jede Replik, Bandbreite bescheinigt der per Beacon zugewiesene Sitz, Einheiten mit
Haushaltsdeckel, gewichtete Guardian-Verlosung. Regeln in [PROTOCOL.md](../PROTOCOL.md#pocc-002--v32-pocc),
Angriffssimulationen und Grenzen in [SYBIL_RESISTANCE.md](SYBIL_RESISTANCE.md).
