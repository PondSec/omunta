# Freigabekriterien je Stufe und externe Prüfunterlagen (RELEASE-001)

Stand: 2026-12-17. Maßgeblicher Status jeder Stufe: [TODO.md](../../TODO.md), Abschnitt „Freigaben je Stufe“.
Diese Datei definiert die **Kriterien**; erfüllt ist eine Stufe erst, wenn jedes Kriterium mit Beleg in
TODO.md als ERLEDIGT geführt ist. Die historische [RELEASE_CHECKLIST.md](../../RELEASE_CHECKLIST.md) (v0.19)
bleibt als Verfahrensliste für einen Build gültig; Abgleich in Abschnitt 5.

## 1. Lokales Labor (ein Rechner, Wegwerfschlüssel)

| Nr. | Kriterium | Prüfung | TODO-ID |
|---|---|---|---|
| L1 | Alle Suiten laufen; jeder Fehlschlag ist als Umgebung oder Regression eingeordnet | `python -m pytest -q -n 3 tests` mit OpenSSL ≥ 3.5 und `.[test,research]` | BASE-001c, BASE-001d |
| L2 | `make todo-check` grün, keine Schlüssel/Wallets/Datenbanken im Index | `git ls-files \| grep -E '\.key$\|wallet\|sqlite'` leer | TODO-001 |
| L3 | Manifest stimmt | `python tools/v20/manifest.py verify` in sauberem Export | BASE-001d |
| L4 | Laborergebnisse tragen Kennzeichnung „Labor/beschleunigt/Loopback“ | Berichte unter docs/v32 | DOC-001a |

## 2. Privates Testnetz (eigene Rechner des Eigentümers, keine Fremden)

| Nr. | Kriterium | Prüfung | TODO-ID |
|---|---|---|---|
| P1 | Labor L1–L4 erfüllt | – | – |
| P2 | CI auf GitHub grün für alle Jobs auf dem freizugebenden Commit | Actions-Lauf | BASE-001b |
| P3 | Geometrie, Vergütung und Snapshotgrößen der gewählten Netzgröße funktionieren Ende-zu-Ende | e2e-Abnahme der Zielgröße | SCALE-001g |
| P4 | Testnet-Kennung im Genesis-Fingerabdruck; Wallet weist fremde Genesis ab | Test mit Wegwerfdaten | UX-001 |
| P5 | Start-, Beobachtungs- und Auswertungsbefehle dokumentiert; Hardware gemessen | Messprotokolle | PERF-001a, PERF-001b |
| P6 | Wiederherstellung nach Ausfall und Neustart auf getrennten Rechnern geprüft | Laufprotokoll | HEAL-001, PERF-001c |

## 3. Öffentliches Testnetz (fremde Betreiber, wertlose Testcoins)

| Nr. | Kriterium | Prüfung | TODO-ID |
|---|---|---|---|
| Ö1 | Privates Testnetz P1–P6 erfüllt, 30-Tage-Lauf ausgewertet | Auswertung | PERF-001d |
| Ö2 | Alle P0-Einträge ERLEDIGT | TODO.md-Übersicht | alle P0 |
| Ö3 | Faire, erreichbare Vergütung und beschränkte Wartezeit neuer Teilnehmer | Tests | PAY-001, PAY-001g |
| Ö4 | Sybil-Annahmen ausdrücklich dokumentiert und in der UI sichtbar | Bericht, UI | SYBIL-001, SYBIL-002, UX-001 |
| Ö5 | Externe Sicherheitsprüfung ohne offene kritische Befunde | Prüfbericht | RELEASE-001d |
| Ö6 | Rechtliche Beurteilung, Datenschutz, Impressum, Lizenz | schriftlich | RELEASE-001e, RELEASE-001f |
| Ö7 | Reproduzierbare Builds, signierte Testartefakte, Prüfsummen | zwei identische Builds | RELEASE-001b |
| Ö8 | Unabhängige Einstiegspunkte (mindestens 7 Betreiber, getrennte Netze) und Betrieb ohne Gründerzugang | Laufprotokoll | PERF-001c, ROT-001 |

## 4. Mainnet

| Nr. | Kriterium | TODO-ID |
|---|---|---|
| M1 | Öffentliches Testnetz Ö1–Ö8 erfüllt und über einen vorab festgelegten Zeitraum ohne Sicherheitsvorfall betrieben | alle |
| M2 | Positive, belegte monetäre Untergrenze der wirtschaftlichen Sicherheit oder ausdrückliche Eigentümerentscheidung, ohne sie zu starten | ECON-001 |
| M3 | Genesis-Zeremonie mit unabhängigen Teilnehmern, öffentlich prüfbar | RELEASE-001 |
| M4 | Verfahren für Protokolländerungen und Betreiberwechsel ohne zentrale Autorität geprüft | Q7-003, ROT-001 |
| M5 | Langfristige Vertrauensanker / Schutz frisch startender Nodes | ROT-001d |

Derzeit ist **keine** dieser Stufen außer dem lokalen Labor freigegeben.

## 5. Abgleich mit der historischen Checkliste (v0.19)

| Schritt alt | heute | Bewertung |
|---|---|---|
| 1 sauberer Stand, keine Geheimnisse | L2 | gilt weiter |
| 2 `make v19-test` | L1 umfasst alle Suiten | erweitert |
| 3 `make v19-e2e` 30/30 | weiterhin Pflicht bei Node-Änderungen | gilt weiter |
| 4 TLA+: genau drei erwartete Verletzungen | CI-Job `tla` | gilt weiter |
| 5 Image und PQ-Interop in beide Richtungen | CI-Job `image`, Schritt im Job `test` | gilt weiter; arm64 nie gestartet (BASE-001e) |
| 6 Docker-Compose-Durchlauf | P5 | gilt weiter |
| 7 Versionsnummer, CHANGELOG | gilt weiter | – |
| 8 `make v19-release`, SBOM | Ö7 | erweitert um reproduzierbare Builds |
| 9 TEST_REPORT und KNOWN_LIMITATIONS | Statusführung jetzt in TODO.md | geändert |
| 10 PR dev → main, Merge-Commit | gilt weiter; zusätzlich Pflichtcheck `todo-check` (TODO-001e) | erweitert |
| 11 keine Veröffentlichung vor Lizenz | Ö6 | gilt weiter |

## 6. Fragenkatalog für die externe Sicherheitsprüfung (RELEASE-001d)

Unterlagen: ARCHITECTURE.md, THREAT_MODEL.md, docs/v19/PROTOCOL.md, docs/v028/Q7.md, docs/v32/*, TODO.md, Testberichte.

1. Gilt die Safety-Aussage (keine zwei finalisierten Werte) unter der dokumentierten Fehlergrenze für Dual- und Q7-Regel, auch über Konfigurationswechsel hinweg?
2. Ist die Bindung von Regel, Geometrie und Profil an Genesis, Konfigurationsdigest und signierte Nachrichten lückenlos (keine Umdeutung von Signaturmengen)?
3. Ist die Integration von ML-DSA-65/ML-KEM-768 über OpenSSL bzw. pyca korrekt (Domänentrennung, kanonische Kodierung, kein klassischer Fallback)?
4. Sind Geldmengenerhaltung, Reservebindung, Konfiszierung und Recycling atomgenau und ohne Burn- oder Mint-Pfad?
5. Welche Angriffe auf Verfügbarkeit (zurückgehaltene Belege, Puffergrenzen, Nachrichtengrößen) sind praktikabel?
6. Ist die Heal-Wiederherstellung gegen Rücksetzung, alte Sicherungen und doppelte Schlüsselinstanzen ausreichend geschützt?

Erwarteter Beleg: schriftlicher Bericht mit Befunden, Schweregrad und Status je Frage.

## 7. Fragenkatalog für die rechtliche Beurteilung (RELEASE-001e)

Technisches Faktenblatt: Omunta ist ein Forschungsnetz mit wertlosen Testcoins (OMT), ohne Vorabzuteilung,
ohne Gründerrechte, ohne Kapitaleinlage; Guardians signieren Konsens mit Wegwerf- bzw. Betreiberschlüsseln;
der Tresor speichert verschlüsselte Fragmente fremder Nutzer, deren Inhalt Betreiber nicht kennen.

1. Unter welchen Bedingungen wäre OMT im öffentlichen Testnetz bzw. Mainnet ein Kryptowert im Sinne von MiCA bzw. KWG, und welche Pflichten folgen für Entwickler, Betreiber und Website?
2. Welche Verantwortlichkeit tragen Node-Betreiber für verschlüsselte fremde Inhalte im Tresor (DSA, TMG-Nachfolgeregelungen)?
3. Welche personenbezogenen Daten entstehen (IP-Adressen, Schlüssel, Metadaten des Tresors: Besitzerkennung, Größe, Zeit), wer ist Verantwortlicher im Sinne der DSGVO, und ist eine Datenschutzerklärung für Omunta.org nötig?
4. Impressumspflicht und Inhalt für Omunta.org.
5. Wirkung der fehlenden Lizenz auf Beiträge Dritter und auf die Weitergabe von Binärdateien.

Keine dieser Fragen wird von der Entwicklung entschieden.

## Python-Paketbuild (RELEASE-001b)

Zwei frische Arbeitsverzeichnisse und getrennte Python-Umgebungen
lieferten auf Commit `251da70` identische Wheels. Die beiden
ursprünglichen setuptools-Quellarchive enthielten dieselben Dateien
und Inhalte. Ihre Zeitstempel unterschieden sich.

Das Paketwerkzeug setzt die Zeitbasis auf den festgehaltenen Commit
und vereinheitlicht Reihenfolge und Metadaten im Quellarchiv. Zwei
Builds mit verschiedenen Python-Hash-Seeds ergaben anschließend
byte-identische Wheels und Quellarchive. Aus dem kanonischen
Quellarchiv mit Dateimodus-Maske 022 extrahiert entstand dasselbe
Wheel erneut.

```bash
python -m pip install --require-hashes -r requirements-build.txt
python tools/release/build_package.py --revision 251da70 --out ./release-artifacts
```

Der Vergleich lief auf einem x86-64-Rechner. Die Lockdatei pinnt
Build-Abhängigkeiten. Plattformabhängige Laufzeitabhängigkeiten und
Container-Artefakte benötigen eigene Hash-Sätze und Nachweise auf
unabhängigen Rechnern.

[Build-Messprotokoll](../../research/v32/release_package_reproducibility.json)

### Gehashte Laufzeitpakete für CPython 3.12

Die Laufzeit-Lockdatei fixiert `cryptography`, `cffi` und `pycparser`.
Der Paketdownload mit Hashprüfung wurde für Linux x86-64 und AArch64
ab glibc 2.34 sowie macOS arm64 ab Version 11 geprüft. Damit stehen
Zielpakete für den Dell-/Proxmox-Linux-Pfad, 64-Bit-Raspberry-Pi-Systeme
und Apple Silicon bereit.

```bash
python3.12 -m pip install --only-binary=:all: --require-hashes -r requirements-runtime-python312.txt
python3.12 -m pip install --no-deps ./release-artifacts/omunta-*.whl
```

Der lokale x86-64-Installationstest bestand `pip check`,
`omuntad --version` und einen ML-DSA-65-Signaturtest. Die AArch64-
und macOS-Pakete wurden anhand ihrer Ziel-Tags und Hashes geprüft.
Ausführung auf den jeweiligen Geräten und Container-Nachweise stehen aus.

[Laufzeit-Lockdatei](../../requirements-runtime-python312.txt)
