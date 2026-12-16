# Abschlussbericht v0.22 (Omunta)

Zweig `claude/project-thread-6w06ao` in `PondSec/omunta`, PR #3 gegen `dev`. Ausgangsstand `dev` 968f000. Getesteter Stand der ganzen Suite: 3997ba4 (856 bestanden). Danach wurden nur Messdaten und Dokumentation ergänzt.

## Antworten auf die Leitfragen

**Wie viel echte SSD-Ersparnis wurde erreicht?** Gleiche geschlossene Historie: 49,4 % weniger (Guardian 18,5 → 9,4 MB nach 80 Schritten). Laufendes 4+28-Labor: Belegung −52,4 % (2.022 → 963 MB/h), Guardian −65,6 %, Full Node −49,1 %. Das Schreibvolumen sinkt um 28–30 %. Kein signiertes Byte wurde verändert. Gemessen im Container, nicht auf SSD-Hardware.

**Wie lange reicht die 60-GiB-VM?** Bei 48 GiB nutzbar und ruhigem Netz: mit 300-s-Runden ca. **68 Tage** (vorher ca. 30), mit 15-s-Runden 3,4 Tage (vorher 1,5). Ein Sieben-Tage-Test mit 300 s passt. Die 300-s-Zahl ist hochgerechnet, nicht gemessen.

**Funktioniert der erste Beitritt ohne DNS und ohne Portfreigabe?** Ja, im Prozesslabor: Beitritt über eine reine IP-Einladung bei gesperrtem DNS (0 Anfragen), Zahlung zwischen zwei Knoten ohne Listen-Socket, Neustart nur aus dem Adressbuch, sichtbarer Offline-Zustand und Wiederaufnahme per Kontaktimport, Adresswechsel eines Guardians (N01–N05). NAT ist durch fehlende Listen-Sockets simuliert, echte Namespaces fehlten. N07 und N08 sind implementiert, aber nicht gelaufen.

**Was passiert beim Wegfall der ursprünglichen Guardians?** Fällt ein Einstiegspunkt aus, verbinden sich Knoten über gelernte Adressen. Fallen höchstens f Guardians aus, geht es weiter. Fallen mehr aus, stoppt der Fortschritt sichtbar, ohne Quorumsenkung. Ein Generationswechsel ist im konservativen Profil nicht automatisch möglich.

**Welche Größen laufen stabil?** Auf 4 vCPU: 4, 7, 10, 16 und 25 Guardians mit je 36/36 Schritten in 540 s, ohne Fork und ohne View-Wechsel (je ein Lauf). Bei 32 Guardians nur 15–16 Schritte. Ursachen: CPU-Sättigung (97 %, Loop-Lag 4 s) und quadratische Weiterleitung (95 % der Stimmen sind Duplikate). Es gab keinen Fork. 64 ist nicht gemessen.

**Welche Rechte können tatsächlich automatisch übertragen werden?** Nur `retire` (freiwillig) und `evict` (nach zertifiziertem Beweis). Rotation, Nominierung, Aktivierung und Live-Ausbau bleiben gesperrt. Die Buchhaltung über diese Wechsel ist unabhängig prüfbar.

**Was bleibt unbewiesen?** Regression aus sauberem Export und der 30-Schritte-Lauf für v0.22, N07/N08, 300-s-Messung, 64 Guardians, drei Läufe je Größe, Hardware (Dell, Pi), Browser-QR-Lauf und eine Betriebswoche. Ebenso offen: die offene Teilnahme ohne Roster, ein unverzerrbarer Zufall, die unabhängige Verfügbarkeitsprüfung, eine Inklusionsregel gegen Quittungszensur und der sichere Generationswechsel. Diese Punkte existieren nur als Modelle.

## Umbenennung

Das Projekt heißt jetzt Omunta: Paket `omunta`, Einheit OMT, Befehle `omunta`/`omuntad`/`omunta-wallet`/`omunta-explorer`, Protokoll `OMUNTA/v0.19`, Adresspräfix `omt`, Logos in `assets/brand/`. Alte C³T-Netze, Wallets und Genesis-Dateien sind inkompatibel. Die Berichte von v0.19 bis v0.21 bleiben als historische Belege unverändert.

## Startbefehle

Siehe `TEST_REPORT.md` (Tests und Labore) und `LAB.md` (Dell-VM, Dauertest-Beobachter).

## Nächste offene Schritte

1. Regression aus sauberem Export, 30-Schritte-Lauf und `join_lab.py` (N01–N08) mit dem Omunta-Code ausführen.
2. Stimmen direkt an Leader bzw. Quorum statt Flooding senden und priorisierte Warteschlangen einführen. Danach 32/64 erneut messen, auch auf dem Dell.
3. 300-s-Speicherlauf und Sieben-Tage-Test auf der Dell-VM mit `soak_runner.py`.
4. Hardwarebenchmark auf Pi Zero 2 W, Pi 4/5 und dem i5-9500.

Vollständige Zuordnung aller Anforderungen: `REQUIREMENT_AUDIT.md`.
