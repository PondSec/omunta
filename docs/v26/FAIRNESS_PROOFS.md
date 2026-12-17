# Fairness-Anforderungen F1–F10 (Auftrag Abschnitt 7)

Bewertet für das gewählte Verfahren F (`v26-decentralized`: FIFO unter
globalem Kohorten-Cap). Stati: PROVEN_UNDER_EXPLICIT_ASSUMPTIONS, TESTED,
MEASURED (Simulation), DISPROVEN (Gegenbeispiel), OPEN.

| # | Anforderung (Auftrag) | Status | Evidenz |
|---|---|---|---|
| F1 | Endliche Wartezeit für dauerhaft Qualifizierte bei stabilen, ausreichend großen Kapazitäten | PROVEN_UNDER_EXPLICIT_ASSUMPTIONS (beschränkter Pool + K-A3); DISPROVEN ohne K-A3 | §1 |
| F2 | Unterschiedliche Bewerbungszeitpunkte führen langfristig nicht zu unverhältnismäßig unterschiedlichen Amtszeiten | MEASURED; Konflikt mit der Kohortenbegrenzung (Gegenbeispiel) | §2 |
| F3 | Gründer ohne privilegierte Stellung | PROVEN_UNDER_EXPLICIT_ASSUMPTIONS, TESTED | §3 |
| F4 | Zusätzliche finanzielle Mittel ändern die Auswahlwahrscheinlichkeit nicht | PROVEN (Konstruktion), TESTED | §4 |
| F5 | Geleistete Arbeit nicht mehrfach als unabhängige Qualifikation anrechenbar | TESTED (v0.24-Regel, neuer v26-Test) | §5 |
| F6 | Gastrechte erzeugen keine unbegrenzte Vermehrung weiterer Gastrechte | TESTED (nur Modell E, Forschung) | §6 |
| F7 | Schlüsselwechsel erzeugt keine neue unabhängige Berechtigung, setzt Historie nicht zurück | TESTED | §7 |
| F8 | Amtszeitende nicht durch Umbenennung oder Schlüsselrotation aufhebbar | TESTED | §7 |
| F9 | Ausschlüsse und Sanktionen nur objektiv prüfbar oder ausgewiesen governancebasiert | unverändert aus v0.23–v0.25; v26 fügt keinen Ausschlussgrund hinzu | §8 |
| F10 | Zu wenige Teilnehmer: transparent ausgewiesen, keine stille Absenkung der Quorumsschwellen | TESTED | §9 |

## 1. F1 – endliche Wartezeit

**Satz.** Annahmen: (a) der qualifizierte Pool jeder Region ist beschränkt
(Ankunftsrate kleiner als die Rotationsrate); (b) K-A3: in jedem Fenster
von `⌈n/cap⌉·W` Runden kommen Aufnahmen aus mindestens `⌈n/cap⌉`
Kohorten hinzu. Dann erhält jedes dauerhaft qualifizierte Credential x
nach endlich vielen Wahlen ein Mandat.

*Beweisskizze.* Vor x stehen in FIFO-Ordnung endlich viele Credentials.
Ein Slot übergeht x nur, wenn `counts[coh(x)] ≥ cap`. Jedes Mandat endet
nach höchstens `n_r` Wahlen (k = 1, bindende Amtszeit); ein Sitz von
`coh(x)` wird dann entweder durch x, durch ein älteres Mitglied von
`coh(x)` (endlich viele) oder durch eine andere Kohorte besetzt; im
letzten Fall sinkt `counts[coh(x)]`. Nach (b) gibt es Kandidaten anderer
Kohorten, also bleiben Slots nicht dauerhaft unbesetzt, und x rückt nach
endlich vielen Schritten an die Spitze seiner Kohorte. ∎

**Messung.** `test_f1_finite_wait_with_enough_cohorts`: alle Aufnahmen
erhalten ein Mandat (maximale Wartezeit ≤ 100 Wahlen im Szenario).

**Gegenbeispiel (minimale Annahme).** `test_f1_counterexample_single_cohort`:
acht Credentials in *einer* Kohorte, cap 1, vier Sitze. Genau eines wird
gewählt, drei Gründer bleiben Übergangsmandate, sieben Credentials warten
unbegrenzt. Mit drei weiteren Kohorten ist der Zustand aufgelöst. Die
kleinste notwendige Zusatzannahme ist also K-A3 (genug verschiedene
Kohorten), nicht ein größerer Pool.

## 2. F2 – Bewerbungszeitpunkt und Amtszeit

FIFO (A) gibt jedem Credential `n_r/M_r` der Amtszeit
(`test_fifo_closed_form_equal_tenure`). Unter dem Cap hängt die Amtszeit
von der Größe der eigenen Kohorte ab.

**Gegenbeispiel.** Kohorte 1 mit einem Mitglied, Kohorte 2 mit zehn,
cap 1: das Einzelmitglied erhält bei jeder Gelegenheit den Kohortenplatz,
die zehn teilen sich einen. Gleiche Amtszeit pro Credential über
Kohorten (F2 in strenger Form) und die Begrenzung einer Eintrittskohorte
(Auftrag Abschnitt 5, Modell D) widersprechen sich: Gleiche Amtszeit pro
Credential belohnt gerade die gleichzeitige Masseneinschreibung.
**Kleinste Änderung der Annahme:** F2 pro *Kohorte* statt pro Credential
(jede Kohorte erhält langfristig gleich viele Sitzzeiten bis cap);
innerhalb einer Kohorte gilt FIFO-Gleichheit.

Gemessene Gini-Werte der Amtszeit pro Präsenzwahl und der Anteil nie
Gewählter über 30 Jahre: [THIRTY_YEAR_MODEL.md](THIRTY_YEAR_MODEL.md).

## 3. F3 – keine Gründerprivilegien

Gründer bilden Kohorte 0. Nach Invariante I steigt `seats_0` nie, solange
`seats_0 > cap`, und fällt auf ≤ cap, sobald Nachfolger anderer Kohorten
existieren (`test_genesis_cohort_shrinks_to_cap_after_first_term`,
`test_over_cap_cohort_only_shrinks`). Kein Genesis-Feld gewährt Vorrang
(`test_no_founder_flag_and_genesis_cohort_is_ordinary`). Nach drei
Generationen hält kein Gründer einen Sitz
(`test_three_generations_all_founders_out_and_reserve_book_consistent`).
Annahme: K-A3. Ohne sie bleiben Gründer als Übergangsmandate – sichtbar
als `genesis_cohort_seats` und Halt-Grund, nicht als Regel-Privileg.

## 4. F4 – kein Einfluss von Vermögen

Sortierung nach `(queue_since, Poolindex)`, Kohorte aus der Aufnahmerunde.
Reserve, Guthaben und Schlüsselwerte gehen nicht ein
(`test_reserve_size_never_changes_the_v26_plan`: der Plan auf einer Kopie
mit veränderter Reserve ist identisch).

## 5. F5 – Arbeit nur einmal anrechenbar

Qualifikation hängt an einem zertifizierten Dienstkonto (`service_op`).
Ein Dienstkonto stützt höchstens ein Credential (`ocgp/state.py`, Fehler
`service record already linked`). Neuer Test:
`tests/v26/test_fairness.py::test_one_service_record_backs_one_credential_in_v26`
– derselbe Betreiber bewirbt sich mit frischen Guardian-Schlüsseln ein
zweites Mal und wird abgelehnt. Fremde Konten ohne deren Schlüssel:
`test_service_record_is_bound_and_cannot_be_borrowed` (v0.24).
Grenze: Wer *zwei* Dienstkonten betreibt und für beide echte Arbeit
leistet, erhält zwei Qualifikationen. Das ist zweimal geleistete Arbeit,
nicht zweimal angerechnete – aber kein Schutz gegen Sybils.

## 6. F6 – keine Vermehrung von Gastrechten (Modell E)

`research/trustcap26.py::VouchBook`, `test_vouchbook_f5_f6`: nur
Kernmitglieder bürgen (keine Weitergabe durch Gäste), K verschiedene
Bürgen, Kapazität gebunden bis Mandatsende, `G_max = ⌊A/K⌋`. Modell E ist
nicht im Konsens ([ROTATION_DECISION.md](ROTATION_DECISION.md)), daher
hat F6 für `v26-decentralized` keinen Gegenstand.

## 7. F7/F8 – Schlüsselwechsel und Amtszeitende

* Mitglieder ohne Sitz dürfen Schlüssel rotieren; Credential,
  Aufnahmerunde, Kohorte und Warteposition bleiben
  (`test_cohort_is_bound_to_credential_not_key`; v0.23:
  `test_v4_key_rotation_keeps_position_and_creates_no_second_entry`).
* Sitzende Guardians können ihren Schlüssel nur über eine Übergabe ändern;
  ein direkter Wechsel wird abgelehnt, der Mandatsbeginn bleibt, die
  Amtszeit endet planmäßig
  (`test_key_rotation_of_a_sitting_guardian_is_refused_and_term_ends`).
* Pause/Resume setzt die Warteposition ans Ende, nicht die Kohorte zurück.
* Eine neue Bewerbung mit neuen Schlüsseln ist ein *neues* Credential mit
  neuer Kohorte und braucht ein eigenes Dienstkonto (F5). Ob dahinter
  dieselbe Person steht, ist unbekannt (Problem C).

## 8. F9 – Ausschlüsse und Sanktionen

v0.26 fügt keinen Ausschlussgrund hinzu. Verurteilungen beruhen weiterhin
auf objektiven Doppelsignatur-Beweisen (v0.25); Aufnahmeentscheidungen
sind Quorum-Endorsements mit sichtbarem Grund (v0.23, governancebasiert
und ausgewiesen). Der Kohorten-Cap schließt niemanden aus, er verschiebt
nur den Zeitpunkt.

## 9. F10 – zu wenige Teilnehmer

`test_insufficient_participants_are_reported_without_lowering_thresholds`:
ohne Kandidaten meldet die Wahl `no qualified successor` mit
Übergangsmandaten; Sitzzahl, F, R, q_r und mb bleiben gleich.
`test_unfilled_slot_keeps_incumbent_and_reports_cohort_cap`: mit
Kandidaten, die nur am Cap scheitern, lautet der Grund
`cohort cap: no admissible successor`. Die Ansicht zeigt beides.

## 10. Vereinbarkeit

* F1 ↔ Kohortenbegrenzung: vereinbar unter K-A3 (Gegenbeispiel §1).
* F2 (streng) ↔ Kohortenbegrenzung: **unvereinbar**; kleinste Änderung:
  F2 pro Kohorte (§2).
* F3 ↔ F10: vereinbar; bei zu wenigen Kohorten bleiben Gründer sichtbar
  als Übergangsmandate im Amt, statt Schwellen zu senken.
* Alle übrigen Paare: kein Widerspruch gefunden.
