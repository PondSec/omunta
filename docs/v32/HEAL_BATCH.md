# HEAL-001d · Entscheidungsstapel im AQ7-Labor

Unter derselben vertrauenswürdigen Genesis und geprüften Epochensicht signieren
alle Sitze die kanonisch nach Coin sortierte Liste von einem bis 4096 Paaren
(Coin-ID, Transaktions-ID) über ihren Digest. Domäne, Chain, Konfiguration,
Epoche, Höhe, Kopf und Anzahl gehören zur Aussage. Der Import prüft jedes Paar,
jede Signatur und AQ7. Eine Teilmenge passt nicht zur ursprünglichen Signatur.

`python -m pytest -qs tests/v32/test_decision_batch.py` misst acht einzeln
signierte Listen gegenüber einer gemeinsamen Liste mit jeweils allen Signaturen.
Kanonische Bytes für Entscheidungen und Signaturen, ohne Transaktionskörper,
Transport und andere Snapshotdaten.

| Sitze | einzeln | gemeinsam |
|---:|---:|---:|
| 28 | 1.486.472 | 186.761 |
| 308 | 16.341.816 | 2.043.679 |

Grenzen der Aussage
-------------------

Die Signierer müssen die Liste aus ihrem finalisierten Zustand ableiten.
Das Labor erzeugt synthetische Paare. Das Zertifikat allein beweist weder
Vollständigkeit gegenüber dem Ledger noch Gültigkeit der Transaktionskörper.
Vor Node-Integration sind eine atomare Bindung aller Stapel an das Manifest,
Prüfung der Eingaben und Abhängigkeiten sowie der Umgang mit Einzel-QCs bei
Refund und Weiterleitung erforderlich. Keine Änderung an Ledger oder Altprofilen.
