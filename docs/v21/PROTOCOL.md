# Zertifizierte Fragmente

1. Genesis bindet Profil, Roster, Höchstzahl, Gewichte, Untergrenze und Zeitparameter.
   Die erste Runde hat keinen Vorgänger und keine Lieferung.
2. Nach jedem zertifizierten Schritt wird der kanonische Registry-Body der Länge L in
   w Bereiche mit Grenzen floor(iL/w) und floor((i+1)L/w) aufgeteilt. w ist das
   Minimum aus Rostergröße und Auftragslimit. Jeder Bereich liefert höchstens
   65.536 Bytes ab seinem Anfang. Bei größeren Bodies bleiben Lücken. Die Hashes
   werden aus dem Body rekonstruiert. QC-Signaturen außerhalb des Body werden
   ausgelassen, da unterschiedliche gültige Unterzeichnergruppen existieren können.
3. Pro zertifizierter Runde r beginnt die Rotation an Position r·w modulo N in der
   sortierten Liste. Bei konstanten N und w differieren Zuteilungszahlen höchstens
   um eins. Die Reihenfolge nach Hash aus Kopf und Betreiber ordnet Bereiche zu.
   Dies ist vorhersehbar und vom Leader beeinflussbar. Ein Slot-Sprung überspringt
   Emission und erhöht den Rotationszähler nur um eine zertifizierte Runde.
4. Eine ID bindet Kopf, Schritt, Betreiber, Schlüsselversion 0, Bereich und Digest.
   Die Dienstsignatur bindet zusätzlich Chain, Konfiguration und Slot. Die ID gilt
   am konkreten Vorgänger. Bei einem Zwischenschritt verfällt die alte Signatur.
   Ein Wechsel des Slots erfordert eine neue Signatur. Keine Rosterrotation.
5. Der Full Node überträgt Bytes direkt. Jeder bestätigende Guardian prüft seinen
   lokalen zertifizierten Stand, Auftrag, Hash und Dienstsignatur. Die Antwort
   signiert den domänengetrennten Nachrichtenhash. Direkte Verbindungen zu genügend
   Guardians sind erforderlich. Der Dienst versucht es nach drei Sekunden erneut.
6. Erst beide Quoren erzeugen einen einreichbaren Beleg. Die Node persistiert ihn
   und verbreitet ihn. Jeder Validator prüft die Signaturen gegen das Roster und
   prüft Eindeutigkeit. Erst die zertifizierte Runde bucht. Ausbleibende
   Anteile bleiben ungeschöpft. Historische Belege leben in den Registry-Bodies.
   Eine fehlende Lieferung begründet keine Sanktion.

Das Labor bestellt die Bereiche als festen Testbedarf. Guardians besitzen den Body
bereits. Das quantifiziert Übertragung und Abrechnung, ohne unabhängige Nachfrage zu
behaupten. Der konservative Betrieb erhält keine solche neue Geldquelle.
