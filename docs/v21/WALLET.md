# Wallet und Auszahlungen

Wallet A und B verwenden getrennte verschlüsselte Dateien. Die Wiederherstellung
erfolgt über den gesicherten Wiederherstellungscode. Eine neue Empfangsadresse
wird unter Receive erstellt. Send akzeptiert Text oder eine QR-Bilddatei.
Empfänger, Betrag und Gebühr vor der finalen Bestätigung prüfen. Akzeptierte
HTTP-Einlieferung und zertifizierte Transaktion sind verschiedene Zustände.
Die lokale Verifikation bindet Inputs, Spend-Belege und Refunds. Die Ansicht
Operator zeigt nach Verknüpfung der ID die rekonstruierten Gutschriften und
Fälligkeiten. Verfügbarer Claim ist erst nach Zertifizierung ein Wallet-Coin.

Das optionale lokale Operatorfenster bietet Deutsch und Englisch. Die bisherigen
Wallet- und Explorer-Seiten enthalten weiterhin englische und zweisprachige
Bereiche. Keine vollständige Lokalisierung aller Fehlermeldungen. Die Verwaltung
akzeptiert eine signierte JSON-Zielrichtlinie und sendet weder den persönlichen
Wallet-Seed noch den privaten Auszahlungsschlüssel an den Browser. Offline auf
dem Rechner mit payout.key, nach unabhängigem Abgleich der Werte, ausführen.

```sh
c3t payout sign-policy --keys "$KEYS" --chain "$CHAIN" --confirm-chain "$CHAIN" \
  --operator "$OP" --to "$ADDRESS" --nonce 1 > policy.json
```

Die Nonce der Richtlinie bei jedem Wechsel erhöhen. Im Operatorfenster die
öffentliche policy.json importieren, Zieladresse eintragen und prüfen.
Zeitplan, Mindestbetrag und Freigabeauszahlung werden lokal gespeichert. Eine
manuelle Anforderung zahlt den gesamten verfügbaren Betrag an das bestätigte Ziel
ohne Mindestschwelle. Bei offener Auszahlung ist ein Zielwechsel gesperrt.
Der Online-Auszahlungsschlüssel muss für automatische Claims verfügbar sein.
Wer ihn kompromittiert, kann selbst Claims signieren. Die Zielrichtlinie ist
eine lokale Kontrolle. Einzelclaims ohne Online-Key sind im nächsten Abschnitt beschrieben.

## Einzelclaim ohne Online-Auszahlungsschlüssel

Bei der Einrichtung nur die öffentlichen Auszahlungsdaten registrieren und
payout.key auf dem Offline-Gerät aufbewahren. Beim Devnet erzeugt der
Initialisierer alle Testschlüssel zusammen. Für den Versuch vor dem ersten
Start payout.key separat sichern und außerhalb des Node-Verzeichnisses
aufbewahren. Der Test trennt Prozesse und Verzeichnisse auf demselben Host.
Er simuliert keine Hardware-Isolation.

Bei ausgeschalteter Automatik auf dem Knoten mit Dienst- oder Guardian-Key
die Zieladresse speichern. Im Operatorfenster den aktuellen Claim-Zähler
ablesen. Den Fingerabdruck, die Betreiber-ID und die Zieladresse unabhängig
prüfen. Auf dem Offline-Rechner mit dem Schlüsselverzeichnis KEYS ausführen.

```sh
c3t payout sign-claim --keys "$KEYS" --chain "$CHAIN" --confirm-chain "$CHAIN" \
  --operator "$OP" --to "$ADDRESS" --nonce "$NONCE" --amount 0.01 > claim.json
```

Nur claim.json übertragen. Im Operatorfenster importieren, Betrag, Ziel und
Zähler bestätigen und den Verlauf bis zur Bestätigung prüfen. Die Signatur
autorisiert exakt diesen Transfer. Eine separate Zielrichtlinie wird dabei
nicht benötigt. Der Zähler ist vom Richtlinienzähler unabhängig und beginnt
bei null. Die Signatur bleibt bis zum Verbrauch der Nonce gültig, auch nach
einer lokalen Änderung der Zieladresse. Keine konkurrierenden Freigaben
derselben Nonce signieren. Ein Neustart kann den signierten Auftrag erneut
senden. Die Registrierung verbucht ihn höchstens einmal.

Die Wallet merkt sich Deutsch oder Englisch im Browser. Während der
Anzeige des Wiederherstellungscodes oder einer Zahlungsprüfung ist der
Sprachwechsel blockiert. Fehlertexte und Teile der Detailansichten bleiben
englisch oder zweisprachig.
