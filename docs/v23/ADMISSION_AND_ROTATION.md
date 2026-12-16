# Bewerbung und Wahlstatus in einem privaten Labor

Die API zeigt unter `/v1/ocgp` den zertifizierten Kopf, die Wahlphase,
Bewerbungs-IDs, Ablauf in Runden und kürzlich zertifizierte Entscheidungen.
In der Betreiberoberfläche sind Wahlstatus und Mandatsbeginn sichtbar. Ein vollständiger Bewerbungs- und
Abstimmungsablauf fehlt. Die nachvollziehbare Bedienung erfolgt über die CLI
und den lokalen Unix-Socket der jeweiligen Wache. Eine API-Instanz soll
nur lokal oder im ausdrücklich eingerichteten Privatnetz erreichbar sein.

## Lokaler Prozessnachweis

~~~sh
python -m venv .venv
. .venv/bin/activate
python -m pip install '.[test,research]' -c constraints-dev.txt
python -c 'from omunta.core import pq; print(pq.info())'
python -m pytest -q tests/v23
python tools/v23/handover_lab.py
python tools/v23/handover_lab.py --with-service --chromium /usr/bin/chromium
~~~

Das Skript nutzt 24160–24165 und 24180–24185, erzeugt fünf oder sechs getrennte
Schlüsselordner und beendet die eigenen Prozesse. Es setzt die
Mindestwartezeit und Aufgabenanforderung im Labor auf null. Die
Teilnehmer laufen auf einem Host. Keine Schlussfolgerung zur
organisatorischen Unabhängigkeit.

## Mehrere unabhängige Betreiber

Für eine unabhängige Versuchsgruppe sollte jeder Betreiber seine Schlüssel
selbst erzeugen. Die öffentliche Genesis mit gemeinsam festgelegtem
Fingerabdruck wird separat verteilt. Das vorhandene Genesis-Verfahren für
separat erstellte Deklarationen ist in [TESTNET_GUIDE](../../TESTNET_GUIDE.md)
beschrieben. Aufeinander abgestimmte Konfiguration, unabhängig erreichbare
Wege und freigegebene private Verbindungen setzen die eigene Infrastruktur
der Beteiligten voraus. Das öffentliche Testnet-Gate bleibt geschlossen.

Der Bewerber prüft Chain-ID, aktuellen zertifizierten Kopf, Wahl-Epoche,
Ablauf und gewünschten Regionalbezug. Er signiert lokal und reicht nur
das öffentliche JSON ein.

~~~sh
omunta ocgp sign-application --keys "$KEYS" --chain "$PIN" --confirm-chain "$PIN" \
  --head "$HEAD" --region r0 --label "$PSEUDONYM" --epoch "$EPOCH" --expires "$ROUND_LIMIT" > application.json
curl --fail-with-body --header 'Content-Type: application/json' --data-binary @application.json \
  http://127.0.0.1:8645/v1/submit
curl --fail http://127.0.0.1:8645/v1/ocgp
~~~

Wenn sich der Registry-Kopf vor der Aufnahme ändert, muss der Antrag mit
geprüftem neuen Stand signiert werden. Jeder Prüfer begutachtet dieselbe
zertifizierte Antrags-ID. Organisatorische Abhängigkeit und freiwillige
Erklärungen werden gemeinsam geprüft, ohne persönliche Dateien in die
Chain aufzunehmen. Eine begründete Ablehnung wird explizit signiert.

~~~sh
omunta ocgp endorse --data-dir "$GUARDIAN_DATA" --chain "$PIN" \
  --application "$APPLICATION_ID" --credential "$CREDENTIAL" --decision accept --reason ok
~~~

Für eine Ablehnung etwa `--decision reject --reason conflict-of-interest`
verwenden. Der Prüfer hat genau eine Empfehlung pro Entscheidungsbucket.
Ergebnis `locally-endorsed` bedeutet lokale Einreichung. Unter
`decisions` ist der spätere zertifizierte Beschluss zu sehen. Bei
Ablauf kann mit neuer Höhe erneut eingereicht werden. Fehlendes
Quorum führt nicht zu Vetorechten außerhalb der zertifizierten Geometrie.

Im aktuellen Profil bleibt der bezahlte Full-Node-Dienstpool gepinnt.
Ein nicht im Pool registrierter Bewerber kann die standardmäßig positive
Aufgabenhürde noch nicht über einen verifizierten freien Dienstweg
erfüllen. Die lokale Simulation benutzt dafür explizite Forschungswerte.
Wartezeit und Qualifikation können unter realer Last ungeeignet sein.
Die nächste Forschungsstufe braucht zertifizierte Dienstnachweise ohne
Startkapital und ohne einen zusätzlichen Stimmrechtskanal.

## Gepinnter Offline-Checkpoint

Für ein separat erhaltenes öffentliches Paket und einen unabhängig
bestätigten kanonischen Omunta-Digest kann der Checkpoint gegen die lokale
Genesis geprüft werden. Der Digest bindet die kanonische Darstellung
des ganzen Pakets und ist kein SHA-256-Wert der formatierten Datei.
Die CLI verwendet die lokale Uhr, den Genesis-basierten Altersrahmen
und eine begrenzte Eingabegröße. Sie richtet keinen aktiven Signer ein.

~~~sh
omunta ocgp verify-checkpoint --genesis genesis.json --chain "$PIN" \
  --snapshot snapshot.json --digest "$TRUSTED_CHECKPOINT_DIGEST"
~~~
