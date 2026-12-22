"use strict";
// Only local UI labels go through this dictionary. Never translate transaction data.
// English is the source text in index.html and app.js; tests/ux/test_ui_i18n.py checks that every label has a German entry.
const german = {
  "Balance unavailable until synchronization completes.": "Guthaben erst nach erfolgreicher Synchronisierung verfügbar.",
  // page frame
  "Omunta Wallet": "Omunta Wallet",
  "Skip to content": "Zum Inhalt springen",
  "Language": "Sprache",
  "Switch between light and dark": "Zwischen hell und dunkel wechseln",
  "Menu": "Menü",
  "Location": "Ort",
  "Lock": "Sperren",
  "Wallet sections": "Bereiche der Wallet",
  "My wallet": "Meine Wallet",
  "Overview": "Übersicht", "Send": "Senden", "Receive": "Empfangen", "Activity": "Verlauf",
  "Security": "Sicherheit", "Vault": "Tresor", "Backup & settings": "Sicherung & Einstellungen",
  "For operators": "Für Betreiber", "Operator earnings": "Betreiber-Einnahmen", "Network": "Netzwerk",
  "Test network. Amounts here are not real money.": "Testnetz. Die Beträge hier sind kein echtes Geld.",
  "Test network ": "Testnetz ", "node ": "Knoten ",
  "Locks itself after ": "Sperrt sich nach ", " min without use": " Min. ohne Nutzung",
  "Safety stop.": "Sicherheitsstopp.",
  "The network reports two contradicting confirmations. Do not send or accept payments until the operators have fixed this.": "Das Netz meldet zwei widersprüchliche Bestätigungen. Sende oder empfange keine Zahlungen, bis die Betreiber das behoben haben.",

  // gate
  "Unlock wallet": "Wallet entsperren",
  "Enter your password to open your wallet.": "Gib dein Passwort ein, um deine Wallet zu öffnen.",
  "Password": "Passwort", "Unlock": "Entsperren",
  "Welcome to Omunta": "Willkommen bei Omunta",
  "Create a new wallet or restore one you already have.": "Erstelle eine neue Wallet oder stelle eine vorhandene wieder her.",
  "New wallet": "Neue Wallet", "Restore wallet": "Wallet wiederherstellen",
  "Choose a password": "Passwort wählen",
  "At least 8 characters. You need it every time you open the wallet.": "Mindestens 8 Zeichen. Du brauchst es jedes Mal, wenn du die Wallet öffnest.",
  "Repeat password": "Passwort wiederholen",
  "Your password stays on this computer. It only locks the wallet file here and is never sent anywhere.": "Dein Passwort bleibt auf diesem Computer. Es verschließt nur die Wallet-Datei hier und wird nirgendwohin gesendet.",
  "Create wallet": "Wallet erstellen",
  "Recovery code": "Wiederherstellungscode",
  "The code you wrote down when you created the wallet.": "Der Code, den du beim Erstellen der Wallet aufgeschrieben hast.",
  "New password for this computer": "Neues Passwort für diesen Computer",
  "Write this code down on paper now.": "Schreibe diesen Code jetzt auf Papier.",
  "With it you can get your money back if this computer breaks. Anyone who knows it can spend your money. It is shown only once.": "Damit bekommst du dein Guthaben zurück, falls dieser Computer kaputtgeht. Wer den Code kennt, kann über dein Guthaben verfügen. Er wird nur einmal angezeigt.",
  "I have written the code down and keep it in a safe place.": "Ich habe den Code aufgeschrieben und bewahre ihn sicher auf.",
  "Continue": "Weiter",
  "Wallet not reachable": "Wallet nicht erreichbar",
  "The wallet program on this computer does not answer. Is it running?": "Das Wallet-Programm auf diesem Computer antwortet nicht. Läuft es?",
  "Open the wallet with the link from the start command. It contains a one-time access key (wallet-ui.token).": "Öffne die Wallet über den Link aus dem Startbefehl. Er enthält einen einmaligen Zugangsschlüssel (wallet-ui.token).",
  "The two passwords are not the same.": "Die beiden Passwörter stimmen nicht überein.",
  "Your recovery code": "Dein Wiederherstellungscode",
  "Your wallet is ready. One last important step:": "Deine Wallet ist bereit. Ein letzter wichtiger Schritt:",

  // overview
  "Your balance and latest payments.": "Dein Guthaben und die letzten Zahlungen.",
  "Last observed balance": "Zuletzt erfasster Kontostand",
  "Observed at step ": "Erfasst bei Schritt ",
  "Checking balance…": "Guthaben wird geprüft…",
  "Available balance": "Verfügbares Guthaben",
  "On the way to you": "Unterwegs zu dir", "usable once confirmed": "nutzbar nach Bestätigung",
  "Being sent": "Wird gesendet", "waiting for confirmation": "wartet auf Bestätigung",
  "Recent activity": "Letzte Aktivität", "Show all": "Alle anzeigen",
  "No payments yet.": "Noch keine Zahlungen.", "Show my address to receive money": "Meine Adresse zum Empfangen anzeigen",
  "Details: coins in this wallet": "Details: Coins in dieser Wallet",
  "Your balance is made of single coins.": "Dein Guthaben besteht aus einzelnen Coins.",
  "Which coins are unspent is reported by the node. The wallet checks where each coin came from itself.": "Welche Coins noch nicht ausgegeben sind, meldet der Knoten. Woher jeder Coin stammt, prüft die Wallet selbst.",
  "Right now there are ": "Gerade sind es ", " coin(s); the largest is ": " Coins; der größte ist ",
  "Coin": "Coin", "Amount": "Betrag", "Origin": "Herkunft", "State": "Zustand", "No coins yet.": "Noch keine Coins.",
  "available": "verfügbar", "being spent": "wird ausgegeben", "spent": "ausgegeben", "returned": "zurückerstattet",
  "spent, not yet checked": "ausgegeben, noch nicht geprüft", "possibly outdated": "eventuell veraltet",
  "contradicting data": "widersprüchliche Daten", "unknown": "unbekannt", "checked": "geprüft", "not checked": "nicht geprüft",
  "Completed": "Abgeschlossen", "In progress": "In Bearbeitung", "Failed, money returned": "Fehlgeschlagen, Geld zurück",
  "Not yet checked": "Noch nicht geprüft",
  "Up to date": "Aktuell", "Possibly outdated": "Eventuell veraltet", "No connection": "Keine Verbindung",
  "Safety stop": "Sicherheitsstopp", "Connecting…": "Verbinde…", "Checked up to step ": "Geprüft bis Schritt ",

  // send
  "Send money": "Geld senden",
  "Enter the recipient's address and the amount. You can check everything before it is sent.": "Gib die Adresse des Empfängers und den Betrag ein. Vor dem Senden kannst du alles prüfen.",
  "Progress": "Fortschritt", "Details": "Angaben", "Check": "Prüfen", "Done": "Fertig",
  "Recipient address": "Adresse des Empfängers", "From QR image": "Aus QR-Bild",
  "Paste the address the recipient gave you, or choose a picture of their QR code.": "Füge die Adresse ein, die du bekommen hast, oder wähle ein Bild des QR-Codes.",
  "Available:": "Verfügbar:",
  "More options: fee and message": "Weitere Optionen: Gebühr und Nachricht",
  "Network fee": "Netzgebühr",
  "A small fee for the network. The suggested value is fine for almost every payment.": "Eine kleine Gebühr für das Netz. Der vorgeschlagene Wert passt für fast jede Zahlung.",
  "Private message (optional)": "Private Nachricht (optional)",
  "Use the recipient’s message key. This wallet keeps an encrypted copy of your sent message.": "Nutze den Nachrichtenschlüssel des Empfängers. Diese Wallet speichert eine verschlüsselte Kopie deiner gesendeten Nachricht.",
  "Copy message key": "Nachrichtenschlüssel kopieren", "Message key copied": "Nachrichtenschlüssel kopiert",
  "Enter the recipient’s message key.": "Gib den Nachrichtenschlüssel des Empfängers ein.",
  "All": "Alle", "Incoming": "Eingänge", "Outgoing": "Ausgänge", "Messages": "Nachrichten",
  "Operator payouts": "Betreiber-Auszahlungen", "Filter payments": "Zahlungen filtern",
  "First seen": "Zuerst gesehen", "Sent at": "Gesendet am", "Time unknown": "Uhrzeit unbekannt",
  "First seen is when this wallet verified the receipt. The payment may be older.": "„Zuerst gesehen“ gibt an, wann diese Wallet den Eingang erstmals geprüft hat. Die Zahlung kann älter sein.",
  "No local copy of this message.": "Keine lokale Kopie der Nachricht vorhanden.",
  "This message could not be decrypted.": "Diese Nachricht konnte nicht entschlüsselt werden.",
  "Between my addresses": "Eigene Umbuchung", "Local time": "Ortszeit", "Change address": "Wechselgeldadresse",
  "My receiving address": "Meine Empfangsadresse", "Input address": "Absenderadresse (Eingabe)",
  "Sender’s network fee": "Netzwerkgebühr des Absenders", "History may be incomplete.": "Der Verlauf ist möglicherweise unvollständig.",
  "No matching payment.": "Keine passende Zahlung gefunden.", "Check with node": "Beim Knoten prüfen",
  "Recipient's message key": "Nachrichtenschlüssel des Empfängers",
  "The recipient finds it under Receive → Details (ML-KEM-768).": "Der Empfänger findet ihn unter Empfangen → Details (ML-KEM-768).",
  "Check your payment": "Zahlung prüfen", "Once sent, a payment cannot be taken back.": "Eine gesendete Zahlung kann nicht zurückgeholt werden.",
  "The payment is only completed when all coins used for it are confirmed. If that fails, the amount comes back to you automatically.": "Die Zahlung ist erst abgeschlossen, wenn alle dafür verwendeten Coins bestätigt sind. Klappt das nicht, kommt der Betrag automatisch zu dir zurück.",
  "Back": "Zurück", "Send now": "Jetzt senden",
  "The picture is too large. Please choose a QR image under 2 MB.": "Das Bild ist zu groß. Bitte wähle ein QR-Bild unter 2 MB.",
  "No Omunta address found in this picture. Please type the address instead.": "In diesem Bild wurde keine Omunta-Adresse gefunden. Bitte gib die Adresse von Hand ein.",
  "Address taken from the QR code": "Adresse aus dem QR-Code übernommen",
  "This is not a valid Omunta address. It starts with “omt” and is 75 characters long.": "Das ist keine gültige Omunta-Adresse. Sie beginnt mit „omt“ und ist 75 Zeichen lang.",
  "Please enter an amount, for example 1.5.": "Bitte gib einen Betrag ein, zum Beispiel 1,5.",
  "Please enter a valid fee.": "Bitte gib eine gültige Gebühr ein.",
  "To": "An", "Total": "Gesamt", "Change back to you": "Wechselgeld an dich", "Message": "Nachricht",
  "none": "keine", "Coins used": "Verwendete Coins",
  "Your available balance is not enough for this amount and the fee.": "Dein verfügbares Guthaben reicht für diesen Betrag und die Gebühr nicht aus.",
  "Payment is on its way": "Die Zahlung ist unterwegs",
  "It is usually completed within a few seconds. The wallet marks it as completed only after it has checked the confirmations itself.": "Meist ist sie in wenigen Sekunden abgeschlossen. Die Wallet zeigt sie erst als abgeschlossen an, wenn sie die Bestätigungen selbst geprüft hat.",
  "Follow the payment": "Zahlung verfolgen", "New payment": "Neue Zahlung",

  // receive
  "Receive money": "Geld empfangen",
  "Give this address to the person who wants to pay you, or let them scan the QR code. You can use it as often as you like.": "Gib diese Adresse der Person, die dir etwas zahlen möchte, oder lass sie den QR-Code scannen. Du kannst sie beliebig oft verwenden.",
  "QR code of the selected address": "QR-Code der ausgewählten Adresse",
  "Address": "Adresse", "Copy address": "Adresse kopieren", "New address": "Neue Adresse",
  "A new address helps keep your payments apart. All addresses belong to this wallet.": "Eine neue Adresse hilft, Zahlungen auseinanderzuhalten. Alle Adressen gehören zu dieser Wallet.",
  "Details: message key": "Details: Nachrichtenschlüssel",
  "Senders need this key to attach a private message (ML-KEM-768).": "Absender brauchen diesen Schlüssel, um eine private Nachricht anzuhängen (ML-KEM-768).",
  "Main address": "Hauptadresse", "Address ": "Adresse ",
  "Address copied": "Adresse kopiert",
  "Copying did not work. Please select the address and copy it by hand.": "Kopieren hat nicht geklappt. Bitte markiere die Adresse und kopiere sie von Hand.",
  "New address created": "Neue Adresse erstellt",

  // activity
  "All payments you sent and received.": "Alle Zahlungen, die du gesendet und empfangen hast.",
  "No activity yet.": "Noch keine Aktivität.",
  "Sent": "Gesendet", "Operator payout": "Betreiber-Auszahlung", "Returned to you": "Zurückerstattet", "Received": "Empfangen",
  "Loading…": "Lädt…", "Status": "Status",
  "Transaction ID": "Transaktions-ID", "Checked by this wallet": "Prüfung durch diese Wallet",
  "Status reported by the node": "Vom Knoten gemeldeter Status",
  "Payment details": "Zahlungsdetails", "Close": "Schließen", "Technical details": "Technische Details",

  // operator earnings
  "For people who run a node. See what your node has earned and when locked amounts are released.": "Für Menschen, die einen Knoten betreiben. Sieh, was dein Knoten verdient hat und wann gesperrte Beträge frei werden.",
  "Link your operator ID to see earnings and releases. You find the ID in the operator console of your node.": "Verknüpfe deine Betreiber-ID, um Einnahmen und Freigaben zu sehen. Die ID findest du in der Betreiberkonsole deines Knotens.",
  "Operator ID": "Betreiber-ID", "Operator ID (64 characters)": "Betreiber-ID (64 Zeichen)", "Link": "Verknüpfen",
  "Ready to pay out": "Bereit zur Auszahlung", "Locked reserve": "Gesperrte Reserve", "released step by step": "wird schrittweise frei",
  "Earnings": "Einnahmen", "Upcoming releases": "Nächste Freigaben", "Round": "Runde",
  "active": "aktiv", "on probation": "auf Probe", "candidate": "Kandidat", "retired": "ausgeschieden", "excluded": "ausgeschlossen",
  "removed": "entfernt", "leaving": "tritt aus",
  "no seat": "kein Sitz", "seat ": "Sitz ", " · round ": " · Runde ",
  "Role": "Rolle", "From new coins": "Aus neuen Coins", "From fees": "Aus Gebühren", "From recycling": "Aus Recycling",
  "Already paid out": "Bereits ausgezahlt", "Taken away (penalty)": "Eingezogen (Strafe)",
  "Audit credit ready to pay out": "Auszahlbare Prüfgutschrift",
  "Delivered / assigned tasks": "Gelieferte / zugewiesene Aufgaben", "Observed rounds": "Beobachtete Runden",
  "Admission": "Aufnahme", "not possible yet": "noch nicht möglich",
  "Reward model": "Vergütungsmodell", "Guardian to Full Node weight": "Gewicht Guardian zu Full Node",
  "Guardian minimum share": "Mindestanteil Guardians",

  // vault
  "A vault key is like a master key for your documents in the Omunta vault. It is safe against future quantum computers.": "Ein Tresorschlüssel ist wie ein Generalschlüssel für deine Dokumente im Omunta-Tresor. Er ist auch gegen künftige Quantencomputer sicher.",
  "Research feature.": "Forschungsfunktion.",
  "Whoever loses the vault key loses access to the documents. Nobody can restore it for you. This page stores nothing.": "Wer den Tresorschlüssel verliert, verliert den Zugang zu den Dokumenten. Niemand kann ihn für dich wiederherstellen. Diese Seite speichert nichts.",
  "1. Create key": "1. Schlüssel erstellen", "2. Share with trusted people": "2. Mit Vertrauten teilen", "3. Restore key": "3. Schlüssel wiederherstellen",
  "Create a new vault key": "Neuen Tresorschlüssel erstellen",
  "You get a paper code. Write it down and keep it like a house key. It opens every document in your vault.": "Du bekommst einen Papiercode. Schreibe ihn auf und bewahre ihn auf wie einen Hausschlüssel. Er öffnet jedes Dokument in deinem Tresor.",
  "Create vault key": "Tresorschlüssel erstellen",
  "Write this code down now. It is shown only once and opens every document.": "Schreibe diesen Code jetzt auf. Er wird nur einmal angezeigt und öffnet jedes Dokument.",
  "Owner ID": "Besitzer-ID", "Print": "Drucken",
  "Share the key with trusted people": "Schlüssel mit Vertrauten teilen",
  "The key is cut into several slips. You give one slip to each trusted person. A few slips together open the vault again. A single slip is worthless and reveals nothing.": "Der Schlüssel wird in mehrere Zettel geteilt. Jede Vertrauensperson bekommt einen Zettel. Einige Zettel zusammen öffnen den Tresor wieder. Ein einzelner Zettel ist wertlos und verrät nichts.",
  "Paper code of the vault key": "Papiercode des Tresorschlüssels",
  "Number of slips": "Anzahl Zettel", "Slips needed to open": "Zettel nötig zum Öffnen", "Create slips": "Zettel erstellen",
  "Restore the key from slips": "Schlüssel aus Zetteln wiederherstellen",
  "Collect enough slips from your trusted people and enter them here.": "Sammle genug Zettel bei deinen Vertrauenspersonen und gib sie hier ein.",
  "Slips, one per line": "Zettel, einer pro Zeile", "Restore vault key": "Tresorschlüssel wiederherstellen",
  "You cannot need more slips than you create.": "Es können nicht mehr Zettel nötig sein, als du erstellst.",
  "Any ": "Beliebige ", " of the ": " der ",
  " slips open the vault. With fewer, nothing can be learned about the key.": " Zettel öffnen den Tresor. Mit weniger lässt sich nichts über den Schlüssel herausfinden.",
  "Slips created. Give each person one slip. A single slip is worthless.": "Zettel erstellt. Gib jeder Person einen Zettel. Ein einzelner Zettel ist wertlos.",
  "Vault key restored. Owner ID: ": "Tresorschlüssel wiederhergestellt. Besitzer-ID: ",

  // explorer inside the wallet, expert view
  "Look up every block, payment and address of the network.": "Schlage jeden Block, jede Zahlung und jede Adresse des Netzes nach.",
  "Block number, transaction, address (omt…) or coin": "Blocknummer, Transaktion, Adresse (omt…) oder Coin",
  "Search the blockchain": "Blockchain durchsuchen", "Search": "Suchen",
  "For experts": "Für Fachleute", "Expert view": "Expertenansicht",
  "Shows technical pages and details such as the network status and raw block data.": "Zeigt technische Seiten und Details wie den Netzstatus und rohe Blockdaten.",
  "Confirmed": "Bestätigt", "Pending": "Ausstehend", "Partly confirmed": "Teilweise bestätigt", "Failed": "Fehlgeschlagen",
  "Failed, refunded": "Fehlgeschlagen, erstattet", "unspent": "nicht ausgegeben",
  "Technical details (raw data)": "Technische Details (Rohdaten)", "Explorer overview": "Explorer-Übersicht",
  "Block ": "Block ", "Block": "Block", " signatures": " Signaturen", "Latest block": "Neuester Block", " rounds confirmed": " Runden bestätigt",
  "Coins issued": "Ausgegebene Coins", "Reward per round": "Vergütung je Runde", "Latest blocks": "Neueste Blöcke", "All blocks": "Alle Blöcke",
  "Latest payments": "Neueste Zahlungen", "← Newer": "← Neuer", "Older →": "Älter →",
  "Block hash": "Block-Hash", "Previous block": "Vorheriger Block", "Fees": "Gebühren", "Payouts": "Auszahlungen", "Fraud proofs": "Betrugsbeweise",
  "Membership change": "Mitgliedsänderung", "Signed by": "Signiert von", "New coins": "Neue Coins", "Confirmed by": "Bestätigt von",
  "guardian signatures": "Guardian-Signaturen", "Block details": "Blockdetails", "← Previous block": "← Vorheriger Block", "Next block →": "Nächster Block →",
  "From (coins spent)": "Von (verwendete Coins)", "To (new coins)": "An (neue Coins)", "Owner": "Besitzer",
  "New coins appear once every spent coin is confirmed.": "Neue Coins erscheinen, sobald jeder verwendete Coin bestätigt ist.",
  "Balance (unspent)": "Guthaben (nicht ausgegeben)", "as reported by the node": "laut Knoten", "Coins": "Coins",
  "Coins of this address": "Coins dieser Adresse", "Spent in": "Ausgegeben in", "No coins.": "Keine Coins.", "Coin ID": "Coin-ID",
  "Not found.": "Nicht gefunden.",
  "Nothing found. Enter a block number, an address starting with omt, or a 64-character transaction or coin ID.": "Nichts gefunden. Gib eine Blocknummer ein, eine Adresse, die mit omt beginnt, oder eine 64-stellige Transaktions- oder Coin-ID.",

  // network
  "Technical information about the test network this wallet is connected to.": "Technische Angaben zum Testnetz, mit dem diese Wallet verbunden ist.",
  "Network fingerprint": "Netz-Fingerabdruck", "Profile": "Profil", " (fast test timing)": " (beschleunigter Testtakt)",
  "Registry step": "Registerschritt", "Certified rounds": "Zertifizierte Runden", "Current reward per round": "Aktuelle Vergütung je Runde",
  "Issued so far": "Bisher ausgegeben", "Maximum supply": "Maximale Geldmenge", "Recycling pool": "Recycling-Pool",
  "Active guardians": "Aktive Guardians", "Connections of the node": "Verbindungen des Knotens",
  "Local supply check": "Lokale Mengenprüfung", "balanced": "ausgeglichen", "discrepancy": "Abweichung",
  "Global coin coverage": "Globale Coin-Abdeckung", "Signature": "Signatur",
  "Checked locally by this wallet": "Lokal von dieser Wallet geprüft", "up to step ": "bis Schritt ", "no": "nein", "Error": "Fehler",

  // settings
  "Keep a copy of your wallet and adjust how it looks.": "Bewahre eine Kopie deiner Wallet auf und passe ihr Aussehen an.",
  "Backup": "Sicherung",
  "Downloads a locked copy of this wallet. Keep it on a USB stick or another computer.": "Lädt eine verschlossene Kopie dieser Wallet herunter. Bewahre sie auf einem USB-Stick oder einem anderen Computer auf.",
  "Password for the backup": "Passwort für die Sicherung",
  "You need this password to open the backup later.": "Du brauchst dieses Passwort, um die Sicherung später zu öffnen.",
  "Download backup": "Sicherung herunterladen",
  "Backup downloaded. Keep the file and its password in a safe place.": "Sicherung heruntergeladen. Bewahre Datei und Passwort sicher auf.",
  "Appearance": "Darstellung", "Theme": "Ansicht", "Light": "Hell", "Dark": "Dunkel", "System": "System",
  "About this wallet": "Über diese Wallet", "Version": "Version", "Node": "Knoten",
  "Automatic lock": "Automatische Sperre", "after ": "nach ",
};
const language = (() => {
  const saved = localStorage.getItem("omunta-lang");
  if (saved === "de" || saved === "en") return saved;
  return (navigator.language || "en").toLowerCase().startsWith("de") ? "de" : "en";
})();
function labelFor(key) {
  if (language === "de" && Object.hasOwn(german, key)) return german[key];
  return key;
}
document.documentElement.lang = language;
const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
while (walker.nextNode()) {
  const node = walker.currentNode, key = node.data.trim();
  if (key && Object.hasOwn(german, key)) node.data = node.data.replace(key, labelFor(key));
}
for (const attr of ["aria-label", "placeholder", "title"]) {
  for (const el of document.querySelectorAll("[" + attr + "]")) el.setAttribute(attr, labelFor(el.getAttribute(attr)));
}
document.title = labelFor(document.title);
for (const el of document.querySelectorAll(".language")) {
  el.value = language;
  el.onchange = () => {
    if (!document.getElementById("recovery").hidden || !document.getElementById("send-review").hidden) {
      el.value = language;
      return;
    }
    localStorage.setItem("omunta-lang", el.value);
    location.reload();
  };
}
