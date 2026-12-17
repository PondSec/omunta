# Heal mit AQ7

## Planer

`heal/geometry.py` enthält jetzt zwei exakte Planer für jede monotone Regel:

* `plan_monotone` (dieser Thread): je Region gibt es nur zwei relevante Zustände
  (lesbar oder nicht). Der Planer sucht in 2^7 Auswertungen die kleinste Menge lesbarer
  Regionen, deren Vektor akzeptiert wird.
* `plan_counts` (Gesamtauftrag, SCALE-001c): Zwei-Optionen-Reduktion mit lexikografisch
  kleinstem Zeugen, gleich der Referenz `plan_counts_reference`.

`plan` nutzt für `aq7` den Planer `plan_monotone`. Beide liefern dieselbe minimale Zahl
lesbarer Regionen. Geprüft: 7 × 4, 8, 12, 44 in `tests/v32/test_heal_planner_scale.py`,
Monotonie von AQ7 bei 7 × 4 erschöpfend, gegen die Referenz bei 7 × 4
(`test_monotone_planner_equals_exhaustive_planner_on_7x4`). 308 Sitze dauern Millisekunden.

## Rückkehrer

`heal/rejoin.py`: Bei AQ7 haben Rückkehrer Vorrang, deren Rückkehr die schwerste
Fünfergruppen-Last am stärksten senkt (`test_aq7_returner_priority_lowers_worst_load`).

## Zertifizierte kodierte Checkpoints (`src/omunta/v32/heal32.py`)

* Der Snapshot der Laborengine wird in 7 Fragmente kodiert (5 systematisch,
  `heal.coding`). Das Manifest ist von einem Quorum der Konfiguration signiert, die laut
  Linie zur Höhe gilt.
* Ein Checkpoint, der vor einem Übergang signiert wurde, bleibt danach prüfbar
  (`test_checkpoint_signed_before_reconfiguration_stays_verifiable`).
* Wiederherstellung aus 5 Fragmenten während eines Übergangs
  (`test_restore_during_reconfiguration_from_fragments`) prüft Linie, Kopfzertifikat und
  Geldmenge.

## Offen

* Die Heal-Manifeste im Node sind auf 7 × 4 fest (HEAL-001e, Gesamtauftrag).
* Snapshots mit einem Zertifikat je Coin wachsen zu schnell (HEAL-001d).
