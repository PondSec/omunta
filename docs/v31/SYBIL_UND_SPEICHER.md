# Omunta v0.31 · Speichertresor und Proof-of-Space-Tickets

Forschungsentwurf vom 17. Dezember 2026 · baut auf v0.30 (Proof of Continuous Service und regionale Verlosung) auf · Labor, keine Laufzeitfunktion

## Entscheidung

**Der verschlüsselte Speichertresor lohnt sich, aber als Markt und nicht als Sybil-Schutz.** Er schafft Nachfrage nach OMT und ein Gebührenbudget für Nodes nach den Halvings. Speicherverdienst darf aber kein Stimmgewicht erzeugen. Im Labor hat ein Uploader, der seine eigenen Nodes bezahlt, 140 von 140 Prüfungen für eine 64-MiB-Datei bestanden und dabei nur 7.232 Byte statt 94 MB gespeichert.

**Als Sybil-Schutz ohne PoW und PoS empfehlen wir Proof-of-Space-Tickets.** Sie bilden die Eintrittskarte in die regionale Guardian-Verlosung aus v0.30. Ein Ticket braucht vorab erzeugte Chia-Plots (chiapos), die fest an den Ticketschlüssel gebunden sind. Dazu kommt die Bandbreitenprobe aus v0.30 im gemeinsamen Prüffenster. Plots kann man weder selbst „kaufen“ noch aus einem Seed nachrechnen. Das ist der Unterschied zu Nutzerdaten.

**Was das nicht leistet:** Es erkennt keinen gemeinsamen Eigentümer. Wer zehnmal so viel Platte und Leitung hat, bekommt ungefähr zehnmal so viele Lose. Der Vorteil wächst also proportional, aber nicht überproportional. Das ist laut v0.30 §1.1 die bestmögliche Grenze für anonyme Teilnahme. Sicherheit entsteht erst durch viele ehrliche Haushalte.

**Ein Deckel pro Ticket hilft weniger als erhofft.** Ein Großbetreiber verteilt seinen Speicher einfach auf mehrere Tickets. Ein knapper Deckel (100 GiB) kappt dagegen auch ehrliche Haushalte und senkt so die Angriffskosten. Empfohlen wird ein großzügiger Deckel in Haushaltsgröße (1 bis 4 TiB, mit Felddaten zu kalibrieren). Er nimmt einem einzelnen Riesenspeicher die Übermacht, ohne normale Teilnehmer zu beschneiden.

Gemessen wurden Verschlüsselung, Aufteilung, Prüfungen, der Angriff, Versiegelung und chiapos-Plots bis k = 20 auf einem Rechner mit 4 Kernen. Haushaltsverteilung, Großbetreiber und Netzgrößen sind Annahmen. Es gibt keine Feldmessung und keinen Geldwert.

## 1. Der Tresor-Ablauf und was wir daran geändert haben

| Schritt | Vorschlag | Umsetzung im Labor |
|---|---|---|
| Verschlüsselung | ML-KEM-768 und symmetrische Nutzlast | ML-KEM-768 kapselt zum eigenen Schlüssel des Nutzers. HKDF-SHA3-256 erzeugt einen einmaligen Dateischlüssel, AES-256-GCM verschlüsselt Blöcke von 64 KiB mit Index und Kopf als Zusatzdaten. |
| 5+2-Aufteilung | Reed-Solomon in 7 Fragmente, SHA3-256 je Fragment | Systematisches Reed-Solomon über GF(256) mit Cauchy-Matrix. Alle 21 Kombinationen aus 5 von 7 Fragmenten rekonstruieren die Datei. |
| Anker | 7 Hashes, Dauer und Gebühr | **Geändert:** 7 SHA3-256-**Merkle-Wurzeln** statt einfacher Hashes. Mit einem einfachen Hash müsste ein Node für jede Prüfung das ganze Fragment senden. Die Transaktion umfasst rund 790 Byte, davon etwa 150 Byte für Besitzer und Kennung. |
| Auslieferung | 7 Nodes aus 7 Regionen | **Geändert:** Ein öffentlicher Beacon wählt die Nodes aus, nicht der Client. Selbst gewählte Regionen sind nicht beweisbar und gelten nur als Bezeichnung. |
| Dienstnachweise | Zufalls-Challenge schaltet Gebühr frei | Beacon wählt Blätter zu 4 KiB, der Node liefert Blätter und Merkle-Pfade. **Kein Verbrennen:** Jede Münze landet bei einem Node, der sie verdient hat, oder zurück beim Besitzer. |

Gemessen (research/v31/results/storage_pipeline.json):

| Datei | Verschlüsseln | Aufteilen und Merkle | Speicherbedarf | Wiederherstellung aus 5 Fragmenten | Prüfung mit 8 Blättern |
|---:|---:|---:|---:|---:|---:|
| 8 MiB | 17 ms | 100 ms | 1,40-fach | 40 ms | 0,12 ms Prüfzeit, 35 KB Antwort |
| 64 MiB | 118 ms | 809 ms | 1,40-fach | 363 ms | 0,15 ms Prüfzeit, 36 KB Antwort |

Weitere Punkte zum Ablauf:

* **Rechtsschutz durch Verschlüsselung** ist eine Rechtsfrage, die hier nicht geprüft wurde. Verschlüsselung verhindert Einsicht. Ob sie Betreiber rechtlich schützt, hängt vom Recht des jeweiligen Landes ab. Der Satz „schützt rechtlich“ sollte nicht ohne juristische Prüfung in Unterlagen stehen.
* **Quantensicherheit:** ML-KEM-768 und AES-256 gelten nach heutigem Stand als geeignet. Geht der ML-KEM-Schlüssel verloren, sind die Daten verloren. Der Tresor braucht deshalb ein Konzept zur Schlüsselsicherung.
* **5+2 verkraftet zwei Ausfälle** und ist für wichtige Dokumente zu knapp. Reparatur und die Wahl der Aufteilung stehen in Abschnitt 7.

## 2. Selbsthandel: Prüfungen bestehen ohne Speicher

Der Angreifer erzeugt seinen Klartext aus einem Seed und kennt den Dateischlüssel. Er lädt die Datei regulär hoch und behält danach nur Kopf, Schlüssel, Seed und die oberen Merkle-Ebenen. Bei einer Prüfung berechnet er nur den betroffenen Teilbaum neu (research/v31/results/generation_attack.json).

| Behaltene Ebene | Gespeichert | Ehrlich nötig | Anteil | Antwortzeit Median / Maximum | Bestanden |
|---:|---:|---:|---:|---:|---:|
| ab Höhe 4 | 93.696 B | 93,99 MB | 1,0 · 10⁻³ | 13 / 21 ms | 140 / 140 |
| ab Höhe 6 | 24.704 B | 93,99 MB | 2,6 · 10⁻⁴ | 41 / 84 ms | 140 / 140 |
| ab Höhe 8 | 7.232 B | 93,99 MB | 7,7 · 10⁻⁵ | 155 / 319 ms | 140 / 140 |

Die Frist aus v0.30 beträgt 5 Sekunden, die Antwort dauert hier höchstens 0,3 Sekunden. Gleichzeitig fließt die Gebühr zum Angreifer selbst zurück, Selbsthandel kostet ihn also nichts. Das ist unschädlich, solange der Tresor weder Stimmen noch Emission vergibt. Deshalb ist auch kein Verbrennen als Abschreckung nötig. **Folge:** Dienstnachweise im Tresor sind eine Abrechnung für Kunden, deren Daten man nicht kennt. Als Nachweis knapper Ressourcen taugen sie nicht. Wahlberechtigung, Guardian-Lose oder Emissionsanteile dürfen deshalb nicht daran hängen. Fremde Kunden bleiben durch die Beacon-Zuteilung geschützt: Ihre Fragmente landen bei zufälligen Nodes, die den Schlüssel nicht kennen.

## 3. Tresor-Speicher als Sybil-Gewicht mit Versiegelung?

Die Idee: Jeder Node speichert eine nur für ihn versiegelte Kopie (Proof of Replication). Dann hilft die Kenntnis des Klartexts allein nicht. Wir haben die einfachste Form gemessen, eine sequentielle Kette pro Node, bei der jedes Blatt vom vorherigen versiegelten Blatt abhängt (research/v31/results/toy_sealing.json).

| Aufwand pro Blatt | Ehrliches Versiegeln pro GiB | Prüffrist | Zusätzlich gespeichert vom Betrüger pro GiB |
|---:|---:|---:|---:|
| 0,03 ms | 7,5 s | 1 s | 239 B |
| 0,53 ms | 138 s | 1 s | 4,4 KB |
| 10 ms | 44 min | 1 s | 85 KB |
| 10 ms | 44 min | 5 s | 17 KB |

Selbst bei 44 Minuten Versiegelung pro GiB genügen dem Betrüger 85 KB je GiB an Zwischenständen. Eine Kette ist nicht tiefenrobust. Echte PoRep-Verfahren wie Filecoins SDR nutzen deshalb gestapelte tiefenrobuste Graphen. Das kostet pro Sektor sehr viel Rechenzeit und Arbeitsspeicher und ist für Heimrechner ungeeignet. **Vergleich:** Reine Plots erzeugt man einmal mit gewöhnlicher Hardware. Sie haben einen geprüften Sicherheitsbeweis und sind nicht durch Selbsthandel angreifbar. Wir empfehlen die Plots für den Sybil-Schutz und den Tresor als nützlichen Markt daneben. Nutzerdaten als Sybil-Gewicht bleiben eine offene Forschungsfrage („useful Proof of Space“).

## 4. Proof-of-Space-Tickets

Ablauf (src/omunta/research/space_tickets.py):

1. **Ticket und Plots.** Ein Ticket ist ein ML-DSA-Schlüssel. Jede Plot-ID ist SHA-256(Domäne, Ticketschlüssel, Plotnummer). Ein Plot zählt daher nur für genau ein Ticket. Ein für einen anderen Schlüssel erzeugter Plot wird abgewiesen. Produktiv gilt k ≥ 32, das sind rund 100 GiB pro Plot.
2. **Registrierung vor dem Zufall.** Ticket und Plots werden vor Beginn des 90-Tage-Fensters aus v0.30 eingetragen. Ein späteres Auswechseln erzeugt keinen neuen Nachweis. So kann niemand nach Kenntnis des Beacons Plots oder Schlüssel nachjustieren (Grinding).
3. **Epochen-Nachweis.** Pro Epoche leitet der Beacon R Challenges je Plot ab. Ein Plot liefert im Mittel etwa einen Beweis pro Challenge. Das Ticket besteht die Epoche mit mindestens der Hälfte der erwarteten Beweise. Bei R = 32 und mindestens 16 Beweisen fällt ein ehrlicher Ein-Plot-Teilnehmer mit 0,066 % Wahrscheinlichkeit durch Pech durch.
4. **Bandbreitenprobe aus v0.30** im gemeinsamen Prüffenster. Pro Ticket fallen 1,75 MiB in 5 Sekunden an. Damit kann ein Anschluss mit 1 Gbit/s höchstens 340 Tickets tragen, egal wie viel Platte dahinter steckt.
5. **Gewicht** = registrierter Platz, mindestens 100 GiB und höchstens der Deckel. **Verlosung** gewichtet ohne Zurücklegen, reproduzierbar aus dem Beacon, regional wie in v0.30. Jeder Sitz hat dieselbe Stimme.

Gemessen mit chiapos 2.0.12 (research/v31/results/pospace.json):

| k | Plotgröße | Plotten | Beweise je Challenge | Beweisen | Prüfen |
|---:|---:|---:|---:|---:|---:|
| 18 | 3,6 MB | 0,9 s | 0,84 | 3,8 ms | 0,09 ms |
| 19 | 8,0 MB | 1,5 s | 0,95 | 3,7 ms | 0,08 ms |
| 20 | 17,7 MB | 3,2 s | 1,17 | 4,8 ms | 0,10 ms |

Für einen Plot mit k = 32 ergeben sich nach der Größenformel rund 97,5 GiB. Dieser Wert ist hochgerechnet, nicht geplottet. Beweise für einen fremden Ticketschlüssel, für eine andere Epoche und doppelt eingereichte Beweise wurden alle abgewiesen.

**Bekannte Risiken:**

* **Rechenzeit gegen Speicher.** Bei einer einzelnen Tabelle lässt sich Speicher durch Rechenzeit ersetzen (Hellman). Deshalb wird die mehrstufige Chia-Konstruktion verwendet und keine eigene.
* **Plot-Kompression.** Im Chia-Umfeld gibt es komprimierte Plots, die Speicher gegen Rechenleistung tauschen. Kurze Fristen dämpfen das. Der verbleibende Vorteil muss vor einem Einsatz gemessen werden.
* **Zufallsquelle.** Commit-Reveal und Withholding aus v0.30 gelten unverändert.
* **Speicher ist wiederverwendbar.** Wer ohnehin leere Platten hat, zahlt wenig, Rechenzentren ebenfalls. Darin liegt die Chance für Haushalte und zugleich die Grenze des Schutzes.

## 5. Fairness: Wie viel Vorteil hat viel Speicher?

Annahme: 1.000 Haushalte mit freiem Speicher von 100 GiB (30 %), 250 GiB (30 %), 500 GiB (20 %), 1 TiB (15 %) und 4 TiB (5 %). Der Angreifer verteilt optimal auf so viele Tickets, wie sein Upload trägt, und füllt jedes bis zum Deckel. Die Tabelle zeigt seinen Gewichtsanteil (research/v31/results/cap_tradeoff.json).

| Deckel pro Ticket | 10 TiB, 1 Gbit/s | 100 TiB, 1 Gbit/s | 100 TiB, 10 Gbit/s | 1 PiB, 1 Gbit/s | 1 PiB, 10 Gbit/s |
|---:|---:|---:|---:|---:|---:|
| 100 GiB (alle gleich) | 9,3 % | 25,4 % | 50,6 % | 25,4 % | 77,3 % |
| 256 GiB | 4,7 % | 29,4 % | 32,9 % | 29,4 % | 80,7 % |
| 1 TiB | 2,4 % | 19,7 % | 19,7 % | 45,4 % | 71,5 % |
| kein Deckel | 1,7 % | 14,5 % | 14,5 % | 63,5 % | 63,5 % |

Die Wahrscheinlichkeit, mindestens 10 von 28 Guardian-Sitzen zu erhalten, wurde mit 1.000 simulierten Wahlen je Zeile ermittelt (fairness.json). Laut v0.30 §5 blockieren 10 Sitze jedes Q7-Muster, 8 oder 9 Sitze einige davon. Die Werte unterschätzen das Risiko also.

| Großbetreiber | Deckel | Tickets | Mindestens 10 von 28 Sitzen |
|---|---:|---:|---:|
| 100 TiB, 1 Gbit/s | kein | 340 | 0,2 % |
| 100 TiB, 1 Gbit/s | 1 TiB | 100 | 2,6 % |
| 100 TiB, 1 Gbit/s | 100 GiB | 340 | 16,4 % |
| 1 PiB, 1 Gbit/s | kein | 340 | 99,9 % |
| 1 PiB, 1 Gbit/s | 1 TiB | 340 | 89,5 % |
| 1 PiB, 1 Gbit/s | 100 GiB | 340 | 14,1 % |

**Was man daraus lernt:**

* Ein Deckel hilft nur gegen jemanden, der viel Platte, aber wenig Upload hat. Gegen alle anderen kappt er vor allem die ehrlichen Haushalte mit großen Platten.
* „Alle Tickets gleich“ ist am fairsten für kleine Teilnehmer, aber am billigsten anzugreifen. 34 TiB und 1 Gbit/s ergeben bereits 25 % des Gewichts.
* **Empfehlung:** Ein Deckel in Haushaltsgröße (1 bis 4 TiB) zusammen mit der Bandbreitenprobe pro Ticket. Damit zählt fast jeder normale Haushalt voll, und ein Einzelner mit sehr großem Speicher muss zusätzlich Leitung und Tickets kaufen.
* In jeder Variante sind 1.000 Haushalte zu wenige. Nach v0.30 §5 braucht es bei 340 Angreifer-Tickets mindestens rund 2.450 übrige gleichgewichtete Tickets für höchstens 1 % Blockaderisiko je Wahl. Für 0,1 % sind es rund 3.700.

## 6. Wie „richtig gut“ realistisch aussieht

Ohne Personenidentität ist die stärkste erreichbare Form eine Kombination mehrerer unabhängiger, pro Ticket nachgewiesener Ressourcen bei proportionalem Gewicht:

1. **Platz** über chiapos-Plots, gebunden an das Ticket.
2. **Leitung** über die gemeinsame Bandbreitenprobe aus v0.30.
3. **Zeit** über 90 Tage durchgehende Qualifikation vor der ersten Wahl. Ein Angreifer muss Platz und Leitung so lange vorhalten.
4. **Zufall** über Registrierung vor dem Beacon, regionale Verlosung und gleiche Stimmen pro Sitz.
5. **Trennung:** Tresorgebühren finanzieren Nodes, Plots wählen Guardians. Keine Umrechnung zwischen beiden.

Damit verdienen Fake-Nodes ohne Platte und Leitung nichts. Ein einzelner Riesenspeicher hat keinen Hebel ohne Leitung und Tickets. Der Vorteil großer Betreiber bleibt proportional zu den Ressourcen, die sie tatsächlich laufend bereitstellen. Haushalte stellen bereits vorhandene freie Platte und Leitung bereit, ihre Grenzkosten sind daher gering. Die verbleibende Schwelle hängt nur noch an der Zahl der ehrlichen Teilnehmer.

## 7. Tresor Ende-zu-Ende: Schlüsselsicherung, Reparatur, Abruf

Umgesetzt in src/omunta/research/vault.py, gemessen in research/v31/results/vault.json.

**Ein Geheimnis für alles.** Aus einem 32-Byte-Hauptgeheimnis werden per SHAKE-256 der ML-KEM-768-Schlüssel (Dokumente öffnen) und der ML-DSA-65-Schlüssel (Anker signieren und eigene Anker im Ledger wiederfinden) abgeleitet. Wer das Hauptgeheimnis hat, bekommt alles zurück. Wer es verliert, verliert alles.

**Zwei Sicherungswege:**

* **Papiercode:** 56 Zeichen Crockford-Base32 in Fünfergruppen, also ohne die leicht verwechselbaren Zeichen I, L, O und U. Eine 24-Bit-Prüfsumme erkennt Tippfehler. Groß- und Kleinschreibung sowie Leerzeichen sind egal.
* **3-von-5-Teilung (Shamir über GF(256)):** fünf Zettel mit je 64 Zeichen, zum Beispiel für Familie, Notar und Bankschließfach. Drei beliebige Zettel ergeben das Geheimnis, zwei verraten nichts darüber. Jede Teilung trägt eine zufällige Kennung, damit Zettel aus zwei verschiedenen Teilungen nicht unbemerkt vermischt werden.

**Reparatur.** Besteht ein Halter drei Prüfungen hintereinander nicht, wählt der Beacon einen Ersatz-Node in einer noch nicht genutzten Region. Der Ersatz holt sich k geprüfte Fragmente, baut das fehlende neu und muss dabei exakt die verankerte Merkle-Wurzel treffen. Reed-Solomon ist deterministisch, deshalb ändert sich der Anker nie. Im Ledger wird nur der Halterwechsel festgehalten. Nicht verdiente Prüfungsanteile wandern in die Reparaturreserve dieser Datei und bezahlen den Ersatz-Node. Nichts wird verbrannt.

**Abruf.** Beliebige k Fragmente, die zur Wurzel passen, genügen. Ein manipuliertes Fragment wird erkannt und übersprungen. Ausgelieferte Fragmente werden pro Node gezählt, als Grundlage für eine spätere Abrufvergütung.

**Gemessener Ablauf** (8 MiB, 60 simulierte Nodes in 24 Regionen): Datei speichern, Gerät „verloren“, mit 3 von 5 Zetteln wiederhergestellt. Dann fallen n−k Halter aus und werden repariert, danach fallen nochmals n−k aus. Die Datei kam trotzdem bitgenau zurück.

| Aufteilung | Speicherfaktor | Speichern | Reparatur von n−k Haltern | Abruf danach |
|---|---:|---:|---:|---:|
| 5 von 7 | 1,40 | 0,15 s | 2 Fragmente, 0,28 s | 0,08 s |
| 8 von 14 | 1,75 | 0,23 s | 6 Fragmente, 1,44 s | 0,16 s |

**Verlustwahrscheinlichkeit pro Jahr (Modell, exakte Markow-Kette).** Annahmen: Halter verlassen das Netz unabhängig und dauerhaft mit Rate d pro Tag. Jedes fehlende Fragment wird pro Tag mit Wahrscheinlichkeit 1/R repariert. Korrelierte Ausfälle wie Stromausfall oder ein Anbieter mit vielen Nodes sind nicht enthalten.

| Abgang pro Tag | Reparatur im Mittel | 5 von 7 | 5 von 9 | 8 von 14 | 10 von 16 |
|---:|---:|---:|---:|---:|---:|
| 0,1 % | 1 Tag | 1,3 · 10⁻⁵ | 4,6 · 10⁻¹¹ | 1,2 · 10⁻¹⁵ | 4,1 · 10⁻¹⁵ |
| 0,1 % | 3 Tage | 2,4 · 10⁻⁴ | 9,4 · 10⁻⁹ | 2,5 · 10⁻¹² | 8,1 · 10⁻¹² |
| 0,5 % | 1 Tag | 1,6 · 10⁻³ | 1,4 · 10⁻⁷ | 9,5 · 10⁻¹¹ | 3,1 · 10⁻¹⁰ |
| 0,5 % | 3 Tage | 2,7 · 10⁻² | 2,7 · 10⁻⁵ | 1,7 · 10⁻⁷ | 5,4 · 10⁻⁷ |
| 2 % | 1 Tag | 9,2 · 10⁻² | 1,4 · 10⁻⁴ | 1,4 · 10⁻⁶ | 4,6 · 10⁻⁶ |
| 2 % | 3 Tage | 7,1 · 10⁻¹ | 1,9 · 10⁻² | 1,6 · 10⁻³ | 4,8 · 10⁻³ |

**Empfehlung:** Für Dokumente 8 von 14 als Standard. Der Speicherfaktor ist 1,75 statt 1,4, das Verlustrisiko liegt in allen Zeilen um Größenordnungen unter 5+2. Bei 0,5 % Abgang pro Tag und 3 Tagen Reparatur verliert 5+2 rund 2,7 % der Dateien pro Jahr, 8 von 14 rund 0,00002 %. 5+2 bleibt als günstige Option für unwichtige Daten. Die Aufteilung steht im Anker, beide laufen im selben Netz. 8 von 14 braucht mindestens 14 Regionen mit Nodes.

**Bezahlung für Reparatur und Abruf.** Der Anker enthält drei zusätzliche Bedingungen. Standardmäßig fließen 10 % der Gebühr in eine Reparaturreserve. Jede gelungene Reparatur zahlt dem Ersatz-Node einen festen Betrag aus dieser Reserve. Für den Abruf gilt ein Preis pro *geprüftem* Fragment: Ein Node mit beschädigtem Fragment bekommt nichts. Nach Ablauf bekommt der Besitzer die ungenutzte Reserve und alle Rundungsreste zurück. Tests prüfen nach jeder Epoche und am Ende, dass Auszahlungen, offene Reserve, Treuhand und Rückzahlung zusammen genau die Gebühr ergeben. Damit wird keine einzige Münze verbrannt, auch nicht bei 0, 2 oder 6 ausgefallenen Haltern.

**Korrelierte Ausfälle (Modell).** Weil die Halter einer Datei in verschiedenen Regionen liegen, kostet ein Regionsausfall höchstens ein Fragment. Wenn ein Anteil p aller Regionen gleichzeitig dunkel ist, ist die Datei in dieser Zeit mit folgender Wahrscheinlichkeit nicht abrufbar (Daten gehen dabei nicht verloren):

| Regionen gleichzeitig aus | 5 von 7 | 5 von 9 | 8 von 14 | 10 von 16 |
|---:|---:|---:|---:|---:|
| 1 % | 3,4 · 10⁻⁵ | 1,2 · 10⁻⁸ | 3,2 · 10⁻¹¹ | 1,1 · 10⁻¹⁰ |
| 5 % | 3,8 · 10⁻³ | 3,3 · 10⁻⁵ | 2,0 · 10⁻⁶ | 6,0 · 10⁻⁶ |
| 10 % | 2,6 · 10⁻² | 8,9 · 10⁻⁴ | 1,8 · 10⁻⁴ | 5,0 · 10⁻⁴ |

**Der gefährlichere Fall ist ein Betreiber mit vielen Nodes, der auf einmal verschwindet.** Das ist das Sybil-Problem im Speicherteil. Regionen sind selbst angegeben, ein Betreiber kann also in allen „Regionen“ Nodes haben. Wahrscheinlichkeit, dass eine Datei dabei sofort verloren geht, also bevor eine Reparatur greifen kann:

| Anteil des Betreibers an allen Nodes | 5 von 7 | 5 von 9 | 8 von 14 | 10 von 16 |
|---:|---:|---:|---:|---:|
| 5 % | 3,8 · 10⁻³ | 3,3 · 10⁻⁵ | 2,0 · 10⁻⁶ | 6,0 · 10⁻⁶ |
| 10 % | 2,6 · 10⁻² | 8,9 · 10⁻⁴ | 1,8 · 10⁻⁴ | 5,0 · 10⁻⁴ |
| 20 % | 1,5 · 10⁻¹ | 2,0 · 10⁻² | 1,2 · 10⁻² | 2,7 · 10⁻² |
| 30 % | 3,5 · 10⁻¹ | 9,9 · 10⁻² | 9,3 · 10⁻² | 1,8 · 10⁻¹ |

Ab etwa 20 % Anteil eines einzigen Betreibers ist der Tresor für wichtige Dokumente nicht mehr verlässlich, egal welche Aufteilung gewählt wird. Gegenmittel, die ohne Identitäten funktionieren: Halter zusätzlich über die Proof-of-Space-Tickets aus Abschnitt 4 auswählen, sodass Nodes ohne eigene Plots keine Fragmente bekommen. Bei wichtigen Dateien zwei unabhängige Anker mit getrennter Zuteilung anlegen. Netzwerkdiagnose als Warnsignal, ohne automatische Strafe.

**Kommandozeile für das Labor** (`tools/v31/vault_cli.py`): `new` erzeugt einen Papiercode. `split` und `join` erzeugen die 3-von-5-Zettel und setzen sie wieder zusammen. `net-init`, `store`, `list`, `get`, `fail`, `epoch` und `status` betreiben ein simuliertes Netz in einem lokalen Ordner. Der Papiercode wird verdeckt eingegeben oder über `OMUNTA_VAULT_CODE` übergeben und nie auf die Platte geschrieben. Getestet wurde der Ablauf Code → Zettel → zurück → speichern → 6 Halter ausfallen lassen → 3 Epochen → Abruf bitgenau. Ein fremder Code sieht keine Dokumente, ein Tippfehler wird abgelehnt.

**Wallet-Seite „Tresor“** (`omunta-wallet`, nur bei entsperrter Wallet): Tresorschlüssel erzeugen und als Papiercode anzeigen (einmalig, druckbar), in t-von-n-Zettel aufteilen (2 bis 4 von 3 bis 7) und aus Zetteln wiederherstellen. Die Seite speichert nichts. Die Schlüsselfunktionen liegen in `src/omunta/research/vault_keys.py` (reines Python, ohne numpy). Geprüft mit `tests/v31/test_wallet_vault.py` gegen den echten Wallet-Prozess und mit einem Browserlauf (Deutsch Desktop, Englisch Mobil, keine JavaScript-Fehler, kein seitliches Scrollen).

**Noch offen:** Speichern und Abrufen über die Wallet-Seite. Das braucht einen echten Tresor-Dienst im Node, bisher gibt es nur das Labornetz. Ein Zeitlimit für Reparaturen. Die Metadaten Besitzer, Größe und Zeitpunkt bleiben sichtbar. Eine Variante mit wechselnder Besitzerkennung pro Datei ist möglich, erschwert aber das Wiederfinden. Die Halterauswahl über Proof-of-Space-Tickets ist noch nicht gebaut.

## 8. Nächste Schritte

* Plot mit k = 32 auf einem Heimrechner und auf einem Pi messen: Dauer, RAM, Strom.
* Komprimierte Plots gegen die Frist messen.
* Deckel und Untergrenze mit echten Felddaten zum freien Speicher kalibrieren.
* Gebührenkurve des Tresors mit Felddaten kalibrieren.
* Kombinierte Risikoauswertung mit den exakten Q7- und AGR-Musterzählungen aus v0.30 statt der Näherung „10 von 28“.

## Reproduktion

```
pip install -e '.[v31-lab]'
python3 -m pytest -q tests/v31
python3 research/v31/lab.py            # alle Teile, etwa 4 Minuten auf 4 Kernen
```
