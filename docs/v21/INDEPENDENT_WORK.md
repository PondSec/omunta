# Was lässt sich beweisen?

Kopierbare Eingaben und eine vollständige gültige Antwort lassen einem Beobachter
zwei ununterscheidbare Abläufe. Der Schlüsselinhaber kann selbst rechnen oder die
Antwort vor dem Commitment von einem Dritten beziehen. In beiden Fällen kann er
dieselbe Verteilung signierter Bytes erzeugen. Das Argument betrifft die betrachteten
Protokolle ohne vertrauenswürdige physische Beobachtung. Es schließt überprüfbare
Ergebnisrichtigkeit und nützliche delegierte Lieferungen ein.

In der Tabelle bezeichnet K Wiederverwendung einer fertigen Antwort, D Delegation
und M geteilte Arbeit für mehrere Identitäten. „Teil“ bedeutet Bindung einer Öffnung
an den Auftrag bei weiterhin teilbaren Daten. ARM und Zentralisierungsdruck sind
qualitative Einschätzungen. PQ beschreibt mögliche Konstruktionen, keine Zertifizierung.

| Verfahren | Beleg und Nutzen | K/D/M | Prüfkosten | Vertrauen | ARM | PQ | Konzentration |
|---|---|---|---|---|---|---|---|
| Verifizierbare Berechnung | Ausgabe entspricht Programm | ja/ja/ja | oft kleiner | korrektes Programm | Prover teuer | systemabhängig | Prover-Farmen |
| Proof of Retrievability | Extrahierbarkeit bei vielen Antworten | Teil/ja/ja | Stichprobe | zufällige Challenges, Extraktor | möglich | Hashvariante | Speicheranbieter |
| Proof of Data Possession | Zugriff auf Blöcke | Teil/ja/ja | kleiner | Tags, Auftraggeber | möglich | klassische Paarungen ungeeignet | gemeinsamer Cache |
| Authentifizierte Verfügbarkeit | Bytes zur Probe abrufbar | Teil/ja/ja | logarithmischer Pfad | erreichbare Stichprobe | gut | SHA3 | Relays |
| Erasure Coding | Rekonstruktion aus Teilmenge | ja/ja/ja | Encoding zusätzlich | unabhängige Ausfälle | RAM begrenzen | mit Hashbindung | gemeinsame Standorte |
| Historischer Replay | Reproduzierbare Geldwerte | ja/ja/ja | linear | authentischer Präfix | langer Lauf | nativ | Archiv |
| Überlappung | lokalisierte Abweichung | ja/ja/ja | mehrfach | getrennte Auswahl | gut | nativ | Kartelle |
| Interaktive Challenge | frische Antwort | Teil/ja/ja | Stichprobe | Beacon und Fristen | gut | nativ | geringe Latenz |
| Zwischenwerte | Bindung an Rechenschritte | Teil/ja/ja | Stichprobe | korrekte Relation | möglich | Hash | Caches |
| Merkle-Trace | Zugehörigkeit eines Schritts | Teil/ja/ja | logarithmisch | bekannte Wurzel | gut | SHA3 | Trace-Speicher |
| Succinct Proof | erfüllte Constraints | ja/ja/ja | klein, Prover teuer | Setup je System | Prover offen | transparent prüfen | Spezialisten |
| Optimistische Prüfung | Widerlegung bei Challenge | ja/ja/ja | billig bis Streit | ehrlicher Challenger, Daten | möglich | nativ möglich | Watchtower |
| Kundenauftrag | quittierte Lieferung | Teil/ja/ja | Signaturen | zahlender Empfänger | gut | ML-DSA | Scheinbedarf |
| Ressourcenmessung | lokale Kosten | ja/ja/ja | Telemetrie | Messstelle | gut | Signatur genügt nur für Herkunft | Plattform |

## Experimente

research/v21/proofs.py prüft eine echte signierte saubere Historie. 40 Zeilen
ergaben identische Ausgaben mit und ohne vollständige Prüfung. Median 4248 gegen
2637 Mikrosekunden Prozesszeit. Beide erhalten null Auditlohn. Das Öffnen von 16
aus 256 synthetischen 4-KiB-Blättern brauchte zur Prüfung etwa 1254 µs, Baumaufbau
9912 µs. Die Öffnungen umfassten 139815 Bytes. Eine XOR-Parität über acht Blöcke
reparierte einen Verlust in etwa 23 µs. Zwei Verluste sind mit dieser Parität
nicht eindeutig reparierbar. Der Test ist kein PoR-Extraktionsbeweis.

Der integrierte Weg prüft konkrete Bytes und getrennte Bereiche. Kopierte Bytes
können nach echter Übertragung und Quittierung verdienen. Eine gefälschte OK-Meldung,
ein alter Beleg oder ein fremder Auftrag reichen nicht. Die nächste belastbarere
Alternative ist ein vom Empfänger aus vorhandenen Mitteln finanzierter, einmalig
einlösbarer Auftrag. Selbstgeschäfte sollten nach Gebühren keinen Emissionsbonus
erhalten. audit/contract.py erprobt dies als lokalen Käuferablauf. Für einen zuvor
genehmigten fehlenden Bereich prüft der Käufer Hash und Dienstsignatur und
signiert einen regulären Coin-Transfer. SQLite bindet Auftrag und Input.
Der Regressionstest zahlt einem unbekannten Dienstschlüssel 42 Testatome
über ein echtes Zertifikat der Testschlüssel. Neustart liefert dieselbe Transaktion,
ein Alias erhält keine zweite Zahlung für denselben Bereich. Lokale Genehmigung
und unabhängig bekannter Hash sind Voraussetzungen. Ein transaktionaler Bereichsindex verhindert auch überlappende
Aufträge desselben Käufers für denselben Kopf. Angrenzende Intervalle
sind zulässig. Alte Aufträge werden beim Öffnen nachindexiert. Schon
vorhandene Überschneidungen stoppen die Migration. Weitere Käufer, andere
Köpfe und Verweigerung nach Lieferung sind nicht abgedeckt. Kein
Escrow, keine automatische Beauftragung, keine Reserve- oder Wahlgutschrift.

## Literaturhinweise

Juels und Kaliski, PORs, CCS 2007. Ateniese et al., Provable Data Possession at
Untrusted Stores, CCS 2007. Shacham und Waters, Compact Proofs of Retrievability,
ASIACRYPT 2008. Al-Bassam et al., Fraud and Data Availability Proofs, 2018.
Ben-Sasson et al., Scalable, transparent, and post-quantum secure computational
integrity, 2018. RFC 9162 Abschnitt 2 zur Merkle-Inklusion. Dies sind fachliche
Bezugspunkte aus Vorwissen. Der öffentliche RFC-Abruf lieferte HTTP 403, eine
erneute externe Quellenprüfung ist ausstehend.

## Zahlung im privaten Prozessnetz

`python tools/v21/customer_lab.py` startet vier Guardians, einen Full Node
und einen Anbieter als eigenen Prozess. Ein separat gegen die Genesis
geprüfter Präfix liefert einen durch Claim entstandenen Input von 10000
Atomen. Ein Käufer simuliert in einer Archivkopie den Verlust der ersten
4096 Bytes. Der unregistrierte Anbieter liest die Originaldaten über einen
Guardian, signiert den Bereich und liefert über eine lokale Pipe. Nach
Wiederherstellung prüft der Käufer den Hash des ganzen Registry-Body.
Nach erneutem Öffnen der Auftragsdatenbank verwendet er dieselbe Transaktion.
Der Käufer prüft das COMMIT-Zertifikat der Zahlung selbst. 42 Atome gingen
an den Anbieter, 9958 zurück an den Käufer. Vom Absenden des Auftrags bis
zum bestätigten Transfer vergingen im ersten Lauf 0,317 s. Siehe customer.json.

Der Versuch zeigt ausdrücklich, wie ein Anbieter aus einer vorhandenen
Kopie bezahlt werden kann. Der Käufer hatte in seinem Prüfer noch eine
eigene Kopie, der künstliche Ausfall betraf das zweite Archiv. Keine
Marktnachfrage, kein Beweis unabhängiger Speicherung, keine automatische
Dienstsuche. Bei Nullgebühr ist ein Selbstgeschäft im Idealfall neutral.
Der Transfer erzeugt keine neue Reserve und keinen Anreiz aus der Emission.
