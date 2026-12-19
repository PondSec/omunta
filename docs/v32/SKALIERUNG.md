# Größenlimits vor jeder Skalierung (SCALE-001)

Stand: 2026-12-18, Branch `dev`. Laufender Arbeitsstand: [TODO.md](../../TODO.md), IDs SCALE-001a–i.
Alle Zahlen sind mit echtem ML-DSA-65 gemessen oder aus dem Code hergeleitet; Reproduktion am Ende.

## 1. Ergebnis in Kürze

1. **Geometrie.** Klassisches Q7 verlangt 7 × 4 Sitze. Adaptive Q7 akzeptiert beim Anlegen auch größere
   Geometrien. Die Freigabe erfordert einen erfolgreichen Ende-zu-Ende-Lauf je Geometrie (SCALE-001g).
2. **Lieferbestätigungen:** Die bisherige Rechnung (5, 2, 1, 1, 0, 0 Aufgaben bei 28, 56, 84, 140, 196, 308 Sitzen)
   ist bestätigt, und zwar auch mit echten, kanonisch kodierten und signierten Nachrichten. Der Standard
   `full_task_limit = 4` ist nur bis 28 Sitze zulässig; die Genesis lehnt ihn ab 56 Sitzen ab.
3. **Schwerer als erwartet:** Schon **eine einzige Signaturliste** über alle Sitze belegt bei 308 Sitzen
   2.042.965 Byte, also 97,4 % des gesamten 2-MiB-Rahmens. Ab etwa 316 Sitzen passt ein vollständiges
   Zertifikat nicht mehr in eine Nachricht. Eine Lieferquittung mit nur der Mindestanzahl T = 206
   Bestätigungen braucht 1.373.201 Byte und damit mehr als den halben Rahmen, den die Genesis für Quittungen reserviert.
   Größere Geometrien brauchen daher ein Transportformat für **Zertifikate**, nicht nur für Quittungen.
4. **Heal-Planer:** Die vollständige Aufzählung ist durch ein exaktes Verfahren ersetzt (Abschnitt 4).
   7 × 44 dauert Millisekunden statt 45^7 = 373.669.453.125 Schritte.

## 2. Messung mit echten Nachrichten (SCALE-001b)

Werkzeug: [tools/v32/scale_limits.py](../../tools/v32/scale_limits.py), Ergebnis:
[research/v32/scale_limits.json](../../research/v32/scale_limits.json). Je Größe frische Wegwerfschlüssel;
die Quittung hat genau die Felder, die `core.rewards.delivery` prüft (`op`, `content`, `signature`,
`acknowledgments = [[seat, sig], …]`). T = N − ⌊(N−1)/3⌋.

| Sitze N | T | Quittung mit T Bestätigungen (Byte) | Quittung mit N Bestätigungen (Byte) | Quittungen je halbem Rahmen (T / N) | `delivery_task_bound` | Signaturliste mit N Einträgen (Byte) |
|---:|---:|---:|---:|---:|---:|---:|
| 28 | 19 | 132.830 | 192.527 | 7 / 5 | 5 | 185.725 |
| 56 | 38 | 258.857 | 378.251 | 4 / 2 | 2 | 371.449 |
| 84 | 57 | 384.884 | 563.975 | 2 / 1 | 1 | 557.173 |
| 140 | 94 | 630.305 | 935.423 | 1 / 1 | 1 | 928.621 |
| 196 | 131 | 875.726 | 1.306.871 | 1 / 0 | 0 | 1.300.069 |
| 308 | 206 | 1.373.201 | 2.049.767 | 0 / 0 | 0 | 2.042.965 |

Die analytische Schranke `(N+1)·(2·3309+144)+256` liegt in allen Fällen über dem Messwert
(`analytic_is_upper_bound_of_measurement = true`), ist also sicher. Ein Eintrag `[seat, sig]` kostet
rund 6.633 Byte, davon 6.618 Byte Hex-Signatur. Kompakte Sitzreferenzen (Bitmap statt Sitzname) sparen
deshalb höchstens etwa 0,2 % und lösen das Problem nicht.

## 3. Weitere feste Grenzen (SCALE-001d)

| Konstante | Fundstelle | Wert | Konflikt mit großen Geometrien |
|---|---|---:|---|
| `MAX_SEATS`, `MAX_REGIONS` | `core/quorum.py` | 64, 16 | 64 Sitze für die übrigen Regeln; Adaptive Q7 prüft seine eigene Form |
| `Q7_SHAPE`, `REGIONS`, `MAX_N` | `core/quorum.py`, `core/aq7.py` | Q7: 7 × 4; AQ7: 7 × n für n = 4, 8, …, 804 | Die geometrische Validierung lässt bis zu 5.628 Sitze zu. Betrieb und Rekonfiguration werden separat geprüft (SCALE-001g, Q7-003a). |
| `MAX_WIRE`, `MAX_FRAME`, `MAX_BODY` | `core/codec.py`, `node/transport.py`, `http.py` | 2 MiB | vollständiges Zertifikat ab ≈ 316 Sitzen zu groß |
| Genesis im Nachrichtencodec | `core/genesis.py` | 2 MiB | Der kanonische Fingerprint-Eingang mit echten Deklarationen misst 1.782.539 Byte bei 56, 2.673.093 bei 84, 3.563.711 bei 112 und 4.454.335 bei 140 Sitzen. AQ7 hasht dieselben Bytes je Deklaration, speichert große Genesis-Dateien zeilenweise und liefert bis zu 16 Deklarationen je API-Seite. |
| `DECLARATIONS_PER_PAGE` | `core/genesis.py` | 16 | Der Wallet-Abruf prüft den vollständigen gepinnten Fingerprint vor der Cache-Übernahme. |
| `MAX_ITEMS` | `core/codec.py` | 16.384 | unkritisch für Signaturlisten, aber Grenze für Registry-Listen |
| `MAX_TASKS`, `MAX_ROSTER` | `core/rewards.py` | 8, 64 | Rosterliste der Genesis höchstens 64 |
| `delivery_task_bound` | `core/rewards.py`, Prüfung in `core/genesis.py` | s. Tabelle | Standard 4 ab 56 Sitzen unzulässig |
| `MAX_SNAPSHOT` / `LIMIT` | `heal/manifest.py`, `heal/service.py` | 64 MiB | Jeder ausgegebene Coin steht mit eigenem Commit-Zertifikat im Snapshot (`ledger.coin_record`). Allein die Signaturliste mit T Einträgen misst 126.028 Byte bei 28 Sitzen und 1.366.399 Byte bei 308 Sitzen; damit passen höchstens 532 bzw. 49 Coin-Entscheidungen in 64 MiB, bevor Checkpoints verweigert werden (HEAL-001b, HEAL-001d) |
| `MAX_INDEXED_SNAPSHOT` | `heal/manifest.py` | 256 MiB | Versioniertes Merkle-Layout im dateibasierten Versuch. Der Live-Abruf verwendet das Layout mit 64 MiB (HEAL-001b). |
| `GEOMETRY`, `require_geometry` | `heal/manifest.py` | fest 7 × 4 (19/5/3) | Heal-Manifeste nur für 28 Sitze (HEAL-001e) |
| Schlüsseltabelle Snapshot | `snapshot.py` | 16.384 Schlüssel, 256 Zeilen je Konfiguration | bei vielen Konfigurationen prüfen |
| `MAX_BUFFER_PER_INSTANCE`, `MAX_BUFFER` | `consensus/engine.py` | 64, 8.192 | Allgemeiner Zukunftspuffer mit 64 Nachrichten je Instanz. Frühe signaturgeprüfte AQ7-Registry-COMMITs erhalten zusätzlich je Sitz einen Platz. Beide Pfade teilen die Gesamtgrenze von 8.192 (SCALE-001i). |
| `service_pool_max` | `core/params.py` | 1.024 (max. 65.536) | PAY-001c: Qualifikation nur bis 2.073 Mitglieder erreichbar |
| `VERIFY_CACHE_MAX` | `core/pq.py` | 65.536 | ausreichend |
| `MAX_PENDING_COIN_BYTES` | `node/logic.py` | 4 MiB | prüfen, sobald Zertifikate größer werden |
| `SEEN_MAX`, `BOOK_MAX` | `node/p2p.py` | 100.000, 2.000 | Adressbuch für > 2.000 Peers zu klein |

Wallet, Explorer und Operator-UI haben keine harte Sitzgrenze, zeigen aber Listen ohne Paginierung an
(UX-001).

Das Wallet setzt große Genesis-Dokumente aus der API-Antwort und den
Deklarationsseiten zusammen und prüft Signaturen sowie den gepinnten
Fingerprint vor der atomaren Dateiübernahme. Ein echter lokaler Daemon
ohne laufendes Guardian-Quorum lieferte eine 84-Sitze-Genesis. Download und
Prüfung dauerten im Einzelversuch 1,244 s. Die lokale Datei umfasste
2.681.011 Bytes.

## 4. Effizienter Heal-Planer (SCALE-001c)

`heal/geometry.py::plan_counts` bestimmt für eine Belegung (Kopien `c_r`, höchstens zurückgehaltene
`b_r` je Region) die schlechteste Zahl lesbarer Regionen über alle Online-Vektoren, die die Regel
akzeptiert. Bisher wurden alle `∏(n_r+1)` Vektoren aufgezählt.

**Satz.** Ist die Regel monoton (zusätzliche Unterzeichner machen aus Annahme nie Ablehnung), so genügt
es, je Region die zwei Werte `o_r ∈ {min(n_r, u_r), n_r}` mit `u_r = n_r − c_r + b_r` zu betrachten.

*Beweis.* Region r ist genau dann lesbar, wenn `o_r > u_r`. Das Lesbarkeitsbit ist eine monoton
steigende Stufenfunktion von `o_r`. Ersetzt man in einem akzeptierten Vektor `o_r` durch den größten
Wert mit demselben Bit, bleibt der Zielwert gleich, und die Annahme bleibt wegen der Monotonie erhalten.
Also wird das Minimum auf dem Gitter der zwei Werte angenommen. Für den Zeugen (lexikografisch kleinster
akzeptierter Vektor mit diesem Minimum) wird Stelle für Stelle der kleinste Wert gewählt, für den eine
akzeptierte Fortsetzung mit höchstens dem Minimum existiert; diese Existenz prüft dasselbe Argument auf
den restlichen Regionen exakt. □

Aufwand: höchstens `2^m` Annahmeprüfungen für das Minimum und `Σ(n_r+1)·2^(m−r−1)` für den Zeugen
(7 × 44: etwa 5.700). Monotonie der ausgelieferten Regeln `dual` und `q7` ist in
`tests/v32/test_heal_planner_scale.py` erschöpfend geprüft; Ergebnis und Zeuge sind für 7 × 4 (q7, dual)
und weitere Dual-Geometrien identisch zur Referenz `plan_counts_reference`. Für 7 × 44 und 7 × 120 mit
einem testinternen Modell der adaptiven Regel (nicht die Konsensregel; die gehört zu Q7-003) dauert ein
Plan 2 bzw. 9 ms. Eine künftige Regel muss monoton sein, sonst ist das Verfahren nicht anwendbar; der
Test `test_shipped_rules_are_monotone` ist dafür zu erweitern.

## 5. Entwurf: begrenztes Format für umfangreiche Belege (SCALE-001e)

Randbedingungen: keine Prüfung entfernen, keine pauschal höheren Limits, alle für die Entscheidung
nötigen Signaturen müssen vorliegen und geprüft sein, Vergütungssemantik bleibt („bezahlt wird nur eine
von einem Doppelquorum bestätigte Lieferung, höchstens einmal je Runde und Mitglied“). ML-DSA-65 hat
keine standardisierte Signaturaggregation; eigene Aggregation wäre ein eigenes Primitiv und ist ausgeschlossen.

| Variante | Größe je Runde bei 308 Sitzen, 4 Aufgaben | Bewertung |
|---|---:|---|
| A Status quo: jede Quittung trägt ihr eigenes Bestätigungsquorum | ≥ 4 × 1,37 MB | passt nicht |
| B Gemeinsamer signierter Stapel: Guardians bestätigen einmal die Merkle-Wurzel aller Lieferungen der Runde | 4 × 6,8 KB + 1,37 MB | spart Faktor 4, passt aber nicht in den halben Rahmen |
| C Kompakte Sitzreferenzen (Bitmap) | −0,2 % | wirkungslos |
| D Getrennt übertragene, verifizierbare Belege: Runde trägt nur Digest der Bestätigungsmenge; Belege werden als eigene, begrenzte Objekte verteilt und vor der Abstimmung vollständig geprüft | Runde: 4 × 6,8 KB + 32 B; Belege getrennt | passt; braucht Verfügbarkeitsregel |
| E Begrenzte Teilnachrichten für Zertifikate (Stückelung mit Index und Gesamtdigest) | je Teil ≤ 1 MiB | nötig für jedes Zertifikat ab ≈ 316 Sitzen |

**Empfehlung:** D für Lieferbestätigungen kombiniert mit B (eine Bestätigung pro Runde statt pro
Quittung) und E als allgemeiner Transport für Zertifikate. Regeln für das Forschungsprofil (SCALE-001f):

1. Ein Guardian stimmt für eine Runde nur, wenn er die Bestätigungsmenge zum Digest vollständig besitzt
   und jede Signatur geprüft hat (keine Entscheidung auf unvollständigen Belegen).
2. Teile tragen `(digest_gesamt, index, anzahl)`; `anzahl` ist durch die Geometrie nach oben begrenzt,
   Duplikate und fremde Indizes werden verworfen, die Reihenfolge der Rekonstruktion ist durch die
   Sitzreihenfolge festgelegt (deterministisch).
3. Speichergrenze: höchstens eine offene Rekonstruktion je Runde und Quelle; nach Ablauf der Runde wird
   verworfen; Wiederanlauf über erneute Anforderung per Digest.
4. Bindung an Genesis-Profil und Konfigurationsdigest wie bei Q7; alte Profile behalten ihre Bytes.

Offene Fragen, die die Implementierung beantworten muss: Verfügbarkeit, wenn eine Minderheit Belege
zurückhält (Liveness, nicht Safety), und Messung der zusätzlichen Runden-Latenz.

## 6. Reproduktion

```sh
PYTHONPATH=src python tools/v32/scale_limits.py --out research/v32/scale_limits.json
python -m pytest -q tests/v32/test_scale_limits.py tests/v32/test_heal_planner_scale.py
```

## 7. SCALE-001f · Getrennte Lieferbelege im AQ7-Labor

`python -m pytest -q tests/v32/test_delivery_batch.py tests/v32/test_cert_parts.py`

Die lokale Zuteilung aus zertifiziertem Zustand und die Betreiberliste sind
vertrauenswürdige Eingaben. Jeder Betreiber signiert weiterhin die ursprüngliche
Custody-Nachricht. Die Guardians prüfen alle Belege und bestätigen gemeinsam
die sortierte Liste einschließlich Signaturen, Chain, Epochensicht und Zuteilung.
Die Anzahl ist durch MAX_TASKS begrenzt. Das Labor prüft das vollständige
Zertifikat mit dem Transport aus SCALE-001h. Nur bestätigte Betreiber werden
zurückgegeben. Das Entfernen eines Eintrags erfordert eine neue Bestätigung.

Die Liste allein garantiert keine Aufnahme aller rechtzeitig gelieferten
Belege. Offen bleiben die Auswahl bei konkurrierenden Teilmengen, Datenabruf
bei Ausfall und die Registrierung eines eigenen Genesis-Profils. Ein
Labortest verwendet die Zuteilung aus zertifiziertem Registry-Zustand und
vergleicht Einzelquittungen mit dem gemeinsamen AQ7-Zertifikat bei voller
und teilweiser Lieferung. Die verifizierten Betreiber fließen über einen
Testadapter in dieselbe Registry-Abrechnung. Konten, Budget und Zustand
stimmen bytegenau überein. Ausgelassene Belege erhalten keine Zahlung.

Die für die Registry vorbereitete Domäne `OMUNTA/v32/registry/custody-batch/1`
bindet Genesis-Fingerabdruck, Digest der aktuellen AQ7-Konfiguration, Digest
der zertifizierten Zuteilung, Anzahl und Digest der Custody-Belege in
kanonischer Reihenfolge. Die Prüfung erwartet den Genesis-Fingerabdruck und
die Konfiguration aus lokalem Zustand. Die bisherige Epochensicht bleibt
eine eigene Labordomäne. Nur `v32-aq7-delivery-batch` akzeptiert das neue
Format in zertifizierten Registry-Runden. Es verwendet den AQ7-Parametersatz
und kann weiterhin Runden mit herkömmlichen Einzelbelegen verarbeiten.
Der unabhängige Reserveprüfer spielt die Vergütung aus beiden Belegformen
nach. Empfangene fertige Stapel können den bestehenden `full_delivery`-Pfad
nutzen. Pro Slot wird höchstens ein geprüfter Kandidat gehalten, für den
aktuellen und den unmittelbar nächsten Slot. SQLite speichert ihn bis zum
nächsten zertifizierten Registry-Schritt. Der Proposer kann einen Stapel
verwenden, wenn er alle lokal bekannten Einzelbelege des Slots abdeckt.
Im [Prozesslauf mit 28 Guardians und zwei Full Nodes](../../research/v32/scaling/process-delivery-batch.json)
wurden die zwei Fragmente und ihre gemeinsame Bestätigung aus der zertifizierten
Zuteilung mit den Wegwerfschlüsseln der Probe erzeugt. Die Probe reicht den
fertigen Beleg bei einem Full Node ein. Beide Lieferungen wurden in Schritt 1
zertifiziert und vergütet. Alle Prozesse stimmten im geprüften Verlauf überein,
die Geldmenge blieb erhalten. Der Stapel misst 199.270 Byte gegenüber
384.945 Byte für zwei Einzelbelege mit je denselben 28 Signaturgebern.
Reproduktion des Tests mit fertigem Beleg über
`python tools/v32/process_delivery_batch.py`.

Der Collector verarbeitet höchstens eine Signatur je Sitz und erzeugt beim
ersten Quorum einen kanonisch sortierten Stapel. Für jede Signatur aktualisiert
er einen von sieben Regionalzählern und wendet das AQ7-Prädikat an.

Für die automatische Erzeugung bietet der View-0-Leader seine beobachteten
Lieferungen in sortierter Form an. Andere Guardians bestätigen nur Belege
für Fragmente, die sie selbst gesehen und geprüft haben. Ein 30-Prozess-Lauf
zertifizierte auf diesem Weg beide Lieferungen bereits in Schritt 1.
Der [reproduzierbare automatische Lauf](../../research/v32/scaling/process-delivery-batch-automatic.json)
mit `python tools/v32/process_delivery_batch.py --automatic` bestätigte
19 Signaturen auf 139.591 Bytes und atomgenaue Geldmengenerhaltung.
Einzelbelege bleiben der Ersatzpfad. Bei einer rechtzeitigen ersten
Lieferung bleiben Einzelbestätigungen aus. Beim Neuversuch nach drei
Sekunden oder unmittelbar vor der Zertifizierungsrunde fordert der Full
Node Einzelbestätigungen an, falls er noch keinen Stapel hat. Bis zur
Stichprobe nach Schritt 1 zählten die Guardians im [Vergleich](../../research/v32/scaling/process-delivery-batch-fallback.json)
bei intaktem Koordinator null gesendete Einzelbestätigungen und bei
ausgefallenem Koordinator 54. Beide Läufe vergüteten zwei Lieferungen und
erhielten die Geldmenge. Teilnachrichten für größere Zertifikate stehen aus.

## 8. HEAL-001b · Dateibasierte Kodierung

`omunta.heal.stream.encode_file` kodiert eine stabile Snapshot-Datei in
ein neues Fragmentverzeichnis. Die Funktion verarbeitet je Zeile bis zu
4 KiB auf einmal und erzeugt dasselbe MSR- oder RS-Layout samt Digests wie
der bisherige speicherbasierte Codec. `restore_file` prüft fünf Dateien
gegen ein zuvor authentifiziertes Manifest. Der rekonstruierte Snapshot
ersetzt das Ziel per Umbenennung erst nach Prüfung des gesamten Digests.
Bei einem Fehler bleibt das bisherige Ziel erhalten. Vorhandene Fragmente
können beim erneuten Aufruf wiederverwendet werden.

`python -m pytest -q tests/heal/test_stream.py` vergleicht die Fragmentbytes
beider Codecs, rekonstruiert mehr als 64 MiB mit zwei fehlenden Regionen und
prüft Abbruch und beschädigte Fragmente. Der Node prüft beim Empfang die
Fragmentdatei gegen das attestierte Layout vor dem Austausch. Beim Versand
eines MSR-Helferstücks liest er höchstens einen Chunk.

Beim Wiederherstellen lädt der Node fünf Regionen in Dateien und berechnet
daraus die Snapshot-Datei in Streifen. Bei einem Neuversuch prüft er jedes
vorhandene Stück gegen das gewählte Layout und lädt nur fehlende oder
beschädigte Stücke erneut. Die rekonstruierte Datei wird nach Prüfung des
Gesamtdigests an den Staging-Import übergeben. Auf `17d7e4f` stellten acht
Guardians nach Löschen ihrer Ledger im 29-Prozess-Lauf je fünf Fragmente
wieder her. Die Teilnahme wurde 49,74 s nach dem Neustart freigegeben.
Der gemeinsame Ledgerzustand war nach 80,72 s erreicht.

Der Proposer serialisiert nun in eine Datei, kodiert die Fragmente in
Streifen und versendet sie chunkweise. Ein Bytevergleich prüft die
Snapshot-Datei, die sieben Fragmente und das signierte Layout gegen das
bestehende Format. Snapshot-Zustand und JSON-Dekodierung benötigen
weiterhin Speicher proportional zum Zustand. Für das bestehende
Peer-Format gilt weiterhin das 64-MiB-Limit.

## 9. SCALE-001i · Frühe Commit-Stimmen

Die Status-API gibt `future_buffer_peak` als höchsten gemessenen Belegungsstand
in Nachrichten und `future_buffer_dropped` als kumulierte Verwürfe seit
Prozessstart aus. Die Prozessprobe fasst die Werte der jeweils laufenden
Guardians je Phase zusammen. Ein voller Puffer legt für verworfene Nachrichten
keine Instanzen an. Die Obergrenzen von 64 und 8.192 Nachrichten gelten weiter.
Die Prozessprobe plant getrennte P2P- und API-Portbereiche auch für Netze
mit mehr als 95 Guardians. Der Planungstest deckt 112 Guardians und zwei
Full Nodes ab. Ein [Lauf mit 84 Guardians und einem Full Node](../../research/v32/scaling/process-aq7-84-startup.json)
startete alle 85 Daemons im gemeinsam genutzten Labor mit vier CPU-Kernen.
Nach Ablauf der Startfrist fehlten API-Stichproben. Beim letzten Blick in die
85 lokalen Ledger war kein Schritt zertifiziert. Die Probe wertet eine
verfehlte Startfrist jetzt unmittelbar als Fehler und beendet die Daemons
mit einer gemeinsamen Wartefrist. Eine Freigabe für diese Geometrie steht aus.

Eine [56-Sitze-Probe](../../research/v32/scaling/process-aq7-56-startup.json)
auf `586f797` hatte bei der Stichprobe auf allen 57 Ledgern einen
zertifizierten Schritt. Die für den Vergleich geforderten drei Schritte
wurden im Startfenster von 600 Sekunden nicht erreicht. Beide Messungen
liefen auf einem gemeinsam genutzten Laborrechner.

Der AQ7-Collector erhält im Test alle gültig signierten Commit-Stimmen,
bevor sein lokaler Kontext für die Instanz verfügbar wird. Bei 56 Sitzen
gehen alle Stimmen in den Puffer und das Zertifikat entsteht beim Leeren
des Puffers. Bei 84 Sitzen bleiben nur 64 Stimmen im Puffer, reichen im
gemessenen Eingangsablauf jedoch aus. Bei 112 Sitzen bleiben ebenfalls
64 Stimmen, unter der flachen Schwelle von 75. Ein Zertifikat entstand
erst nach erneuter Zustellung weiterer Stimmen. Dies war der Ausgangszustand
vor dem sitzgebundenen Puffer für frühe AQ7-Registry-COMMIT-Stimmen.

Der Collector speichert nun je berechtigtem Sitz höchstens eine früh
eingegangene, gültig signierte COMMIT-Stimme in der aktuellen Konfiguration.
Identische Wiederholungen benötigen keinen Platz. Der simulierte Host
finalisiert nach Freigabe des Kontexts bei 56, 84 und 112 Sitzen. Die
8.192-Gesamtgrenze und das reguläre Quorum gelten weiter.
Überholte Instanzen geben ihre Einträge beim nächsten Konsenstakt frei.

`python -m pytest -q tests/v32/test_future_votes.py` führt diese Fälle
mit der echten Konsensmaschine und einem simulierten Host aus. Die
Ende-zu-Ende-Latenz hängt zusätzlich von der Zustellung zwischen Peers ab.

Der Wiederholungslauf auf `173bbfd` verwendete die indizierte
Zuweisung und verarbeitete 20 echte Bestätigungen in einem Stapel mit
146.222 Byte. Die Registry vergütete zwei Lieferungen.
[Rohdaten](../../research/v32/scaling/process-delivery-batch-indexed-assignment.json)
