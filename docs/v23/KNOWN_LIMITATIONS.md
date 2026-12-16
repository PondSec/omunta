# Freigabegrenzen v0.23

| Stufe | Status | Bedingung |
|---|---|---|
| Isoliertes Labor | Forschung | Wegwerfnetz, explizites Profil, abgesenkte Qualifikationswerte sichtbar |
| Unabhängiges privates Mehrpersonen-Testnet | HARD FAIL | Mehrere reale Betreiber und absichtlich gestörter Generationenwechsel stehen aus |
| Öffentliches Testnet | HARD FAIL | Sicherheit bei konkurrierenden Wechseln, zu langen Berichten, Entzug, fehlenden Nachfolgern und Recovery offen |
| Mainnet | HARD FAIL | Unabhängiger Audit, Produktionsbetrieb, Sicherheitsnachweis und weitere Gates offen |

Der Restore nach einem gewöhnlichen Wechsel und nach einem unterbrochenen
Seal wurde mit SQLite geprüft. Die Freeze- und READY-Nachrichten haben
keinen verifizierten persistierenden Abrufpfad über wechselnde Peers.
Bestätigte Anträge können beim Kopfwechsel erneut gestellt werden müssen.
Die bisherige Korrektur beweist keine Inklusionsfrist.

Der Planer kann fehlende Nachfolger markieren. Das Ablaufbudget
`max_overdue_elections` ist bisher nicht erzwungen. Bei der nächsten
Iteration ist ein zertifizierter Wiederaufnahmeweg nötig, der keine
abgelaufenen Stimmen reaktiviert und neue Mitglieder vor einem
unumkehrbaren Halt prüfen kann. Eine chronische Lücke darf nicht als
funktionierende Rotation ausgewiesen werden.

Eine unabhängige Full-Node-Betreiberidentität bleibt unerkennbar.
Zugelassene Aliase und Betreiberkompromittierung können ein Quorum
erreichen. Wirtschaftliche Servicezulassung nach dem Netzstart,
Aufnahme alter Quittungen bei Partition und tatsächliche Nachfrage
bleiben offen. Das 20×/40%-Profil ist eine Laborentscheidung. Gebühren,
Reserve und Recycling haben keinen Stimmrechtseffekt.

Die v0.22-Testdaten zu SSD, Bootstrap, Browser und Skalierung bleiben als
historische Referenz erhalten. In v0.23 fehlen vollständige N01–N08 nach
einem Schlüsselwechsel, der stabile 64-Guardian-Lauf, eine reale
Betriebswoche sowie Pi-/Dell-Messungen. Browser-Workflow, private
Zahlungen, eine vollständige neue SBOM und externe Prüfung stehen aus.
