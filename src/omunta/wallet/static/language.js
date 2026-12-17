"use strict";
// Only local UI labels go through this dictionary. Never translate transaction data.
const german = {
  "Omunta Wallet – private testnet":"Omunta Wallet – privates Testnetz",
  "Skip to content":"Zum Inhalt",
  "Private research testnet · test units have no intended monetary value":"Privates Forschungsnetz · Testeinheiten haben keinen vorgesehenen Geldwert",
  "Unlock wallet":"Wallet entsperren","Passphrase":"Passwort","Unlock":"Entsperren",
  "Set up wallet":"Wallet einrichten","Create new":"Neu erstellen","Restore":"Wiederherstellen",
  "New passphrase (at least 8 characters)":"Neues Passwort (mindestens 8 Zeichen)",
  "Repeat passphrase":"Passwort wiederholen",
  "The passphrase encrypts the wallet file on this computer (scrypt + AES-256-GCM). It is never sent to a node.":"Das Passwort verschlüsselt die lokale Wallet-Datei mit scrypt und AES-256-GCM. Kein Knoten erhält das Passwort.",
  "Create wallet":"Wallet erstellen","Recovery code":"Wiederherstellungscode",
  "New passphrase":"Neues Passwort","Restore wallet":"Wallet wiederherstellen",
  "Write down your recovery code":"Wiederherstellungscode aufschreiben",
  "Whoever has this code controls the funds. Store it offline. It is shown only now.":"Wer diesen Code kennt, verfügt über das Guthaben. Bewahre ihn offline auf. Er wird nur einmal angezeigt.",
  "I have written the code down.":"Ich habe den Code aufgeschrieben.","Continue":"Weiter",
  "Toggle dark or light theme":"Helle oder dunkle Ansicht wählen","Theme":"Ansicht","Lock":"Sperren",
  "Wallet sections":"Wallet-Bereiche","Overview":"Übersicht","Send":"Senden","Receive":"Empfangen",
  "Activity":"Verlauf","Network":"Netzwerk","Settings":"Einstellungen",
  "Safety halt.":"Sicherheitsstopp.",
  "Two valid finality certificates disagree. Do not accept or send payments on this network until the operators have resolved it.":"Zwei gültige Finalitätszertifikate widersprechen sich. Bis zur Klärung keine Zahlungen annehmen oder senden.",
  "Spendable (verified)":"Verfügbar (geprüft)","Incoming, not yet verified":"Ungeprüfte Eingänge",
  "not spendable until certificates are verified":"Erst nach Prüfung der Zertifikate verfügbar",
  "Pending outgoing":"Offene Ausgänge","submitted, awaiting finality":"Eingereicht, noch nicht final",
  '"Unspent" is reported by the node; absence of a spend certificate cannot be proven by a single server. Origins are verified by this wallet.':'Der Knoten meldet ungenutzte Coins. Ein einzelner Server kann kein fehlendes Ausgabenzertifikat beweisen. Die Wallet prüft die Herkunft.',
  "Amount":"Betrag","Origin":"Herkunft","State":"Zustand","No coins yet. Share an address from":"Noch keine Coins. Teile eine Adresse unter",
  "Recipient address":"Empfängeradresse","Amount (OMT)":"Betrag (OMT)","Fee and memo":"Gebühr und Nachricht",
  "Fee (OMT)":"Gebühr (OMT)","Encrypted memo (optional)":"Verschlüsselte Nachricht (optional)",
  "Recipient's ML-KEM-768 memo key":"ML-KEM-768-Nachrichtenschlüssel des Empfängers",
  "Review payment":"Zahlung prüfen","Confirm payment":"Zahlung bestätigen",
  "All inputs are committed atomically: either every input is spent to this payment, or all of them are refunded.":"Die Zahlung wird erst mit allen Eingängen final. Bei einem Konflikt werden die für diese Zahlung gebundenen Beträge zurückerstattet.",
  "Back":"Zurück","Sign and send":"Signieren und senden","Address":"Adresse",
  "QR code of the selected address":"QR-Code der ausgewählten Adresse",
  "Copy address":"Adresse kopieren","New address":"Neue Adresse","Memo key (ML-KEM-768)":"Nachrichtenschlüssel (ML-KEM-768)",
  "Direction":"Richtung","Transaction":"Transaktion","No activity yet.":"Noch keine Zahlungen.",
  "Operator id":"Betreiber-ID","Link":"Verknüpfen","Available to claim":"Abrufbares Guthaben",
  "Locked reserve":"Gesperrte Reserve","Earnings":"Einnahmen","Upcoming releases":"Nächste Freigaben","Round":"Runde",
  "Encrypted backup":"Verschlüsselte Sicherung",
  "Downloads an encrypted copy of this wallet. Choose a backup passphrase.":"Lade eine verschlüsselte Kopie der Wallet herunter. Wähle dafür ein Passwort.",
  "Backup passphrase":"Sicherungspasswort","Download backup":"Sicherung herunterladen","About":"Informationen",
  "unspent (per node)":"ungenutzt laut Knoten","spending…":"Ausgabe läuft…","spent":"ausgegeben","refunded":"erstattet",
  "spent (unverified)":"ausgegeben (ungeprüft)","verified":"geprüft","not verified":"ungeprüft",
  "final":"final","pending":"offen","failed · refunded":"fehlgeschlagen und erstattet","unverified":"ungeprüft",
  "Synchronized · verified":"Synchronisiert und geprüft","Verified, possibly stale":"Geprüft, eventuell veraltet",
  "Node unreachable":"Knoten nicht erreichbar","CONFLICT – safety halt":"KONFLIKT – Sicherheitsstopp","Not synchronized":"Nicht synchronisiert",
  "Passphrases differ.":"Die Passwörter stimmen nicht überein.","Wallet created":"Wallet erstellt",
  "Address copied":"Adresse kopiert","Copy failed – select the address manually":"Kopieren fehlgeschlagen. Adresse manuell markieren.",
  "New address created":"Neue Adresse erstellt","This is not a valid OMT address.":"Ungültige OMUNTA-Adresse.",
  "To":"An","Fee":"Gebühr","Inputs":"Eingänge","Change back to you":"Wechselgeld","Memo":"Nachricht",
  "encrypted (ML-KEM-768)":"verschlüsselt (ML-KEM-768)","none":"keine","Payment submitted":"Zahlung eingereicht",
  "The wallet marks it final only after it has verified the COMMIT certificates of every input.":"Die Wallet meldet die Zahlung erst nach Prüfung der COMMIT-Zertifikate aller Eingänge als final.",
  "Track transaction":"Transaktion verfolgen","New payment":"Neue Zahlung","Sent":"Gesendet","Guardian claim":"Auszahlung",
  "Refund":"Erstattung","Received":"Empfangen","Loading…":"Lädt…","Wallet verification":"Wallet-Prüfung",
  "Node status":"Knotenstatus","Outputs":"Ausgänge","Genesis fingerprint":"Genesis-Fingerabdruck","Profile":"Profil",
  "Registry step":"Registerschritt","Rounds certified":"Zertifizierte Runden","Current reward":"Aktuelle Vergütung",
  "Issued so far":"Bisher ausgegeben","Maximum supply":"Maximale Geldmenge","Recycling pool":"Recycling-Pool",
  "Active guardians":"Aktive Guardians","Peers of the node":"Verbindungen des Knotens","Signature":"Signatur",
  "Verified locally by wallet":"Lokal von der Wallet geprüft","Error":"Fehler","Node":"Knoten","Pinned genesis":"Festgelegte Genesis",
  "Auto-lock":"Automatische Sperre","Encrypted backup downloaded.":"Verschlüsselte Sicherung heruntergeladen.",
  "Network ":"Netzwerk "," · node ":" · Knoten "," · step ":" · Schritt "," coin(s) · largest ":" Coins · größter Betrag ",
  " coin(s)":" Coins","Address ":"Adresse ","unknown":"unbekannt","no seat":"kein Sitz","seat ":"Sitz "," · round ":" · Runde ",
  " (accelerated test timing)":" (beschleunigtes Testnetz)","holds":"ausgeglichen","discrepancy":"Abweichung","no":"nein",
  "step ":"Schritt "," min idle":" Min. Inaktivität","Cannot reach the wallet: ":"Wallet nicht erreichbar. ",
  "Open the wallet using the token in wallet-ui.token.":"Öffne die Wallet mit dem Token aus wallet-ui.token.",
  "Vault":"Tresor","Research feature. One vault key opens all documents in the quantum-safe vault. Whoever loses it loses the documents. Nothing on this page is stored.":"Forschungsfunktion. Ein Tresorschlüssel öffnet alle Dokumente im quantensicheren Tresor. Wer ihn verliert, verliert die Dokumente. Diese Seite speichert nichts.",
  "New vault key":"Neuer Tresorschlüssel","Create vault key":"Tresorschlüssel erzeugen",
  "Write this code down now. It is shown only once and opens every document.":"Schreibe diesen Code jetzt auf. Er wird nur einmal angezeigt und öffnet jedes Dokument.",
  "Owner id":"Besitzerkennung","Print":"Drucken","Split into slips":"In Zettel aufteilen",
  "Any t slips restore the key, fewer reveal nothing. Give them to people you trust.":"Beliebige t Zettel stellen den Schlüssel wieder her, weniger verraten nichts. Gib sie Menschen, denen du vertraust.",
  "Vault paper code":"Papiercode des Tresors","Needed":"Benötigt","Slips":"Zettel","Create slips":"Zettel erzeugen",
  "Restore from slips":"Aus Zetteln wiederherstellen","One slip per line":"Ein Zettel pro Zeile","Restore vault key":"Tresorschlüssel wiederherstellen",
  "Needed slips cannot exceed the number of slips.":"Es können nicht mehr Zettel benötigt werden, als es gibt.",
  "Slips created. Each one alone is useless.":"Zettel erzeugt. Einzeln ist jeder wertlos.","Owner id ":"Besitzerkennung "
};
const language = localStorage.getItem("omunta-lang")==="de" ? "de" : "en";
function labelFor(key) {
  if (language === "de" && Object.hasOwn(german,key)) return german[key];
  return key;
}
document.documentElement.lang=language;
const walker=document.createTreeWalker(document,NodeFilter.SHOW_TEXT);
while(walker.nextNode()){
  const node=walker.currentNode, key=node.data.trim();
  if(key && Object.hasOwn(german,key)) node.data=node.data.replace(key,labelFor(key));
}
for(const el of document.querySelectorAll("[aria-label]")) el.setAttribute("aria-label",labelFor(el.getAttribute("aria-label")));
for(const el of document.querySelectorAll(".language")){
  el.value=language;
  el.onchange=()=>{
    if(!document.getElementById("recovery").hidden || !document.getElementById("send-review").hidden){
      el.value=language;
      return;
    }
    localStorage.setItem("omunta-lang",el.value);
    location.reload();
  };
}
