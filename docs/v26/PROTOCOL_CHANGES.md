# Protokolländerungen v0.26

Alle Änderungen gelten nur im neuen, isolierten Profil
`v26-decentralized`. Alle älteren Profile (v19 … v25-secure) spielen
byte-identisch ab (`tests/v26/test_v26_compat.py`, vollständige Regression in
[TEST_REPORT.md](TEST_REPORT.md)). Keine Sicherheitsgrenze wurde erhöht
(MAX_SEATS = 64, MAX_WIRE, `admissions_per_election ≤ 16` unverändert).

## 1. Neues Profil `v26-decentralized`

* Basis: alle Regeln von `v25-secure` (Reserveverpflichtungen,
  bindende Amtszeiten, Abklingzeit, Räumung nur mit Lebendigkeitsreserve).
* Zwei neue Genesis-Felder (`core/params.py`, `V26_FIELDS`):

| Feld | Default | Bereich | Bedeutung |
|---|---|---|---|
| `cohort_rounds` | 2016 (7 Tage bei 300 s) | 1 … 518 400 | Länge einer Aufnahmekohorte in zertifizierten Runden |
| `cohort_seat_cap` | 1 | 1 … 64, und `< min_blocking` der Genesis-Geometrie | höchstens so viele Sitze pro Kohorte in jeder Konfiguration |

* Beide Felder gehen in den Genesis-Fingerabdruck ein
  (`test_parameters_are_bound_into_the_genesis_fingerprint`); andere
  Profile tragen sie nicht (`test_old_profiles_do_not_carry_cohort_fields`).
* CLI: `omunta devnet init --profile v26-decentralized --cohort-rounds N
  --cohort-seat-cap C` (`test_cli_builds_v26_genesis_with_pinned_cohort_parameters`).
* Genesis-Prüfung: `cohort_seat_cap < min_blocking_keys()`
  (`test_cap_must_stay_below_min_blocking`).

## 2. Konsensregel: Nachfolgerauswahl

`ocgp/selection.py` (neu) und `ocgp/state.py::Cooperative.plan`:

1. Kohorte `coh(x) = ⌊admitted(x) / cohort_rounds⌋`; `admitted` ist die
   zertifizierte Runde der ersten Aufnahme des Credentials.
2. Eine globale Zählung aktiver Sitze je Kohorte über alle Regionen.
3. Pro Region in fester Reihenfolge: Vakanzen, dann Pflichtwechsel, dann
   die `rotation_k` dienstältesten. Jeder Slot nimmt den FIFO-ersten
   Kandidaten (`queue_since`, Poolindex), dessen Kohorte nach dem Wechsel
   höchstens `cohort_seat_cap` Sitze hätte. Die Zählung wird sofort
   aktualisiert.
4. Kein zulässiger Kandidat → Amtsinhaber bleibt (Übergangsmandat,
   `overdue`). `plan.cohort_blocked` zählt solche Slots. Ändert die Wahl
   nichts, ist der Halt-Grund `cohort cap: no admissible successor`.
5. Die Reihenfolge der Halt-Felder (`election`, `reason`, `overdue`) ist
   unverändert, damit ältere Historien byte-identisch bleiben.

Keine Zufallsquelle, keine Uhrzeit, keine Gleitkommazahl.

## 3. Ökonomische Anzeige

`econ/view.py::security_view`: Für Registries mit Kohorten-Cap verwendet
die CONSERVATIVE-Kategorie `V_dynamic = (n − mnq)/n` und nennt beide
Schranken (`v_static`, Bound "dynamic (A1 only)"). v25-secure unverändert.

## 4. Neue Schnittstelle

`GET /v1/decentralization` (`node/api.py`, `econ/decentralization.py`).
Jede Zahl ist ein Objekt `{status, value, source}` mit Status aus
VERIFIED, MEASURED, SIMULATED, CONDITIONAL, UNKNOWN, INSUFFICIENT_DATA.
Inhalte: Sitze, Quorum und Regionen, ESI-Auswirkung (V-Schranken),
Rotation (Pool, Qualifizierte, Mandate pro Wahl, Generation = Zahl der
Übergaben, nächste Wahl/Snapshot, Halt, Übergangsmandate, aktuelle
Wartezeiten), Mandatsverteilung (Gini, HHI, nie gewählt – ab vier
Übergaben, sonst INSUFFICIENT_DATA), Kohorten (Cap, Sitze je Kohorte,
Genesis-Kohorte, Gruppenschranke K1 als CONDITIONAL), Konzentration
(Schlüssel, Credentials, Sitze VERIFIED; deklarierte Organisationen
CONDITIONAL; Betreiber UNKNOWN) und Simulationsergebnisse aus
`econ/data/decentralization-research.json` als SIMULATED.

## 5. Explorer

Neuer Bereich "Dezentralisierung / Decentralization"
(`#/decentralization`), Deutsch/Englisch, hell/dunkel, Desktop/Mobil. Kein
grünes Abzeichen auf dieser Seite: VERIFIED bezeichnet eine Registry-
Tatsache, keine Dezentralisierung. Keine Gesamt-Sicherheitsprozentzahl.

## 6. Audit

`audit/accounting.py`, `audit/cooperative.py`, `audit/reserve.py`
akzeptieren das neue Profil; die unabhängigen Prüfer rechnen dieselben
Regeln nach.

## 7. Forschungscode (kein Konsens)

`src/omunta/research/geom26.py`, `sortition26.py`, `trustcap26.py`,
`rotation26.py`; Werkzeuge in `tools/v26/`.
