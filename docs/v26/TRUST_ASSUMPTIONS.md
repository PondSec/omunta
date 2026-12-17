# Vertrauensannahmen v0.26

Jede Aussage in docs/v26 gilt nur unter den hier genannten Annahmen. Wird
eine Annahme verletzt, gilt die Aussage nicht. Keine dieser Annahmen ist
gemessen. Keine Zahl in diesem Dokument ist eine garantierte
Netzwerksicherheit.

## 1. Übernommen aus v0.25

| Kürzel | Annahme | Wofür |
|---|---|---|
| A1 | Die Sitze des Angreifers erfüllen allein das Zertifikatsprädikat nicht (weder flach noch regional) | Satz 1 v0.25, `V_dynamic` |
| A2 | Ein Doppelsignatur-Beweis erreicht einen ehrlichen Guardian vor Fristende | Beschlagnahme |
| A3 | Ehrliche Guardians wenden die Zensurregel an | Beschlagnahme |
| A4 | Zertifizierte Runden laufen weiter oder stehen still | Fristen in Runden |

## 2. Neu in v0.26

| Kürzel | Annahme | Wofür | Prüfbar? |
|---|---|---|---|
| K-A1 | Die Aufnahmerunde eines Credentials ist zertifiziert und unveränderlich | Satz K1 | ja, Registry (VERIFIED) |
| K-A2 | Eine Gruppe kann ihre Aufnahmezeitpunkte nicht unbegrenzt verteilen, ohne dabei Zeit zu verlieren | Wirkung von K1 | nein |
| K-A3 | Ehrliche Aufnahmen verteilen sich über mindestens `⌈n/cap⌉` Kohorten pro Diversitätshorizont | vollständige Erneuerung (F1) | teilweise: die Ansicht zeigt die Kohorten der Sitze |
| L-A | Etiketten (ehrlich/Angreifer) sind i.i.d. und der Regel unbekannt | Komiteewahrscheinlichkeiten (Lemma L1) | nein |
| B-A | Für Sortition (Modell C) existiert ein unverzerrbarer, öffentlich prüfbarer Zufall | Modell C | nein: es gibt keinen PQ-VRF im Code; der Commit-Reveal-Beacon in `research/beacon.py` erlaubt `2^t` Verzerrung durch t zurückhaltende Teilnehmer |
| E-A | Ein Kern vertrauenswürdiger Bürgen existiert | Modell E | nein, widerspricht dem Verzicht auf dauerhafte Gründerprivilegien |

## 3. Was ausdrücklich NICHT angenommen wird

* Verschiedene Schlüssel bedeuten verschiedene Betreiber: **nein**. Die
  Ansicht `/v1/decentralization` zeigt Betreiber als UNKNOWN und
  deklarierte Organisationen als CONDITIONAL.
* Verschiedene Kohorten bedeuten verschiedene Betreiber: **nein**. K1
  begrenzt Sitze einer *zeitlich konzentrierten* Gruppe; eine Gruppe mit
  Geduld verteilt sich über Kohorten.
* Zufallsauswahl verhindert Sybils: **nein** (Douceur 2002; Lemma L1).
* Eine Simulation ohne beobachtete Fehler beweist eine
  Fehlerwahrscheinlichkeit null: **nein** (Regel der Drei).

## 4. Reduktion der Abhängigkeit von A1

Der Auftrag fragt, wie die Abhängigkeit von A1 verringert werden kann.

* v0.26 macht `V` unter A1 allein herleitbar (`V_dynamic`), statt die
  stärkere Zusatzannahme "kein weiterer Sitz im Recycling-Horizont" zu
  brauchen. Der Wert wird kleiner (ehrlicher), die Annahme schwächer.
* K1 macht die Verletzung von A1 durch *eine zeitlich konzentrierte
  Gruppe* unmöglich, sofern `⌈mc/cap⌉` bzw. `⌈mb/cap⌉` Kohorten nicht
  erreicht werden. Damit wird A1 für diese Angreiferklasse aus einer
  Annahme zu einer Folgerung (unter K-A1).
* Für verteilte Gruppen bleibt A1 eine Annahme. Ohne verlässliche
  Identitätsprüfung ist sie nicht zu beweisen (Douceur 2002; Budish,
  Lewis-Pye und Roughgarden 2024 zeigen, dass ab 1/3 Angreiferanteil in
  quasi-erlaubnisfreien, teilweise synchronen Netzen keine
  EAAC-Eigenschaft erreichbar ist).
