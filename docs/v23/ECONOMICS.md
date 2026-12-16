# Dienstrechte und Reserve

Das laufende v23-Profil erbt die v0.22-Wirtschaft für Full Nodes mit
Genesis-Dienstrechten und für Guardians mit aktuellen Mandaten. Eine
Kauftransaktion, Reserve oder höhere Vergütung ändert keine Berechtigung.
Emissionsbudget, Halvings, 54/46 und No-Burn werden durch den Handover
nicht geändert. Ausgeschiedene Mandate nehmen ihre Reserven und
Ansprüche mit. Neue Guardians verdienen nach der eigenen nachgewiesenen
Beteiligung. Eine unabhängige Rechnung vergleicht jeden Schritt im
simulierten Handover, einschließlich alter und neuer Zahlungszertifikate.

Das frühere Modell participation.py verwendet einen Bond. Es wurde
hier nicht aktiviert. Die alternative Kapazitätsstudie beginnt ohne
Einlage und setzt bereits geprüfte, föderiert zertifizierte Dienstrechte
voraus. Alle gewährten Rechte werden individuell rotiert. Ein Recht
bringt keine Stimme. Bei ursprünglich 28 Anbietern und 1.500 zusätzlich
erteilten Rechten für denselben Betreiber sind 1.501 von 1.528
Zuweisungen wirtschaftlich unter seiner Kontrolle. Mit fixem 28er-Limit
bleibt seine Quote ohne Abgabe bestehender Rechte bei 1/28. Das feste
Limit eröffnet allerdings keinen Platz für einen neu qualifizierten
ehrlichen Betreiber. Rückgabe, befristete Rechte und transparente
Neuprüfung sind deshalb vor einer Aktivierung zu untersuchen. Ohne
Einlagen, Hardwareerkennung oder externe Personendaten bleibt die
Erkennung gemeinsamer Kontrolle eine Aufgabe der föderierten Prüfer.

Für den Abschreckungsversuch ist der Nettoanreiz der externe oder
interne Gewinn minus Kosten minus erwarteter wirksamer Verlust. Dieser
Verlust ist Reserve × Entdeckungswahrscheinlichkeit × bedingte
Durchsetzungswahrscheinlichkeit × tatsächlich beim Angreifer
verbleibender Verlustanteil. Bei 0,46 OMT Reserve, 10 % Entdeckung,
10 % Durchsetzung und 10 % wirksamem Verlust beträgt der erwartete
Reserveschaden 0,00046 OMT. Bei 90 %, 90 % und 100 % beträgt er
0,3726 OMT. Damit ist eine prozentuale Reserve allein keine Aussage
darüber, ob eine konkrete Handlung wirtschaftlich unattraktiv ist.
Kollusion kann Entdeckung und Durchsetzung reduzieren sowie einen
Teil der Recyclingzahlungen indirekt zurückbringen. Keine dieser
Wahrscheinlichkeiten ist als Feldwert gemessen.

Die bestehende Studie über alle Halvings in src/omunta/research/economics.py
setzt nach der letzten Emission auf vorhandene Gebühren, Kundenmittel
und tatsächlich verfügbares Recycling. Kundenfinanzierte Aufträge
können auch bei null Emission als gewöhnliche Ausgaben vorhandener
Coins bezahlt werden. Selbstfinanzierung begründet keinen
Emissionsbonus. Ohne wiederkehrende Nachfrage oder ausreichende
Gebühren ist dauerhafte Kostendeckung offen.
[Rechenwerte](../../research/v23/service-capacity.json)
