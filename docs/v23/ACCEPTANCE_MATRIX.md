# Abnahme-Matrix

| ID | Hypothese und Prüfung | Ergebnis | Ausstehend |
|---|---|---|---|
| A1 | Fremde Schlüssel verleihen keine Zulassung oder Stimme. `tests/v23/test_ocgp_admission.py` | Codeexperiment mit 1.500 Schlüsseln und begrenzter Warteschlange | 1 Mio. unbekannte Schlüssel unter echter Netz- und Speicherlast |
| A2 | Einzelsitz/Minderheit zertifiziert nicht allein. `test_ocgp_security.py`, `test_ocgp_admission.py` | Modell und Registry-Test. Region mit drei Sitzen liefert Vetogegenbeispiel. | unabhängige Betreiber und gezielte Fehler unter Netzlast |
| A3 | Replay, fremder Kontext, Kettenwechsel, Deduplikation, Ablauf. `test_ocgp_admission.py`, `test_ocgp_rotation_registry.py` | Codeexperimente abgeschlossen | mehrere durch Quorum genehmigte Betreiberaliase |
| A4 | Fehlende Zustimmung gibt kein Recht. `test_ocgp_admission.py`, `test_ocgp_operator.py` | Codeexperiment. Status, Ablehnung und Ablauf reproduzierbar. | fairer Beitritt trotz wiederkehrender Leader-Zensur |
| R1 | Zwei oder mehr Wahlzyklen, faire Referenzzahlen und alle Gründer ablösen. `test_ocgp_rotation*.py` | 10.062 Referenzfälle, 460.635 Perioden, 4/4 Gründer im Registry-Test und in SimNet ersetzt. | vollständig erzwungene Amtszeit, realer Mehrgenerationenlauf |
| R2 | Cluster, Capture, regionale Blockade, zu wenige Nachfolger. `test_ocgp_security.py`, `test_ocgp_rotation_registry.py` | Negativkontrollen belegt. Haltgrund sichtbar, gleiche Schwellen. | Ablauf und Wiederaufnahme aller blockierten Fälle |
| H1 | Freeze, Seal, READY und Mehrfacheingang. `test_ocgp_handover_sim.py`, `test_ocgp_signer.py` | Reale Engine/SQLite in Simulation, ein alter und ein neuer Coin-COMMIT, Neustart und Seal-Crash-Recovery. | beliebige konkurrierende Übergänge, Race-/Partition- und Größenfälle |
| H2 | Historische Schlüssel, falscher, alter Checkpoint. `ocgp/checkpoint.py`, `test_ocgp_handover_sim.py` | Gepinnter Offline-Prüfpfad akzeptiert passenden und verwirft geänderten oder alten Anker. | unabhängige Aktualitätsquellen, vollständiges Bootstrap nach kompromittierter Historie |
| E1 | Erhaltung, 54/46, kein Burn, Entkopplung von Stimmgewichten. `audit/cooperative.py`, `test_ocgp_handover_sim.py` | Unabhängig nachgerechneter Emissions- und Zahlungspräfix nach Sitzwechsel. | dynamische Dienstzulassung, Bilanztest aller künftigen Wechselfälle |
| E2 | Objektiver Beweis und zertifizierte Sanktion, keine Strafe auf Verdacht. `tests/v19/test_discipline.py` und Prozesssuite | konservativer Pfad in der Regression | verspätete Beweise über mehrere OCGP-Generationen |
| N1 | N01–N08 nach Umbenennung. `tools/v22/join_lab.py`, `tests/v22/test_bootstrap.py` | N01–N05 und N08 auf f848553, N07 mit 28 Teilnehmern auf 59211e9, N06 als Runtime-Unit-Test. | alle Fälle nach realem Guardian-Wechsel |
| P1 | 4/7/10/16/25/32/64, variable Last, drei Wiederholungen und Ausfälle. `tools/v22/scale.py` | Messung v22 bis 32 als Baseline, neue 32/64-Kurzläufe in SCALING.md | neue volle Matrix, Wiederholungen, 64-Stabilität, Hardware |
| V1 | Stimmgewicht und Geometrie unabhängig von Geld, Schlüsselmenge und Reserven | Signierter Claim, Reserve, unveränderte Wahlgrundlage und 1 Mio. synthetische IDs | 1 Mio. IDs ohne echte Netzwerk- oder Schlüssellast |
| V2 | Vor, am, nach Cutoff. `test_ocgp_rotation_registry.py` | Registry-Test, Anwendung nach dem Rundenwechsel wartet auf spätere Wahl | Netztests an der Grenze unter Partition |
| V3 | Divergierende Mempools/Roots, frei gewählte oder konkurrierende Snapshot-ID | Vorzeitiger Freeze und gefälschte Plan-Digests in der Registry abgewiesen. | konkurrierende Netzsicht und View-Change im Prozesslauf |
| V4 | Entzug, Wechsel, aktueller Schlüssel und Zertifikatsprüfung. `test_ocgp_rotation_registry.py`, `test_ocgp_handover_sim.py` | Schlüsselwechsel in der Warteschlange, Nachfolger übernimmt im Simulationslauf. | aktiver Key-Recovery-Pfad und abgrenzende Übernahmetests |
| V5 | Generationenwechsel, Churn, Neustart, Quoren. `test_ocgp_rotation_registry.py`, `test_ocgp_handover_sim.py` | volle Ablösung in SimNet mit neun Knoten, ein nativer Sitzwechsel mit Restart | gesamte Generation unter unabhängigen realen Betreibern |
| V6 | Adaptive Einflüsse vor Wahlbeginn. `research/v23/handover_model.py`, `test_ocgp_security.py` | mobile Fehler, deterministische Cluster und schleichende Capture-Serie als Gegenbeispiele | operative Erkennung korrelierter Standorte und Betreiber |
| V7/V8 | optionale Commit-Reveal-/ZK-Pfade | Konzept und Grenzen dokumentiert | keine aktive Funktion |

## Gesamtabschluss aus v0.22

| Paket | Stand und Evidenz |
|---|---|
| A Konsens, Mitgliedschaft, Recovery, Governance | Experimentell über isolierte Profile. Neue CLI und Status-API. Sicherheitsargument und negatives Modell siehe OCGP_PROTOCOL.md. GUI für Anträge und Empfehlungen, verbindlicher Ablauf und sichere Aktivierung bei breit verteilter Last offen. |
| B Wirtschaft und Dienste | Geldrechnung im Sitzwechsel. Buyer-/Alias-/Beacon-Modelle und Runtime-Dienstquittung aus v0.22 erhalten. Offener zertifizierter Dienstpool, sichere vollständige Inklusionsfristen und Feldnachfrage fehlen. |
| C Zensur, Datenverfügbarkeit, P2P | Berichtslimits und Prüfung historischer Zertifikate. Ausfall und fehlende Beobachtung verleihen kein Recht. Keine sichere erzwungene Aufnahme gegen ein korruptes Quorum und globale Vote-Weiterleitung noch nicht ersetzt. |
| D Speicher, Performance und Betrieb | Wiederherstellung aus unterbrochenem Seal getestet. Bestehende v0.22-Prognosen und Runner bleiben verfügbar. 7 Tage, physische Pi/Dell, stabiler 64er-Lauf und fachliche Browser-Recovery fehlen. |
| E Privatsphäre/PQ | Signaturdomänen und tatsächlicher PQ-Startup belegt. Privatsphäre und TLS-Grenzen beschrieben. Kompatible vertrauliche Zahlungen, Review und Schlüssel-Lifecycle im Feld ausstehend. |
| F Release und Testnachweis | saubere Exporte, Prüflogs und lokale Commits. Reproduzierbare Release-Container, externe Signaturen, neue plattformübergreifende SBOM und externe Audits offen. HARD FAIL siehe KNOWN_LIMITATIONS.md. |

Die v0.22-Einzelzuordnung A01–S03 und die Netzwerkfälle stehen weiterhin
im [ursprünglichen Anforderungsaudit](../v22/REQUIREMENT_AUDIT.md).
Die dortigen Labels gehören zu den damaligen Revisionen. Neue
Laufzeitbelege stehen im [Testbericht](TEST_REPORT.md).
