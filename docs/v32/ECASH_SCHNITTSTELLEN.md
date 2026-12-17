# Omunta eCash: offenzuhaltende Kernschnittstellen (FUTURE-001a)

Stand: 2026-12-17. eCash ist eine **spätere, separat priorisierte Phase** (FUTURE-001, VERSCHOBEN).
Dieses Dokument ändert kein Protokoll; es hält fest, welche Eigenschaften der Kern nicht verbauen sollte.

## Anforderungen der späteren Phase

| Anforderung | Bedeutung |
|---|---|
| Private Zahlungen | Absender und Empfänger nicht öffentlich verknüpfbar |
| Vertrauliche Beträge | Beträge verborgen, Summen trotzdem prüfbar |
| Nichtverknüpfbarkeit | Ausgabe nicht mit Ausgabe derselben Person verknüpfbar |
| Doppelausgabeschutz | jede Einheit höchstens einmal ausgebbar, auch ohne Klartext |
| Post-Quanten | keine Sicherheitsannahme, die ein Quantenrechner bricht (auch nicht für Vertraulichkeit „jetzt speichern, später entschlüsseln“) |
| Eindeutige OMT-Bilanz | Gesamtmenge jederzeit prüfbar gleich der emittierten Menge; kein Burn, kein zusätzlicher Mint |
| Unabhängige Prüfung | Kryptografie nur aus geprüften Bibliotheken, externe Begutachtung vor Aktivierung |

## Schnittstellen, die der Kern offenhalten sollte

1. **Versionierte Transaktionsarten.** `core/coins.py` prüft heute genau eine Transaktionsform. Neue Arten
   müssen über ein genesis-gebundenes Profil und eine Typkennung hinzukommen können, ohne die Bytes alter
   Transaktionen zu ändern (gleiches Muster wie `v28-q7`).
2. **Bilanzschnittstelle.** Die globale Erhaltung (`Ledger.supply`, `Registry._check`) sollte einen
   eigenen Posten „abgeschirmter Bestand“ aufnehmen können, dessen Summe beim Ein- und Austritt exakt
   verbucht wird. Damit bleibt die OMT-Bilanz eindeutig, auch wenn Einzelbeträge verborgen sind.
3. **Nullifier-Menge statt Münz-IDs.** Doppelausgabeschutz für verborgene Münzen braucht eine
   append-only-Menge von Ausgabemarkern mit begrenztem Wachstum und Snapshot-Fähigkeit
   (Zusammenhang mit HEAL-001b, Snapshots > 64 MiB).
4. **Größenbudget.** PQ-Beweissysteme erzeugen große Belege; das Begrenzungsformat aus SCALE-001e
   (getrennt übertragene, verifizierbare Belege) sollte auch für Transaktionsbelege nutzbar sein.
5. **Memo- und Schlüsselkanal.** `core/memo.py` und ML-KEM-768 bieten bereits verschlüsselte Notizen;
   Empfängeradressen für spätere Zahlungen sollten getrennt von Signaturschlüsseln versioniert werden.
6. **Keine Annahmen über Klartextbeträge in Audit und Explorer.** Neue Auswertungen sollten Beträge als
   optional behandeln, damit spätere verborgene Beträge nicht zu falschen Anzeigen führen.

## Nicht jetzt

Keine Änderung am laufenden Zahlungsprotokoll, keine Auswahl eines Beweissystems, keine Implementierung.
Offene Forschungsfrage: welche PQ-sicheren, durch Bibliotheken verfügbaren Verfahren Vertraulichkeit von
Beträgen bei vertretbarer Belegsgröße erlauben.
