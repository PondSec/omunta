# Die 108 nicht bestätigten Zuweisungen aus v0.21

Quelle: `research/v21/coverage.json` (zertifizierte Zähler aus 1.546 Schritten, 1.543 Runden). Auswertung: `python tools/v22/unconfirmed_v21.py research/v21/coverage.json` → `research/v22/unconfirmed-v21.json`.

**Datenlage:** Es gibt nur Zähler je Betreiber und Tagesfenster (288 Runden), **keine Einzeldatensätze je Zuweisung**. Ursachen lassen sich daher nur eingrenzen, nicht beweisen.

| Fenster | Zuweisungen | unbestätigt | Betreiber mit Lücke | Verteilung |
|---|---|---|---|---|
| 0 (Start) | 1.148 | 27 | 16 von 28 | 12× 1, 1× 3, 3× 4 |
| 1–4 | je 1.152 | 0 | 0 | – |
| 5 (Ende, 103 Runden) | 412 | 81 | 27 von 28 | 27× 3 |
| Summe | 6.168 | **108** (1,75 %) | | |

## Einordnung

Regel im Code (`registry._round`): Eine Quittung zählt nur, wenn sie im zertifizierten Rundendatensatz **desselben Slots** steht (`full_service`). Fehlt sie dort, ist die Zuweisung endgültig unbezahlt; es gibt keine Nachreichung. „Unbestätigt" heißt also: Die Runde wurde ohne Quittung dieses Betreibers zertifiziert.

- **Fenster 5 (81 Fälle, 75 %):** gleichmäßig 3 je Betreiber bei 27 von 28 Betreibern. Bei 4 Aufgaben je Runde entspricht das etwa 20 aufeinanderfolgenden Runden ohne Quittungen. Das passt zu einer Unterbrechung aller Full Nodes am Ende des Laufs (laut `docs/v21/OVERNIGHT_PROGRESS.md` Neustart von full0 vor Schritt 1525), nicht zu einzelnen fehlerhaften Lieferungen. Ohne Einzeldaten nicht unterscheidbar: fehlende Lieferung (Full Node offline) oder fehlende Quittung/Beobachtung (Guardian hatte die Lieferung nicht rechtzeitig).
- **Fenster 0 (27 Fälle, 25 %):** 12 Betreiber mit genau einer Lücke (erste Runde vor dem Verbindungsaufbau) und 4 Betreiber mit 3–4 Lücken (spät gestartete Container). Wahrscheinlich Startphase, also Beobachtungslücke bzw. fehlende Lieferung.
- **Fristablauf, fehlendes Quorum:** Ein fehlendes Quorum hätte gar keine Runde zertifiziert (dann gäbe es auch keine Zuweisung). Fristablauf im engeren Sinn ist identisch mit „nicht in derselben Runde enthalten". Beides wird als **ungeklärt** geführt.

Ergebnis: 108 von 108 bleiben formal **ungeklärt (fehlende Einzeldaten)**; 81 lassen sich zeitlich einer Ende-Unterbrechung und 27 der Startphase zuordnen. Kein Hinweis auf Betrug oder Fehlbuchung; die unabhängige Bilanz war erhalten.

## Instrumentierung für neue Läufe

- `/v1/metrics` zählt je Nachrichtentyp empfangene, doppelte, gesendete und verworfene Nachrichten (`full_delivery` eingeschlossen) und protokolliert Schreibzeiten. Damit lassen sich „nicht gesendet", „nicht empfangen" und „empfangen, aber nicht aufgenommen" trennen.
- Das Zensurmodell (`RESEARCH_MODELS.md` §4) zeigt, dass ein einzelner korrupter Leader bei n=4 bis zu 24,5 % der Quittungen auslassen kann, weil es keine Inklusionsregel gibt. Eine solche Regel ist nur Modell.
