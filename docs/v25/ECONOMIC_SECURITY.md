# Economic Security v0.25 – Überblick und Abschlussbericht

Stand: Branch `dev`, Ausgangsstand v0.24.0 auf `cc9536c`, Zielversion
0.25.0. Alle Zahlen dieses Dokuments stammen aus Dateien unter
`research/v25/` und sind dort mit Git-Revision und Reproduktionsbefehl
abgelegt. Kein Wert stammt aus einem öffentlichen oder produktiven Netz;
es gibt bisher keines.

Kennzeichnung jeder Aussage:

| Kürzel | Bedeutung |
|---|---|
| **BEWIESEN (A)** | mathematisch bewiesen unter den genannten Annahmen A, siehe [MATHEMATICAL_MODEL.md](MATHEMATICAL_MODEL.md) |
| **REGEL** | implementierte, deterministische Protokollregel (Konsenscode) |
| **GEMESSEN** | experimentell gemessen (Laborsimulation oder echte Prozesse auf einem Host) |
| **SCHÄTZUNG** | statistische Schätzung mit angegebener Methode |
| **ANNAHME** | nicht belegte Annahme oder Planungswert |

## 1. Ausgangsstand (v0.24, `cc9536c`)

* Version 0.24.0, Python ≥ 3.11, ML-DSA-65/ML-KEM-768 über OpenSSL.
* Volle Regression vor jeder Änderung: **1038 bestanden in 294,8 s**
  (`research/v25/regression-baseline-cc9536c.txt`; benötigt eine
  libcrypto mit ML-DSA, hier OpenSSL 3.5.5 aus dem Ubuntu-Paket).
* Geldpolitik im Code geprüft (`core/params.py`, `core/rewards.py`):
  20 OMT/Runde, 300 s, Halving alle 420.420 Runden, 8 Dezimalstellen,
  Maximum 1.681.679.994.534.540 Atome = 16.816.799,94534540 OMT, kein
  Premine, keine Gründerzuteilung, kein Burn. Standardprofil v0.24:
  60 % Guardians / 40 % Full Nodes; davon 54 % sofort verfügbar, 46 %
  Sicherheitsreserve mit `LOCK_ROUNDS = 51.840` (180 Tage).
  Test: `tests/v25/test_longterm.py::test_full_emission_reaches_the_cap_exactly`.
* Aktive Sicherheitsmechanik v0.24: HotStuff-artiger Guardian-Konsens mit
  doppelter Quorumsuntergrenze (flach + regional), No-Mercy-Beweise
  (Equivocation / widersprüchliche Commits) führen zu Bann und Beschlagnahme
  der gesperrten Reserve in den Recycling-Pool, Zensurregel für bekannte
  Beweise, deterministische FIFO-Rotation (OCGP), offener Service-Pool.
* **Befund (v0.24):** Die Reserve reift bucketweise. Zwischen einer
  betrügerischen Signatur und der zertifizierten Verurteilung konnte ein
  Bucket frei werden, und dieselbe Reserve galt gleichzeitig als Sicherheit
  für beliebig viele Signaturen. Außerdem setzt der Handover `exit_until`
  für rotierte Mitglieder, die Freigabeprüfung wirkt aber nur für
  `RETIRED`/`EVICTED`; der Kommentar dort verspricht mehr Haftungsnachlauf
  als der Code liefert. v0.25 schließt beides über Verpflichtungen
  (siehe [DYNAMIC_RESERVE.md](DYNAMIC_RESERVE.md)); v0.24-Profile bleiben
  unverändert (byte-identischer Replay, `tests/v25/test_compat.py`).

## 2. Was v0.25 hinzufügt

1. **ESI-Rechenkern** `omunta.econ.esi` (Analyse, kein Konsens): exakte
   Bruchrechnung, Atome als Ganzzahlen, Reserve aufrunden, absicherbare
   Beträge abrunden, getrennte Kategorien MODEL / OBSERVED / CONSERVATIVE /
   GUARANTEED, Status UNKNOWN … GUARANTEED. **REGEL** für die Anzeige.
2. **Exakte Clopper-Pearson-Grenzen** `omunta.econ.stats` mit Bonferroni.
3. **Exklusive Reserveverpflichtungen** im neuen Profil `v25-secure`
   (`core/reserve.py`, Konsenscode) mit unabhängiger Nachrechnung
   (`audit/reserve.py`). **REGEL**.
4. **Quorum- und Konzentrationsanalyse** `omunta.econ.concentration`.
5. **API** `GET /v1/economics`, **Explorer-Bereich** „Economic Security“
   (DE/EN, hell/dunkel), CLI-Optionen `--obligation-rounds`,
   `--evidence-window`.
6. **Werkzeuge** `tools/v25/`: vorregistrierte Sanktionsversuche,
   Langzeitsimulation, Rotationskonzentration, Ressourcenmessung,
   Prozesslabor mit Browserprüfung.

## 3. ESI – Definition und Kategorien

ESI = (C + R·P·V) / G. Details, Rundung und Sonderfälle in
[MATHEMATICAL_MODEL.md](MATHEMATICAL_MODEL.md).

| Kategorie | P | V | Quelle |
|---|---|---|---|
| ESI_MODEL | 9/10 | 4/5 | **ANNAHME** (Planungswerte der Anforderung) |
| ESI_OBSERVED | Punktschätzer der Messreihe | kleinster beobachteter Verlustanteil | **GEMESSEN** |
| ESI_CONSERVATIVE | Bonferroni-Clopper-Pearson-Untergrenze | min(V beobachtet, geometrische Untergrenze) | **SCHÄTZUNG** |
| ESI_GUARANTEED | 0, solange nicht jede Annahme A1–A4 verifiziert ist | – | **BEWIESEN (A)**, sonst 0 |

R ist die Reserve der kleinsten Konfliktkoalition: die Summe der
`min_conflict` kleinsten Beträge, die in der laufenden Epoche exklusiv
gebunden sind. C ist 0, weil Omunta keine nachweisbaren unvermeidbaren
Angriffskosten erzeugt (kein Mining, keine Einzahlung). G muss der
Betrachter angeben; ohne G bleibt der Status UNKNOWN.

Referenzfälle (Abschnitt 9 der Anforderung), alle **GEMESSEN** in
`tests/v25/test_esi.py`:

| Fall | Erwartet | Ergebnis |
|---|---|---|
| A: R_min bei C=0, G=0,1, P=0,9, V=0,8, Ziel 10 | 1,38888889 OMT | 1,38888889 OMT (aufgerundet) |
| B: ESI bei R=1,4 | 10,08 | 10,08 (exakt 252/25) |
| C: G_max bei R=0,46 | 0,03312 OMT | 0,03312000 OMT (abgerundet) |
| D: P=0 | 0 | 0, auch bei beliebig großer Reserve |
| 16 historische Szenarien (`research/v23/service-capacity.json`) | min 0,0146 · Median 0,469 · max 37,36 · 5 > 1 · 1 ≥ 10 | identisch reproduziert (C = `cost_atoms` als nachweisbare Kosten, P = detect·enforce, V = retained_penalty) |

Die historischen 999 OMT werden nicht als Mindestreserve übernommen; die
erforderliche Reserve skaliert linear mit G
(`test_historical_999_omt_is_not_a_universal_minimum`).

## 4. Antworten auf die 15 Fragen

**1. Wie hoch ist der tatsächlich berechnete ESI?**
Es gibt kein laufendes Netz mit echtem Wert. Berechnet wurde:

* *Echtes Prozessnetz im Labor* (4 Guardians + 1 Full Node, 5 Prozesse,
  beschleunigte Parameter L = W = 6, Sperrfrist 18 Runden, 2 s/Runde,
  nach 64 Schritten, Bezugsgewinn G = 0,1 OMT, R = 16,56010868 OMT):
  MODEL 119,23 · OBSERVED 165,60 · CONSERVATIVE 149,19 · GUARANTEED 0.
  Status: **INSUFFICIENT_DATA**, weil die Messreihe nicht in diesem Netz
  erhoben wurde (`research/v25/process-v25.json`). Die Zahlen gelten nur
  für das gewählte G und die beschleunigte Sperrfrist.
* *Normative Parameter, Simulation* (`research/v25/longterm.json`,
  16 Guardians in 4 Regionen, Jahr 1, ohne Gebühren):
  Koalitionsreserve R = 35.769,6 OMT. ESI_CONSERVATIVE mit
  P = 0,900924 und V = 5/8 (geometrische Untergrenze) bei G = 100 OMT:
  **201,4**; bei G = 10.000 OMT: **2,01**. Jahr 30: R = 279,45 OMT,
  G = 100 OMT → **1,57**.

**2. Konservative Untergrenze?** P_lower = 0,900924 je Gruppe und
kombiniert (168/168, Bonferroni α = 0,0125 je Gruppe). Damit ist der
größte bei ESI ≥ 10 absicherbare Vorteil für 16 Sitze im Jahr 1
**2.014,10 OMT** (V = 5/8) bzw. 3.222,57 OMT (V = 1, ein Angreifer), im
Jahr 30 **15,74 OMT** bzw. 25,18 OMT. **SCHÄTZUNG**, nur für die
untersuchten Laborbedingungen.

**3. Empirisch gemessen:** 168/168 erfolgreiche Sanktionsversuche in
SimNet mit echter Knotenlogik und echten Signaturen (Serie 2); Serie 1
mit 156/168 (Harness-Fehler in Gruppe C, siehe
[STATISTICAL_METHODS.md](STATISTICAL_METHODS.md)); Verurteilung im echten
Prozessnetz in 0,72 s auf allen 5 Knoten; Ressourcenverbrauch v24 vs. v25
(Abschnitt 11). V wurde nur für einen einzelnen Angreifer gemessen
(V = 1); Rückflüsse über mehrere Angreiferidentitäten wurden nicht
gemessen.

**4. Mathematisch garantiert:** (a) Geldmengenerhaltung und
Exklusivität der Bindung als Invarianten (**REGEL**, in jedem Schritt
geprüft, Auditor unabhängig); (b) unter A1–A4 kann gebundene Reserve
nicht vor der Verurteilung freigegeben werden (**BEWIESEN (A)**);
(c) ESI_GUARANTEED = C/G = 0, weil keine Sanktionswahrscheinlichkeit
ohne Annahmen garantiert ist. Es gibt **keinen** unbedingten
wirtschaftlichen Sicherheitswert > 0.

**5. Unbelegte Annahmen:** A1 Angreifer erreichen ohne Ehrliche kein
Quorum; A2 Beweise erreichen ehrliche Guardians innerhalb der Beweisfrist;
A3 die Zensurregel wird von einem Quorum durchgesetzt; A4 zertifizierte
Runden laufen weiter. Außerdem: Repräsentativität der Laborbedingungen
für reale Netze, Unabhängigkeit der Betreiber (nicht prüfbar), Höhe von
G für reale Anwendungen, Gebühreneinnahmen.

**6. Wird ESI ≥ 10 erreicht?** Nur relativ zu einem gewählten G.
Modell- und konservative Werte erreichen 10 für G bis zu den in Frage 2
genannten Beträgen. Der Garantiewert erreicht 10 nie. Der Explorer zeigt
deshalb im Labornetz INSUFFICIENT_DATA, nie Grün.

**7. Voraussetzungen:** A1–A4; G ≤ G_max der laufenden Epoche; Messung
im betreffenden Netz (sonst kein OBSERVED_TARGET_MET); Reserve vorhanden,
also Emission oder Gebühren in den letzten 180 Tagen.

**8. Reserve über 30 Jahre** (Summe aller Guardian-Sitze, ohne
Gebühren, **SIMULIERT**): Jahr 1 gesperrt 286.156,8 OMT, davon in der
laufenden Epoche gebunden 95.385,6 OMT; Jahr 30 gesperrt 2.235,6 OMT,
laufende Epoche 745,2 OMT. Die Reserve folgt der Emission der letzten
180 Tage und halbiert sich mit jedem Halving.
[LONG_TERM_ECONOMICS.md](LONG_TERM_ECONOMICS.md).

**9. Nach der letzten Emission** (Tag 45.253): ohne Gebühren 180 Tage
später **0** Reserve, ESI = 0. Mit angenommenen Gebühren beträgt die
Reserve 46 % der Gebühreneinnahmen von 180 Tagen: 1 OMT/Tag → 82,8 OMT,
100 OMT/Tag → 8.280 OMT, 10.000 OMT/Tag → 828.000 OMT. Für die
Reserve des Jahres 1 braucht es ≈ 3.456 OMT Gebühren pro Tag.

**10. Bleibende wirtschaftliche Grenzen:** Die Abschreckung ist durch
die Reserve der laufenden Epoche begrenzt (Bestandsgröße), nicht durch
den Wert, den ein Angriff verschiebt. Angriffe mit G > G_max sind
wirtschaftlich nicht abgeschreckt. Long-Range-Angriffe mit Schlüsseln,
deren Reserve abgelaufen ist, sind nicht abgeschreckt (vgl. Lewis-Pye &
Roughgarden zu Long-Range-Angriffen bei PoS). Eine Koalition mit
Quorum kann Beweise zensieren (A1/A3 verletzt). Sybil-Identitäten werden
durch Reserve nicht verhindert.

**11. Zusätzliche Ressourcen v0.25:** Registry-Anwendung +40 % (4 Sitze,
0,689 → 0,968 ms/Schritt), +24 % (16), +19 % (64); Zustand +36/+54/
+120 KB; SimNet-Gesamt-CPU +11 % (7,71 → 8,57 s für 120 Runden, 5 Knoten);
Signaturen, Nachrichten und SQLite-Größe unverändert; Replay 0,161 →
0,203 s. Echte Prozesse: kein messbarer Unterschied bei CPU und RSS
(≈ 66 MiB je Guardian). Details in [TEST_REPORT.md](TEST_REPORT.md).

**12. Kleine Betreiber:** Keine Einzahlung, keine Vermögensanforderung.
Die Liquiditätsverzögerung bleibt die von v0.24 (46 % für 180 Tage) plus
höchstens Epoche + Beweisfrist (normativ ≤ 2 Tage); in der Tagesmodell-
Simulation trat keine zusätzliche Verzögerung auf
(`deferred_releases = 0`). Wer die Reserve verliert, verliert sie nur
nach kryptografischem Beweis. Zusätzliche CPU ≈ 0,3–1,7 ms pro Schritt.
Lange Bindung benachteiligt Betreiber mit hohem Liquiditätsbedarf
wirtschaftlich, gibt aber niemandem mehr Sitze.

**13. Geldmenge exakt erhalten?** Ja, als Invariante in jedem
Registry-Schritt geprüft, im Prozesslabor nach der Beschlagnahme auf allen
Knoten bestätigt (`supply_conserved: true`), in 168/168 Versuchen,
in Zufallshistorien gegen den Auditor und über die volle Emission
(Summe = 1.681.679.994.534.540 Atome).

**14. Fehlt für ein öffentliches Testnet:** Feldmessung der
Sanktionierung im Mehrpersonennetz (eigene Messreihe mit Scope
`this-network`), Messungen mit mehreren Angreiferidentitäten (V < 1),
Lauf über eine vollständige normative Sperrfrist, Sybil-resistente
Zulassung oder ausdrücklich akzeptiertes Risiko, Betriebsdokumentation
für fremde Betreiber, externer Review des Konsenscodes.

**15. Fehlt für ein Mainnet:** zusätzlich unabhängige Sicherheitsprüfung
und formale Verifikation der Reserve-Regel, belastbare Lösung für
Sybil-Resistenz und Betreiberunabhängigkeit, ein Finanzierungsmodell nach
der Emission, Lösung gegen Long-Range-Angriffe (z. B. Checkpoints mit
sozialem Konsens) und Monate stabiler öffentlicher Testnetzbetrieb.

## 5. Freigabestufen

| Stufe | Freigabe | Begründung |
|---|---|---|
| Lokales Entwicklungslabor | **freigegeben** | Tests grün, Replay-kompatibel, Messungen reproduzierbar |
| Privates Mehrpersonen-Testnet | **bedingt freigegeben** (wertlose Testcoins, bekannte Teilnehmer) | Regeln implementiert und getestet; Messungen aber nur Labor, ein Host |
| Öffentliches Testnet | **nicht freigegeben** | Frage 14 |
| Mainnet | **nicht freigegeben** | Frage 15; keine Freigabe aufgrund von Modellannahmen |

## 6. Vergleich mit Proof of Stake

Gemeinsamkeiten (ehrlich benannt):

* Sicherheit beruht auf einer sanktionierbaren Bestandsgröße
  (gesperrte Reserve) und auf Zurechenbarkeit (signierte widersprüchliche
  Aussagen). Das ist die Logik von Slashing.
* Opportunitätskosten der Bindung: gesperrte Coins sind 180 Tage nicht
  verfügbar.
* Gleiche Grenze bei Long-Range-Angriffen: nach Ablauf der Reserve sind
  alte Schlüssel nicht mehr sanktionierbar.
* Budish, Lewis-Pye und Roughgarden zeigen, dass Angriffe auf Konsistenz
  nur unter bestimmten Modellannahmen teuer gemacht werden können
  (EAAC); im teilweise synchronen quasi-permissionless Modell ist das ab
  einem Drittel der Ressourcen des Gegners unmöglich. Für Omunta gilt
  dieselbe Grenze sinngemäß: Ab einer Koalition mit Quorum bietet die
  Reserve keine Garantie.

Unterschiede (geprüft):

* Keine Stimme, kein Sitz und keine Auswahlwahrscheinlichkeit hängt von
  Reserve oder Guthaben ab. Sitze vergibt die deterministische FIFO-
  Rotation nach Credential. Test:
  `tests/v25/test_reserve.py::test_reserve_size_never_changes_seats_quorum_or_rotation_order`
  (Reserve künstlich vervielfacht → gleiche Sitze, Quoren, Rotationsreihenfolge).
* Keine Einzahlung aus privaten Wallets; die Reserve entsteht nur aus
  verdienten Vergütungen eines Sitzes und ist daher proportional zur
  Sitzzeit, nicht zum Vermögen.
* Die Reserve ist kein handelbarer Einsatz; sie kann weder erhöht noch
  übertragen werden.

Konzentrationseffekte: Wer viele Credentials betreibt, erhält mehr Sitze
(Sybil), unabhängig von der Reserve – das ist die eigentliche Schwäche,
nicht Kapitalgewichtung. Die Rotationsstudie zeigt, dass eine im Block
eintretende Gruppe alle Sitze gleichzeitig halten kann
([GUARDIAN_CONCENTRATION.md](GUARDIAN_CONCENTRATION.md)). Lange Bindung
begünstigt Betreiber mit niedrigen Kosten und ohne Liquiditätsbedarf;
dieser Effekt wirkt über den Verbleib im System, nicht über Stimmgewicht.

## 7. Quellen (in dieser Sitzung geprüft)

* John R. Douceur: *The Sybil Attack*. IPTPS 2002, LNCS 2429. Aussage:
  Ohne zentrale Instanz, die Identitäten bestätigt, kann eine Entität
  in praktisch relevanten Modellen beliebig viele Identitäten vorspiegeln.
* Maofan Yin, Dahlia Malkhi, Michael K. Reiter, Guy Golan Gueta, Ittai
  Abraham: *HotStuff: BFT Consensus in the Lens of Blockchain*,
  arXiv:1803.05069 (PODC 2019 als *HotStuff: BFT Consensus with Linearity
  and Responsiveness*). Grundlage des Quorum-Zertifikat-Konsenses.
* Eric Budish, Andrew Lewis-Pye, Tim Roughgarden: *The Economic Limits of
  Permissionless Consensus*, arXiv:2405.09173 (v2, 2024). Geprüft:
  Definition EAAC; drei Unmöglichkeits- bzw. Möglichkeitsresultate
  (synchron/dynamisch verfügbar: ab 1/2; teilweise synchron/
  quasi-permissionless: ab 1/3; synchron/quasi-permissionless: PoS EAAC
  unter 2/3).
* Andrew Lewis-Pye, Tim Roughgarden: *Permissionless Consensus*,
  arXiv:2304.14701 (v5). Geprüft: Hierarchie fully permissionless /
  dynamically available / quasi-permissionless; PoS-SMR mit nur
  zeitformbaren kryptografischen Primitiven ist im synchronen
  quasi-permissionless Modell anfällig für Long-Range-Angriffe.
* *The Cost of Sybils, Credible Commitments, and False-Name Proof
  Mechanisms*, arXiv:2301.12813. Die Abstract-Seite nennt Bruno Mazorra
  als Einreicher; die vollständige Autorenliste wurde hier nicht
  verifiziert. Geprüft: Modell mit kostenpflichtigen Identitäten
  („Sybil game“); glaubwürdige Selbstbindung über Sybils kann
  false-name-proof Mechanismen brechen.
* C. J. Clopper, E. S. Pearson: *The use of confidence or fiducial limits
  illustrated in the case of the binomial*. Biometrika 26(4), 1934,
  S. 404–413. Exakte Binomialgrenzen über die Beta-Verteilung.

Die Folgerungen für Omunta sind eigene Einordnung und keine Aussagen der
Autoren.
