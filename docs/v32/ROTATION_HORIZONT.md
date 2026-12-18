# Diversitätshorizont der Gründerablösung (ROT-001a)

Stand: 2026-12-17. Arbeitsstand: [TODO.md](../../TODO.md), ROT-001. Werkzeug
[tools/v32/rot_horizon.py](../../tools/v32/rot_horizon.py), Daten [research/v32/rot_horizon.json](../../research/v32/rot_horizon.json).

**Bestätigt:** Mit FIFO und Kohorten-Cap 1, Kohorten von 2.016 Runden zu 300 s (7 Tage) braucht eine volle
Diversität bei 308 Sitzen `⌈(308−1)/1⌉ = 307` neue Kohorten, also **307 Wochen (≈ 5,9 Jahre)**
Aufnahmehistorie. Wenn ausschließlich Gründer zur Kohorte 0 gehören, braucht
die vollständige Ablösung 308 neue Kohorten. Bei 64 Sitzen ergibt
dieselbe Formel die in v0.26 genannten 63 Wochen. Das ist eine **Untergrenze**: Sie setzt voraus, dass
in jeder Kohorte mindestens ein qualifizierter Bewerber aufgenommen wird und rechtzeitig eine Wahl stattfindet.

**Zielkonflikt (Satz K1):** Eine Gruppe, die innerhalb einer Woche aufgenommen wurde, hält höchstens
`cap·(⌈2016/W⌉+1)` Sitze gleichzeitig. Kürzere Kohorten oder größere Caps verkürzen den Horizont, erhöhen
aber genau diese Schranke:

| Sitze | Cap | Kohorte (Runden) | volle Diversität (Wochen) | Gruppe aus einer Woche hält höchstens |
|---:|---:|---:|---:|---:|
| 308 | 1 | 2.016 | 307 | 2 |
| 308 | 2 | 2.016 | 153 | 4 |
| 308 | 4 | 2.016 | 76 | 8 |
| 308 | 1 | 288 | 43,9 | 8 |
| 308 | 8 | 2.016 | 38 | 16 |
| 308 | 8 | 288 | 5,4 | 64 |
| 140 | 1 | 2.016 | 139 | 2 |
| 64 | 1 | 2.016 | 63 | 2 |

Für 308 Sitze (7 × 44) beträgt die kleinste AQ7-Blockade 93 Sitze. Für 28
Sitze sind es 8. Das Werkzeug berechnet diese Grenzen mit
[`aq7.min_blocking`](../../src/omunta/core/aq7.py) für alle auf sieben gleich
große Regionen verteilbaren Tabellenzeilen. Bei 64 Sitzen ist diese Geometrie
nicht definiert. Ein K1-Wert unterhalb der Blockadegrenze schließt in diesem
Modell eine Blockade durch genau eine solche Aufnahmewoche aus. Die Aussage
gilt für feste Caps und gewöhnliche Aufnahmekohorten nach dem Gründerübergang.
