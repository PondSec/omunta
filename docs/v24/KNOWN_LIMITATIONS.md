# Bekannte Grenzen v0.24

## Freigabestufen

| Stufe | Stand | Bedingung |
|---|---|---|
| Isoliertes Labor | möglich | Wegwerfnetz, Profil sichtbar, gesenkte Qualifikationswerte im Ergebnis vermerkt |
| Privates Mehrpersonen-Testnet (eingeladene Personen, wertlose Coins) | **bedingt bereit** | Leitfaden vorhanden, Ablauf auf einem Rechner mit getrennten Prozessen geprüft; erster Lauf mit echten Personen, getrennten Rechnern und Netzen steht aus |
| Öffentliches Testnet | HARD FAIL | keine Sybil-Resistenz, Zulassung hängt an Empfehlenden (A) oder ist manipulierbar (B), keine externe Prüfung, kein NAT-Traversal |
| Mainnet | HARD FAIL | unabhängiger Audit, Betrieb über Monate, Wirtschaftsmodell (Full-Node-Anteil), Hardwarebelege, Recht |

## Offen und ehrlich benannt

**Sybil.** Viele Identitäten einer Person sind nicht erkennbar. Im
Service-Pool bringen sie keine zusätzliche Emission und keine Stimme,
aber mehr Anteil am Pool und längere Warteschlangen für andere. Für
Guardian-Sitze hängt die Abwehr an der Aufmerksamkeit der Empfehlenden
(Profil `v24-open`) oder fehlt (Profil `v24-objective`). Vollständige
Sybil-Resistenz wird **nicht** behauptet.

**Zulassung.** Keines der verglichenen Konzepte (A–D) erreicht
dezentrale Zulassung ohne Vertrauensannahme. Sortition (C) braucht eine
nicht beeinflussbare Zufallsquelle, die fehlt.

**Wirtschaft.** Die 60/40-Aufteilung ist ein gesetzter Parameter, keine
hergeleitete Optimallösung. Pool bei 1.024 gedeckelt (gebunden an die
Qualifikationszeit: 2 Aufgaben je Runde bei 64 Sitzen); darüber Wartezeit
und abgewiesene Anmeldungen. Mehrere Identitäten eines Betreibers
verteilen den Full-Node-Anteil um (keine Geldschöpfung), sind aber nicht
verhinderbar.

**Skalierung.** Nativ gemessen bis 64 Guardians auf einem 4-Kern-Rechner
(alle Prozesse auf demselben Host; siehe [SCALING.md](SCALING.md)). 128
und 256 nur als Modell bzw. Größengrenze; `MAX_SEATS` bleibt 64, die
Genesis mit 128 Guardians überschreitet `MAX_WIRE` (2 MiB). Mit der
Wiederholung eigener Nachrichten (bis zu 3× pro View) erreicht v24 in der
Simulation (7 Guardians, 80 s) bei 10 % Verlust volle Geschwindigkeit
(40/40 Schritte, vorher 13–22); bei 20 % Verlust nur teilweisen
Fortschritt (1–30 Schritte). Sicherheit bei allen Verlustraten.

**Kollektoren.** Ein bösartiger Leader kann das Commit-Zertifikat
zurückhalten; Backup-Kollektoren senden nach `backup_delay`. Halten alle
Kollektoren zurück, greift der View-Wechsel (getestet). Das kostet Zeit,
keine Sicherheit.

**Recovery.** Fehlende Freeze-Berichte und READY werden abgefragt;
historische Zertifikate vor einem Snapshot kann ein Snapshot-Knoten
nicht liefern (unverändert seit v0.22). Konkurrierende Pläne über eine
Partition hinweg sind durch den Plan-Hash ausgeschlossen, aber nicht in
einem echten Mehrhost-Netz mit Uhrabweichungen geprüft.

**Speicher.** Registry-Historie wächst linear mit Schritten und
Sitzzahl. Die sichere Begrenzung ist der Neustart aus einem
attestierten Snapshot (v0.22/v0.23 Prüfpfad); ein In-Place-Pruning
bestehender Knoten gibt es bewusst nicht (siehe
[RESOURCE_REQUIREMENTS.md](RESOURCE_REQUIREMENTS.md)).

**Hardware.** Raspberry Pi Zero 2 W, Raspberry Pi 5 und Dell i5-9500
standen nicht zur Verfügung. Alle Werte für diese Geräte sind
Projektionen, keine Messungen. `tools/v22/hwbench` misst sie vor Ort.

**Bedienoberfläche.** Bewerbung mit Service-Verknüpfung erwartet einen
lokalen Pfad zum Ordner mit `service.key` auf demselben Rechner.
Genesis-Zeremonie und Knotenstart brauchen weiterhin ein Terminal
(einmalig); der laufende Betrieb nicht.

**Sicherheitsprüfung.** Kein externer Audit, keine formale
Verifikation der Kollektorregel, keine neue SBOM.
