# Forschungsmodelle v0.22 (nicht aktiviert)

**Status aller Inhalte dieser Datei: Modell.** Nichts davon ist in einem Laufzeitprofil aktiviert. Code: `src/omunta/research/`, Tests: `tests/v22/test_research_models.py` (16), Rohdaten: `research/v22/models.json`, Befehl: `python tools/v22/models.py --output research/v22/models.json`.

## 1. Offene Full-Node-Teilnahme ohne Genesis-Roster (`participation.py`)

Modell eines Registers mit Bond (Sicherheitsleistung in vorhandenen OMT, kein Burn): Registrierung → Qualifikation durch nachgewiesenen Dienst → Kapazität (FIFO) → Beacon-Zuweisung → Claim → Austritt mit Haltefrist. Test: Ein-/Austritt, Ertrag, Claim und Geldmengenerhaltung.

Ergebnis: Ein Bond macht Identitäten teuer, verhindert aber keine Aliase eines kapitalstarken Betreibers (1.500 Bonds à 1.000 OMT = 1,5 Mio. OMT). Eine begrenzte Kapazität verdrängt Ehrliche, wenn Aliase zuerst in der Warteschlange stehen (Kapazität 64 oder 256: 0 ehrliche Aufnahmen). Stehen Ehrliche zuerst, erreicht die Alias-Gruppe 56 % (64) bzw. 89 % (256). **Sybil-Resistenz ist ökonomisch, nicht identitätsbasiert; ohne Roster gibt es keinen Schutz gegen Konzentration.** Deshalb bleibt im konservativen Profil der Genesis-Roster aktiv.

## 2. Unverzerrte, öffentlich prüfbare Zuweisung (`beacon.py`)

Commit-Reveal-Beacon, Zuweisung `H(beacon, slot, i)` über die qualifizierte Menge; jeder kann die Zuweisung nachrechnen. Fehlende Reveals werden sichtbar (Degradation statt stiller Annahme).

Zurückhaltung (letzter Enthüller lässt sein Reveal aus), 28 Knoten, 4 Slots je Epoche, faire Quote 0,143:

| Kolludierende | Anteil des begünstigten Knotens |
|---|---|
| 0 | 0,130 |
| 1 | 0,228 |
| 2 | 0,333 |
| 3 | 0,410 |

Fairness/Starvation (40 Knoten, später Beitretende): reiner Beacon 0,087–0,132 je Knoten, längste Lücke 72 Slots; gemischter Modus (Beacon + Rotation der am längsten Wartenden) 0,093–0,123, längste Lücke 15. Neue Knoten erhalten etwa dieselbe Rate. **Grenze:** Commit-Reveal ist durch Zurückhaltung beeinflussbar; ohne VDF/Schwellen-Signatur bleibt ein Bias pro Kolludierendem.

## 3. Unabhängige Verfügbarkeitsprüfung (`availability.py`)

Klassen je Zeitraum: `up`, `down`, `partition`, `insufficient-coverage`, `observer-outage`, `no-demand`, `maintenance`, `unknown`. Regeln: Schweigen ist nie Erfolg; fehlende Beobachter ergeben `insufficient-coverage`, nicht `down`; Wartung ist budgetiert. Qualifikation zählt nur bestätigte Dienstleistung, Lernfortschritt und wirtschaftliche Berechtigung bleiben getrennt.

## 4. Zensurresistenz (`censorship.py`)

Simulation mit n Guardians, Quorum q, c korrupten Leadern (je 2.000 Versuche):

- Beweise und Transaktionen: Innerhalb des Fehlerbudgets (c ≤ f) werden alle Elemente aufgenommen; p95 3 Views, max. 6–8. Bei c > f (Negativkontrolle) nie.
- **Quittungen ohne Inklusionsregel**: 24,5 % (n=4) bis 29,7 % (n=16) gehen verloren, obwohl ein Quorum den Auftrag keinem anderen Anbieter zuschreiben kann. Mit der modellierten Regel „Leader muss bekannte gültige Quittungen aufnehmen, sonst View-Wechsel“ 0 %. Diese Regel ist **nur Modell**.
- Partition (n=4, c=1, 20 Views getrennt): Aufnahme nach p50 21 Views, danach vollständig.

Keine automatische Konfiszierung wegen fehlender Nachrichten. Grenze: Ein korruptes Quorum (> f) kann jede Aufnahme verweigern; das ist nicht durch Protokollregeln, nur durch soziale Wiederherstellung lösbar.

## 5. Betreiberunabhängigkeit / Aliase (`aliases.py`)

Ein Betreiber mit k separat erteilten Aufnahmerechten neben 28 ehrlichen Anbietern (4 Zuweisungen je Slot, 2.000 Slots):

| Aliase | Anteil Zuweisungen | Nakamoto-Koeffizient (50 %) |
|---|---|---|
| 1 | 3,6 % | 14 |
| 28 | 49,5 % | 2 |
| 100 | 77,9 % | 1 |
| 1.500 | 98,2 % | 1 |

Sitzübernahme bei zufälliger Auswahl aus Qualifizierten (4 Sitze, Quorum 3): 28 vs. 28 → Blockade 69 %, Quorum 31 %; 1.500 vs. 28 → 100 % / 99,8 %. **Folgerung:** Die Zahl der Rechte muss begrenzt bleiben; physische Unabhängigkeit ist kryptografisch nicht nachweisbar. Reine Auditberichte bleiben ohne Vergütung (Strategie „alles gültig“ ist nicht unterscheidbar).

## 6. Wirtschaft nach der Emission (`economics.py`)

Parameter unverändert: 20 OMT je 300-s-Slot, 420.420 Slots je Halving, max. 16.816.799,94534540 OMT, kumulativ 54/46, kein Burn. Emission endet nach Epoche 30 (Jahr ≈ 123,9); Gesamtmenge exakt 1.681.679.994.534.540 Atome.

Jahresertrag (16 Guardians, 28 Full Nodes, 4 Aufgaben):

| Epoche | Gebühren/Jahr | Guardian OMUNTA/Jahr | Full Node OMUNTA/Jahr |
|---|---|---|---|
| 0 | 0 | 129.867 | 928 |
| 10 | 0 | 127 | 0,9 |
| 10 | 36.525 (100.000 Tx/Tag à 0,001) + 10 OMUNTA/Tag Dienste | 2.410 | 131 |
| 31 | 0 | 0 | 0 |
| 31 | wie oben, 30 % Gebühren an liefernde Full Nodes (nur Modell) | 1.598 | 522 |

Ohne Gebühren oder kundenfinanzierte Aufträge gibt es nach der Emission **keine** Vergütung. Recycling ist auf den Konfiszierungspool begrenzt und kein Geschäftsmodell. Break-even-Rechnungen in `models.json` beruhen ausdrücklich auf Annahmen (Kosten, Preis) und sind keine Prognose oder Renditeaussage.
