# Mitgliedschaft, Übergabe und dynamische Buchhaltung (v0.22)

## Was tatsächlich automatisch übertragen werden kann

| Recht | Profil v20/v21 (konservativ) | Status |
|---|---|---|
| Sitz freiwillig abgeben (`retire`) | zertifizierter Registry-Wechsel | Laufzeit |
| Inaktiven Sitz freimachen (`evict`) | nicht strafend: nur wenn der zertifizierte Verlauf zeigt, dass der Guardian seit mindestens `inactivity_rounds` (Standard 8.640) zertifizierten Runden keine Dienstleistung mehr erbracht hat (`registry._change`, `last_service_round`). Keine Konfiszierung, Reserve läuft über `exit_until` normal aus. Doppel-Signatur-Beweise sind ein getrennter Weg (`evidence` → `banned`, Konfiszierung) | Laufzeit |
| Schlüsselrotation (`rotate`), Nominierung/Aktivierung neuer Guardians | in v20+-Profilen **gesperrt** (`registry._change`), nur in älteren Forschungsprofilen | gesperrt |
| Ausbau 4 → 7 → 10 → 16 im laufenden Netz | kein Live-Wechsel; isoliertes Übergabemodell aus v0.21 (`research/v21/transition.py`, `audit/handoff.py`) | Modell |
| Dienstrecht einer Full Node (Aufgaben, Vergütung) | Genesis-Roster `full_rewards` | Laufzeit, statisch |
| Offene Teilnahme ohne Roster | `src/omunta/research/participation.py` | Modell |

Damit bleibt die automatische Übertragung von **Stimmgewalt** gesperrt. Grund (unverändert aus v0.21, `docs/v21/DYNAMIC_CONSENSUS.md`): Ein sicherer Übergang setzt einen nicht rücksetzbaren Freeze, vollständige dauerhafte Journale aller alten Mitglieder, nicht kompromittierte historische Schlüssel und die Übernahme aller Lock-/Commit-once-Meldungen voraus. Bei 4 Sitzen und 2 Fehlerhaften (jenseits des Budgets) scheitern 2 von 16 Kombinationen; ein fehlender Bericht stoppt den Fortschritt. Das ist als Gegenbeispiel jenseits des Fehlerbudgets dokumentiert, nicht als Sicherheitslücke innerhalb davon.

## Wegfall der ursprünglichen Guardians

- Ausfall ≤ f: Fortschritt geht weiter, Bootstrap über gelernte Peers (N03, N07).
- Ausfall > f: sichtbarer Stillstand, keine Quorumsenkung, keine automatische Ersetzung. Wiederaufnahme erst, wenn genug Original-Guardians zurückkehren.
- Freiwillige Abgabe aller Sitze ist nicht möglich: `retire` verlangt, dass die verbleibende Konfiguration ihre Kapazität behält.
- Ein vollständiger Generationswechsel braucht den gesperrten Nominierungs-/Aktivierungspfad und damit ein neues, getrenntes Profil nach Klärung der offenen Punkte unten.

## Dynamische Buchhaltung – Laufzeitwerkzeug (unabhängiger Prüfer)

`src/omunta/audit/dynamic.py` (`DynamicAccounts`), Tests `tests/v22/test_dynamic_accounts.py`:

- Rekonstruiert alle Konten aus den zertifizierten Registry-Datensätzen über `retire`, `evict` und `rotate` (Schlüssel-Lineage, Guthaben bleibt beim Betreiber), inklusive der Haltefrist (`exit_until`) auf Reserven.
- Start aus einem Snapshot (`from_snapshot`) und Vergleich mit einem Vollreplay: identisch.
- Lücken und unbekannte Änderungen werden abgewiesen.
- `coin_supply(ledger)` zählt laufende (noch nicht finale) Zahlungen mit, damit offene Multi-Input-Zahlungen die Bilanz nicht verfälschen.

## Offen (nicht bewiesen)

Nicht rücksetzbarer Freeze, Vollständigkeit des übergebenen Zustands (Claims, Nonces, Reserven, Recyclingquoten), konkurrierende Übergänge, Kompromittierung historischer Schlüssel, erzwungene Verfügbarkeit, regionale Schwellen bei wechselnden Fehlermengen, gemeinsam kontrollierte Sitze. M01 (keine zweite Wartefrist) und M02 (Wechsel während Multi-Input-Zahlung) sind daher nur im Modell bzw. für retire/evict geprüft, nicht für eine Live-Erweiterung.

## Korrektur (v0.23)

Die frühere Zeile zu `evict` beschrieb eine Entziehung „nur nach verifiziertem
Doppel-Signatur-Beweis“. Das war falsch. Der Code (`src/omunta/core/registry.py`,
Zweig `else: # evict`) verlangt nur einen aktiven Status und
`rounds - last_service_round >= inactivity_rounds`. Es wird nichts konfisziert.
Doppel-Signaturen laufen ausschließlich über `evidence` (`_ban`). Eine
Inaktivitätsentfernung ist damit eine zertifizierte, nicht strafende
Zustandsänderung; sie beweist kein Fehlverhalten.
