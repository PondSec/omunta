# Omunta v0.32 – Adaptive Q7 und Proof of Continuous Capacity

**Status:** Forschungsstand auf Branch `dev-adaptive-q7`. Kein Mainnet, keine öffentliche
Freigabe. Das Profil `v32-adaptive-q7` ist ein Laborprofil. `v32-pocc-lab` ist kein
Genesis-Profil, sondern ein isoliertes Rechenmodell.

Aufgabenstand: maßgeblich ist [TODO.md](../../../TODO.md), Einträge Q7-001, Q7-001a, Q7-002,
Q7-003, Q7-003a, Q7-003b und POCC-001.

## Was neu ist

| Baustein | Ort | Stand |
|---|---|---|
| AQ7-Regel 7 × n (n = 4 … 804, Vielfaches von 4) | `src/omunta/core/aq7.py`, Regel `aq7` in `core/quorum.py` | erschöpfend geprüft bis n = 20 |
| Unabhängige 21-Gruppen-Referenz (Bruchrechnung) | `tests/v32/aq7_reference.py` | 0 Abweichungen |
| Profil `v32-adaptive-q7` | `core/params.py`, Geometrie-Domäne `OMUNTA/v0.32/geometry` | Labor, genesis-gebunden |
| Risikobasierte Dimensionierung (30 Jahre) | `tools/v32/sizing.py` | Faktor 20 verworfen |
| Deterministischer Regler | `src/omunta/v32/controller.py` | getestet |
| Epochen- und Rekonfigurationsengine | `src/omunta/v32/epochs.py` | Labor, nicht in omuntad |
| PoCC-Laborprofil | `src/omunta/v32/pocc.py` | Rechenmodell mit chiapos |
| Profil `v32-pocc` (PoCC im Protokollpfad) | `src/omunta/ocgp/pocc.py`, `core/params.py` | Labor, genesis-gebunden, Registry- und Mehrprozesstests |
| Heal/Vault | `heal/geometry.py` (`plan_monotone`), `heal/rejoin.py`, `src/omunta/v32/heal32.py` | getestet |
| UI „Konsens & Dezentralisierung“ | Explorer `#/consensus`, Operator-UI, `GET /v1/consensus` | DE/EN, hell/dunkel |
| Werkzeuge und Rohdaten | `tools/v32/`, `research/v32/` | reproduzierbar |

## Dokumente

| Datei | Inhalt |
|---|---|
| [ADAPTIVE_Q7.md](ADAPTIVE_Q7.md) | Regel, Parameter, Implementierungen |
| [MATHEMATICAL_PROOFS.md](MATHEMATICAL_PROOFS.md) | Beweise und widerlegte Vermutungen |
| [MAXIMALITY.md](MAXIMALITY.md) | Maximalität von Q7 und AQ7 |
| [FORMAL_VERIFICATION.md](FORMAL_VERIFICATION.md) | Z3-Beweise für alle n, Fehlerbudget je Geometrie, TLA+-Modelle; bewiesen / begrenzt geprüft / offen |
| [THIRTY_YEAR_MODEL.md](THIRTY_YEAR_MODEL.md) | Risikomodell, Dimensionierung |
| [CORRELATED_RISK.md](CORRELATED_RISK.md) | Korrelierte Ausfälle nach Zone, Region, Anbieter, Betreiber |
| [RECONFIGURATION.md](RECONFIGURATION.md) | Übergänge, Zertifikate, Regler |
| [ROTATION.md](ROTATION.md) | Auswahlverfahren A–F |
| [POCC.md](POCC.md) | Proof of Continuous Capacity |
| [SYBIL_RESISTANCE.md](SYBIL_RESISTANCE.md) | PoCC im Protokoll, Angriffssimulationen, Douceur-Grenze |
| [RESOURCE_MODEL.md](RESOURCE_MODEL.md) | Kapazitätsfunktion, Nicht-Verstärkung |
| [ECONOMIC_SECURITY.md](ECONOMIC_SECURITY.md) | Ökonomie, Kennzeichnung PROVEN … UNKNOWN |
| [SCALING.md](SCALING.md) | Messungen 28 … 5628 Sitze |
| [HEAL_INTEGRATION.md](HEAL_INTEGRATION.md) | Heal mit AQ7 |
| [VAULT_INTEGRATION.md](VAULT_INTEGRATION.md) | Tresor ohne Geldvernichtung |
| [TRUST_ASSUMPTIONS.md](TRUST_ASSUMPTIONS.md) | Vertrauensannahmen |
| [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) | Grenzen |
| [TEST_REPORT.md](TEST_REPORT.md) | Tests und Regression |
| [ACCEPTANCE_MATRIX.md](ACCEPTANCE_MATRIX.md) | Abnahme je Anforderung |
| [NEXT_STEPS.md](NEXT_STEPS.md) | Verweis auf TODO.md |
| [ABSCHLUSSBERICHT.md](ABSCHLUSSBERICHT.md) | Abschlussbericht |
| Paper | englisches Forschungspapier, offen (TODO Q7-004) |

Alle Zahlen stammen aus [research/v32/TABLES.md](../../../research/v32/TABLES.md), das
`tools/v32/report.py` aus den Rohdaten erzeugt.

Die Dokumente liegen unter `docs/v32/aq7/`, weil der parallele Gesamtauftrag bereits
`docs/v32/ABSCHLUSSBERICHT.md` und weitere Dateien angelegt hat.

## Reproduktion

```sh
python3 -m venv --system-site-packages /tmp/v32venv
/tmp/v32venv/bin/pip install hypothesis networkx scipy chiapos mpmath
export PYTHONPATH=src
/tmp/v32venv/bin/python -m pytest -q tests/v32
python3 tools/v32/aq7_math.py        # ~70 s
python3 tools/v32/sizing.py          # Dimensionierung
python3 tools/v32/economics.py
python3 tools/v32/selection.py       # Seed 3207
python3 tools/v32/scaling.py
LD_LIBRARY_PATH=/tmp/openssl35/lib python3 tools/v32/process_aq7.py --n 4 --out research/v32/scaling/process-aq7-28.json
python3 tools/v32/build_ui_data.py
python3 tools/v32/report.py          # TABLES.md und SHA256SUMS
```
