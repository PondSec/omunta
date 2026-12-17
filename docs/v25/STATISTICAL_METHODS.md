# Statistische Methoden und Sanktionsversuche v0.25

Code: `src/omunta/econ/stats.py`, Versuchswerkzeug
`tools/v25/sanction_trials.py`. Daten: `research/v25/sanction-*`.

## 1. Exakte einseitige Clopper-Pearson-Grenze

Für k Erfolge in n Versuchen ist die einseitige untere Grenze p_L zum
Niveau 1 − α die Lösung von P(X ≥ k | n, p_L) = α (für k = 0: p_L = 0).
Für k = n folgt p_L = α^(1/n). Die obere Grenze ist symmetrisch definiert.

Implementierung: ganzzahlige Binomialsummen mit exakten Brüchen,
Bisektion auf einem Raster von 10⁻⁹; die untere Grenze wird **abgerundet**
(der zurückgegebene Wert ist nie größer als die exakte Grenze), die obere
aufgerundet. Keine Gleitkommazahl.

Bonferroni: vier vorab definierte Gruppen, Gesamtniveau 95 %,
α je Gruppe = 0,05/4 = 0,0125. Die gemeinsame Aussage „in jeder Gruppe
liegt P über ihrer Grenze“ gilt dann mit mindestens 95 %. Der für ESI
verwendete kombinierte Wert ist das Minimum der Gruppengrenzen; er gilt
für jede Mischung der vier untersuchten Bedingungen.

Referenzwerte (`tests/v25/test_stats.py`, gegen Beta-Quantile von SciPy
geprüft, SciPy ist keine Laufzeitabhängigkeit):

| k/n | α | p_L |
|---|---|---|
| 42/42 | 0,0125 | 0,900924 (exakt 0,0125^(1/42) = 0,90092437…) |
| 41/42 | 0,0125 | 0,857450 |
| 40/42 | 0,0125 | 0,820186 |
| 0/n | – | 0 |

## 2. Unabhängigkeit und Repräsentativität

| Prüfpunkt | Ergebnis |
|---|---|
| unterschiedliche Seeds | 168 verschiedene Seeds je Serie (Seed = Basis + 1000·Gruppe + i, Basis s1 25000, s2 26000), `independence.distinct_seeds = 168` |
| identische Testbedingungen | eine Konfiguration je Gruppe, Konfigurations-Hash im Datensatz |
| Duplikate / identische Spuren | keine (`duplicates = []`, `identical_traces = []`) |
| Wiederholung desselben Tests | Replikation von s2 (`sanction-replication-s2.jsonl`): 168/168 identische Ergebnisfelder, Fingerprints verschieden (zufällige Schlüssel, randomisierte Signaturen). Ergebnis je Seed deterministisch → Wiederholungen sind **keine** zusätzliche Evidenz und werden nicht gezählt (`independence_audit`, `test_repeated_deterministic_runs_are_not_independent_evidence`). |
| gemeinsame systematische Fehler | alle Versuche teilen Code, Host, SimNet-Netzmodell und eine Geometrie [4]. Ein Fehler in diesen Teilen würde alle Versuche gleich treffen; die Grenze deckt das **nicht** ab. |
| Repräsentativität | nur 4 Guardians, eine Region, ein Angreifer, synthetischer Beweis, simulierte Latenz/Verluste, beschleunigte Fristen (L = W = 6 Runden, 1 s/Runde) |
| Labor vs. Produktion | Ergebnis gilt nur für die untersuchten Bedingungen. Der Explorer zeigt deshalb für jedes Netz außer einer Messung mit Scope `this-network` höchstens INSUFFICIENT_DATA. |

Trennung von P und V: P ist die Wahrscheinlichkeit, dass alle acht
Kriterien erfüllt sind (darunter „≥ 80 % des vorgesehenen Verlusts
wirksam“). V ist der gemessene Verlustanteil (beschlagnahmt / vorgesehen,
ohne Rückfluss). Ein Versuch mit V < 0,8 zählt als Fehlschlag mit Verlust
0; der Betrag fließt nicht zusätzlich ein. Das ist konservativ und zählt
keinen Risikofaktor doppelt.

## 3. Experiment: Sanktionsversuche

* **Ziel:** Zuverlässigkeit der protokollgemäßen Sanktionierung messen.
* **Hypothese:** In jeder der vier Gruppen werden alle 42 Versuche
  erfolgreich sanktioniert; dann ist P ≥ 0,900924 je Gruppe (95 %
  simultan).
* **Voraussetzungen:** isolierte SimNet-Umgebung in einem Prozess, echte
  `NodeLogic`, echte ML-DSA-65-Signaturen, SQLite, wertlose Testcoins.
* **Aufbau:** 4 Guardians in einer Region + 1 Beobachter (Full Node);
  Gruppe C zusätzlich ein Bewerber, der per Wahl und Handover einen Sitz
  übernimmt. Nach Aufwärmphase (zufällig L…3L Runden) signiert ein
  zufälliger Guardian (Gruppe C: der ausscheidende) zwei widersprüchliche
  Commit-Stimmen; der synthetische Beweis wird über einen Knoten
  eingereicht.
  * A normal; B Neustart aller Knoten nach Einreichung, Wiederaufnahme aus
    SQLite; C Beweis nach Guardian-Wechsel gegen das alte Mandat;
    D 5 % Paketverlust, Latenz 0,05–0,5 s, verzögerte Einreichung innerhalb
    der Frist (bis 7,96 s).
* **Parameter:** `v25-secure`, 1 s/Runde, L = W = 6, Sperrfrist 18 Runden,
  `rotation_k = 1`, 1 Zulassung je Wahl, Latenz 0,01–0,05 s (A–C).
* **Erfolgskriterien:** (1) Beweis gültig, (2) von allen Knoten validiert,
  (3) Verurteilung vor der Frist zertifiziert, (4) Reserve und
  Verpflichtungen korrekt bilanziert, (5) ≥ 80 % des vorgesehenen Verlusts
  wirksam, (6) Geldmenge erhalten, (7) kein Unbeteiligter sanktioniert,
  (8) Zustand nach Neustart reproduzierbar (gleicher State-Root).
  Nicht abgeschlossene Versuche zählen als Fehlschlag.
* **Seeds:** Basis + 1000·Gruppenindex + Versuchsindex (Serie 1: 25000–25041, 26000–26041, 27000–27041, 28000–28041; Serie 2: 26000–26041 … 29000–29041), vorab im Plan
  festgelegt und committet (`017f541`, `8c469dd`), Plan-Hash s2
  `fd4e290e…`.
* **Hinweis zu den Seeds:** 126 Seed-Zahlen von Serie 2 kommen auch in
  Serie 1 vor, aber nie in derselben Gruppe (Serie-2-Gruppe A nutzt die
  Zahlen der Serie-1-Gruppe B usw.). Gruppenbedingungen und Schlüssel
  unterscheiden sich, die Ablaufpläne der Simulation sind es teilweise
  nicht. „Neue Seeds“ heißt deshalb nur: neu je Gruppe. Innerhalb jeder
  Serie sind alle 168 Seeds verschieden.
* **Git-Revision:** Serie 1 auf `b2cebbc` (Werkzeug-Stand, Plan in
  `017f541` committet), Serie 2 auf `8c469dd`.

### Ergebnisse

| Serie | A | B | C | D | kombinierte Untergrenze |
|---|---|---|---|---|---|
| 1 (vorregistriert) | 42/42 | 42/42 | **30/42** | 42/42 | 0,532261 |
| 2 (vorregistriert, je Gruppe neue Seeds) | 42/42 | 42/42 | 42/42 | 42/42 | **0,900924** |

Serie 2 im Detail (`sanction-report-s2.json`): je Gruppe P_L = 0,900924,
Punktschätzer 1; V beobachtet min = 1 (n = 168); Abstand Verurteilung →
Frist min 7 (A, B), 6 (C), 5 (D) Runden; Verurteilung höchstens 2 Runden
nach Einreichung (D); Laufzeit 401 s für 168 Versuche.

### Gegenbeispiel / Fehlschläge (Serie 1)

12 Versuche der Gruppe C scheiterten an allen Kriterien ab (2). Ursache
im Versuchsaufbau, nicht im Protokoll: Der Handover rutschte in die zweite
Wahl nach Ablauf der Stimmfrist, und das Harness gab danach keine Zeit
mehr (Wartehorizont ≤ 0). Serie 1 bleibt unverändert als Datensatz
erhalten und ist hier berichtet. Das Harness wurde korrigiert (Warten auf
den Plan, der den Täter ersetzt; Horizont ≥ 30 Runden), und Serie 2 wurde
**vor** der Ausführung mit neuen Seeds registriert. Die Ergebnisse von
Serie 1 werden nicht mit Serie 2 verrechnet; Serie 2 wird nicht als
Bestätigung einer Protokolleigenschaft für Gruppe-C-Bedingungen außerhalb
dieses Aufbaus gelesen.

### Einschränkungen

Nur Geometrie [4]; V nur für einen Angreifer (kein Rückfluss über
behaltene Sitze, siehe MATHEMATICAL_MODEL §5); synthetischer Beweis statt
eines echten Angriffs auf Netzebene; ein Host.

### Reproduktion

```
python3 tools/v25/sanction_trials.py plan --out research/v25/sanction-plan-s2.json   # erzeugt denselben Plan (Seeds fest)
python3 tools/v25/sanction_trials.py run --plan research/v25/sanction-plan-s2.json --out trials.jsonl --jobs 2
python3 tools/v25/sanction_trials.py report --plan research/v25/sanction-plan-s2.json --trials trials.jsonl --out report.json
```

Voraussetzung: libcrypto mit ML-DSA (OpenSSL ≥ 3.5), z. B.
`LD_LIBRARY_PATH=/opt/ossl35/root/usr/lib/x86_64-linux-gnu`.
