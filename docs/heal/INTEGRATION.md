# Omunta Heal · Integration in den Daemon (Branch dev-quorum)

Stand 17. Dezember 2026 · Basis Omunta 0.24.0 (dev `cc9536c`, identisch mit dem Patch-Ausgangsstand `8f34976`) · Protokollname `OMUNTA/v0.19` unverändert · privates Testnetz, keine echten Guthaben

Dieses Dokument beschreibt, was gegenüber dem importierten Forschungspatch (`omunta-integration.patch`, Commit `b2a6618`) im regulären Daemon umgesetzt wurde, welche Annahmen gelten und wo die Grenzen liegen. Messwerte und die Statustabelle stehen in [STATUS.md](STATUS.md), die Bedienung in [BETRIEB.md](BETRIEB.md).

## 1 · Protokollgrenzen

**Profil.** Alles läuft im Abschnitt `[heal]` der `node.toml` und ist standardmäßig aus (`enabled = false`). Ohne das Profil legt der Daemon nicht einmal das Verzeichnis `heal/` an, und das Hello-Paket ist byte-identisch zum bisherigen Stand.

**Fähigkeitsaushandlung.** Das bestehende authentifizierte Hello (`node/transport.py`, ML-DSA-65 an das TLS-Zertifikat gebunden) trägt ein optionales Feld `info.caps`, zum Beispiel `["heal/2", "snapshot-keytable-v1"]`. Alte Peers prüfen `info` nur auf Typ und Größe (höchstens 4096 Byte) und ignorieren das Feld. `P2P.peer_caps` liest höchstens 16 Einträge mit je höchstens 32 Zeichen. Heal-Nachrichten werden nur an Sitzungen gesendet, die `heal/2` angekündigt haben, und nur von solchen angenommen. Ein Peer ohne die Fähigkeit bekommt nie eine Heal-Nachricht. Schickt er trotzdem eine, landet sie in `NodeLogic.handle` und wird wie jeder unbekannte Typ verworfen. Das kompakte Snapshot-Format (`snapshot-keytable-v1`) wird nur mit `compact = true` angekündigt. Der Betriebsmodus verteilt im ersten Integrationsstand ausschließlich das Format `omunta-snapshot-v1`.

**Unverändert.** `MAX_WIRE` (2 MiB), die kanonische Kodierung (`core/codec.py`), alle Prüfpfade für Register- und Coin-Datensätze, das Konsensprotokoll und die Schwellen. Fragmente laufen in Stücken von 256 KiB (Hex-kodiert höchstens 512 KiB je Nachricht).

**Nachrichten.** `heal_propose`, `heal_sign`, `heal_store`, `heal_ack`, `heal_stored`, `heal_release`, `heal_get_latest`, `heal_latest`, `heal_get`, `heal_part`. Jede Annahme prüft Feldtypen, Längen und Hashes. Signaturen werden immer gegen die Registry-Konfiguration geprüft, und die Antworten werden der Sitzung zugeordnet, deren P2P-Schlüssel laut Registry zum Sitz gehört.

## 2 · Signaturrollen und Kanonisierung

Der Guardian-Schlüssel bleibt ausschließlich im `Signer` (`consensus/signer.py`). Es gibt dort weiterhin keine Methode für beliebige Bytes. Neu sind drei eng typisierte, domänengetrennte Methoden (Domäne `OMUNTA/HEAL/2`):

| Methode | Signierte Nachricht | Dauerhafte Regel |
|---|---|---|
| `sign_checkpoint(body, local)` | `[DOMAIN, "manifest", chain, pin]` und die bestehende Zustandsattestierung `[OMUNTA/v0.19, "state-attestation", …]` | `body` muss Feld für Feld den lokal berechneten Fakten entsprechen. Pro (Konfiguration, Schritt) höchstens ein Pin, in `heal_manifests` gespeichert, bevor die Signatur das Modul verlässt |
| `sign_storage_receipt(…)` | `[DOMAIN, "stored", chain, pin, Sitz, Region, Layout, Fragmenthash, Nonce, Ablauf]` | wird nur nach dauerhaftem Schreiben (fsync, atomares Umbenennen) und vollständigem Rücklesen mit Hashprüfung aufgerufen |
| `sign_links(…)` | `[DOMAIN, "links", chain, Konfiguration, Sitz, Sequenz, Zeit, Links]` | Sequenz in `meta` gespeichert und streng steigend |

Die Labor-Callbacks des Patches (`Holder(sign=lambda m: pq.sign(seed, m))`) bleiben auf `heal/service.py`, die Labore und die Tests beschränkt. Der Daemon ruft sie nicht auf. Das Ersatzlabor bricht ab, sobald es nicht unter `accelerated-test` läuft (`manifest.replacement_path`).

**Was der Manifest-Body bindet.** Netz, Konfigurationsdigest und -version, Schritt, zertifizierten Kopf, Wurzel des Registerzustands, Digest der vom Register erzeugten Coins, Digest der vollständigen Konfigurationszeilen, Vorgänger-Pin, Budget `b` und die Geometrie `7x4:19/5/3`. Das sind Größen, die jeder ehrliche Knoten aus seinem eigenen zertifizierten Ledger beim Schritt `N` identisch berechnet (`manifest.local_facts`).

**Was er nicht bindet.** Die Snapshot-Bytes. Coin-Entscheidungen reisen als einzeln zertifizierte Datensätze. Ihre Reihenfolge und die konkret gewählten Signaturteilmengen der QCs unterscheiden sich zwischen Knoten. Jede dieser Kodierungen stellt denselben Registerzustand her, und jeder Coin-Datensatz wird beim Import neu geprüft. Die Fragmentbelegung (Layout) ist ein zweites, separat geprüftes Objekt. Konkurrierende Vorschläge führen deshalb zu **identischen** Manifest-Bodies und teilen die Abstimmung nicht. Sie können nur verschiedene Layouts desselben Pins anbieten, und das Freigabezertifikat wählt genau eines. Der Vorgänger ist der Pin des neuesten **freigegebenen** Checkpoints unter `N`, den der Knoten geprüft hält. Ein Mitunterzeichner akzeptiert einen abweichenden Vorgänger nur, wenn er dieses Bündel selbst geprüft hält und alle Zustandsfelder exakt übereinstimmen; einen Vorgänger zu entfernen, ist nicht möglich. Eine frühere Fassung leitete den Vorgänger aus den nur im Speicher gehaltenen Fakten ab. Im 21-Paar-Lauf führte das nach mehreren Neustarts zu dauerhaft verschiedenen Linien und keinem Manifestquorum mehr (Protokoll unter `research/heal/process/all-pairs-attempt1-failed/`). Behoben, mit Regressionstest. Die Digests der Konfigurationen werden jetzt immer über die ausgeschriebenen Zeilen gebildet. Damit hat ein Snapshot im Tabellenformat dieselbe Attestierung wie im Standardformat. Für `omunta-snapshot-v1` ändert sich nichts.

Getestet: gleiche Pins bei umgekehrter Coin-Reihenfolge und anderer gültiger Signaturteilmenge, verschiedene Layouts bei gleichem Pin, kanonische Bytes unabhängig von der lokalen Coin-Historie, Ablehnung eines zweiten Pins für denselben Schritt auch nach Neustart (`tests/heal/test_operational.py`).

## 3 · Speicherung, Replikation und Aktualität

**Ablauf einer Freigabe.** Bei jedem Schritt `N` mit `N mod interval = 0` berechnet jeder Guardian die Fakten. Der Vorschlagende ist der erste Sitz in der Ordnung `H(DOMAIN, "proposer", chain, N, Sitz)`, nach `3 × round_seconds` ohne Freigabe der zweite. Er exportiert den Snapshot im selben Tick (Speicherkopie unter `ledger.mu`, keine Ein- und Ausgabe). Kodierung und Layout entstehen im Worker-Thread. Danach holt er Manifest- und Attestierungssignaturen ein. Ein Guardian, der Schritt `N` noch nicht erreicht hat, merkt sich den Vorschlag (höchstens 8) und antwortet, sobald er den Zustand selbst zertifiziert hat. Bei 19 Stimmen in 5 Regionen werden die sieben Fragmente stückweise an alle vier Sitze ihrer Region verteilt. Jeder Halter prüft das Manifestquorum, das Layout und jedes Stück, schreibt, synchronisiert, benennt atomar um, liest zurück und quittiert. Erst wenn die Belegungsregel erfüllt ist, entsteht das Freigabebündel (Manifest, Signaturen, Attestierungen, Layout, Quittungen, Ankerdatensatz). Unvollständig gespeicherte Checkpoints werden zurückgehalten, und es gibt kein Bündel.

**Replikation statt Einzelindex.** Jeder Knoten mit dem Profil, auch ein Full Node, holt sich das Bündel einmal (Ankündigung `heal_release {pin, step}`, danach Abruf) und speichert es unter `heal/bundles/<pin>.json`. Diese Dateien sind die Quelle. `heal/index.db` ist nur ein Cache. Fehlt er oder ist er beschädigt, wird er beim Start aus den Bündeln neu aufgebaut, und eine beschädigte Datei wandert nach `heal/quarantine/`. Das ist getestet, und im Prozesslauf wurde der Index eines Halters gelöscht.

**Aktualität.** Ein Knoten, der wiederherstellt, fragt alle Heal-Sitzungen nach ihrem neuesten Pin. Er verlangt Antworten einer Doppelmehrheit **anderer** Sitze (19 Stimmen, 5 Regionen mit 3, aus der Registry) über authentifizierte Sitzungen. Der gewählte Pin muss gültig sein und mindestens die zehnthöchste gemeldete Schrittzahl erreichen, denn bei höchstens neun fehlerhaften Sitzen liegt dann ein ehrlicher Melder darauf oder darüber. Ein isolierter gültiger alter Pin genügt nicht. Ohne frisches Quorum wartet der Knoten als Beobachter.

**Konfigurationswechsel.** Im ersten Integrationsstand gilt die feste Geometrie 7×4 (`manifest.require_geometry`). Ein Bündel ist nur unter genau der aktuellen Konfiguration gültig. Ändert sich die Konfiguration, wird eine neue Kette mit `previous = null` begonnen. Der Nachweis des Wechsels sind die zertifizierten Registerdatensätze des Ledgers selbst. Eine bündelübergreifende Konfigurationskette ist offen.

**Belegungsregel.** `c_i ≥ 2 + b` in jeder Region und die erschöpfende Prüfung `geometry.plan` über alle erreichbaren Doppelquoren. Mit `b = 0` reichen zwei Kopien je Region, mit `b = 1` drei und mit `b = 2` vier. Der Daemon verteilt immer an alle vier Sitze. Die Schwellen werden bei Ausfällen nie gesenkt. Fünf von sieben Fragmenttypen reichen zur Rekonstruktion. Bei weniger als fünf verweigert der Knoten die Freigabe aus diesem Satz.

**Aufbewahrung.** `Store.gc` behält mindestens die zwei neuesten freigegebenen Bündel samt Fragmenten und löscht ältere erst, nachdem ein neueres Bündel geprüft und gespeichert ist. Unreferenzierte Reste abgebrochener Versuche werden entfernt, aber erst nach 15 Minuten, denn ein frisches Verzeichnis kann zu einer Freigabe gehören, die noch unterwegs ist (Freigaben können in anderer Reihenfolge ankommen). Der Ledger selbst löscht in Omunta keine Historie. Register-, Coin- und Übergabedaten seit dem letzten Checkpoint bleiben im Ledger aller Knoten.

**Quittungen.** Sie gelten zeitgebunden (`RECEIPT_TTL` = 1 Stunde, Ablauf in der signierten Nachricht). Das Audit liest alle `audit_seconds` das eigene Fragment des neuesten Bündels vollständig und prüft den Hash. Vorher liest es ein zufälliges Stück bei einem anderen Halter der Region und prüft es gegen den Stückhash im Layout (entfernte Leseprobe statt Selbstauskunft). Ist das eigene Fragment beschädigt oder fehlt es, repariert der Knoten in dieser Reihenfolge: vollständige Kopie aus der eigenen Region, sonst Teilblockreparatur mit je einer Hälfte von sechs Helfern aus den anderen Regionen (`msr-halves`, 40 % weniger Daten als fünf volle Fragmente), sonst fünf volle Fragmente (`rs-five`). Methode und geholte Bytes stehen in `/v1/heal` unter `last_repair`. Im Prozesslauf (Fall 7) wurde das real gemessen.

## 4 · Holen, Zahlungen während der Reparatur

- **Kein Lock, kein Eventloop.** Netzwartezeiten laufen als asynchrone Aufgaben. Dateiarbeit, Hashing, Kodierung und der Staging-Import laufen in `asyncio.to_thread`. Unter `ledger.mu` steht nur die Speicherkopie des Snapshots im Tick des Checkpoint-Schritts.
- **Vorrang.** Heal-Rahmen haben in `Conn.enqueue` die niedrigste Priorität 2 und ein eigenes Budget (höchstens 1 MiB und 64 Einträge je Verbindung). Abstimmungen (Priorität 0) und Zahlungen (Priorität 1) bleiben davon unberührt. Reparaturbytes haben einen eigenen Token-Bucket (`repair_rate_mib`). Bei voller Warteschlange wartet der Sender (Backpressure) statt zu verwerfen.
- **Netzübertragung statt Verzeichnissen.** `fetch_fragment` holt Stück für Stück mit Zeitlimit, prüft jedes Stück und danach das Fragment. `fetch_five` startet je Region eine Aufgabe, sortiert die Halter einer Region nach lokal gemessener Antwortzeit, wechselt bei Fehlern, Timeouts oder Verbindungsabbruch zur nächsten Quelle und bricht ab, sobald fünf geprüfte Regionen vorliegen. Ein Timeout gilt nur als Fehlschlag einer Quelle. Es beweist nichts über Schlüssel.
- **Verteilt wird nie:** ein privater Schlüssel, ein Signaturjournal oder Walletdaten. Ein Test prüft, dass kein Seed im Snapshot vorkommt.
- **Linkmeldungen.** `routes.Map` mit signierten, kurzlebigen Meldungen und Dijkstra bleibt als Vergleich im Labor (`tools/heal/discovery.py`, 6.300 synthetische Szenarien). Der Daemon verwendet direkte Parallelität mit lokal gemessenen Antwortzeiten. Routendaten ändern weder Region noch Gewicht noch Zulassung. Es werden keine OSPF- oder BFD-Pakete gesendet.

## 5 · Startpfad von Daemon und Signer

Vertrauensannahmen, die im Code (`heal/resume.py`) umgesetzt sind:

1. **Erstinitialisierung ist explizit.** `keys.write_key(…, "guardian")` legt neben dem Schlüssel `signer.init` an. Nur mit dieser Markierung, und nur wenn der Schlüssel im lokalen zertifizierten Verlauf noch nie signiert hat, entsteht ein neues Journal. Danach wird die Markierung gelöscht.
2. **Ein fehlendes, leeres, zurückgesetztes (ohne Identitätszeile) oder beschädigtes Journal** erzeugt nie stillschweigend einen stimmberechtigten Signer (`Signer(create=False)` löst `SignerLocked` aus). Der Knoten läuft als Beobachter.
3. **Ein vorhandenes Journal startet gesperrt.** Jede Signatur außer der Wiederholung einer bereits journalisierten identischen Stimme ist technisch blockiert, bis das Gate öffnet. Ein gesperrter Signer hat keine Pflichten.
4. **Gate.** Statusantworten einer Doppelmehrheit anderer Sitze über authentifizierte Sitzungen (höchstens 30 Sekunden alt). Der Ledger muss den zehnthöchsten gemeldeten Schritt erreichen. Danach wird das Journal gegen den zertifizierten Verlauf geprüft: Jede zertifizierte Commit-Stimme dieses Sitzes muss als Zeile vorhanden sein, und keine Journalzeile darf einem zertifizierten Wert widersprechen. Bei Lücken oder Widersprüchen bleibt der Knoten Beobachter. Wo die Geometrie ohne den eigenen Sitz kein Quorum zulässt (Mini-Devnets), gilt nur die lokale Prüfung.
5. **Nach Ledgerverlust** (Ledgerdatei fehlt, oder ein Wiederherstellungsauftrag ist noch nicht abgeschlossen, auch nach einem Absturz mittendrin) wird zusätzlich `signer.fence` verlangt, eine Erklärung des Betreibers, dass die alte Instanz dauerhaft gestoppt ist. Nach dem Öffnen gelten eine Untergrenze für Registerstimmen (keine Stimme bis zum frischen Schritt) und eine Quarantäne für Coin-Stimmen.

Was das nicht leistet: Ein Journal, das aus einer alten Sicherung zurückgespielt wurde und dessen fehlende Stimmen nie zertifiziert wurden, ist lokal nicht erkennbar. Die Untergrenze und die Quarantäne begrenzen dieses Fenster nur. Deshalb bleibt die Regel A3 bestehen: Journale nie aus Sicherungen zurückspielen, im Zweifel einen neuen Schlüssel regulär zulassen. Eine zweite laufende Instanz mit demselben Schlüssel auf einem anderen Rechner kann das System nicht technisch ausschließen. Das deckt die Fence-Erklärung ab.

## 6 · Wiederherstellung (Fall 2)

1. Start ohne Ledger mit erhaltenem Journal und Fence-Datei. Der Signer bleibt gesperrt, die Registersynchronisation pausiert, ein Auftrag wird in `heal/job.json` angelegt.
2. Es wird ein frisches Quorum abgefragt, das Bündel geholt und geprüft, und fünf Regionen werden parallel geholt.
3. Im Worker-Thread wird dekodiert, gegen das Manifest geprüft und in einen neuen Pfad `heal/staging/<pin>/…` importiert. Danach wird geschlossen, neu geöffnet (vollständiges Wiedereinspielen und Neuprüfen) und verglichen: Kopf, Registerwurzel, ausgegebene Coins mit Transaktions-IDs, UTXOs, offene und gescheiterte Mehrfacheingänge, Gebühren, Reserven und Geldmenge (`ledger_view`). Erst dann wird der Auftrag `staged`.
4. Es folgt ein echter Prozessneustart (`os.execv`). Vor dem Öffnen des Ledgers tauscht `Store.apply_staged` den geprüften Staging-Ledger atomar ein und legt den vorherigen in die Quarantäne. Der Tausch ist idempotent.
5. Der Ledger holt den Rest über die bestehende P2P-Synchronisation von beliebigen Peers. Ein zentraler Full Node ist nicht nötig. Das Gate öffnet nach der Prüfung, der Auftrag wird `done`. Das Audit stellt das eigene Fragment wieder her.

Ein Absturz in jedem Zustand wird beim nächsten Start wiederholt oder fortgesetzt (Fall 4, real geprüft).

## 7 · Dauerhafter Verlust

Ein Sitz ohne gültiges Journal bleibt gesperrt (Fall 3, real geprüft). Er kommt nur über den Ersatzweg des **tatsächlich verwendeten Profils** zurück (`manifest.replacement_path`). Unter `accelerated-test` ist das der Labortreiber (`replace_lab.py`, ein Rechner hält die Testschlüssel). Unter `v24-open` und `v24-objective` gelten Dienstqualifikation, Bewerbung mit Dienstnachweis, Wahl, Übergabe- und READY-Zertifikate. Der Labortreiber wird dort verweigert. Aus Fragmenten entstehen nie Schlüssel, Stimmen oder Mandate. Alte Schlüssel sind nach der Aktivierung des Nachfolgers nicht mehr in der Konfiguration. Ein realer Mehrprozess-Ersatz unter einem v24-Profil wurde nicht durchgeführt.

## 8 · Sybil-Grenzen

Die bestehenden Prüfungen in `ocgp/state.py`, `ocgp/security.py` und `core/quorum.py` sind unverändert. Neu getestet (`tests/field/test_sybil_bounds.py`):

| Aussage | Grenze |
|---|---|
| Kleinstes Quorum | 19 Sitze in 5 Regionen |
| Kleinste Konfliktmenge (zwei Quoren) | 10 Sitze |
| Kleinste blockierende Menge | 6 Sitze (2+2+2 in drei Regionen) |
| Zwei komplette Regionen (8 Sitze) | weder allein zertifizieren noch blockieren |
| Drei komplette Regionen | können blockieren |
| Zeit bis zur Blockade, zum Konflikt und zur Alleinzertifizierung bei B angenommenen Zulassungen je Wahl ohne Entfernung | ⌈6/B⌉, ⌈10/B⌉ und ⌈19/B⌉ Wahlen (obere Schranke im schlechtesten Fall) |
| Ein Dienstnachweis | höchstens eine offene Bewerbung oder Mitgliedschaft, keine Nutzung ohne Schlüssel |
| Getrennte Nachweise desselben Betreibers | werden angenommen, das ist nicht erkennbar |

Freie Schlüssel, IPs, Standorte oder Selbstauskünfte beweisen keine verschiedenen Personen. Das System ist **nicht** Sybil-resistent. Die Zahlen sind Sitze und Wahlen, keine Personen.

## 9 · Vergleich

`tools/heal/compare.py` rechnet bei gleichem Fehlerbudget (jedes erreichbare Doppelquorum muss lesen können, `c = 2 + b`) und gleicher Hardware in Bytes:

- **Vollständige Replikation:** Speicher `7·c·L`. Für dieselbe Garantie genügen auch drei Regionen (`3·c·L`), weil höchstens zwei Regionen ohne lokale Mehrheit sind. Lesen `L`, Einzelreparatur `L`.
- **5+2-Vollrekonstruktion:** Speicher `7·c·128w ≈ 1,4·c·L`. Lesen und Einzelreparatur je `640w`.
- **Teilblockreparatur (MSR):** gleicher Speicher, Einzelreparatur `384w`, also 40 % weniger Helferdaten.

Audits (lokales Lesen der eigenen Kopie, entfernte Stichproben) und das Nachholen der Registerdatensätze nach dem Checkpoint kommen in allen drei Verfahren gleichermaßen hinzu. Die Tabelle steht in STATUS.md. Gemessene Werte aus den Prozessläufen sind dort getrennt ausgewiesen.

Zur Einordnung, getrennt nach Fehlermodell und ohne Geschwindigkeitsvergleich:

- **GeoBFT** (Gupta et al., VLDB 2020): Byzantinische Fehler innerhalb jedes Clusters, Cluster selbst bleiben verfügbar. Ziel ist Durchsatz durch lokale Abstimmung. Der Ausfall ganzer Regionen ist nicht das untersuchte Modell.
- **ORION** (arXiv 2504.21410): behandelt ausdrücklich den Ausfall ganzer Cluster. Das liegt Omuntas Frage am nächsten, aber mit anderem Protokoll und anderen Annahmen.
- **DispersedLedger** (Yang et al., NSDI 2022): asynchrones BFT mit Datenverteilung durch Erasure-Coding, um Bandbreitenschwankungen auszugleichen. Kodiert werden laufende Blöcke, keine Checkpoints mit regionaler Belegungsregel.

Ob die Kopplung von quorumabhängiger Speicherfreigabe und sicherem Wiederanlauf messbare Vorteile bringt, ist offen. Eine Neuheits- oder Überlegenheitsaussage wird nicht gemacht.
