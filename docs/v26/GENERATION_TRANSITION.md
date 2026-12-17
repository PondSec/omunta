# Generationswechsel

Frage des Auftrags (Abschnitt 10): Wie geht die Verantwortung von einer
Guardian-Generation auf die nächste über, ohne Lücke, ohne doppelte
Autorität und ohne dass ausgeschiedene Guardians später Schaden anrichten?

## 1. Bestehender Mechanismus (unverändert in v0.26)

v0.23–v0.25 wechseln Konfigurationen in vier Schritten
(`ocgp/state.py`, `docs/v23`):

1. **Snapshot** `S_e` vier Runden vor der Wahl e (`snapshot_lead = 4`):
   der Kandidatenpool wird zertifiziert eingefroren.
2. **Plan** in der Wahlrunde: deterministisch aus dem Snapshot; jede Full
   Node berechnet denselben Plan (`plan.hash`).
3. **Freeze → Seal**: die alte Konfiguration zertifiziert den Plan
   (Freeze) und versiegelt ihren letzten Schritt (Seal).
4. **Handover mit READY**: die neue Konfiguration bestätigt Bereitschaft;
   der Konfigurationswechsel ist ein einziger zertifizierter Schritt.

v0.26 ändert nur, *wer* im Plan steht (Kohorten-Cap), nicht *wie*
gewechselt wird. Ein Plan mit abweichender Auswahl wird abgelehnt
(`test_plan_with_modified_selection_is_rejected`). Drei vollständige
Generationen auf der echten Registry mit unabhängigem Reserve-Auditor:
`test_three_generations_all_founders_out_and_reserve_book_consistent`.

## 2. Verglichene Varianten

| Variante | Beschreibung | Lücke | doppelte Autorität | Aufwand | Bewertung |
|---|---|---|---|---|---|
| G1 schrittweise (k = 1, bestehend) | ein Sitz pro Region und Wahl | nein | nein (atomarer Wechsel) | gering | beibehalten |
| G2 atomar ganze Generation | alle Sitze in einer Wahl | nein | nein | hoch: neue Generation ohne Betriebserfahrung, Quorum hängt an Neulingen | verworfen |
| G3 überlappende Komitees | alte und neue Konfiguration signieren eine Zeit lang beide | nein | **ja**, zwei Quoren gleichzeitig gültig → Konfliktmöglichkeit, wenn die Schnittmenge klein ist | mittel | verworfen |
| G4 mehrstufiges READY | neue Konfiguration bestätigt in zwei Runden, bevor die alte abgibt | nein | nein | gering | bei k > 1 erwägenswert; bei k = 1 kein Gewinn, weil `n−1` Sitze gleich bleiben |

G1 hat eine Eigenschaft, die für v0.26 wichtig ist: Zwei aufeinanderfolgende
Konfigurationen teilen `n − m` Sitze (k = 1 pro Region). Die
Sicherheitsannahme muss also nicht für eine völlig neue Menge neu gelten.

## 3. Ausgeschiedene Guardians ("I still work here")

Kuznetsov und Tonkikh (DISC 2020, arXiv 2005.13499) beschreiben den
Angriff, bei dem Mitglieder einer alten Konfiguration nach dem Wechsel mit
ihren alten Schlüsseln eine alternative Historie signieren. Ihre Lösung
sind vorwärtssichere Signaturen: Schlüssel werden nach dem Wechsel
unbrauchbar gemacht.

Stand in OMUNTA:

* Zertifikate einer Konfiguration gelten nur für Schritte, in denen diese
  Konfiguration laut zertifizierter Registry aktiv ist. Ein Full Node, der
  die Kette ab Genesis prüft, akzeptiert keine Signaturen einer alten
  Konfiguration für spätere Schritte.
* Ein *neu startender* Knoten ohne Checkpoint, dem nur alte Schlüssel
  begegnen, kann eine alternative Kette nicht von der echten
  unterscheiden, wenn eine alte Mehrheit kollaboriert. Das ist der
  klassische Long-Range-Fall; v0.22 bietet dafür nur experimentelle,
  extern geprüfte Checkpoints (`checkpoint_max_age`).
* ML-DSA ist nicht vorwärtssicher. XMSS (RFC 8391) und SLH-DSA (FIPS 205)
  sind hashbasierte PQ-Verfahren; XMSS ist zustandsbehaftet und kann
  über Schlüssel-Epochen eine Form von Vorwärtssicherheit liefern
  (XMSS-MT/XMSS^FS in der Literatur). Eine Integration ist in v0.26 nicht
  erfolgt. Status OPEN, siehe [NEXT_STEPS.md](NEXT_STEPS.md).

## 4. Wirkung des Kohorten-Caps auf Generationen

* Die Genesis-Generation (Kohorte 0) schrumpft nach Invariante I auf
  höchstens cap Sitze, sobald andere Kohorten Nachfolger stellen. In den
  Registry-Tests sind nach drei Generationen alle Gründer ausgeschieden.
* Eine "Generation" ist unter dem Cap keine Kohorte: Jede Konfiguration
  enthält mindestens `⌈n/cap⌉` Kohorten. Ein Generationswechsel im Sinne
  "eine Gruppe übernimmt alles" ist durch K1 ausgeschlossen, solange die
  Gruppe zeitlich konzentriert ist.
* Halt-Fall: Gibt es keine zulässigen Nachfolger, bleiben Amtsinhaber
  (Übergangsmandate). Abgelaufene Mandate werden nur geräumt, wenn die
  Lebendigkeitsreserve (`live_margin ≥ 1`) es erlaubt (v0.24). Der Cap kann
  also eine Erneuerung verzögern, aber kein Quorum zerstören.

## 5. Anforderungen aus Abschnitt 10 und ihre Evidenz

| Anforderung | Mechanismus | Evidenz |
|---|---|---|
| eindeutige Version je Konfiguration | `version` + Digest im Plan und im Freeze | `test_a3_endorsement_bound_to_configuration_version` (v23) |
| vorheriger Zustand eindeutig referenziert | Plan bindet Snapshot-Root, `parent`, `version` | `test_v3_cannot_freeze_unfinalized_or_forged_election_plan` (v23), `test_plan_with_modified_selection_is_rejected` (v26) |
| Berechtigungen an ihre Generation gebunden | Zertifikate gelten nur für die laut Registry aktive Konfiguration | `test_a3_endorsement_bound_to_configuration_version` |
| keine Stimmen vor Aktivierung | neue Sitze erst mit dem zertifizierten Handover-Schritt | `test_open_payment_survives_certified_handover` (v23) |
| Ausgeschiedene behalten keine aktiven Stimmen | Sitz-Belegung wechselt atomar | `test_revocation_of_active_guardian_takes_effect_at_handover` (v23) |
| alte wirtschaftliche Verpflichtungen bleiben | Reserveverpflichtungen hängen am Credential | `test_handover_keeps_old_obligations_and_binds_the_new_mandate`, `test_evidence_after_handover_still_confiscates_the_old_mandate` (v25), `test_three_generations_…_reserve_book_consistent` (v26) |
| Schlüsselwechsel setzt keine Haftung zurück | aktive Guardians wechseln Schlüssel nur per Übergabe | `test_key_rotation_of_a_sitting_guardian_is_refused_and_term_ends` (v26) |
| keine zusätzlichen Stimmen durch Übergänge | k Ausgänge = k Eingänge pro Region | `test_property_each_election_k_out_k_in` (v23), Invariante I (v26) |
| unvollständige Übergänge wiederherstellbar | sichtbarer Halt, Neuplanung in der nächsten Wahl | `test_late_handover_is_visible_and_replanned` (v24), `test_v26_network_certifies_restarts_and_replays_identically` (v26) |
| keine automatische Absenkung der Sicherheitsgrenzen | Halt statt Schwellenänderung | `test_r2_no_successor_visible_halt_without_threshold_change` (v23), `test_insufficient_participants_are_reported_without_lowering_thresholds` (v26) |
| keine widersprüchliche gleichzeitige Aktivierung | ein Plan-Hash pro Wahl, Freeze nur für den deterministischen Plan | `test_v3_cannot_freeze_…`, `test_freeze_blocks_coin_votes_persistently` (v23) |

Sicherheit der Zwischenzustände: Zwischen Freeze und Handover signiert nur
die alte Konfiguration, und zwar nur noch den Übergang (Coin-Stimmen sind
gesperrt, `test_freeze_blocks_coin_votes_persistently`). Nach dem Handover
signiert nur die neue. Es gibt keinen Zustand, in dem zwei Konfigurationen
für denselben Schritt gültig sind (anders als bei G3).

## 6. Ergebnis

Der Generationswechsel bleibt G1 (schrittweise, atomar, READY). v0.26 fügt
keine neue Übergabemechanik hinzu. Offene Punkte: vorwärtssichere
Signaturen, Long-Range-Schutz ohne vertrauten Checkpoint.
