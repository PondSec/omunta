# Sybil-Resistenz mit PoCC im Protokollpfad (POCC-002, SYBIL-001)

**Stand:** 19. Dezember 2026 · Profil `v32-pocc` (Forschungsprofil, nur über die Genesis wählbar)
· Regeln: [PROTOCOL.md § POCC-002](../PROTOCOL.md#pocc-002--v32-pocc) · Code:
[ocgp/pocc.py](../../../src/omunta/ocgp/pocc.py)

## Kurzantwort

**Wie weit reicht die Sybil-Resistenz?** Die Registry verlangt ticketgebundene Speicherbeweise
und signierte Bandbreitenmeldungen. Ziel je Einheit sind ein k32-Plot und 5 Mbit/s im gemeinsamen
Fenster mit 180 Epochen Qualifikation. Eine Signatur bestätigt die Herkunft einer Meldung.
Sie belegt weder gleichmäßige Datenströme noch durchgehend belegten Speicher.

* **Verlosung:** Bei gleichem gutgeschriebenem Gewicht ist Aufteilen nur für die erste Ziehung
  neutral. Bei mehreren Plätzen kann es helfen (§3.1). Die simulierten Verhältnisse von Sitz-
  zu Kapazitätsanteil von 0,98 bis 1,02 gelten für die untersuchten Populationen.
* **Konzentration:** Mehrere Schlüssel können demselben Betreiber gehören. Bei 28 Sitzen blockiert ein Betreiber
  mit 15 % der Kapazität die Lebendigkeit in rund 3 % der Sitzverteilungen, mit 25 % in rund 30 %.
  Die Sicherheit hängt deshalb daran, dass ehrliche Teilnehmer die große Mehrheit der Kapazität stellen.
  Die Netzgröße ändert den Anteil nicht, nur den Preis.
* **Offene Punkte mit Gewicht:** Die Bandbreitenmessung ist eine Bescheinigung von drei per Beacon
  zugewiesenen Prüfer-Sitzen (Mehrheitswert, POCC-002a) und kein Beweis. Auch ehrliche Prüfer können
  ungleiche Ströme überschätzen (§3.5). Ein globales Fenster begrenzt die Netzgröße auf die Download-Kapazität
  der Prüfer (28 × 1 Gbit/s: 5.600 Einheiten bei Sollrate). Eine schnelle GPU kann in der Antwortfrist etwa sieben
  k32-Plots neu berechnen. WAN und komprimierte Plots sind nicht gemessen. Den Seed der Verlosung kann seit POCC-002d kein
  Vorschlagender mehr steuern; wer als festgelegter Sitz sein Geheimnis zurückhält, kann aber einmal zwischen
  zwei Werten wählen und wird dafür gesperrt.

## 1. Was umgesetzt ist

| Baustein | Regel im Profil `v32-pocc` | Test |
|---|---|---|
| Plotbindung an den Ticketschlüssel | Plot-ID = `plot_id(Ticket, Index)`, exklusiv je Mitglied; Guardian- und Ticketsignatur; Ticket ≠ Guardian-Schlüssel; Neuregistrierung startet die Probezeit neu; Plots zählen erst ab der nächsten Epoche | `test_ticket_binding_rules`, `test_ticket_replay_on_another_head_is_rejected`, `test_qualification_needs_the_full_probation_and_restarts_on_new_ticket` |
| Speicherbeweis in jeder Replik | chiapos-Beweise zu Beacon-Herausforderungen, ≥ 4 gültig, ein Versuch je Plot und Epoche, Antwortfrist 1 Runde | `test_response_deadline_and_beacon_binding`, `test_forged_and_truncated_proofs_do_not_count` |
| Bandbreitenprobe | 4 s Vorlauf, 20 s Fenster, nur Bytes im Fenster; Berichte von k = 3 per Beacon zugewiesenen Sitzen, gezählt wird der Mehrheitswert (m-größter Wert, m = 2); vollständige Gruppe; 30 ‰ Toleranz auf die Gruppensumme | `test_probe_needs_assigned_seat_and_complete_group`, `test_shared_uplink_is_split_never_multiplied`, Mehrprozesslauf |
| Haushaltsdeckel | höchstens `pocc_unit_cap` = 10 Einheiten je Mitglied | `test_household_cap_limits_units_per_credential` |
| Fortlaufende Kapazität | 98 % von 180 Epochen, Gültigkeit 2 Epochen | `test_lapse_expires_qualification` |
| Guardian-Verlosung | gewichtete Ziehung ohne Zurücklegen nach Snapshot-Einheiten (ein Schlüssel je Kandidat), Seed = Commit-Reveal-Wert, Kohorten-Cap danach | `test_lottery_order_is_deterministic_and_proportional`, `test_pocc_qualified_member_wins_seat_unqualified_never`, `test_lottery_keys_are_per_candidate` |
| Commit-Reveal-Beacon (POCC-002d) | Sitze legen sich in e − 2 fest, decken in der ersten Hälfte von e − 1 auf; R ohne Blockinhalt; Zurückhalten sichtbar und gesperrt | [tests/v32/test_pocc_beacon.py](../../../tests/v32/test_pocc_beacon.py) |
| Gründerkohorte (ROT-001e) | Genesis-Mitglieder bilden eine eigene Kohorte | `test_genesis_cohort_is_separate`, `test_separate_genesis_cohort_ends_the_wait` |
| Determinismus | Replay ab Genesis ergibt dieselbe Zustandswurzel | `test_replay_from_genesis_reproduces_pocc_state` |

Alle Registry-Tests laufen mit echten ML-DSA-65-Signaturen und echten chiapos-Plots (k = 18,
Laborparameter) in [tests/v32/test_pocc_protocol.py](../../../tests/v32/test_pocc_protocol.py).

## 2. Einordnung der Aussagen

| Aussage | Art | Beleg |
|---|---|---|
| Bei additiven Ressourcen vor Deckelung bringt Aufteilen nie mehr Einheiten (Satz P1) | **bewiesen** | [MATHEMATICAL_PROOFS.md](MATHEMATICAL_PROOFS.md), Hypothesis-Test |
| Festes Gewicht, nur erste Ziehung | proportional nach Konstruktion, Gegenbeispiel für zwei Plätze | §3.1 |
| Identität ohne Plot und Probe: 0 Einheiten | **getestet** in der Registry | `test_self_dealt_service_gives_no_units` |
| Fremde Plots können weder gezählt noch blockiert werden | **getestet** (Plot-ID aus dem eigenen Ticket abgeleitet) | `test_ticket_binding_rules` |
| Ein Uplink zählt in einem Fenster höchstens einmal plus 3,1 % | **gemessen** (Mehrprozess, Loopback) und in der Registry **getestet** | Abschnitte 3.5, 4 |
| Wechselgruppen über Epochen qualifizieren nicht | **berechnet** mit der Konsensfunktion | Abschnitt 3.6 |
| Seat-Anteil ≈ Einheitenanteil, Blockadewahrscheinlichkeiten | **modelliert** (Monte Carlo, angenommene Haushaltsverteilung) | Abschnitt 3.2 |
| Bei zwei gleichen ehrlichen Meldungen kann der dritte Sitz den Median nicht verändern | **getestet** (Registry und Mehrprozesslauf) | Abschnitt 4, 5 |
| Die Mehrheit der zugewiesenen Prüfer misst ehrlich und gleichzeitig | **angenommen** | Abschnitt 5 |
| Kosten je Einheit, Faktor für Profis | **angenommen** (economics.py) | Abschnitt 3.7 |
| Neuberechnung eines k32-Plots in 80–90 s auf einer GPU | **externe Quelle** | [chia.net, 21.01.2023](https://www.chia.net/2023/01/21/gpu-plotting-is-real-and-very-fast/) |

## 3. Angriffe und Ergebnisse

Daten: [research/v32/sybil/sybil.json](../../../research/v32/sybil/sybil.json), Werkzeug
[tools/v32/sybil_attacks.py](../../../tools/v32/sybil_attacks.py). Haushaltsverteilung wie in
economics.py (1, 2, 4, 8 Einheiten mit 55/25/15/5 %), Regionen gleich verteilt.

### 3.1 Viele Identitäten pro Betreiber

Eine Region mit 100 Haushalten (211 Einheiten). Der Angreifer hat 40 Einheiten. 3.000 Ziehungen mit der
Konsensfunktion `order()`:

| Aufteilung | gezählte Einheiten | erwartet erster Sitz | gemessen erster Sitz | Anteil an 4 Sitzen |
|---|---:|---:|---:|---:|
| 1 Identität mit 40 (Deckel 10) | 10 | 4,5 % | 5,2 % | 4,5 % |
| 4 × 10 | 40 | 15,9 % | 16,3 % | 15,7 % |
| 8 × 5 | 40 | 15,9 % | 17,2 % | 16,0 % |
| 40 × 1 | 40 | 15,9 % | 17,8 % | 16,3 % |

Der Standardfehler je Zelle liegt bei etwa 0,7 Prozentpunkten. Eine Nachmessung von 40 × 1 mit 15.000
Ziehungen ergab 15,6 % erster Sitz (erwartet 15,9 %). Seit POCC-002d nutzt `order()` einen eigenen Schlüssel
je Kandidat (exaktes Efraimidis–Spirakis); das Gesetz der Ziehung ist dasselbe.

**Gegenbeispiel vor Kohortenfilterung.** Zwei Plätze, ein ehrlicher Schlüssel mit Gewicht 2,
ein Betreiber mit Gewicht 2. Bei je einem Schlüssel erhält jeder genau einen Platz. Mit zwei
Schlüsseln zu je einer Einheit gewinnt der Betreiber weiterhin mit Wahrscheinlichkeit 1/2 die
erste Ziehung, aber mit (2/4)(1/3) = 1/6 beide. Im Mittel erhält er 7/6 Plätze. Bei 6.000
festen Seeds ergaben sich 6.000 bzw. 7.002 Plätze. Reproduktion mit
`python -m pytest -q -s tests/v32/test_sybil_attacks.py -k split_changes`.
Für eine konservative Modellierung der Rangliste den Betreiber in Einzelgewichte aufteilen.
Im idealen stetigen Modell hat das Maximum von w unabhängigen gleichverteilten Losen die
Verteilungsfunktion x^w wie ein Los mit Gewicht w. Die übrigen Lose können dem Betreiber nur
zusätzliche Plätze bringen. Das gilt bei festen Gutschriften und unverzerrtem Seed vor allen
Filtern. Kohortendeckel, Regionen, Sperrzeiten und Zurückhalten im Beacon sind nicht erfasst.

### 3.2 Großbetreiber gegen die Sitzverteilung (Douceur-Grenze)

Unabhängige gewichtete Ziehung aller Sitze, 2.000 Wiederholungen, Angreifer wählt die beste
Verteilung auf 1 bis 7 Regionen. Der Kohorten-Cap ist nicht berücksichtigt, die Werte gelten also für
einen geduldigen Angreifer. Blockade = die übrigen Sitze erfüllen die AQ7-Regel nicht
(7 × 4: mindestens 8 Sitze nötig). „≥ 10“ = mindestens die Zahl, ab der widersprüchliche Zertifikate
möglich werden.

| Anteil des Angreifers an allen Einheiten | 28 Sitze Blockade | 28 Sitze ≥ 10 | 56 Sitze Blockade | 112 Sitze Blockade |
|---:|---:|---:|---:|---:|
| 5 % | 0,0 % | 0,0 % | – | – |
| 10 % | 0,5 % | 0,1 % | 0,0 % | 0,0 % |
| 15 % | 3,2 % | 0,6 % | 0,1 % | 0,0 % |
| 20 % | 13,1 % | 4,0 % | 0,9 % | 0,0 % |
| 25 % | 31,3 % | 13,0 % | 8,0 % | 2,1 % |
| 30 % | 53,5 % | 25,5 % | 30,0 % | 19,4 % |
| 33 % | 66,6 % | 38,0 % | – | – |

Werte für 10.000 Haushalte. 1.000 und 100.000 Haushalte liefern dieselben Anteile innerhalb der
Monte-Carlo-Streuung, weil nur der Anteil zählt. Das Verhältnis Sitzanteil zu Einheitenanteil liegt in
allen Läufen zwischen 0,98 und 1,02. Die Konzentration auf wenige Regionen bringt dem Angreifer kaum
etwas (bestenfalls +1 bis +2 Prozentpunkte).

**Folge:** PoCC macht Sitze teuer, aber nur proportional. Mit 28 Sitzen ist das Netz bereits bei
10–15 % Angreiferkapazität messbar gefährdet. Größere Gremien senken die Streuung deutlich: 112 Sitze
halten 20 % ohne beobachtete Blockade. Das stützt die Größenwahl aus [SCALING.md](SCALING.md) und ist kein
Ersatz für eine ehrliche Kapazitätsmehrheit.

### 3.3 Dynamische Rotation: Ansturm gegen Geduld

Simulator `rotation26` mit der Regel des Profils (gewichtete Verlosung unter Kohorten-Cap 1,
eigene Gründerkohorte, k = 1, 104 Wochen, Mittel über die zweite Hälfte):

| Angreiferanteil | Ankunft | Identitäten | mittlerer Sitzanteil | höchstens Sitze | Wahlen mit ≥ 8 Sitzen |
|---:|---|---:|---:|---:|---:|
| 10 % | alle in Woche 1 | 17 | 2,9 % | 1 | 0 % |
| 10 % | eine pro Woche | 17 | 9,9 % | 9 | 0,2 % |
| 25 % | alle in Woche 1 | 50 | 3,3 % | 1 | 0 % |
| 25 % | eine pro Woche | 50 | 26,3 % | 17 | 46,1 % |
| 33 % | eine pro Woche | 73 | 34,3 % | 19 | 79,2 % |

Der Kohorten-Cap stoppt einen Ansturm vollständig (Satz K1: eine Kohorte, ein Sitz). Ein geduldiger
Angreifer erreicht seinen Kapazitätsanteil. Wegen der zeitlichen Korrelation der Rotation liegt er dabei
lange über der Blockadegrenze.

### 3.4 Eigenhandel

Tresor- und Dienstbelege fließen nicht in die PoCC-Historie. Im Konsenszustand gibt es dafür kein Feld.
10¹⁵ selbst gelieferte Tresor-Bytes und 10⁶ Dienstbelege ergeben 0 Einheiten.

### 3.5 Geteilter Uplink

Uplink 20 Mbit/s, B0 = 5 Mbit/s, ehrlich wären 4 Einheiten:

| Identitäten | gemeinsam erklärte Gruppe | getrennte Gruppen im selben Fenster |
|---:|---:|---:|
| 1–4 | 1–4 Einheiten | 1–4 Einheiten |
| 5–8 | 0 Einheiten | 0 Einheiten |

Die Tabelle setzt gleiche Anteile voraus. Bei ungleichen Strömen kann selbst ehrliche
Hochrechnung zu viel gutschreiben. Der Registry-Test
`test_asymmetric_streams_can_exceed_physical_capacity` verwendet synthetisch 1,65, 1,65
und 0 Mbit/s je Gruppe. Mit Faktor drei ergibt sich ein Median von 4,95 Mbit/s über der
Schwelle von 4,85. Drei Gruppen mit eigenen gültigen Laborplots erhalten bei insgesamt
9,9 Mbit/s drei Einheiten. Gezeigt ist eine Epoche in der Registry. WAN-Tauglichkeit und
dauerhafte Qualifikation sind damit nicht belegt.

### 3.6 Wechselgruppen und Plot-Neuberechnung

* **Ein Uplink für mehrere Identitätsgruppen im Wechsel über Epochen:** Mit 2, 3 oder 5 Gruppen
  qualifiziert keine (0 Einheiten), weil jede Gruppe 98 % der 180 Epochen braucht. Der Spielraum der
  Verfügbarkeitsregel bringt höchstens 180/177 = +1,7 %.
* **Mehrere Messfenster je Epoche** würden einen Uplink W-fach zählen. Das Profil verlangt deshalb ein
  globales Fenster. Der Kontrolllauf mit getrennten Fenstern ließ alle vier Sybil-Identitäten bestehen.
* **Plot-Neuberechnung:** gemessen (chiapos 2.0.12, ein Thread, Rechner unter Last) k = 18: 1,4 s,
  k = 19: 2,5 s, k = 20: 4,8 s je Plot; 16 Herausforderungen beantworten: 0,07–0,12 s. Hochgerechnet
  braucht ein k32-Plot auf einer CPU rund 31.000 s und ist in der Frist (höchstens 2 Runden = 600 s)
  nicht neu zu berechnen. Eine GPU schafft laut chia.net 80–90 s je k32-Plot. Damit ersetzt eine GPU
  etwa **7 Plots (≈ 683 GiB) Platte je Epoche**. Das ist teurer als die Platte selbst, aber nicht
  unmöglich. Komprimierte Plots wurden nicht gemessen.

### 3.7 Vorteil großer Betreiber in Geld (Annahmen)

Mittlere Preise aus economics.py: 6,29 € je Einheit und Monat für einen Haushalt, Profi-Faktor 0,35.
Für 1 % Blockadewahrscheinlichkeit je Sitzverteilung (28 Sitze) braucht ein Profi 15 % der Kapazität:

| Haushalte | ehrliche Einheiten | Einheiten des Angreifers | Kosten Angreifer pro Monat | Kosten aller Ehrlichen pro Monat |
|---:|---:|---:|---:|---:|
| 1.000 | 1.954 | 345 | ≈ 760 € | ≈ 12.300 € |
| 10.000 | 20.551 | 3.627 | ≈ 7.990 € | ≈ 129.400 € |
| 100.000 | 205.986 | 36.350 | ≈ 80.100 € | ≈ 1,3 Mio. € |

Ein Profi bekommt je Euro rund 2,9-mal so viele Sitze wie ein Haushalt. Das ist der eigentliche Hebel
großer Betreiber und kein Protokollfehler. Gegen ihn hilft nur eine große ehrliche Basis, deren Platte und
Leitung ohnehin vorhanden ist.

## 4. Mehrprozesslauf

[tools/v32/pocc_multiprocess.py](../../../tools/v32/pocc_multiprocess.py),
[research/v32/sybil/multiprocess.json](../../../research/v32/sybil/multiprocess.json),
[tests/v32/test_pocc_multiprocess.py](../../../tests/v32/test_pocc_multiprocess.py).
Drei Prüferprozesse, je physischem Uplink ein Relay-Prozess mit gemeinsamer Ratenbegrenzung und je Identität ein
Prover-Prozess, also 17 Betriebssystemprozesse. Jeder Prover teilt seinen Strom auf die drei Prüfer auf;
jeder Prüfer bescheinigt seine eigene Messung, die Registry zählt den Mehrheitswert. Jeder Prüfer sendet allen Provern seine eigene Nonce, jeder Datenstrom ist
SHAKE-256(Domäne | Nonce | Identität). Die Bescheinigungen gehen zusammen mit chiapos-Beweisen durch die
echte Registry.

| Uplink | Identitäten und Gruppen | gemessen je Identität | Einheiten in der Registry |
|---|---|---:|---:|
| ehrlich, 1 · B0 | 1 | ≈ 1,00 · B0 | 1 |
| ehrlicher Haushalt, 2 · B0 | 2 in einer Gruppe | ≈ 1,00 · B0 | je 1 |
| Sybil, 2 · B0 | 4 in 4 Gruppen | ≈ 0,5 · B0 | 0 |
| Sybil, 2 · B0 | 3 in einer Gruppe | ≈ 0,67 · B0 | 0 |
| Sybil, 2 · B0, **getrennte Fenster** | 4 in 4 Gruppen | ≈ 0,99 · B0 | wären 4 |

In diesem gleichmäßigen Versuch gilt dasselbe Ergebnis, wenn ein Prüfer lügt: Bläht er die Sybil-Gruppen um das Zwanzigfache auf oder
meldet er für ehrliche Gruppen 0, bleiben die Einheiten unverändert
(`test_global_window_through_the_registry`, parametrisiert). Zwei von drei lügenden Prüfern setzen sich
durch (`test_two_dishonest_probers_of_three_win`).

Weichen die ehrlichen Meldungen voneinander ab, kann der dritte Sitz den
Median zwischen beiden Werten verschieben. Im [kurzen Messfenster](../../../research/v32/DEV_REGRESSION.md)
lag eine ehrliche Meldung unter und die andere über 3,88 Mbit/s. Durch
Überhöhung der dritten Meldung stieg C3 in `v32-pocc` von null auf eine
Einheit. Dieselben Meldungen ergaben in `v32-pocc-strict` null Einheiten
(`test_replay_legacy_c3_rate_skew`).

Gemessen auf Loopback mit emulierten Uplinks, nicht im WAN.

## 5. Grenzen und offene Probleme

1. **Douceur-Grenze (grundsätzlich):** Ohne Personenidentität ist Proportionalität das Beste, was
   erreichbar ist. Schlüssel, Regionen, IPs oder Tickets werden nie als unabhängige Menschen gezählt.
2. **Prüfer sind eine Mehrheitsannahme (POCC-002a):** Die Registry prüft Signaturen, Zuweisung und
   Vollständigkeit der Gruppe und zählt den Mehrheitswert von drei zugewiesenen Sitzen. Ein einzelner
   bösartiger Sitz kann den Wert innerhalb der ehrlichen Spanne verschieben. Ob gleichzeitig und korrekt gemessen
   wurde, prüft sie nicht. Kontrolliert ein Angreifer zwei der drei Sitze einer Gruppe, kann er ihr
   Bandbreite bescheinigen. Bei einem Sitzanteil q geschieht das je Gruppe mit etwa 3q² − 2q³
   (q = 15 %: 6,1 %; q = 25 %: 15,6 %). Da Sybil-Gruppen eigene Gruppen sind, kann ein Angreifer mit
   vielen Gruppen dann viele Lose ziehen; solche Einheiten bringen aber nur etwas, wenn die Plots echt
   sind, denn die Speicherbeweise bleiben vertrauenslos. Weitere Prüfer (k = 5) senken die Rate auf
   q = 25 %: 10,4 %. Die Gesamtlast auf den Prüfern steigt nicht, weil jeder Prover seinen Strom aufteilt; jeder Prüfer
   misst aber nur ein Drittel des Stroms, was die Messung je Prüfer ungenauer macht.
3. **Prüferkapazität (POCC-002b, Modell).** Für ein gemeinsames Fenster von 20 s gilt
   je Prüfer j mit nutzbarer Datenrate D_j die Planungsbedingung
   Σ über die j zugewiesenen Gruppen (Einheiten × B0 / 3) ≤ D_j. Vorausgesetzt sind drei
   gleich große Teilströme mit voller Sollrate. Bei B0 = 5 Mbit/s und 28 × 1 Gbit/s
   schafft jeder Prüfer 600 Anteile. Drei Anteile je Einheit ergeben höchstens
   5.600 Einheiten bei Sollrate (70 GB je Fenster), bei 10 Gbit/s 56.000. Ziehen alle
   Gruppen dasselbe Trio, passen nur 600. Für Protokollaufwand und ungleiche Zuteilung
   sind Reserven nötig. Die Registry prüft weder Empfängerlast noch Gleichverteilung.
   Zwei Ströme mit 0,97 B0 / 3 und ein dritter mit null können nach Hochrechnung und
   Toleranz den Median bestehen. Gutschriften können daher die Planungsgrenze überschreiten.
   Schon 1 s Versatz erlaubt über beide Fenster zusammen 21 statt 20 B0·s trotz 19 s
   Überlappung. Deshalb ein Fenster beibehalten. Zusätzliche Full Nodes erfordern unabhängig
   belegte Kapazität und vertrauenswürdige Zuweisung. Freie Anmeldung erlaubt Sybils.
4. **Antwortfrist rundengenau:** Bei 300-s-Runden liegt die Frist bei 300–600 s. Eine GPU ersetzt dann
   etwa 7 Plots je Epoche. Kürzere Fristen brauchen Herausforderungen unterhalb der Runde, zum Beispiel
   gekoppelt an die Probe. Komprimierte Plots sind nicht gemessen.
5. **Beacon (POCC-002d):** Verlosung und Prüferzuweisung hängen nur noch am Commit-Reveal-Wert R_e,
   nicht mehr am Elternkopf. Gemessen (`sybil.json`, Abschnitt `beacon`; eine Region mit 4 Sitzen,
   Angreifer mit 15 % der Einheiten, fair 0,61 Sitze): Wer unter N Seeds den besten wählen kann, bekommt
   bei N = 2/4/16/64 im Mittel 0,96/1,29/1,94/2,47 Sitze. Vorher konnte der Vorschlagende des
   Snapshot-Schritts viele Varianten des Elternkopfs durchprobieren, also großes N. Heute bleibt nur das
   Zurückhalten: t verbündete festgelegte Sitze wählen unter 2^t Werten. Das ist sichtbar, der Sitz wird
   `pocc_probation_epochs` Epochen gesperrt; es bleibt aber ein echter Vorteil (ein Zurückhalter: 0,96
   statt 0,61 Sitze in dieser Wahl). Grenzen von Verzögerungs- und Schwellenverfahren
   stehen in §8. Zusätzlich gab es mit der alten fortlaufenden
   Ziehung einen zweiten Hebel: Ein Betreiber mit 8 Identitäten konnte wählen, welche antreten, und kam so
   auf 1,60 statt 0,66 Sitze. Mit einem Schlüssel je Kandidat ist das wirkungslos (0,58 = 0,58). Die
   Herausforderungen mischen den Elternkopf weiter ein, damit sie bis zum Epochenstart geheim bleiben;
   der Vorschlagende kann dort begrenzt wählen, was ohne echten Plot nicht hilft.
6. **Aufnahme:** Mitglied wird man weiter über die Bestätigung der Guardians wie in `v32-adaptive-q7`.
   PoCC entscheidet über Qualifikation und Losgewicht, nicht über die Aufnahme.
7. **Regionen sind Selbstauskunft.** Die Simulation zeigt nur einen kleinen Vorteil durch Konzentration.
8. **S0:** vorläufig ein k32-Plot. Die Entscheidung des Eigentümers steht aus.
9. **Keine WAN-, Hardware- oder Feldmessung.** Kosten und Haushaltsverteilung sind Annahmen.

## Reproduktion

```
pip install -e '.[test,research,v31-lab]'
python -m pytest -q tests/v32/test_pocc_protocol.py tests/v32/test_pocc_multiprocess.py \
    tests/v32/test_sybil_attacks.py tests/v32/test_rot_genesis_cohort.py
python tools/v32/sybil_attacks.py          # etwa 3 Minuten auf 4 Kernen
python tools/v32/pocc_multiprocess.py      # etwa 1 Minute
python tools/v32/rot_genesis_cohort.py     # etwa 15 Minuten
```

## 6. POCC-002a – konservative Untergrenze im Labor

`omunta.v32.pocc_accounting.supported_bps` wird in §9 genutzt. Die Registry von `v32-pocc`
verwendet weiter den Mehrheitswert. Voraussetzung sind k verschiedene zugewiesene
Empfänger, eindeutige geprüfte Berichte, disjunkte Unicast-Ströme im selben Fenster
und mindestens m = ⌊k/2⌋ + 1 ehrliche Empfänger. Jeder meldet das k-Fache seiner
eigenen Nutzdatenrate. Fehlende Berichte zählen als null. Bei weniger als m
Berichten gibt es keine Auswertung.

Die Summe der m kleinsten Werte ist höchstens die Summe jeder ehrlichen
m-Teilmenge. Division durch k und Abrunden liefert deshalb eine Untergrenze
für den tatsächlichen Durchsatz vor Toleranz. Ohne weitere Annahmen kann man
aus denselben Zahlen keine größere sichere Untergrenze ableiten. Genau die m
kleinsten Werte könnten ehrlich sein, der Rest erfunden. Die Aussage gilt
weder bei Multicast noch bei einer unehrlichen Mehrheit.

Bei drei Prüfern mit je 4,95 / 4,95 / 0 Mbit/s hochgerechneten Meldungen
bleiben 1,65 Mbit/s. Drei gleichmäßige Ströme brauchen zusammen 7,275 Mbit/s
für die Schwelle von 4,85 Mbit/s. Ein schweigender Prüfer kann die Gutschrift
weiter halbieren. Die Kosten und die Möglichkeit gezielter Verweigerung sprechen
gegen eine stille Aktivierung. Reproduktion mit
`python -m pytest -q tests/v32/test_pocc_accounting.py`.

## 7. POCC-002c – Antwortzeit

**Messung.** `python tools/v32/pocc_deadline.py` erzeugt einen temporären
ticketgebundenen k18-Plot und misst 20 Durchläufe. Je Durchlauf erzeugt der
Prover Antworten auf 16 frische Herausforderungen. Der Verifikationspfad der
Registry muss mindestens vier gültige Beweise zählen. Die lokale Uhr läuft
von der Ausgabe des zufälligen Werts bis nach der Prüfung. Einmaliges Öffnen,
Plot-Erzeugung und Netzwerk sind ausgenommen. [Messwerte](../../../research/v32/sybil/deadline-k18.json)
mit chiapos 2.0.12, unkomprimiert, parallel zur Regression: 20/20 unter 20 s,
Maximum 240,71 ms, mindestens sechs gültige Beweise. Keine Hochrechnung auf k32.

**Noch zu messen.** Für einen vorhandenen komprimierten, ans Ticket gebundenen
Testplot mit unterstütztem Dekompressor:
`python tools/v32/pocc_deadline.py --compressed-k32 --plot "$PLOT" --ticket "$PUBLIC_TICKET" --index 0`.
Nur den öffentlichen Ticketschlüssel verwenden. Falsche Größe oder Stufe null
bricht ab. Die Cloud hat keinen solchen Plot und keinen sichtbaren GPU-Zugriff.

**Entwurf, nicht aktiviert.** Erst nach dem 4-s-Vorlauf eine unvorhersehbare
Herausforderung freigeben. Die Prüfer müssen den Empfang derselben Antwort bis
zum Ende des 20-s-Fensters attestieren. Jede Replik muss die Beweise weiterhin
selbst prüfen. Der bereits bekannte Epochenwert allein ist dafür ungeeignet.
Vor Aktivierung fehlen eine verifizierbare gemeinsame Freigabe ohne Vorwissen,
bindungssichere Zeitbelege und Tests mit Verzögerung, Ausfall und Kompression.
Eine lokale Stoppuhr darf keine Konsensentscheidung treffen. Die Rundenfrist gilt weiter.

## 8. POCC-002e – Auswahl des Beacon-Verfahrens

**Entscheidung:** Keine der geprüften Schnittstellen für eine Aktivierung empfehlen.
Ein Sitz darf weder über die Menge der Beiträge noch über den Abbruch einen zweiten
nutzbaren Wert erhalten. Auch beim Ausfall eines Sitzes muss derselbe Wert rechtzeitig
rekonstruierbar bleiben. Ein höheres Reveal-Minimum verlagert die Wahl gegebenenfalls
auf den bekannten Ersatzwert (`test_withholding_still_selects_a_second_seed`).

* **Verzögerung.** [chiavdf](https://github.com/Chia-Network/chiavdf) dokumentiert CPU-
  und ASIC-Auswertung. Eine VDF auf zwei möglichen Eingaben lässt zwei Ausgaben zu.
  Sie könnte die Auswahl erschweren, wenn auch die schnellste Hardware vor dem
  irreversiblen Ende der Offenlegung keine Variante auswerten kann. Dafür fehlen
  eine belastbare Zeitschranke und ein geprüfter Post-Quanten-Nachweis. Nicht einsetzen.
* **Schwelle.** Der [NIST-Aufruf](https://csrc.nist.gov/Projects/threshold-cryptography/tcall-1)
  listet Mithril, Quorus und TALUS als Vorschauen für Threshold ML-DSA. Die Liste
  belegt weder ein Bibliotheksaudit noch eine eindeutige Ausgabe für alle Teilmengen.
  OpenSSL 3.5.7 und die ML-DSA-API von cryptography 50.0.0 bieten hier nur die
  Einzelsignatur. Im Versuch ergaben 32 Signaturen desselben Schlüssels über dieselbe
  Nachricht 32 verschiedene gültige Signaturen. Das Hashen der Signatur garantiert
  damit keinen eindeutigen Seed. Dies testet den lokalen Anbieter, nicht die Vorschauen.
* **Bevorzugte Prüfrichtung:** Ein extern geprüftes Post-Quanten-Verfahren mit
  eindeutiger Ausgabe, verteilter Schlüsselerzeugung, nachprüfbaren Anteilen und
  dokumentiertem Schlüsselwechsel. Zu testen sind gleiche Ausgabe für alle zulässigen
  Teilmengen, Unvorhersagbarkeit, verweigerte Anteile, Neustart und Sitzrotation.

`python tools/v32/pocc_beacon_check.py` wiederholt die ersten beiden Zeilen des
Beacon-Modells in `sybil.json` (500 Versuche, 15,15 % Einheiten). Ein Seed ergibt
0,608 und freie Wahl aus zwei Seeds 0,956 von vier Plätzen. Das ist die Modellreferenz,
keine Messung eines Ersatzverfahrens. Die Sperre bleibt bestehen, der Vorteil bleibt offen.

## 9. SYBIL-001 – strikte Bandbreitenabrechnung und Rotation

`v32-pocc-strict` ist nur bei Genesis wählbar. Bestehende `v32-pocc`-Ketten
behalten den Median. Das strikte Profil verwendet §6 ohne Toleranz. Bei k
zugewiesenen Prüfern und m = floor(k/2) + 1 müssen m signierte Meldungen
vorliegen. Fehlende Werte zählen als null. Die Summe der kleinsten m Werte
wird durch k geteilt und abgerundet. Eine ehrliche Mehrheit mit disjunkten
gleichzeitigen Unicast-Nutzdaten begrenzt diese hochgerechnete Summe.
Die anteilige Verteilung rundet erneut ab. Bei unehrlicher Mehrheit,
überlappenden Messungen oder entfernten Helfern folgt daraus keine Aussage
über die eigene Leitung. Dauerhafte Verfügbarkeit bleibt unbelegt.

Drei gleiche Meldungen von 7.500.000 bit/s ergeben 5.000.000 bit/s. Bei je
einem bit/s weniger entfällt die Einheit. Fehlt eine Meldung, halbiert sich
die Gutschrift. Bei 28 × 1 Gbit/s sind vor Overhead höchstens 3.733 gleichmäßig
verteilte Einheiten möglich. Der Fall mit 9,9 Mbit/s aus §3.5 ergibt null
statt drei Einheiten. Test mit
`python -m pytest tests/v32/test_pocc_protocol.py -k 'strict or asymmetric'`.

Beide Profile behalten dieselbe Wahlregel. Im Modell mit vier Sitzen, sechs
ehrlichen Einzelgewichten und zwei gegnerischen Einheiten, einem Wechsel je
Wahl und einer Wahl Pause hielten zwei verschiedene Zulassungskohorten in
430 von 2.000 Wahlen zwei Sitze. Einer Identität oder zwei in derselben
Kohorte gelang dies nie. Feste Qualifikation, deterministische Seeds und kein
Teilnehmerwechsel liefern ein Gegenbeispiel zur Aufteilungsneutralität.
Daraus folgt keine WAN-Häufigkeit. Test mit
`python -m pytest tests/v32/test_sybil_attacks.py -k 'rotation or vacancies'`.

Die strikte Genesis verlangt `pocc_validity_epochs = 1`. Je Kandidat zählt
das kleinere qualifizierte Gewicht aus Stichtag und Wahl. Zu beiden Zeitpunkten
begrenzt die letzte abgeschlossene Epoche die Qualifikation trotz Fehlertoleranz
in der Probezeit. Die Summe über Kandidaten überschreitet damit in keinem der
beiden Fenster die gemessenen Einheiten. Eine fehlende Meldung kann die
Wählbarkeit bis zur nächsten Epoche kosten. Laufende Mandate bleiben bestehen.
Aktivität zwischen Messfenstern und Eigentum sind damit nicht belegt.

## 10. Warum vollständige Besetzung der Aufteilungsneutralität widerspricht

Zwei freie Sitze und zwei wählbare Identitäten mit Gewicht 2 und 1 aus
verschiedenen Kohorten ergeben bei vollständiger Besetzung genau einen Sitz
je Identität. Teilt der erste Betreiber sein Gewicht auf zwei Kohorten auf,
liegen drei Einzelgewichte in drei Kohorten vor. Bei Symmetrie beträgt der
Erwartungswert je Identität 2/3, da die Summe zwei ist. Der erste Betreiber
erwartet jetzt 4/3 Sitze. Auch ohne Symmetrie muss mindestens ein Paar im
Erwartungswert mindestens 4/3 erreichen, wie das Mittel über alle drei Paare
zeigt. Keine Seed-Wahl löst das für jede mögliche Zuordnung zu Betreibern.
Test: `test_full_occupancy_and_one_seat_per_credential_preclude_split_neutrality`.

Mindestens eine Annahme muss fallen. Verifizierte gemeinsame Kontrolle
erfordert externes Vertrauen. Mehrfachgewinner ändern die Annahmen über
unabhängige Unterschriften und Fehler. Freie Sitze gefährden das Quorum.
Eine Bandbreitenmessung allein rechtfertigt keine dieser Änderungen.

## 11. Nutzdaten je qualifizierter Einheit im strikten Standardprofil

Für 177 erfolgreiche von 180 Epochen beträgt die unter §9 vorausgesetzte
Mindestmenge beobachteter Nutzdaten je Einheit
177 × 20 s × 5 Mbit/s ÷ 8 = 2,2125 GB. Ein ehrlicher gleichmäßiger Lauf
einschließlich vier Sekunden Vorlauf je Epoche benötigt vor Overhead
180 × 24 s × 7,5 Mbit/s ÷ 8 = 4,05 GB je Einheit. Eine Epoche dauert
nominell einen Tag. Test: `test_strict_default_payload_budget`.
Die dezimalen Datenmengen belegen weder positive Grenzkosten in Geld noch
exklusive Kontrolle über eine Leitung. Bei einer Flatrate kann zusätzlicher
Verkehr kostenlos sein. Unabhängige WAN-Messungen müssen nötige Reserven
und Wiederholungsverkehr bestimmen.

### Kosten fehlender Meldungen

Bei k zugeteilten Sitzen, Mehrheit m und s fehlenden Meldungen tragen nur
m − s gleich große Ströme zur strikten Untergrenze bei. Erhält jeder Sitz
seinen Strom vor der Entscheidung über die Meldung, braucht der Sender
k × ⌈5.000.000 / (m − s)⌉ bit/s. Ohne meldende Mehrheit genügt keine Rate.

| Sitze | Fehlende Meldungen | Sender Mbit/s | GB über 180 × 24 s |
|---:|---:|---:|---:|
| 3 | 0 | 7,5 | 4,05 |
| 3 | 1 | 15 | 8,1 |
| 15 | 0 | 9,375 | 5,0625 |
| 15 | 7 | 75 | 40,5 |

Die Rechnung setzt in jeder Epoche gleich viele fehlende Meldungen sowie
gleich große Unicast-Ströme ohne Paket-Overhead voraus. Siehe
`test_strict_balanced_sender_cost` und `test_strict_window_with_silent_receivers`.

## 12. SYBIL-001a – Rotation fester Einheiten (nur Labor)

Das Experiment lockert §10 durch Sitze für verschiedene Kapazitätseinheiten.
Mehrere Sitze unter gemeinsamer Kontrolle sind möglich. Eine feste Permutation
aus mindestens 42 eindeutigen Einheiten wird in Siebenerzeilen aufgeteilt.
Vier zyklisch aufeinanderfolgende Zeilen bilden eine Konfiguration mit einer
Spalte je Region. Jede Wahl verschiebt das Fenster um eine Zeile. Ausscheidende
Einheiten pausieren mindestens bei der folgenden Wahl. Für jede Betreibermenge
U sind ihre Sitze genau die Positionen ihrer Einheiten im Fenster. Eine
Verteilung auf Schlüssel ändert keine Position. Einheiten, Reihenfolge und
Kontrolle müssen gleich bleiben. Neue IDs, Kapazitätswechsel und die Wahl der
Reihenfolge nach Bekanntwerden des Seeds sind nicht erfasst. Das Protokoll
liefert keine solche feste Liste.

`PYTHONPATH=src python tools/v32/audit_unit_rotation.py roster.json --max-colluding 2`
prüft synthetische Daten. Eingabe ist ein JSON-Array aus Zeichenkettenpaaren
in Permutationsreihenfolge, je Einheit ein Paar wie `["unit-01","domain-A"]`.
Gemeinsame Kontrolle muss unabhängig belegt sein. Bei unbekannter Zugehörigkeit
sind mögliche Verbindungen zu bekannten Betreibern einzubeziehen. Ohne Beleg
gilt das Ergebnis nur bedingt. Die stärkste Koalition aus bis zu zwei Gruppen
ergibt sich je Wahl aus den zwei größten Sitzanzahlen. Der Befehl prüft einen
vollen Zyklus und meldet das erste Maximum (ab Wahl null). Exit 0 bedeutet
höchstens sieben Sitze, 1 eine Überschreitung und 2 ungültige Eingaben.
Auslassungen gegenüber einem externen Inventar erkennt die Datei allein nicht.

Bei höchstens sieben fehlerhaften von 28 Sitzen akzeptiert AQ7 die übrigen
Sitze, zwei Quoren überlappen um mindestens zehn und unter 15 verschiedenen
zugewiesenen Prüfern sind mindestens acht ehrlich. Diese Grenzen sind statisch.
Weitere Ausfälle zählen mit. Die üblichen drei Prüfer liefern diese Garantie
nicht. Auch bei 15 kann Verweigerung die Qualifikation verhindern. Kein Node
aktiviert das Modell oder leitet Eigentum aus Schlüsseln ab.

### Exaktes Risiko vor der Auslosung

A von M Einheiten stehen vor einer gleichverteilten Permutation unter
gemeinsamer Kontrolle. Jedes Fenster zieht 28 ohne Zurücklegen. Für b
kontrollierte Sitze gilt C(A,b) C(M−A,28−b) / C(M,28). Bedingt auf b ist
jede b-Teilmenge gleich wahrscheinlich. Die Funktion `risk` in
[unit_rotation.py](../../../src/omunta/v32/unit_rotation.py) gewichtet jeden
Regionalvektor mit dem Produkt seiner sieben Binomialkoeffizienten und prüft
die übrigen Unterzeichner mit der AQ7-Regel der Registry. Das Ereignis
b ≥ 8 umfasst jede statische Blockade und jede mögliche unehrliche Mehrheit
von 15, erzwingt aber keines von beiden. Zehn Sitze sind eine notwendige
Überlappungszahl für widersprüchliche Zertifikate, kein Konfliktbeweis.

| A von 700 | Statische Blockade je Wahl | Mindestens acht je Wahl | Zyklusobergrenze für mindestens acht |
|---:|---:|---:|---:|
| 14 | 3,256e−9 | 5,811e−9 | 5,811e−7 |
| 35 | 1,525e−5 | 2,614e−5 | 0,002615 |
| 70 | 0,002543 | 0,004057 | 0,405745 |
| 105 | 0,030486 | 0,045083 | 1 |

Die Vereinigungsgrenze zählt min(Wahlen, M/7) verschiedene Fenster und wird
bei eins gedeckelt. Für Beispielbudgets 1 %, 0,1 %, 0,01 %, 0,001 % ist das
größte A innerhalb dieser Grenze jeweils 41, 31, 23, 18. Eine zusätzliche
kontrollierte Einheit kann die Zahl kontrollierter Sitze nur erhöhen oder
gleich lassen. Beide Seiten prüft `python -m pytest tests/v32/test_unit_rotation.py`.
Die Budgets sind Beispiele. Bei 35 Einheiten und Neuauslosung in jeder der
157.788 Wahlen liefert die Vereinigungsgrenze nur eins. Ein vorhersehbarer
Zyklus erleichtert gezielte Störungen. Adaptive Übernahme, wechselnde
Teilnahme und Seed-Wahl verletzen die Modellannahmen. Die Zahlen gelten
nicht für den laufenden PoCC-Wahlpfad.

## 13. Bedingte Prüfung eines strikten Registry-Zustands

`omunta.audit.sybil.audit_control(registry, config_digest, control_by_key, max_colluding)`
erwartet eine vertrauenswürdige Registry, den bei der Kontrollprüfung erfassten
Konfigurationsdigest und für jeden zugelassenen öffentlichen Schlüssel eine
extern geprüfte Kontrollgruppe. Unvollständige Belege vor dem Aufruf ablehnen.
Die Funktion prüft Abdeckung und Konfigurationsstand. Sie kann weder Angaben
beglaubigen noch einen Verkauf der Kontrolle erkennen. Sie liefert getrennte
hinreichende Bedingungen für statische Verfügbarkeit, ehrliche Quorenschnittmenge
und ehrliche Mehrheit in jeder möglichen Prüferzuweisung. Bei falsch reicht
die Schranke nicht aus. Nach jeder Änderung erneut prüfen. Keine automatische
Zulassungsregel oder Vorhersage künftiger Wahlen. Siehe `tests/v32/test_sybil_audit.py`.

## 14. Docker-TCP-Messung und Registry-Wiedergabe

Im Checkout mit Docker sowie den Extras test und v31-lab ausführen.

```sh
python tools/v32/docker_probe.py > /tmp/omunta-rates.json &&
OMUNTA_DOCKER_RATES=/tmp/omunta-rates.json python -m pytest -q tests/v32/test_docker_probe.py
```

Ohne Variable verwendet der Test die [Messdaten](../../../research/v32/sybil/docker-rates.json).
Ein Sender und drei Empfänger teilen eine interne Docker-Bridge und die
monotone Host-Uhr. Jeder Empfänger prüft noncegebundene Inhalte und zählt
TCP-Nutzdaten nach vier Sekunden Vorlauf für 20 Sekunden. Der Sender
versetzt Schreibvorgänge um 10/60/150 ms mit 0–8 ms Schwankung auf
Anwendungsebene. Vier Identitäten haben feste Anteile von zusammen knapp
10 Mbit/s. Paketverlust, Kernel-Engpass und unabhängige WAN-Pfade fehlen.

Der Host spielt die dreifachen Einzelraten mit Laborsignaturen und k18-Belegen
in zwei Registrys ein. Die Empfänger signieren nicht für aktive Sitze.
Bei 8,4 Mbit/s vergeben beide eine Epocheneinheit. Bei 3,3 Mbit/s auf zwei
Strömen, sechs Sekunden Pause oder vorzeitigem Ende eines Stroms vergibt nur
das ursprüngliche Profil eine Einheit. Beide vergeben null je aufgeteilter
Identität. Das strikte Profil kann einen ehrlichen gestörten Anschluss
abweisen. Geprüft ist eine Epoche vor Abschluss der Probezeit.

## 15. Strikte Fensterplanung (POCC-002b)

`omunta.v32.pocc_accounting.strict_window_plan` erhält strikte Genesisparameter,
nutzbare bit/s je zugelassenem Sitz und pro Gruppe (geforderte Einheiten,
zugewiesene Sitze). Bei k tatsächlichen Sitzen, m = floor(k/2)+1, u Einheiten
und T Sekunden benötigt jeder gleichmäßige Strom mindestens
ceil(T × ceil(u × B0 / m) / 8) Bytes. Jeder Sitz meldet das k-Fache der
abgerundeten eigenen Bitrate. Damit deckt die kleinste Mehrheit die Forderung.
Vor dem Vergleich mit dem Fensterbudget jedes Empfängers werden die Bytes
seiner Gruppen summiert.

Bei B0 = 5 Mbit/s, 20 s und 28 Empfängern mit je 1 Gbit/s benötigen drei
Prüfer jeweils 6.250.000 Bytes je Einheit. Das sind 400 Anteile je Empfänger,
höchstens floor(28 × 400 / 3) = 3.733 Einheiten. Bei 15 Prüfern sind es
je 1.562.500 Bytes, 1.600 Anteile und höchstens 2.986 Einheiten. Treffen alle
Gruppen dieselben Sitze, passen nur 400 bzw. 1.600. Die Planung setzt gleiche
Ströme, vollständige Meldungen und keinen Overhead voraus. Sie ist weder
Zulassungsregel noch WAN-Messung. Reproduktion mit
`python -m pytest tests/v32/test_pocc_accounting.py`.

## 16. POCC-002e – Wiederherstellung nach zertifiziertem Stichtag

**Nur Forschung.** Die aktuellen PoCC-Profile verwenden weiterhin Commit
und Reveal. Das [Experiment](../../../src/omunta/v32/beacon_lab.py)
repliziert Beiträge. Jeder Verwahrer kennt einen vollständigen Beitrag.
Es implementiert weder Schwellensignaturen noch verteilte Schlüsselerzeugung.
Eine unabhängige kryptografische Prüfung steht aus.

### Verfahren und Annahmen

Fest stehen 28 verschiedene öffentliche Schlüssel in zertifizierter
Regionsreihenfolge, Chain, Zielepoche und Vorgängerwert. Vorausgesetzt
sind insgesamt höchstens sieben fehlerhafte Sitze von der Verteilung bis
zur Öffnung, authentifizierte vertrauliche Kanäle, dauerhafte Speicherung,
unabhängiger ehrlicher Zufall, ein endgültiger Stichtag und rechtzeitige
Zustellung danach. Ehrliche Sitze signieren je Kontext höchstens eine
Fixierung, bewahren diese Entscheidung über Neustarts und öffnen erst nach
Zertifizierung. Das Modell simuliert Speicherung und Transport im Arbeitsspeicher.

1. Aufeinanderfolgende Sitze bilden Paare. Jede der 1.001 Kombinationen aus
   vier Paaren hat acht Verwahrer. Der erste Sitz verteilt privat einen
   frischen unabhängigen 32-Byte-Wert an seine Gruppe. Keine Wiederverwendung
   zwischen Gruppen oder Epochen.
2. Jeder Sitz signiert mit ML-DSA-65 eine Zeile domänengetrennter Bindungen an
   geprüfte und gespeicherte Werte. Der Kontext bindet die gesamte Besetzung.
   Nur acht identische Hashwerte bringen eine Gruppe in die sortierte Liste.
   Zeilen vor Aufnahme prüfen. Nach Finalisierung bleibt die Liste unverändert.
3. Vor jeder Freigabe prüft `certified_freeze` die Zeilen, die AQ7-Signaturen
   auf den Listenhash und ob sieben Sitze alle aufgenommenen Beiträge kennen
   könnten. In diesem Fall erfolgt keine Freigabe. `freeze` allein erzeugt
   nur einen Vorschlag. Ein Quorum allein genügt nicht.
4. Jeder Verwahrer darf öffnen. `recover` nur mit zertifizierter Liste
   aufrufen. Ungültige und doppelte Öffnungen werden ignoriert. In den Hash
   gehen Kontext und vollständige sortierte Liste aus Gruppen-IDs und Werten
   ein. Weder Fristablauf, Ersatzwert, Teilmenge, Signaturbytes noch Elternkopf
   verändern ihn. Bei einer Lücke gibt es kein Ergebnis. Keine Neuauslosung.

### Bedingte Sicherheitsargumente

* **Eindeutige Fixierung.** AQ7 verlangt mindestens 19 Stimmen. Zwei Quoren
  überschneiden sich in mindestens 19 + 19 − 28 = 10 Sitzen. Bei sieben
  fehlerhaften müssten mindestens drei ehrliche Sitze doppelt signieren.
  Das widerspricht der Signierregel bei fälschungssicheren Signaturen und
  kollisionsresistentem Hash.
* **Bindung nach dem Stichtag.** Zwei verschiedene vollständige Eingabelisten
  zu denselben zertifizierten Bindungen erfordern für mindestens einen Hash
  zwei gültige Öffnungen. Unter der Bindungsannahme für SHA3-256 ist dies
  praktisch ausgeschlossen. Reihenfolge und Wiederholung ändern nichts.
  Zurückhalten erzeugt auch bei Kenntnis des Ergebnisses keinen zweiten Wert.
* **Wiederherstellung.** Acht verschiedene Sitze quittieren jede aufgenommene
  Gruppe. Selbst bei sieben Ausfällen bleibt mindestens ein ehrlicher
  Verwahrer. Dessen Zustellung genügt je Gruppe. Acht Ausfälle in derselben
  Gruppe können die Ausgabe verhindern. Diese Aussage gilt nach Fixierung.
* **Geheimer Beitrag.** Sieben kompromittierte Sitze treffen höchstens sieben
  Paare. Selbst wenn alle Gruppen von drei weiteren Paaren wegfallen, bleiben
  vier unberührte Paare und damit eine rein ehrliche Gruppe. Bei beliebigen
  Auslassungen prüft die öffentliche Abdeckung alle möglichen Koalitionen.
  Ein Vertreter je Paar genügt wegen identischer Gruppenzugehörigkeit.
  Jede akzeptierte Liste enthält damit eine rein ehrliche Gruppe. Bei
  frischem Geheimnis, privater Zustellung und im Random-Oracle-Modell für
  getrennte Bindungs- und Ausgabedomänen muss die verborgene Eingabe für
  eine frühe Berechnung erraten werden. Das ist ein bedingtes Argument.
  Ein maschineller Post-Quanten-Beweis für Unvorhersagbarkeit oder
  Gleichverteilung liegt nicht vor.
* **Vor dem Stichtag.** Vier fehlende Zeilen aus verschiedenen Paaren lassen
  zehn Paare übrig. Sieben Sitze in sieben verbleibenden Paaren treffen
  jede übrige Vierergruppe von Paaren. Die konservative Prüfung verweigert
  dann die Freigabe. Auch weniger Netzfehler können Zeitannahmen verletzen.
  Sieben späte Ausfälle sind keine Garantie für sieben Ausfälle in allen Phasen.

Beim ersten Versuch mit 136 Gruppen genügte für das Scheitern der öffentlichen
Abdeckung bereits das Fehlen von Sitz 0. Version 2 benötigt mehr Daten.
Die [Tests](../../../tests/v32/test_beacon_lab.py) prüfen 1.184.040
Siebener-Fehlermengen und alle 1.001 Ausschlüsse von zehn Paaren. Z3 prüft
Abdeckung und Quorenschnitt. Weitere Tests behandeln signierte Fixierungen,
widersprüchliche Angaben, Reihenfolge, alten Kontext, Ausfälle und die
Ablehnung von Teilergebnissen.

### Paarvergleich

Mit den Extras research und test ausführen:
`python -m pytest -q tests/v32/test_beacon_lab.py tests/v32/test_pocc_beacon.py`
und `PYTHONPATH=src python tools/v32/pocc_recovery_check.py`.
Die [Ergebnisse](../../../research/v32/sybil/beacon-recovery.json) nutzen
die Belegung aus sybil.json (15,15 % kontrollierte Einheiten). Bei 500
Versuchen erzielt die Referenz 0,608 von vier Sitzen mit einem Seed und
0,956 bei freier Wahl aus zwei. Version 2 erzielt 0,576 mit allen Verwahrern
und 0,576 bei sieben schweigenden Sitzen. Alle 500 Wertepaare sind exakt
gleich. Die neuen Seeds unterscheiden sich von der Referenz. Nur innerhalb
eines Paars ist der Effekt des Zurückhaltens isoliert. Die größte codierte
Quittungsmenge umfasst 769.287 Bytes ohne private Verteilung, Stimmen zur
Fixierung, Öffnungen und Transport.

Der Versuch nutzt öffentliche synthetische Geheimnisse, vollständige
signierte Zeilen und simulierte verbleibende Speicher. Er prüft die
Wiederherstellung nach fester Fixierung. Separate Tests prüfen die
AQ7-Freigabe. Geheimhaltung ist damit nicht messbar. Vor einer Aktivierung
sind unabhängige Prüfung, vertrauliche Verteilung, dauerhafte Signier- und
Speicherzustände, zuverlässige Einigung, Neustart und Rekonfiguration nötig.
Frühe Verweigerung behandeln und unter realen Netzfehlern prüfen.
Der endgültige Loswert darf keinen vom Leiter wählbaren Elternkopf enthalten.

## 17. POCC-002g – sieben frühe Ausfälle

Version 3 ist ein getrenntes Modell mit 28 Sitzen. Zwei Hälften mit je
14 Sitzen bilden gleichzeitig 13 Paarungen nach dem Rundenturnierprinzip.
Jedes Paar innerhalb einer Hälfte kommt genau einmal vor. Pro Paarung
gibt es 1.001 Möglichkeiten, vier Paare zu wählen. Jede Achtergruppe
erhält vertraulich ein eigenes unabhängiges 32-Byte-Geheimnis, auch bei
wiederholter Zusammensetzung. Eine AQ7-Abstimmung bindet alle 13 geordneten
Listen mit getrennten Kontexten.

**Abdeckungsbeweis.** Entferne bis zu sieben fehlerhafte Sitze und sieben
beliebige hypothetische Beobachter. Wähle 14 der übrigen Sitze. Liegen
davon a in der ersten Hälfte, ergeben sich innerhalb der Hälften zusammen
C(a,2) + C(14−a,2) ≥ 42 Kanten. Höchstens drei Kanten pro Paarung ergäben
höchstens 39. Also enthält eine Paarung vier vollständige Paare außerhalb
beider Mengen. Ihr Beitrag ist enthalten, sofern alle rein ehrlichen Gruppen
rechtzeitig ihre Quittungen zustellen und die vereinbarte Liste sie aufnimmt.
In jeder Paarung bleiben bei sieben Ausfällen mindestens sieben Paare intakt.
Die hypothetischen Beobachter dienen der Abdeckungsprüfung. Das Fehlerbudget
beträgt insgesamt sieben statische Sitze. Vor der Freigabe prüft das Modell
die tatsächlichen Listen gegen alle 1.184.040 Siebenerkoalitionen.

**Eindeutigkeit und Wiederherstellung.** Zwei Zertifikate mit je mindestens
19 Stimmen haben bei fester Sitzliste mindestens zehn Sitze gemeinsam.
Bei höchstens sieben Fehlern müssten mindestens drei ehrliche Sitze doppelt
signieren. Der Laborwähler speichert vor der Signatur einen einzigen Hashwert
pro Kette, Epoche und Schlüssel. Er setzt ein einziges intaktes lokales
Journal je Schlüssel sowie festgelegte Sitzliste und Vorgänger voraus.
Acht übereinstimmende Quittungen je Gruppe garantieren mindestens einen
ehrlichen Verwahrer. Bei bindenden Commitments, authentischen Signaturen
und Kollisionsresistenz ergibt die geordnete vollständige Öffnung genau
einen Wert. Fehlende Daten verzögern die Ausgabe. Geteilte Stimmen können
die Einigung vor dem Zertifikat blockieren. Das Journal schützt weder vor
dem Zurücksetzen der Datenbank noch vor Schlüsselkopien.

**Nachweis.** `python -m pytest -qs tests/v32/test_beacon_pairs.py` prüft
mit Bitmengen und Symmetrie der Hälften alle 40.116.600 Teilmengen aus
14 Sitzen. Signierte Tests prüfen Wiederherstellung, Abstimmung nach
Wiederöffnen von SQLite und Ablehnung trotz AQ7-Quorum beim Ausfall der
Sitze 6 bis 13. Dann treffen die Sitze 17 bis 22 und 27 jede enthaltene
Gruppe. Die kodierten Quittungen benötigen bei Vollbesetzung 10.000.731
Bytes (größte Liste 769.287), im Test mit sieben frühen Ausfällen 5.617.016
Bytes (größte Liste 469.894). Jede Liste passt einzeln in eine Nachricht.
Stimmen, geheime Verteilung, Öffnungen und Transport sind ausgenommen.
Die 500 Versuche aus §16 gelten nur für Version 2.

Vorausgesetzt sind vertrauliche Verteilung, unabhängiger ehrlicher Zufall,
verbergende Commitments, dauerhafte Verwahrung und spätere Zustellung
ehrlicher Öffnungen. Die Tests belegen weder Fortschritt im Netz noch
Geheimhaltung, Betreiberunabhängigkeit oder Schutz bei adaptiven Fehlern.
Beide aktiven Profile behalten die in §16 beschriebene Wahlmöglichkeit.

## 18. SYBIL-001 – Wirtschaftliche Grenze

**Das Protokoll garantiert keine positiven Mindestausgaben je Identität.**
Ein zusätzlicher Schlüssel allein erhält keine Kapazität. Für eine
qualifizierte Einheit im strikten Standardprofil folgt aus §§9–11 eine
bedingte Ressourcenuntergrenze. Messen ehrliche Mehrheiten gleichzeitige,
getrennte Ströme, müssen in 177 von 180 Epochen jeweils mindestens
5.000.000 bit/s für 20 Sekunden belegt sein. Das ergibt mindestens
2.212.500.000 Nutzbytes. Die letzte Epoche muss ebenfalls zählen.
Die Menge gilt für ein gleitendes Fenster. Wer aufeinanderfolgende Fenster
addiert, zählt überlappenden Verkehr mehrfach.

Zwei Betreiber liefern dieselben signierten Nachweise. Einer mietet
Kapazität nach Verbrauch. Der andere hat noch freie Speicher-, Rechen-,
Strom- und Netzkapazität in einem Pauschalvertrag. Innerhalb des Kontingents
bleibt seine Rechnung bei einer weiteren qualifizierten Einheit gleich.
Beide verbrauchen reale Ressourcen und können unterschiedliche
Opportunitätskosten haben. Die Registry kennt keinen der Verträge. Auch
bei fehlerfreier Messung folgt keine positive Untergrenze für Geldzahlungen.

Schlüssel, Tickets, IP-Adressen und Regionen belegen keine unabhängigen
Menschen. In derselben Konfiguration mit 28 Sitzen kann ein Betreiber
bei getrennter Kontrolle einen Sitz oder bei gemeinsamer Kontrolle alle
28 Sitze halten. Der Konfigurationsdigest bleibt gleich. Die Aussagen über
Verfügbarkeit, Quorenschnittmenge und Prüfermehrheiten ändern sich alle.
Die Prüfung braucht externe Belege für gemeinsame Kontrolle.

`python -m pytest -q tests/v32/test_sybil_audit.py` prüft beide
Kontrollszenarien und die Qualifikationsgrenzen. Vor öffentlichem Betrieb
bleiben die Sitzregel, unabhängige Prüfung und WAN-Belege offen. Keines
der Profile garantiert Aufteilungsneutralität über Kohorten hinweg (§10).

## 19. SYBIL-002 – Sitzregel für eine geprüfte Liste

Für das isolierte Gremium mit 28 Sitzen gilt **höchstens ein gleichzeitiger
Sitz je geprüfter Kontrollgruppe**. Kapazität begründet die Zulassung.
Weitere Einheiten bringen keine zusätzlichen Amtszeiten. Damit entfallen
proportionale Auswahl und bedingungslose Vollbesetzung (§10). Die Regel
braucht eine externe Stelle oder ein Prüfverfahren, das gemeinsame Kontrolle
erkennt. Sie löst das Sybil-Problem für einen offenen, erlaubnisfreien Zugang
nicht.

Vor der ersten Wahl wird die vollständige unabhängig geprüfte Reihenfolge
mit einer qualifizierten Einheit und einem Signierschlüssel je Gruppe fixiert.
Keine Gruppierung nach Selbstauskunft, Adressen, Tickets oder Schlüsseln.
Ungeklärte Kontrolle ausschließen. Die Reihenfolge unabhängig von den
Bewerbungen veröffentlichen und authentisieren. Der Planer prüft Konsistenz.
Der SHA-256-Digest bindet die Warteliste. Er belegt weder Eigentum noch eine
unvoreingenommene Anfangsreihenfolge.

Bei N ≥ 42 Gruppen belegt Zeile r die Positionen (7r + j) modulo N für
Regionen j = 0…6. Wahl t nutzt Zeilen t bis t + 3 auf festen Plätzen r
modulo 4. Die 28 aufeinanderfolgenden Positionen sind verschieden. Bei jedem
Übergang wechseln genau sieben. Auch bei der folgenden Wahl kann eine
ausgeschiedene Zeile noch nicht zurückkehren, denn sechs Zeilen umfassen 42
verschiedene Positionen. Die Periode beträgt 4N / ggT(N, 28), weil sowohl
Listenversatz als auch Platzindex zurückkehren müssen. Jede Gruppe tritt
gleich häufig ein und bleibt vier Wahlperioden, auch über die Zyklusgrenze.

Nur synthetische Daten verwenden. Beide Eingaben sind JSON-Listen von
Tripeln mit den Kennungen für Gruppe, Einheit und öffentlichen Signierschlüssel
als Zeichenketten. Die erste Liste fixiert die Reihenfolge. Die zweite enthält
die erneut geprüften zugelassenen Nominierungen der jeweiligen Wahl.
Jede Kennung muss in ihrer Spalte eindeutig sein. Beispiel ab Projektwurzel:

```sh
python -c 'import json; print(json.dumps([[f"d{i}", f"u{i}", f"k{i}"] for i in range(43)]))' > frozen.json
PYTHONPATH=src python tools/v32/plan_control_rotation.py frozen.json frozen.json --election 0 --probers 15 --faults 7 > term0.json
PYTHONPATH=src python tools/v32/plan_control_rotation.py frozen.json frozen.json --election 1 --previous term0.json --probers 15 --faults 7 > term1.json
```

Das Beispiel nimmt unveränderte Zulassungen an. Vertrauenswürdigen Vorgänger
und tatsächliche Anzahl verschiedener zugewiesener Prüfer verwenden.
Absprachen und weitere Ausfälle zusammen zählen. Die statische Grenze liegt
bei sieben mit 15 Prüfern und bei einem mit drei Prüfern. Diese Grenze ist
eine Annahme. Fehlende Nominierungen oder ein unpassender Vorgänger stoppen
die Planung. Kein stiller Ersatz, Neustart oder Verlängern abgelaufener
Mandate. Wiederanlauf, Änderungen der Mitgliedschaft, unabhängige Prüfung und
zertifizierte Übergabe bleiben Voraussetzungen für den Betrieb. Das Werkzeug
signiert und übermittelt keine Konfiguration.

## 20. SYBIL-002 – Unbekannte Betreiber im Konsens

Bei unbekannter Kontrolle gilt die [globale Einheitenwahl](../PROTOCOL.md).
Abschnitt 19 ist ein Offline-Vergleich und liefert keine Konsenseingaben.
Das neue Genesis-Profil `v32-pocc-units` hebt die Kohortengrenze für die
Wahl auf. Jedes zugelassene Einzelplot-Ticket hat eine eigene Zulassung und
einen eigenen Signierschlüssel. Ein Betreiber kann mit mehreren qualifizierten
Einheiten mehrere Sitze gewinnen. Unqualifizierte Kandidaten füllen keine
Vakanzen.

Bei fester Kette, Zufallswert, Wahlnummer, angebotenen Sitzen und
qualifizierten Plot-IDs bleibt die Gewinnerreihenfolge bei jeder Änderung
der dahinterstehenden Eigentümerzuordnung identisch. Der Vergleich liest
diese Zuordnung nie. Bei gleichverteilter Rangfolge von N Einheiten gewinnt
eine unbekannte Koalition mit A Einheiten nach Linearität des Erwartungswerts
im Mittel kA/N der k neu vergebenen Sitze. Bei acht Einheiten für sieben
Plätze gewinnt jedes Paar mindestens einen Sitz und kann beide gewinnen.
Der Erwartungswert beträgt im Modell 1,75. Diese Aussage betrifft die
Neuvergabe und lässt sich nicht auf alle 28 laufenden Mandate übertragen.

Die Rechnung umfasst weder Änderungen der zugelassenen Plotmenge noch
vorgetäuschte Gutschriften, selektive Teilnahme oder Einfluss auf den Beacon.
Regionale Zulassungsgrenzen bleiben bestehen. Die frühere Begrenzung
gleichzeitiger Eintritte über Kohorten entfällt. Ein Betreiber mit allen
qualifizierten Ressourcen könnte langfristig das ganze Gremium kontrollieren.
Die statischen AQ7- und Prüfergrenzen setzen Schranken für fehlerhafte
**Sitze** voraus. Gemeinsame Kontrolle bleibt in Risikoszenarien unbekannt.
Weder der Offline-Nachweis noch eine behauptete Zahl unabhängiger Betreiber
ist Voraussetzung für diese Wahlen.
