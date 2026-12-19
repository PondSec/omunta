# Testbericht v0.32 (AQ7/PoCC)

## Baseline (Ausgangsstand f33c73a)

Sauberer Worktree, Python 3.13.18, pyca cryptography 50.0.1 (OpenSSL 4.0.2), System-libcrypto
OpenSSL 3.5 über `LD_LIBRARY_PATH=/tmp/openssl35/lib`: **1 700 bestanden, 0 fehlgeschlagen,
1 461,9 s**. Ein erster Lauf ohne OpenSSL 3.5 scheiterte an der Umgebung. Details:
`research/v32/baseline/`.

## Neue Tests (tests/v32, dieser Thread)

| Datei | Tests |
|---|---|
| test_aq7_math.py | 35 |
| test_aq7_profile.py | 14 |
| test_reconfig.py | 12 |
| test_pocc.py | 11 |
| test_heal_vault.py | 7 |
| test_consensus_view.py | 2 |
| test_heal_planner_scale.py (Ergänzung AQ7) | 5 |

## Endstand

Siehe Abschnitt „Endlauf“ unten. Er wird nach dem Merge nach `dev` eingetragen.

## Q7-003b · Wiederanlauf und Partition mit 28 Guardians

Jeder Versuch nutzt 28 getrennte Guardian-Prozesse und einen Full Node auf
Loopback. Die Knoten verwenden ML-DSA-65 und ML-KEM-768 über OpenSSL 3.5.7.
Die Rundenlänge beträgt 15 Sekunden. Die Basisläufe stammen aus `17d7e4f`.
Die anschließenden Pilotläufe verwenden die Startfreigabe aus `c66b3a3`.

| Versuch | Beobachtung |
|---|---|
| AQ7 und Q7 vor dem Fix | Fortschritt mit sieben Ausfällen im Muster `[3,3,1,0,0,0,0]`. Beide Netze hielten bei einem achten Ausfall auf Schritt 13. Nach Rückkehr eines Sitzes blieb Schritt 13 bis zum Ende der Beobachtung stehen. |
| AQ7-Neustart nach dem Fix | Der wiederkehrende Sitz öffnete seine Signaturfreigabe nach 8,573 s. Die 22 laufenden Prozesse zertifizierten anschließend weiter und meldeten bis zum geprüften Schritt 26 denselben Verlauf. Die alte Messroutine lieferte für die Wiederanlaufzeit keinen belastbaren Messpunkt. |
| AQ7-Partition nach dem Fix | Die Probe schloss 210 TLS-Streams zwischen zwei Gruppen mit je 14 Guardians. Beide Gruppen blieben auf Schritt 17. 21,74 s nach Freigabe der Verbindungen war das Netz über Schritt 17 hinaus, mit übereinstimmender zertifizierter Historie bis Schritt 19. |

In beiden Basisläufen war der zurückgekehrte Sitz mit 21 Peers verbunden und
hatte 20 frische Sitzmeldungen. Das regionale Quorum der anderen Sitze reichte
für seine Signaturfreigabe nicht aus. Genau dieser Sitz fehlte dem Netz, um
das Quorum wieder zu erreichen. In der Stichprobe stiegen die Views an, ohne
dass der gesperrte Sitz abstimmen konnte. Bei einem intakten Ledger zählt die
Startfreigabe jetzt den eigenen berechtigten Sitz mit. Die Zielhöhe stammt
weiterhin ausschließlich aus authentifizierten Peer-Meldungen. Die Prüfung
des Signaturjournals, die Regeln nach Ledgerverlust und die Quoren für Stimmen
und Zertifikate bleiben wirksam.

Ein erster Wiederholungslauf unter paralleler CPU-Last wurde wegen fehlender
API-Stichproben abgebrochen. Auf `9c70f94` liefen die beiden Profile anschließend
nacheinander. Je Profil kam derselbe Sitz dreimal zurück. Jede Wiederholung
begann mit einem dokumentierten Halt und prüfte den vollständigen gemeinsamen
Verlauf aller laufenden Prozesse nach dem Neustart.

| Profil | Wiederanlauf in Versuchsreihenfolge (s) | Median (s) | Startfreigabe (s) | Wiedervereinigung 14/14 (s) |
|---|---:|---:|---:|---:|
| `v28-q7` | 167,9 / 293,9 / 19,3 | 167,9 | 8,478–8,515 | 13,14 |
| `v32-adaptive-q7` | 169,3 / 42,3 / 24,3 | 42,3 | 8,309–8,384 | 9,19 |

Alle sechs Wiederanläufe lagen innerhalb der Messfrist von 360 s. Die
Signaturfreigabe war jeweils deutlich früher offen als das Netz wieder
zertifizierte. Die Werte hängen auch davon ab, wann ein erreichbarer Leader
ein gültiges View-Quorum sammeln kann. Drei Stichproben je Profil belegen
keinen generellen Laufzeitvorteil und keine WAN-Zeitgrenze. In beiden
Partitionsläufen blieb der gemeinsame Schritt während der Trennung stabil.
Die Prüfroutine fand weder dort noch nach Neustart oder Wiedervereinigung
abweichende zertifizierte Schritte.

[Pilotdaten](../../../research/v32/scaling/q7-recovery-pilots.json) ·
[Wiederholungsdaten](../../../research/v32/scaling/q7-recovery-repeats.json) ·
[Startregeln](../../v19/PROTOCOL.md#8-consensus)

Die Partitionssimulation hat bei AQ7 einen separaten Diagnosefehler ausgelöst.
Der bisherige Übergangsbericht fragte lokale Regionalschwellen für die
Dual-Regel ab. AQ7 meldet jetzt die Summe der fünf größten gedeckelten
Defizite und das erlaubte Budget. Regressionen prüfen die Haltemuster für
28 und 56 Sitze und den Wechsel über die Grenze bei Rückkehr eines Sitzes.
