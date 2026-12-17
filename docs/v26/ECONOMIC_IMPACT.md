# Wirtschaftliche Auswirkungen v0.26

Alle Beträge sind wertlose Testeinheiten in isolierten Forschungsnetzen.

## 1. Was sich nicht ändert

* Geldpolitik, Emissionsplan, Belohnungsformeln, Guardian-Anteil (60 %),
  Sperranteil (46 %), Sperrfrist (180 Tage), Reserveverpflichtungen von
  v0.25 – unverändert im Profil `v26-decentralized`.
* Keine Einzahlung, kein Stake, keine Stimme nach Vermögen. Die Reserve
  verändert die Auswahl nicht (`test_reserve_size_never_changes_the_v26_plan`).
* Bestehende Ansprüche älterer Profile: byte-identisch
  (`tests/v26/test_v26_compat.py`). Keine rückwirkende Änderung.

## 2. Was sich ändert

### 2.1 Wer Mandate (und damit Belohnungen) erhält

Unter FIFO erhält jedes Credential `n_r/M_r` der Amtszeit. Unter dem Cap
erhalten Mitglieder großer Kohorten weniger Amtszeit als Mitglieder kleiner
Kohorten (FAIRNESS_PROOFS §2). Wirtschaftliche Folge: Wer viele
Credentials gleichzeitig aufnehmen lässt, erhält pro Credential weniger
Mandatszeit. Das ist eine Bremse für zeitlich konzentrierte
Einschreibung, keine Bremse für über Zeit verteilte Einschreibung.

### 2.2 Wirtschaftlicher Vorteil zusätzlicher Identitäten (Ziel 3)

Eine Gruppe mit s Credentials, gleichmäßig über Kohorten verteilt, erhält
im Mittel `s·n/M` der Mandatszeit – linear in s. v0.26 begrenzt diesen
Vorteil nicht. Begrenzung bräuchte entweder Kosten pro Identität
(Mazorra Roig und Della Penna 2023 untersuchen genau diese Kosten von
Sybils für falschnamenresistente Mechanismen) oder eine Identitätsprüfung.
Status OPEN.

### 2.3 Reserve und ESI

* Die Reserve rotiert mit den Mandaten. Bei Pool M hält die aktive
  Koalition etwa `n/M` des gesperrten Bestands (Registry-Messung 0,3157
  gegen 0,25 bei n/M = 1/4, [ESI_RECONCILIATION.md](ESI_RECONCILIATION.md)).
* CONSERVATIVE-ESI für `v26-decentralized` nutzt `V_dynamic`, also
  kleinere, aber nur auf A1 gestützte Werte. Labor 4 Guardians:
  149,19 → 74,60.
* Der Cap selbst ändert R, P, V oder G nicht direkt. Indirekt verkleinert
  er die Zahl der Sitze, die eine zeitlich konzentrierte Gruppe hält, und
  damit ihre Chance, A1 zu verletzen.

### 2.4 Übergangsmandate

Bleibt ein Slot unbesetzt, behält der Amtsinhaber das Mandat und die
Belohnung (wie in v0.24 bei fehlendem Nachfolger; `transitional_reward_percent`
unverändert). Gründer können so länger im Amt bleiben, wenn K-A3 verletzt
ist. Das ist sichtbar (`genesis_cohort_seats`, Halt-Grund), aber kein
Privileg im Regelwerk.

## 3. Kosten

Rechenaufwand des Caps pro Wahl: siehe [SCALING.md](SCALING.md). Keine
zusätzlichen Nachrichten, Signaturen oder Speicherfelder außer den zwei
Genesis-Parametern.
