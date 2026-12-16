# Dynamische Reservebindung (Profil `v25-secure`)

Code: `src/omunta/core/reserve.py` (Konsens), Einbindung in
`core/registry.py` und `ocgp/state.py`, unabhängige Nachrechnung in
`src/omunta/audit/reserve.py`. Alle Beträge sind ganzzahlige Atome; es gibt
keine Gleitkommazahl im Konsens. Status: **IMPLEMENTED, TESTED**.

## 1. Problem (Befund aus v0.24)

Die 46-%-Reserve eines Guardians reift in Buckets nach `lock_rounds`. Ein
Bucket konnte zwischen einer betrügerischen Signatur und der Verurteilung
frei werden, und dieselbe Reserve galt gleichzeitig für beliebig viele
Signaturen als Sicherheit. Für rotierte Mitglieder setzt v0.24 zwar
`exit_until`, die Freigabe prüft es aber nur für `RETIRED`/`EVICTED`.

## 2. Begriffe und Bilanz

| Größe | Definition | Feld |
|---|---|---|
| Total earned | alle gutgeschriebenen Vergütungen | `ops[op].earned` |
| Available balance | sofort verfügbarer Anteil (54 %) + gereifte Freigaben | `ops[op].available` |
| Locked reserve | gesperrte Reserve | `ops[op].locked` = Σ `maturities` |
| Obligation-bound reserve | Summe offener Verpflichtungen | `reserve.bound[op]` |
| Unallocated reserve | `locked − bound` | berechnet |
| Pending release | gereifte Buckets, die wegen Bindung noch warten | Buckets mit Reife ≤ Runde |
| Finalized release | tatsächlich freigegebene, gereifte Reserve | `counters.matured_atoms` |
| Confiscated reserve | nach Verurteilung beschlagnahmt | `ops[op].penalty`, `counters.confiscated_atoms` |
| Recycled reserve | aus dem Recycling-Pool wieder ausgezahlt | Recycling-Zähler v0.23 |

Invarianten (in jedem Schritt geprüft, `ReserveBook.check`,
`Registry.check_invariants`):

* `0 ≤ bound[op] ≤ locked[op]` – keine negative Reserve, keine Bindung
  über die gesperrte Reserve hinaus.
* `bound` ist genau die Summe der offenen Verpflichtungen (Index-Konsistenz).
* `created_atoms = released_atoms + confiscated_atoms + Σ offen`,
  ebenso für Anzahlen – jede Verpflichtung wird genau einmal geschlossen.
* Kein offener Eintrag eines gebannten Betreibers.
* Die bestehende Geldmengeninvariante der Registry bleibt unverändert:
  Das Verpflichtungsbuch erzeugt, verschiebt und vernichtet keine Atome.

## 3. Verpflichtung

Felder (`OB_FIELDS`): `id`, `chain`, `op` (Credential-ID), `generation`
(Mandatszähler des OCGP-Mitglieds), `object` (referenziertes Prüfobjekt),
`amount`, `epoch`, `created` (Runde), `step`, `earliest_release`,
`deadline` (Ende der Beweisfrist), `status`, `version` ("0.25").

* `epoch = rounds // L` mit `L = obligation_rounds` (normativ 288 Runden
  = 1 Tag).
* `deadline = (epoch + 1)·L + W` mit `W = evidence_window` (normativ 288);
  `earliest_release = deadline + 1`.
* `object = H(PROTOCOL, DOMAIN, "signatures", chain, op, epoch, version,
  head)`: Die Verpflichtung deckt **alle Signaturen** dieses Credentials in
  der Epoche, verankert am Registry-Kopf und der Konfigurationsversion.
* `id = H(PROTOCOL, DOMAIN, "id", chain, op, epoch, generation, step)`;
  doppelte IDs werden abgelehnt.

## 4. Zustandsautomat

```
            create (Epochenbeginn / Aktivierung)
  (kein Eintrag) ───────────────────────────────▶ open
                                                   │
             deadline < Runde (finalize)           │  zertifizierte Verurteilung (_ban)
                ┌──────────────────────────────────┴───────────────┐
                ▼                                                  ▼
            released                                         confiscated
       (endgültig, unveränderlich)                     (endgültig, unveränderlich)
```

Ablauf eines Registry-Rundenschritts (deterministische Reihenfolge):

1. `finalize`: alle offenen Verpflichtungen mit `deadline < rounds` werden
   `released`.
2. Reifung: Jeder fällige Bucket wird nur bis `locked − bound` freigegeben,
   sortiert nach ganzzahligem Reifeschlüssel. Der Rest bleibt gesperrt
   („pending release“, Zähler `deferred_releases`).
3. Vergütung und Sperre wie v0.24.
4. OCGP-Runde (Wahl, Handover).
5. `on_round`: an jeder Epochengrenze erhält jeder aktive Sitzinhaber in
   Geometriereihenfolge eine Verpflichtung über seine **gesamte
   ungebundene** Reserve. Beim Handover bekommt das neue Mitglied sofort
   eine Verpflichtung für den Rest der Epoche (`on_activation`).

Verurteilung (`Registry._ban`): `reserve.confiscate` schließt alle offenen
Verpflichtungen des Betreibers als `confiscated`, danach beschlagnahmt die
Registry wie bisher die ganze gesperrte Reserve in den Recycling-Pool.

Geschlossene Verpflichtungen fließen in einen Hash-Akkumulator `acc` und in
eine auf 64 Einträge begrenzte Liste `recent` (keine unbeschränkt
wachsenden Listen). Offene Verpflichtungen gibt es je Credential höchstens
⌈W/L⌉ + 2 aus Epochengrenzen, plus eine je Aktivierung in der Epoche.

## 5. Eigenschaften und wie sie belegt sind

| Anforderung | Umsetzung | Beleg |
|---|---|---|
| keine Mehrfachanrechnung | Betrag = `locked − bound` zum Erstellungszeitpunkt | `test_epoch_obligations_are_exclusive_and_cover_every_active_guardian` |
| atomar | Teil desselben zertifizierten Registry-Schritts; der Zustand wird nur aus dauerhaft gespeicherten Schritten abgeleitet | Registry-Architektur v0.19+, `test_obligations_survive_restart_and_replay_identically` |
| Neustart / Replay | Zustand wird aus zertifizierten Schritten neu berechnet | `tests/v25/test_persistence.py` (echte NodeLogic, SQLite, Neustart, gleicher State-Root) |
| deterministisch über Knoten | nur ganzzahlige, sortierte Operationen | `test_registry_replay_is_deterministic_across_nodes`, 168 Versuche mit Prüfung aller Knoten |
| Guardian-Wechsel | Verpflichtung hängt am Credential, nicht am Sitz | `test_handover_keeps_old_obligations_and_binds_the_new_mandate`, `test_evidence_after_handover_still_confiscates_the_old_mandate`, Gruppe C |
| Schlüsselwechsel / Austritt | `op` ist die Credential-ID; Status ändert offene Einträge nicht | Code, Auditor |
| Freigabe erst nach Sperrfrist **und** Beweisfrist | Reifung begrenzt auf `locked − bound` | `test_matured_reserve_waits_for_the_proof_deadline`, `test_no_release_before_deadline_per_operator` |
| keine doppelte Freigabe/Beschlagnahme | `_close` verlangt `open` | `test_conviction_confiscates_bound_reserve_once` |
| Unbeteiligte unberührt | nur Einträge des verurteilten `op` | `test_other_guardians_are_untouched_by_a_conviction`, Kriterium 7 in 168 Versuchen |
| historische Ansprüche unverändert | v24-Profile ohne Buch; Felder nicht auf dem Draht | `test_compat.py` (v24-Historie byte-identisch), `test_old_profiles_have_no_reserve_book` |
| unabhängig prüfbar | `audit/reserve.py` rechnet Verpflichtungen aus den Rohdaten nach | `test_random_histories_conserve_money_and_match_the_auditor` (Hypothesis) |
| keine Stimmgewichtung | kein Konsenspfad liest die Reserve außer der Freigaberegel | `test_reserve_size_never_changes_seats_quorum_or_rotation_order` |

## 6. Welche Verpflichtungen sind wirtschaftlich wirksam?

| Verhalten | objektiv beweisbar? | in v0.25 sanktioniert |
|---|---|---|
| widersprüchliche endgültige Signaturen (Equivocation, Commit-Konflikt) | ja, zwei Signaturen desselben Schlüssels | **ja** (No Mercy, seit v0.19) |
| Zertifizierung eines ungültigen Zustands | nur mit vollständigem Replay; Beweis wäre der Zustand selbst | nein – ehrliche Knoten lehnen ab, Beweisformat fehlt |
| widersprüchliche Zustandsbestätigungen | ja, wenn signiert und auf dieselbe Höhe bezogen | ja, soweit als Vote-Konflikt kodiert |
| falsche Leistungsnachweise (Service-Pool) | teilweise; Lieferquittungen v24 | nein – nur Vergütung entfällt |
| Verletzung von Mandatsregeln | Regeln sind deterministisch; Verstöße werden abgelehnt, nicht bestraft | nein |
| Ausfall, Verzögerung, Verbindungsabbruch, fehlende Daten | nicht vom Fehlverhalten unterscheidbar | **nein** (bewusst) |
| mehrdeutiges Verhalten, Verdacht, Mehrheit von Behauptungen | nein | **nein** |

Transaktionsvolumen ist nicht der Betrugsgewinn: Eine Equivocation kann
höchstens die Werte gefährden, die zwischen den widersprüchlichen Zweigen
doppelt ausgegeben werden. G ist deshalb vom Betrachter anzugeben. Normale
Transaktionen werden nicht einzeln besichert; das Buch arbeitet
epochenweise und braucht keine Operation pro Transaktion. Durchsatz und
Konsensfortschritt sind unverändert (gleiche Nachrichten, gleiche
Signaturen, siehe TEST_REPORT); Liquidität: höchstens Epoche +
Beweisfrist zusätzliche Wartezeit für gereifte Reserve.

## 7. Grenzen

* Gebunden wird nur, was zu Epochenbeginn ungebunden ist. In derselben
  Epoche neu verdiente Reserve deckt erst die nächste Epoche. Weil bis zu
  drei Epochen gleichzeitig offen sind, deckt die laufende Epoche bei
  L = W etwa ein Drittel der gesperrten Reserve. Das ist konservativ
  gegenüber Angriffen, die mehrere Epochen gleichzeitig ausnutzen.
* Die Bindung schützt nur, wenn ein Beweis bis `deadline` zertifiziert
  wird (A2, A3, A4 in MATHEMATICAL_MODEL).
* Mit beschleunigten Testparametern (Sperrfrist kürzer als L + W) treten
  viele verzögerte Freigaben auf (Prozesslabor: 28); mit normativen
  Parametern im Tagesmodell keine.
