# Architektur und Versionsgrenzen

Wallet und Explorer lesen den lokalen Full Node. Die Wallet verifiziert die Zertifikate
gegen den angehefteten Genesis-Fingerprint und hält ihren eigenen Seed. Ein Guardian
ist ein Full Node mit zusätzlicher Stimme. Kandidatur und Abrufbereitschaft sind Zustände.
Der Node besitzt separate Transport-, Dienst- oder Guardian- und Auszahlungsschlüssel.

Im Labor erzeugt devnet init für v21-custody die Dienst- und Auszahlungsschlüssel der
Full Nodes, sofern kein externes Roster übergeben wird. Die öffentlichen Schlüssel
stehen in der Genesis. Ein Wechsel der Regeln erfordert eine neue Genesis und ein
neues Datenverzeichnis. Bestehende v0.19- und v0.20-Profile bleiben lesbar.
Die Wallet rekonstruiert den Registry-Zustand einschließlich fragmentbezogener Werte.
Der Explorer verwaltet keine Schlüssel.

Der Dienst läuft in node/custody.py. core/custody.py definiert die deterministische
Aufteilung, core/registry.py die Abrechnung. ledger.py speichert die zertifizierte
Historie sowie ausstehende Belege. Beim Start rekonstruiert die Node den Zustand
durch Prüfung der Historie. Unvollständige Coin-Abhängigkeiten verbleiben nach
Signaturprüfung in SQLite, begrenzt auf 4 MiB im Arbeitsspeicher. Verdrängte Belege
brauchen erneute Synchronisation. Ein lokaler Präfix belegt nur die Sicht des Peers.

Der Kontrollpfad unter audit/ ist separat. Accounts berechnet alle statischen
v21-Guthaben, Sperren, Gebühren, Auszahlungen und Recyclingquoten mit eigenen
Ganzzahlformeln. Der Ledger authentifiziert die Eingaben. Das Referenzmodell
verweigert Sitzänderungen und benötigt den Präfix ab Genesis. Die Vergleiche
decken Konten des Registers ab, keine Garantie über unbekannte Coin-Entscheidungen.
