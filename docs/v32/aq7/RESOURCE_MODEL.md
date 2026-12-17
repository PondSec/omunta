# Ressourcenmodell

## Ressourcen und ihre Rolle

| Ressource | zählt für Kandidatur | Grund |
|---|---|---|
| an den Schlüssel gebundener Proof-of-Space (k ≥ 32) | ja (S) | nicht billig vervielfachbar, kryptografisch prüfbar |
| gleichzeitig gemessener Upload | ja (B) | ein Anschluss kann nur einmal je Fenster gezeigt werden |
| Tresorspeicher (Nutzerdateien) | nein | Self-Dealing möglich |
| OMT-Guthaben, Reserve | nein | kein Stake, kein Stimmgewicht |
| Betriebsalter, Zahl der Schlüssel | nein | würde Gründer bzw. Sybils bevorzugen |

## Kapazität und Nicht-Verstärkung

C(S, B) = min(⌊S/S0⌋, ⌊B/B0⌋) mit Σ C(S_i, B_i) ≤ C(ΣS_i, ΣB_i) (Satz P1).
Die Minimumbildung verhindert, dass viel Speicher fehlende Bandbreite ersetzt oder
umgekehrt.

## Was das Modell nicht leistet

* Es bindet Ressourcen, keine Personen. Ein Betreiber mit großer Infrastruktur erhält
  proportional viele Einheiten. Begrenzt wird das nur durch den Kohorten-Cap und die
  Regionsstruktur (ROTATION.md) und nicht durch PoCC selbst.
* Ein Angreifer mit ohnehin vorhandenem, ungenutztem Speicher und Upload hat keine
  Grenzkosten (ECONOMIC_SECURITY.md, beweisbare Untergrenze 0 €).
* Professionelle Betreiber zahlen je Einheit weniger (angenommen: 35 % der Haushaltskosten).

## Einheitenmix (ASSUMED, für die Ökonomie)

55 % der Teilnehmer mit 1 Einheit, 25 % mit 2, 15 % mit 4, 5 % mit 8.
