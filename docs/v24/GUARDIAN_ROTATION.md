# Amtszeiten und Rotation v0.24

Status: **implementiert und getestet** in Registry- und SimNet-Tests
(`tests/v24/test_guardian_rotation.py`, `tests/v24/test_recovery.py`)
sowie ein realer Prozesswechsel (`tools/v22/join_lab.py --handover`).
Mehrgenerationenlauf mit unabhängigen Betreibern: **nicht geprüft**.

## Regel

Je Wahl (alle 20 zertifizierten Runden) und Region werden ersetzt, in
dieser Reihenfolge: freie Sitze, Sitze mit beschlossenem Entzug, dann
die `rotation_k` am längsten amtierenden Guardians. Daraus folgt eine
bindende Amtszeit von `Sitze der Region / rotation_k` Wahlen (Plan-Feld
`terms`). Nachfolger ist das am längsten wartende qualifizierte Mitglied
derselben Region aus dem Snapshot vor dem Stichtag. Gründersitze
unterliegen derselben Regel.

v0.24 ergänzt (nur in `v24-*`-Profilen):

| Fall | Verhalten | Test |
|---|---|---|
| reguläres Ende mit Nachfolger | Austausch im Plan, Freeze → Seal → Handover | `test_three_full_generations_on_one_chain_with_bounded_terms` (3 Generationen, alle Gründer ersetzt, längste ununterbrochene Amtszeit ≤ Grenze) |
| Wiederwahl direkt nach Ende | gesperrt bis zur übernächsten Wahl (`cooldown_until`) | gleicher Test |
| fehlender Nachfolger | sichtbares Übergangsmandat (`overdue` steigt, Plan hält mit Grund) | `test_missing_successor_keeps_transitional_mandate_when_no_margin` |
| Übergangsmandat zu lang | nach `max_overdue_elections` wird der Sitz geräumt (`vacate`), **nur** wenn danach jeder weitere einzelne Ausfall das Quorum nicht bricht (Liveness-Marge ≥ 1) | `test_expired_transitional_mandate_vacated_only_while_margin_remains` |
| Vergütung im Übergangsmandat | fester Anteil `transitional_reward_percent` (genesisfixiert), Rest bleibt unausgegeben, keine Vernichtung | `test_transitional_reward_percent_is_pinned_and_conserving` |
| Wiederaufnahme nach Halt | sobald ein qualifiziertes Mitglied im Snapshot ist, plant die nächste Wahl | `test_resume_after_halt_when_a_qualified_member_appears` |
| gleichzeitige Amtsenden | höchstens `rotation_k` je Region und Wahl | `test_simultaneous_term_ends_replace_k_seats_per_region` |
| verspätete Übergabe | Plan bleibt sichtbar offen, wird nicht still verworfen | `test_late_handover_is_visible_and_replanned` |
| regionale Unterbesetzung | nie Kandidaten aus anderen Regionen | `test_regional_underpopulation_never_borrows_from_other_regions` |
| Amtsverlängerung durch Planmanipulation | anderer Plan-Hash oder übersprungener Plan wird abgewiesen | `test_incumbents_cannot_extend_by_altering_or_skipping_the_plan` |
| Partition während Freeze/READY | Berichte/READY werden gespeichert und bei Peers abgefragt (`get_ocgp`) | `test_pull_recovers_freeze_reports_and_ready_after_partition` mit Negativkontrolle |
| Neustart in jeder Phase | nach Berichten, nach Seal | `test_restart_of_every_node_after_reports_keeps_them`, `test_restart_after_seal_before_handover` |

## Sicherheit gegen Verfügbarkeit (mathematisch hergeleitet)

Die Schwellen werden **nie** gesenkt. Sicherheit (keine zwei
widersprüchlichen Zertifikate) hängt nur von den unveränderten
Dual-Floor-Quoren über alle *n* Sitze ab. Ein geräumter Sitz zählt wie
ein ausgefallener: er kann nicht mehr signieren, aber auch nicht
falsch signieren. Räumen kann deshalb nur die Verfügbarkeit verringern.

Darum räumt die Regel nur, wenn die verbleibenden aktiven Sitze das
Quorum auch nach einem weiteren beliebigen Ausfall noch erfüllen
(`live_margin = 1`; Quorumprädikate sind monoton, daher genügt die
Prüfung aller Einzelausfälle). Gibt es diese Marge nicht, bleibt der
Guardian im sichtbaren Übergangsmandat. Damit gilt:

- Sicherheit: unverändert für jede Kombination aus Räumung und Rotation.
- Verfügbarkeit: eine Räumung kostet nie die letzte Fehlertoleranz.
- Preis: ohne Nachfolger kann ein Mandat länger als die Amtszeit dauern.
  Das ist sichtbar (`overdue`, Plan-Halt, GUI „Übergangsmandat“) und
  reduziert die Vergütung, wenn die Genesis das festlegt.

Gegenbeispiel, warum nicht schneller geräumt wird: Bei 4 Sitzen in einer
Region braucht das Quorum 3. Wird bei 4 aktiven einer geräumt, toleriert
der Rest keinen weiteren Ausfall mehr; ein Absturz stoppt das Netz.

## Mehrere Generationen

`test_three_full_generations_on_one_chain_with_bounded_terms` durchläuft
drei vollständige Generationen auf derselben Kette (alle Gründer
ersetzt, Nachfolger später selbst ersetzt), prüft nach jedem Schritt
die Bilanz mit dem unabhängigen Auditor und die Amtszeitgrenze.
Real: ein Wechsel mit Prozessen, danach N01–N08 bestanden
([TEST_REPORT.md](TEST_REPORT.md)).
