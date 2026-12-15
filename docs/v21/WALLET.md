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
eine lokale Kontrolle. Vollständig offline signierte Einzelclaims sind noch
kein grafischer Workflow.
