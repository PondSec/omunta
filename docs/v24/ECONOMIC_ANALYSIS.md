# Wirtschaftliche Analyse v0.24

Kennzeichnung je Abschnitt. Nichts hier ist eine Feldmessung mit realem
Geldwert; Testcoins haben keinen Wert.

## 1. Invarianten (implementiert und getestet)

| Größe | Regel | Prüfung |
|---|---|---|
| Emission | `reward(slot)` = 20 OMT, Halbierung alle 420.420 Runden, Obergrenze 16.816.799,94534540 OMT, kein Premine, keine Gründerzuteilung | `params.cap()`, Genesis-Validierung |
| Ausgabe | `issued + unissued == scheduled` in jedem Registry-Schritt | `check_invariants`, unabhängiger Auditor `audit/cooperative.py` |
| 54/46 | gesperrter Anteil eines Kontos ist immer `floor(kumuliert · 46 / 100)` | `reserve_part`, Simulation unten |
| unverdiente Anteile | bleiben unausgegeben (`unissued`), werden nicht vernichtet und nicht umverteilt | Registry (d) |
| Übergangsmandat | fester genesisfixierter Prozentsatz, Rest unausgegeben | `test_transitional_reward_percent_is_pinned_and_conserving` |
| Gebühren, Beschlagnahme, Recycling | Beschlagnahme fließt in den Recycling-Pool, Ausschüttung gedeckelt (`recycle_cap`) und nur an dienende aktive Sitze; kein Burn | `test_objective_evidence_preserves_money_and_historical_lineage` (v23), Auditor |
| Service-Konten | Registrierung, Austritt, Inaktivität und Räumung ändern keine Salden | `tests/v24/test_service_pool.py` |
| Zahlungen während Übergaben | offene Coin-Entscheidung über Freeze/Seal/Handover übertragen, genau einmal final | `test_open_payment_survives_certified_handover` (v23, in v24 grün) |
| unabhängige Bilanzprüfung | Auditor rechnet alle Registry-Schritte unabhängig nach: v24-open E2E, drei Generationen Rotation, Handover mit Zahlung | `test_new_participant_joins_…`, `test_three_full_generations_…`, `test_open_payment_…` |

Der unabhängige Auditor rechnet die Übergangsvergütung für jeden
genesisfixierten `transitional_reward_percent` nach (vorher nur 100 %).
Getestet mit 100 % (Standard) und 50 % (`audited()` im Übergangstest).

## 1a. Aufteilung Guardian / Full Node (geändert in v0.24, implementiert und getestet)

Neues Modell `split-cursor`, Standard für `v24-open` und `v24-objective`:

- fester genesisfixierter Guardian-Anteil `guardian_floor_percent` = 60 %
  (`--guardian-share` beim Erzeugen der Genesis, 0–100);
- 40 % gehen an die in dieser Runde zugewiesenen Full-Node-Aufgaben, nur
  bei nachgewiesener Lieferung; nicht gelieferte Anteile und der ganze
  Full-Node-Anteil bei leerem Pool bleiben **unausgegeben** (nicht an
  Guardians umgeleitet, nicht vernichtet);
- die Aufgabenzahl je Runde wird auf `delivery_task_bound(Sitze)`
  begrenzt (64 Sitze: 2), damit die Quittungen in jeden Rahmen passen;
- Emission, Halbierung, Obergrenze und 54/46 sind unverändert. Geändert
  ist nur, wie die Emission einer Runde aufgeteilt wird.

Vorher (`weighted-cursor`) bekamen Full Nodes ab 64 Sitzen 0,31 % der
Emission. Die 60/40-Aufteilung ist ein Parameter, keine hergeleitete
Optimallösung; der Wert ist in der Genesis frei wählbar.

## 2. Exakte Ganzzahlsimulation eines Jahres (simuliert)

`tools/v24/economics_sim.py` → `research/v24/economics.json`.
105.120 Runden (300 s), Protokollfunktionen, alle zugewiesenen Aufgaben
geliefert:

| Teilnehmer | geplant (Atome) | ausgegeben | Erhaltung | gesperrt / ausgegeben | Sperre je Konto exakt |
|---|---|---|---|---|---|
| 10 | 210.240.000.000.000 | 210.240.000.000.000 | ja | 0,4599999999… | ja |
| 100 | 210.240.000.000.000 | 210.240.000.000.000 | ja | 0,4599999999… | ja |
| 1.000 | 210.240.000.000.000 | 210.240.000.000.000 | ja | 0,4599999999… | ja |

Geplante Menge: 12,5 % der Obergrenze nach 1 Jahr, 50,0 % nach 4,
75,0 % nach 8, 96,9 % nach 20 Jahren.

## 3. Wachstumsszenarien (simuliert)

Annahmen im Kopf von `economics_sim.py`: Sitze = min(64, Teilnehmer/4),
v24-open-Standardwerte (`split-cursor` 60/40, Aufgaben je Runde =
min(4, `delivery_task_bound`)), 20 % Pool-Abgang pro Jahr.
OMT je Jahr in den ersten vier Jahren (vor der ersten Halbierung):

| Teilnehmer | Sitze | Pool | Warteschlange | abgewiesene Anmeldungen | Aufgaben/Runde | Guardian-Anteil | Full-Node-Anteil | je Guardian-Sitz | je Full Node | Wartezeit (Jahre) | Anteil mit Service-Einkommen |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | 4 | 6 | 0 | 0 | 4 | 60 % | 40 % | 315.360 | 140.160 | 0 | 100 % |
| 100 | 24 | 76 | 0 | 0 | 4 | 60 % | 40 % | 52.560 | 11.065 | 0 | 100 % |
| 1.000 | 64 | 936 | 0 | 0 | 2 | 60 % | 40 % | 19.710 | 898 | 0 | 100 % |
| 10.000 | 64 | 1.024 | 256 | 8.656 | 2 | 60 % | 40 % | 19.710 | 821 | 1,25 | 10,3 % |
| 100.000 | 64 | 1.024 | 256 | 98.656 | 2 | 60 % | 40 % | 19.710 | 821 | 1,25 | 1,0 % |

Befunde:

1. **Full Nodes erhalten jetzt 40 % der Emission** (vorher 0,31 % ab 64
   Sitzen). Ein Full Node verdient bei 1.000 Teilnehmern rund 1/22 eines
   Guardian-Sitzes (vorher 1/5.000). Guardians tragen weiterhin mehr
   Last (Konsens, Signaturen, Rotation) und erhalten mehr je Kopf.
2. **Ab etwa 1.100 Full Nodes ist der Pool voll.** Danach entscheidet die
   Warteschlange (256) und der Abgang; ab 10.000 Teilnehmern haben 90 %
   kein Service-Einkommen, Anmeldungen darüber werden abgewiesen.
3. **Zusätzliche Identitäten** (10 je Betreiber): Emission unverändert,
   Anteil je Identität sinkt, aber der Betreiber mit 10 Identitäten
   erhält das Zehnfache seines Pool-Anteils auf Kosten anderer
   (bei 1.000 Teilnehmern 8.212 statt 821 OMT/Jahr) und füllt die
   Warteschlange schneller. Das ist Umverteilung, keine Geldschöpfung.
   Ohne Identitätsprüfung ist das nicht verhinderbar.
4. Guardians: Sitzvergütung hängt nur von der Sitzzahl ab; kein Weg, mit
   Vermögen oder mehr Schlüsseln mehr Sitze oder Stimmgewicht zu
   erhalten.

Gebühren und Recycling sind nicht modelliert (keine reale Nachfrage
bekannt).
