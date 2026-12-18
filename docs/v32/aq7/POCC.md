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
| Bandbreitenprobe | 20 s, gleichzeitig für eine Uplink-Gruppe |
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

## Was bewiesen, gemessen, modelliert und angenommen ist

| Aussage | Kennzeichnung |
|---|---|
| Nicht-Verstärkung durch Aufteilen | PROVEN |
| Plot zählt nur einmal, für einen Eigentümer | getestet |
| Gleichzeitige Probe vervielfacht einen Uplink nicht | getestet |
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
