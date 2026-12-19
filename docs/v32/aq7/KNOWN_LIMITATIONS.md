# Bekannte Grenzen (Stand v0.32, `dev-adaptive-q7`)

Maßgeblich ist TODO.md. Diese Liste fasst den Stand dieses Arbeitspakets zusammen.

1. **Bei 28 Sitzen wird F = 8 verfehlt.** Die Toleranz ist 7, weil Q7 selbst so gebaut ist.
2. **Maximalität nur bei ungeradem d** bewiesen. Bei geradem d ist offen, ob eine nicht
   budgetförmige größere Familie existiert.
3. **Kein formales Modell** (Q7-001a). Beweise auf Papier, Prüfungen bis n = 20 erschöpfend.
4. **Rekonfiguration nur in der Laborengine** (Q7-003a). omuntad kann die Größe nicht live
   ändern. Die Benutzeroberfläche sagt das ausdrücklich.
5. **Wiederaufnahme nach Halt** ist im Loopback-Netz mit 28 Guardians für Q7 und AQ7 wiederholt gemessen. Die Messwerte begründen keine Zeitgrenze für WAN oder größere Netze ([Testbericht](TEST_REPORT.md#q7-003b--wiederanlauf-und-partition-mit-28-guardians)).
6. **Lieferbelege ab 196 Sitzen**: Genesis wird abgelehnt (SCALE-001b/f). Damit sind
   Leiterstufen ab 196 im Node derzeit nicht startbar.
7. **2-MiB-Rahmen** ab ≈ 316 Signaturen (SCALE-001h): Zertifikate und Konfigurationen ab
   560 Sitzen passen nicht.
8. **Echte Mehrprozess-Netze nur bis 28 Sitze** gemessen.
9. **Korrelierte Fehler** lassen sich durch Größe nicht ausgleichen (THIRTY_YEAR_MODEL.md).
10. **PoCC**: 64 GiB passt zu keinem k = 32-Plot. Bandbreite ist eine Messung durch Prüfer
    und kein Beweis. Die beweisbare Euro-Untergrenze ist 0.
11. **Vakanzen** werden nicht ausdrücklich abgelehnt (sie entstehen im Labor nicht).
12. **`conflict_possible` ist für n > 8 konservativ** (meldet „möglich“, wenn die globale
    Schranke es nicht ausschließt).
13. Ein sporadischer Fehlschlag im v0.31-Speichermarkt-Test trat in der ersten Baseline
    einmal auf und war danach 6 von 6 Mal grün (BASE-001f).
14. Nichts davon ist für ein öffentliches Netz oder Mainnet freigegeben.
