# Offene Teilnahme v0.24 (Profil `v24-open`)

Status: **implementiert und getestet** (Registry, SimNet mit echten
Knoten und Signern, native Prozesse, Browser). Kein Feldbetrieb mit
unabhängigen Personen.

## Weg eines neuen Teilnehmers

| Schritt | Mechanismus | Beleg |
|---|---|---|
| Installation | Wheel/sdist, `omuntad -c node.toml` | Build in [TEST_REPORT.md](TEST_REPORT.md) |
| Schlüssel | `omunta service keygen` (service.key, payout.key, 0600, lokal) | `cli.py` |
| Synchronisation | normaler Registry-/Coin-Sync, kein Kapital | `test_new_participant_joins_earns_qualifies_and_becomes_guardian` |
| Anmeldung | signierte `service_register`-Änderung, gebunden an Chain, einen zertifizierten Kopf der letzten `service_registration_window` (64) Schritte und Ablaufrunde; Besitznachweis beider Schlüssel | `test_registration_binding_and_replay_rules` |
| Warteschlange | höchstens `service_queue_max` (256) Einträge; Einträge verfallen; Aufnahme eines Eintrags je `service_admit_interval` (1) Runden, solange der Pool unter `service_pool_max` (1024) liegt | `test_registration_queue_and_paced_admission`, `test_queue_is_bounded_and_expires` |
| Aufgaben | Fragment-Lieferaufgaben reihum über den zertifizierten Pool (`full_task_limit` je Runde) | Registry `full_assignment` |
| Nachweis | Zustellbeleg je zugewiesener Aufgabe, im Registry-Schritt geprüft | `verify_delivery` |
| Zahlung | Service-Budget je Runde, 54 % abrufbar, 46 % gesperrt (`reserve_part`) | Auditor `CooperativeAccounts` |
| Inaktivität | nach `service_inactivity` (8) verpassten Aufgaben hintereinander Austritt ohne Strafe; Guthaben bleibt | `test_inactive_member_leaves_without_penalty_and_keeps_balance` |
| Austritt | nur mit dem Service-Schlüssel signiert | `test_exit_requires_the_service_key` |
| Qualifikation | `service_record_ok`: zugestellt ≥ `qualification_min_tasks`, Quote ≥ `qualification_percent` | `test_service_record_is_bound_and_cannot_be_borrowed` |
| Bewerbung | Guardian-Antrag mit **neuen** Guardian-/Payout-/P2P-Schlüsseln, verknüpft mit dem Service-Datensatz über eine zusätzliche Signatur des Service-Schlüssels; ein Datensatz trägt höchstens eine Bewerbung | `state._apply` |
| Zulassung | Profil `v24-open`: Empfehlungsquorum der amtierenden Guardians (v0.23-Regel). Profil `v24-objective` (experimentell): objektive FIFO-Aufnahme ohne Veto, siehe unten | `test_objective_profile_admits_by_record_without_endorsement` |
| Wahl und Übergabe | Plan, Freeze, Seal, Handover wie v0.23, mit Abruf fehlender Berichte | [GUARDIAN_ROTATION.md](GUARDIAN_ROTATION.md) |

Der gesamte Weg wurde in einem Test von der Anmeldung bis zum aktiven
Guardian-Sitz mit unabhängiger Bilanzprüfung durchlaufen und nativ mit
echten Prozessen wiederholt (`tools/v22/join_lab.py --profile v24-open
--handover`, Wechsel in 145 s bei 8-s-Runden). Dort waren die
Qualifikationswerte für das Labor gesenkt (`min_rounds 0`, `min_tasks 3`)
und im Ergebnis vermerkt. Die Pytest-E2E-Strecke nutzt keine
deaktivierte Qualifikation.

## Trennung von Vergütung und Stimmrecht

- Ein Service-Konto hat den Status `service-pending`, `full-reward` oder
  `service-exited`, nie `active` (Guardian). Kein Codepfad gibt einem
  Service-Konto einen Sitz, eine Stimme oder ein Gewicht.
- Ein Guardian-Sitz verlangt einen eigenen Antrag mit eigenen Schlüsseln.
  Der Service-Datensatz ist nur Zulassungsvoraussetzung.
- Das Stimmgewicht ist je Sitz gleich (Dual-Floor-Quorum über Sitze), nie
  nach Guthaben, Reserve oder Anzahl der Identitäten.

## Zusätzliche Identitäten

- Emission je Runde ist fest (`params.reward`). Das Service-Budget je
  Runde ist ein fester Anteil (Standard 40 %, `split-cursor`) und hängt
  nicht von der Zahl der Identitäten ab (`rewards.budgets`,
  `full_task_limit`). Mehr Identitäten
  teilen dieselben Aufgaben; `test_many_identities_create_no_extra_emission_and_no_vote`
  prüft das mit 24 Identitäten in Folge.
- Doppelte Abrechnung: ein Beleg je (Slot, Konto); dieselbe Aufgabe kann
  nicht zweimal bezahlt werden; Kopien eines fremden Belegs scheitern an
  der Signatur des zugewiesenen Kontos.
- Ein Service-Datensatz kann nicht für eine zweite Bewerbung genutzt
  oder geliehen werden (Besitznachweis des Service-Schlüssels, eine
  Verknüpfung je Datensatz).
- **Nicht gelöst:** viele Identitäten einer Person bekommen insgesamt
  mehr Aufgaben im Pool und verlängern die Warteschlange für andere.
  Siehe [ECONOMIC_ANALYSIS.md](ECONOMIC_ANALYSIS.md) und
  [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## Dezentrale Zulassung – Vergleich (simuliert)

`tools/v24/admission_compare.py`, `research/v24/admission-compare.json`.
Modell: Angreiferanteil *x* an neuen qualifizierten Bewerbungen, eine
Rotation je Region und Wahl, 300 Läufe, 120 Wahlen. A und D nehmen an,
dass Empfehlende einen Angreifer mit Wahrscheinlichkeit 0,5 erkennen
(Modellwert, nicht gemessen). Mediane Wahlen bis zur Blockademinderheit /
bis zum Konfliktquorum (– = nicht im Horizont erreicht):

| Konzept | Vertrauensannahme | Veto-Sitze | 16 Sitze, x=0,1 | 16, x=0,2 | 64 Sitze, x=0,1 | 64, x=0,2 |
|---|---|---|---|---|---|---|
| A Empfehlungsquorum (v23/v24-open) | Amtierende erkennen Angreifer teilweise; sie können ehrliche Bewerber dauerhaft blockieren | 4 / 12 | 119 / – | 15 / – | – / – | 61 / – |
| B objektive FIFO-Aufnahme | nur Arbeitsnachweis; Angreifer kann Bewerbungen zeitlich bündeln | 0 | 5 / 17 | 3 / 4 | 15 / – | 8 / 14 |
| C zufällige Auswahl aus qualifizierten Bewerbern | Zufall aus zertifiziertem Kopf; keine Bündelung | 0 | 24 / – | 5 / 17 | – / – | 15 / – |
| D objektiv + einmaliges Supermehrheits-Veto | wie A, aber kein Dauerveto | 0 | 119 / – | 15 / – | – / – | 61 / – |

Schluss (mathematisch/simuliert, nicht feldgeprüft):

1. Kein Konzept unterscheidet viele arbeitsnachweisende Identitäten
   einer Person von vielen Personen. Arbeit ist kopierbar, solange sie
   billig ist. Vollständige Sybil-Resistenz wird nicht behauptet.
2. B ist für den Angreifer am günstigsten (Zeitbündelung verdoppelt
   seinen Anteil an der Warteschlangenspitze).
3. C ist ohne Vertrauensannahme die beste objektive Variante, braucht
   aber eine nicht vorhersagbare Zufallsquelle; der Kopf-Hash ist durch
   den Leader beeinflussbar (Grinding), deshalb nicht aktiviert.
4. A schützt nur, wenn Amtierende ehrlich und aufmerksam sind, und gibt
   ihnen ein Dauerveto gegen Neue. D beseitigt das Dauerveto bei
   gleicher Modellsicherheit, wurde aber nicht implementiert.
5. `v24-open` behält A als Standard. `v24-objective` setzt B
   experimentell um (kein Veto, keine Ablehnung, kein Entzug durch
   Empfehlung), um den Ablauf ohne Zulassungsinstanz testen zu können.
   Es ist ausdrücklich **experimentell** und nicht für ein Testnet mit
   Fremden empfohlen.
