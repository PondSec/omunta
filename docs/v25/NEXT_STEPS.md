# Nächste Schritte nach v0.25

Reihenfolge nach Nutzen für die Freigabe eines öffentlichen Testnets.

1. **Feldmessung im privaten Mehrpersonen-Testnet** mit `v25-secure`:
   Messwerkzeug, das vorregistrierte Sanktionsversuche gegen ein
   laufendes Netz ausführt und einen Bericht mit Scope `this-network` und
   passender Chain-ID erzeugt (einziger Weg zu OBSERVED-Status).
2. **Mehrere Angreiferidentitäten messen** (V < 1, Rückfluss über den
   Recycling-Pool) in den Geometrien [4,4,4,4] und [7,7,7,7].
3. **Recycling-Rückfluss schließen** (Konsensänderung, neues Profil):
   Recycling-Quoten für eine Beweisfrist aussetzen oder an den
   Full-Node-Pool leiten, damit V = 1 auch bei regionalen Geometrien
   beweisbar wird. Vorher Wirkung auf Anreize ehrlicher Guardians prüfen.
4. **Rotation gegen Block-Eintritt härten** – nur als ausdrücklich
   dokumentierte Änderung der Auswahlstrategie: Begrenzung neuer Sitze je
   Region und Wahl, Mindestabstand innerhalb einer Zulassungskohorte oder
   überprüfbarer Zufall aus zertifizierten Daten. Mit
   `tools/v25/rotation_concentration.py` vorher/nachher vergleichen.
5. **Deckung neuer Mandate:** Prüfen, ob ein neues Mitglied erst nach
   einer Mindestreserve (aus eigener Vergütung, keine Einzahlung) volles
   Stimmrecht erhält – Achtung: Das darf keine Vermögensanforderung werden.
6. **Beweisformate** für ungültige Zertifizierung und widersprüchliche
   Zustandsbestätigungen, damit mehr Fehlverhalten objektiv sanktionierbar
   wird.
7. **Lauf über eine volle normative Sperrfrist** (180 Tage) im privaten
   Testnet, um Reifung, Fristen und Historie unter echten Parametern zu
   beobachten.
8. **Messung auf schwacher Hardware** (Pi Zero 2 W, Pi 5) des
   v25-Mehraufwands.
9. **Finanzierung nach der Emission:** Gebührenmodell und Nachfrage
   untersuchen; Break-even 3.456 OMT/Tag für das Reserveniveau von Jahr 1.
10. **Formale Verifikation** von Satz 1 (z. B. TLA+ oder ein
    Beweisassistent) und externer Review von `core/reserve.py`.
11. **Long-Range-Schutz** (Checkpoints mit sozialem Konsens oder
    Schlüssellöschung) – siehe Lewis-Pye & Roughgarden.
