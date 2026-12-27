# goldi · Pilot

Fahrzeugzentrale mit ESP32-S3, lokaler React-Oberfläche, bestätigter HTTPS-Telemetrie und einem Kundenportal auf Hetzner. Pilotfahrzeug: **SIG JE 405**, IMEI **354017111433286**. Der Name wurde nach Rückmeldung des Auftraggebers mit GPS-Server.net abgeglichen.

## Installierter Stand · Portal 0.7.6 / Zentralen-Firmware 0.2.0

Die gemeinsame Gestaltung von Webportal und lokalem ESP-React-Frontend nutzt Ocker-/Goldakzente, cremefarbene Flächen und dunkle Schrift. Eingabefelder und Tastaturfokus haben klar erkennbare Konturen. Gerenderte Textkontraste wurden in Anmeldung, Dashboard, Fahrzeugkonfiguration und CRM geprüft; der kleinste gemessene Wert in diesen Ansichten beträgt 4,7:1.

- Öffentliche Adresse: **https://goldi.fleeton.info**. DNS und HTTPS wurden am 23.12.2026 aktiviert. Das Zertifikat gilt zunächst bis 23.03.2027; Certbot-Timer und goldi-spezifischer Nginx-Reload-Hook sind eingerichtet und geprüft.
- Die bisherige Prüfadresse **https://elena.fleeton.info/goldi/** bleibt vorerst zusätzlich erreichbar. Für neue Zugriffe die eigene goldi-Domain verwenden.
- Linux-Systembenutzer `goldi`, ohne Shell, ohne Docker-Gruppe. Anwendung `/opt/goldi`, Container `goldi-api`, Host-Port ausschließlich `127.0.0.1:8097`.
- Eigene PostgreSQL-Datenbank und Rolle `goldi` im vorhandenen PostgreSQL-Dienst; kein Zugriff auf ELENA-Tabellen über die goldi-Rolle. Zwei Docker-Netze für Datenbankzugang und ausgehendes HTTPS.
- React-Kundenportal mit Fahrzeugansicht, EYE-Werten, Zeitverläufen, direkten Energiewerten, Kunden-CRM, Kundenkonten, Geräteprovisionierung und Updateaufträgen.
- Passwort **und TOTP sind für jeden Benutzer verpflichtend**. Erstzugang erzwingt Passwortwechsel und Einrichtung einer Authenticator-App. Kein angemeldeter Benutzerzustand nach der ersten Passwortprüfung allein.
- Vier Victron-Gerätetypen, EYE-Sensoren, freigegebene iBeacons und eigene BLE-Module in der Firmware. Mehrere Geräte je Typ sind konfigurierbar; MAC-Adressen und Schlüssel für die Fahrzeughardware stehen noch aus. Shelly BLU nutzt BTHome v2.
- Zentrale und optionale Module haben eigene Firmware-Projekte, USB-Provisionierung und signierte OTA-Verarbeitung. Ein erfolgreicher Compilerlauf ersetzt keinen Test am realen Board.

Private Arbeitsplatzdateien liegen unter `%LOCALAPPDATA%/goldi-dev/private`, außerhalb des freigegebenen Projektlaufwerks, mit Zugriff nur für das eigene Windows-Konto und SYSTEM. Werkzeuge unterstützen alternativ `GOLDI_PRIVATE_DIR`. Der Erstzugang steht in **`%LOCALAPPDATA%/goldi-dev/private/initial-access.json`**. Das dortige Einmalpasswort bei der ersten Anmeldung durch ein persönliches Passwort ersetzen und TOTP einrichten. Die Produktions-2FA wurde nicht stellvertretend für den Benutzer eingerichtet. Gerätezugang: `%LOCALAPPDATA%/goldi-dev/private/pilot-device.json`. Geheimnisse nicht in Git, Tickets oder Screenshots übernehmen.

## Fahrzeugübersicht und Positionskarten

Die Verlaufsdiagramme besitzen eine numerisch beschriftete Y-Achse mit Einheit (z. B. °C, V, A, %, W oder kWh). Einheit und Skalierung folgen dem gewählten Messwert und gelten gleichermaßen für GPS-Server- und direkte Messdaten. Minimum und Maximum enthalten ebenfalls die Einheit; konstante Werte und negative Messungen werden berücksichtigt. Die Diagrammbreite passt sich an, während die Beschriftung lesbar groß bleibt.

**Übersicht** zeigt die OpenStreetMap-Positionskarte zum oben ausgewählten Fahrzeug direkt neben den Fahrzeuginformationen. **Fahrzeuge** bündelt die Verwaltung in einer Tabelle mit Suche, Sortierung, Seitenwechsel und Zahnrad zum Konfigurieren. Diese Verwaltungsseite enthält keine Karten; ein separater Menüpunkt „Fahrzeugkonfiguration“ entfällt; auf Mobilgeräten füllt das rechte Bearbeitungsfenster die Bildschirmbreite aus. Das Fenster lässt sich über Schließen oder Escape verlassen und führt den Tastaturfokus zum auslösenden Zahnrad zurück. Speichern übernimmt die Werte gemeinsam und dauerhaft.

Die Positionsabfrage ist mandantenbezogen und verwendet gebündelte GPS-Server-Abfragen nur für die zugeordneten IMEIs. Bei Hybridfahrzeugen wird ein neuerer direkt empfangener Positionsdatensatz bevorzugt; die Messzeit ist maßgeblich, nicht eine verspätete Uploadreihenfolge. Gemeldete Koordinaten und bestätigter GPS-Fix bleiben getrennte Eigenschaften: Bei `loc_valid=0` erscheint „GPS-Fix nicht bestätigt – keine aktuelle Ortung“. Die angegebene Zeit ist die Zeit des Datensatzes und kein behaupteter Zeitpunkt eines früheren GPS-Fixes. Fehlende, nicht endliche, außerhalb des Koordinatenbereichs liegende oder 0/0-Koordinaten erzeugen keine erfundene Kartenposition.

## Ländereinstellungen und Zeitdarstellung · 0.5.0

Unter **Kunden & CRM → Kunde bearbeiten → Ländereinstellungen** sind Land, Datumsgebietsschema und IANA-Zeitzone einstellbar. Standard für bestehende und neue Kunden ist Deutschland, `de-DE`, `Europe/Berlin`: automatische MEZ/MESZ-Umstellung. Eine Landauswahl setzt passende Vorgaben; Gebietsschema und Zeitzone können danach unabhängig geändert werden. Alle Zugänge eines Kunden verwenden diese Einstellungen. Als Administrator folgt die Fahrzeugansicht dem ausgewählten Kundenfahrzeug.

Alle Datums-/Uhrzeitanzeigen im Portal, einschließlich Diagrammachsen, Karten, Tracking, Geräteempfang und nächstem Bereinigungslauf, werden daraus formatiert. UTC-Zeiten ohne Zeitzonenkennung aus Bestandsdaten werden ausdrücklich als UTC gelesen, unabhängig von der Gerätezeitzone. Tracking-Eingaben verwenden das Landesdatum und eine 24-Stunden-Uhrzeit; Beispiel und Zeitzone stehen am Formular. Nicht existierende Ortszeiten beim Vorspringen der Uhr werden zurückgewiesen. Bei der wiederholten Stunde im Herbst muss das erste oder zweite Vorkommen gewählt werden.

API-Zeitstempel und Speicherung bleiben UTC; Bereinigung weiterhin täglich um **00:00 UTC**, in Deutschland also 01:00 MEZ bzw. 02:00 MESZ. Die neue Tabelle `tenant_regional` wird additiv angelegt. Bestehende Konten, Passwörter und 2FA bleiben erhalten.

## Sensorverwaltung, Begleiter und Fahrzeugbild · 0.4.0

**Fahrzeuge → Zahnrad → Sensorverwaltung** erlaubt Kunden, numerische GPS-Server-Sensoren ihres eigenen Fahrzeugs hinzuzufügen, zu ändern und zu entfernen. Parameter, Bezeichnung, Einheit, Faktor, Offset und ungültige Rohwerte sind einstellbar. Es gilt `Messwert = Rohwert × Faktor + Offset`. Die Vorschlagsliste markiert aktuell empfangene Parameter; Rohwerte stehen neben der Zuordnung und in der Parameterauswahl. „Konfiguration speichern“ übernimmt Stammdaten, Sensorzuordnungen und Fristen gemeinsam; alternativ lässt sich nur die Sensorzuordnung speichern. Alle Zugänge eines Kunden verwenden die Fahrzeugzuordnung gemeinsam, ihre Dashboard-Auswahl bleibt persönlich.

Vorlagen nach der [Teltonika-FMB140-AVL-Dokumentation](https://wiki.teltonika-gps.com/view/FMB140_Teltonika_Data_Sending_Parameters_ID): EYE-Temperatur/Luftfeuchte für vier Kanäle, Bord- und Backupspannung, Batteriestrom, Kilometer-/Streckenzähler, Zündung, Bewegung, Geschwindigkeit und GNSS-Status. Zusätzlich sind die im GPS-Server bereits dekodierten Werte `gsmlev`, `gpslev`, `hdop` und `pdop` mit Faktor 1 auswählbar. CAN-Vorlagen umfassen Kraftstoffmenge, Drehzahl und Kilometerzähler. **`io84` ist eine Kraftstoffmenge in Litern mit Faktor 0,1, kein Prozentwert**; siehe auch die [Teltonika-Erläuterung](https://community.teltonika.lt/t/lv-can200-fuel-value-problem/17369). Vorlagen werden erst durch bewusste Auswahl aktiviert; Parameter und Plausibilität am eigenen Fahrzeug prüfen.

Änderungen an einer Zuordnung wirken auf aktuelle Messungen und noch vorhandene, zulässige Rohhistorie. Abgeleitete Sensorproben tragen ab diesem Stand die verwendete Zuordnung. Ohne passende Rohdaten werden frühere Proben mit anderer Parameter-/Skalen-/Offset-Zuordnung im Verlauf ausgeblendet, statt falsch umgerechnet oder mit neuen Einheiten vermischt zu werden. Die bestehende Referenzhistorie der bisherigen Standards wird dabei kompatibel gelesen. Ein leeres Sensorverzeichnis bleibt tatsächlich leer und aktiviert keine Standardkanäle erneut.

**Dein Begleiter** zeigt Kennzeichen, Fahrgestell-Nr., IMEI, Kilometerstand, Status, Geschwindigkeit und Positions-/Serverzeit unter der Überschrift in einer Spalte. Das eigene Fahrzeugbild bzw. Piktogramm steht oben rechts. Die Fahrgestell-Nr. lässt sich unter **Fahrzeuge → Zahnrad → Fahrzeugstammdaten** hinterlegen; ohne manuelle Angabe wird eine vorhandene Anbieter-VIN verwendet. Unbekannte Werte bleiben als „–“ sichtbar. Der Status basiert auf dem letzten Serverempfang (aktuell bis 5 Minuten).

**Standort** bündelt Karte, Adresse, Koordinaten, Höhe, Winkel sowie freigegebene nächste Zone/nächsten Ort. Ein unbestätigter GPS-Fix wird ausdrücklich gekennzeichnet; die Datensatzzeit ist kein behaupteter Zeitpunkt eines früheren GPS-Fixes. Adresse wird über den vorhandenen GPS-Server-Geocoder bezogen und positionsbezogen gecacht; Ortsentfernungen sind Näherungswerte. Ein direkt empfangener Tracker liefert seine verfügbaren Werte ohne Zugriff auf den gemeinsamen GPS-Anbieterzugang.

Orte und Zonen aus dem gemeinsamen Anbieterzugang werden **pro Fahrzeug ausschließlich durch die Administration freigegeben**. Kunden sehen nur den daraus berechneten nächsten freigegebenen Ort/die nächste Zone, keine Liste fremder Anbieterobjekte. Die beiden ausdrücklich im Screenshot gezeigten Pilot-Einträge werden einmalig zu SIG JE 405 zugeordnet. Die Freigabe lässt sich im Fahrzeugdialog administrativ ändern.

Im Fahrzeugdialog unter **Dein Fahrzeugbild** können Kunden JPG, PNG oder WebP hochladen und wieder entfernen. Der Browser verkleinert die Auswahl; der Server prüft Pixel-/Größenlimits, dekodiert ausschließlich unterstützte Rasterformate und speichert ein JPEG ohne Kamera-Metadaten (maximal 512 KB). Das Bild liegt mit den Fahrzeugeinstellungen in der Datenbank und in der jeweils aktuellen Datenbanksicherung. Der Abruf erfordert Anmeldung und Fahrzeugberechtigung und wird nicht öffentlich gecacht. Ohne eigenes Bild oder bei einem fehlgeschlagenen Bildabruf erscheint das vorhandene Piktogramm. Es wird kein Testbild als Produktions-Fahrzeugbild gesetzt.

## Persönliche Übersicht und Zugänge · 0.3.0

**Übersicht → Dashboard anpassen** speichert Widget-Auswahl und Reihenfolge pro Benutzer und Fahrzeug. Sensorwerte, Positionskarte, GPS-Sensorverlauf und direkte Energiedaten lassen sich ein-/ausblenden und über Pfeile sortieren. „Automatische Auswahl wiederherstellen“ entfernt die persönliche Einstellung und folgt wieder den erkannten Sensoren. Mehrere Zugänge desselben Kunden sehen dieselben Fahrzeuge, gestalten ihre Übersicht aber unabhängig.

Die automatische Übersicht zeigt Sensor-Widgets erst nach mindestens einem gültigen Messwert. Null ist ein gültiger Messwert. Ein bereits erkannter Sensor wird bei einem vorübergehenden Ausfall weiter angezeigt, mit „Kein aktueller Messwert“ statt eines erfundenen oder als aktuell ausgegebenen Werts. Nie erkannte Standard-Sensorfelder werden automatisch ausgeblendet und können bei Bedarf im Editor bewusst gewählt werden. Ausfall und physischer Ausbau lassen sich aus einem fehlenden Datenpaket nicht sicher unterscheiden. Der Sensorkatalog enthält nur Namen, Einheiten und Erkennungszeiten; er folgt der Sensor-Aufbewahrungsfrist. Vorhandene gültige Provider-Sensorhistorie wird einmalig berücksichtigt.

Oben rechts öffnet das **Benutzer-Symbol → Passwort ändern** den Passwortdialog. Aktuelles Passwort, neues Passwort mit Wiederholung und ein frischer 2FA-Code sind erforderlich. Danach werden sämtliche Sitzungen und offenen Anmeldevorgänge dieses Benutzers beendet; die nächste Anmeldung verlangt neues Passwort und weiterhin 2FA. Die 2FA-Einrichtung selbst wird dabei nicht verändert.

Unter **Kunden & CRM** sind mehrere persönliche Zugänge je Kunde möglich; **Kundenzugänge anzeigen** listet E-Mail und 2FA-/Aktivstatus. E-Mail-Adressen werden beim Anlegen und Anmelden von äußeren Leerzeichen befreit und kleingeschrieben. Ein globaler eindeutiger Datenbankindex auf `lower(trim(email))` schützt die Eindeutigkeit auch kundenübergreifend und bei konkurrierenden Anfragen. Die additive Migration `account-email-v1` vereinheitlicht vorhandene Adressen und bricht bei bereits vorhandenen Kollisionen ab, statt Konten zusammenzuführen. Passwörter und bestehende 2FA-Schlüssel werden bei dieser Migration nicht verändert.

## Fahrzeuganlage und Kundenlimit · 0.2.2

Als Administrator **Fahrzeuge → Neues Fahrzeug anlegen** öffnen und den Kunden, Fahrzeugnamen, die 15-stellige Tracker-IMEI und die Datenquelle auswählen. Das Formular steht weiterhin auch unter **Kunden & CRM → Fahrzeug anlegen und zuordnen** bereit. Ohne angelegten Kunden zeigt die Fahrzeugseite einen Hinweis auf die Kundenanlage im CRM. Nach dem Anlegen erscheint das Fahrzeug unter **Fahrzeuge**. Für GPS-Server-Daten muss die IMEI bereits im verwendeten Anbieterzugang verfügbar sein; goldi legt kein externes GPS-Server-Konto oder Anbieterfahrzeug an.

Kunden können unter **Fahrzeuge → Neues Fahrzeug anlegen** selbst Fahrzeugname und IMEI eintragen, solange ihr CRM-Kontingent nicht ausgeschöpft ist. Die API weist das Fahrzeug ausschließlich dem angemeldeten Kunden zu; eine Kunden-ID, Datenquelle oder ein höheres Limit kann der Kunde nicht mitsenden. Die Datenquelle bleibt Administrationssache: Neue Kundenfahrzeuge beginnen ohne Zugriff auf den gemeinsamen GPS-Anbieterzugang (`direct`); Administration und Geräteprovisionierung richten die Datenanbindung anschließend ein. Dadurch berechtigt die bloße Eingabe einer IMEI nicht zum Lesen von Anbieterhistorie. Kunden können ihr CRM-Limit nicht ändern. Der Kontingentstand erscheint über der Fahrzeugtabelle und aktualisiert sich nach der Anlage oder über Aktualisieren. Bei vollem Limit wird die Anlage gesperrt; auch veraltete Browseranzeigen erhalten keine zusätzliche Kapazität.

Beim Anlegen/Bearbeiten eines Kunden ist **Maximale Fahrzeuge** einstellbar. Leer bedeutet unbegrenzt (auch für bestehende Kunden ohne bisheriges Limit), 0 sperrt weitere Anlagen. Bestand und Limit erscheinen in Kundenliste und Fahrzeuganlage. Bei ausgeschöpftem Limit ist die Schaltfläche gesperrt; die API weist zusätzliche Fahrzeuge ebenfalls zurück. Ein kleineres Limit entfernt keine vorhandenen Fahrzeuge. API und Limitänderung sperren dieselbe Kundenzeile in PostgreSQL bis zum Transaktionsende, sodass parallele Anfragen die Grenze nicht umgehen. Die Zusatz-Tabelle `customer_vehicle_quotas` wird additiv angelegt; andere Kundendaten bleiben erhalten.

## Tracking und Aufbewahrung · 0.2.0

Bei Hybridfahrzeugen mit beiden Positionsquellen wird je UTC-Tag die vorhandene GPS-Server-Historie bevorzugt; an Tagen ohne GPS-Server-Positionen dienen direkte Teltonika-Daten als Ersatz. Dadurch wird dieselbe Fahrt nicht doppelt gezählt. Mit der Fahrzeug-Datenquelle „goldi direkt“ wird ausschließlich die direkte Historie angezeigt.

**Tracking** bietet die Fahrzeugauswahl, einen frei wählbaren Zeitraum in der Kundenzeitzone sowie 24-Stunden-/7-/30-/90-Tage-Vorgaben. Die Karte zeigt Teilstrecken und Positionen mit Zeit und Geschwindigkeit. Lücken über 30 Minuten, ausdrücklich ungültige GPS-Positionen, Quellenwechsel und unplausible Sprünge unterbrechen die Linie. Die Entfernung beschreibt nur verbundene Teilstrecken und ist näherungsweise. Der Anbieter liefert in historischen Nachrichtentupeln häufig keine Fix-Gültigkeit; solche Positionen werden ausdrücklich als unbestätigt behandelt. Aktuell gleichbleibende Koordinaten ergeben keine erfundene Fahrt.

GPS-Server-Nachrichten werden jetzt ausdrücklich in der goldi-Datenbank gecacht: standardmäßig die letzten **90 UTC-Kalendertage einschließlich heute**. Der Hintergrunddienst aktualisiert die beiden jüngsten Tage alle 15 Minuten und ergänzt fehlende historische Tage. Erfolgreich abgefragte Tage ohne Nachrichten erhalten ebenfalls einen Prüfpunkt. Abgebrochene/fehlgeschlagene Tage bleiben offen; Tracking zeigt die Abdeckung an. Änderungen am bereits abgeschlossenen historischen Datenbestand des Anbieters werden nicht automatisch nachimportiert. Abgeleitete Sensorwerte haben eine getrennte Frist; der erstmalige Import umfasst die GPS-Cachefrist, danach wächst die Sensorhistorie bis zur eingestellten Grenze.

Kundenstandards: **GPS-Cache 90 Tage, Teltonika-Rohdaten 365 Tage, Sensordaten 365 Tage**. Im CRM beim Kunden ändern; Kunden können die eigenen Standards unter Fahrzeuge ändern. Im rechten Fahrzeugdialog überschreibt jedes ausgefüllte Feld seinen Kundenstandard; leere Felder erben wieder. Erlaubt sind 1–365 Tage, auch bei Fahrzeugausnahmen. Lesende APIs berücksichtigen verkürzte Fristen sofort, physische Bereinigung erfolgt täglich um **00:00 UTC** durch `goldi-housekeeping.timer` (nachgeholter Lauf bei Ausfall). `goldi-cache.timer` aktualisiert viertelstündlich. Beide Worker sind gegeneinander gesperrt und erhalten eigene Ressourcenlimits.

Direkt empfangene Teltonika-Codec8/8E-Drahtpakete werden nach validierter Dekodierung vor der Bestätigung archiviert. Enthält ein Paket bereits abgelaufene Datensätze, wird das unteilbare Originalpaket nicht archiviert; zulässige dekodierte Datensätze bleiben erhalten. Frühere, ausschließlich dekodiert gespeicherte Daten können nicht nachträglich in originale Drahtpakete zurückverwandelt werden. Rohpakete enthalten zwangsläufig auch die darin übertragenen Sensordaten und unterliegen insgesamt der Rohdatenfrist; separat abgeleitete Sensorwerte der Sensorfrist. Der direkte Listener bleibt an private/VPN-Anbindung gebunden und wird durch dieses Update nicht öffentlich aktiviert. GPS-Server liefert keine originalen Teltonika-Drahtpakete.

Zusätzliche Tabellen werden additiv angelegt; `tracking-retention-v1` kennzeichnet die wiederholbar ausführbare Übernahme bestehender Batch-Zeitindizes, Teltonika-Positionen und Empfangsquittungen. Opaque Empfangsquittungen mit Inhaltsfingerabdruck verhindern bis maximal 365 Tage erneute Speicherung nach der Nutzdatenlöschung. Bereits abgelaufene Messdaten werden bei Wiederholung bestätigt, ohne sie erneut aufzubewahren.

Karten: [Leaflet](https://leafletjs.com/reference) mit sichtbarer [OpenStreetMap-Attribution](https://www.openstreetmap.org/copyright). Kacheln werden im Browser nur für sichtbare Karten geladen; Browser-Caching bleibt aktiv, keine Offline-/Massenabfragen. Ein Origin-Referer und die gezielte CSP-Freigabe für `tile.openstreetmap.org` sind eingerichtet. Bei Kachelfehlern bleiben Koordinaten und der externe Kartenlink verfügbar. Für einen größeren Rollout ist die [Kachelnutzungsrichtlinie](https://operations.osmfoundation.org/policies/tiles/) zu beachten und gegebenenfalls ein eigener bzw. vertraglicher Kartenanbieter einzuplanen.

## Datenwege

Unter **Fahrzeuge → Zahnrad → Sensorbezeichnungen** lassen sich die in goldi eingebundenen GPS-Server-Sensoren je Fahrzeug individuell benennen, beispielsweise nach ihrem Einbauort. Die Tabelle bietet Suche, Sortierung und Seitenwechsel. Das Zahnrad öffnet rechts ein Bearbeitungsfenster für Fahrzeugname, Sensorbezeichnungen und (bei Administratoren) Datenquelle. Die Namen gelten für Messwertkarten und die Verlaufsauswahl; ein leeres Feld verwendet den Standardnamen. Änderungen werden dauerhaft in der Fahrzeugkonfiguration gespeichert und verändern weder GPS-Server.net noch die Messwerte, Einheiten oder Skalierung. Administratoren können alle Fahrzeuge bearbeiten, Kunden ausschließlich ihre zugeordneten Fahrzeuge. Sensorbezeichnungen dürfen bis zu 80 Zeichen enthalten.

```mermaid
flowchart LR
  V[SmartShunt / BMV-712 / SmartSolar / Orion-Tr Smart] -->|Instant Readout BLE| E[ESP32-S3 Zentrale]
  B[EYE / iBeacon] -->|Advertising + ggf. Scan Response| E
  B -->|unabhängiger Empfänger| F[FMB140]
  M[ESP32-S3 Module] -->|Advertising| E
  E <-->|GATT: Befehle / signierte Updates| M
  E -->|WLAN iPhone SE / congstar| H[HTTPS goldi API]
  E --- L[Lokale React UI / HTTPS + 2FA]
  F --> G[GPS-Server.net]
  G -->|serverseitiger API-Abruf| H
  H --> D[(goldi PostgreSQL)]
  H --> C[Kundenportal / Admin CRM / 2FA]
```

Der Pilot verwendet `hybrid`: Trackerhistorie bleibt bei GPS-Server.net, eigene ESP-Datensätze werden in goldi gespeichert. Anbieterantworten liegen nur in einem begrenzten Arbeitsspeicher-Cache. GPS-Schlüssel und rohe Anbieterhistorie werden nicht an den Browser weitergegeben; der Browser erhält ausschließlich die dem Kunden zugeordneten Fahrzeuge. Beim Ausfall des Anbieters bleibt der Zugriff auf direkte Gerätedaten bestehen.

Ein optionaler Codec8/8E-TCP-Empfänger ist unter `backend/goldi/teltonika.py` vorhanden und getestet, im Pilot jedoch **nicht aktiviert und nicht öffentlich freigegeben**. Dazu muss ein separates Gerät namens `Teltonika direct` zu einem Fahrzeug mit Quelle `direct`/`hybrid` angelegt werden. Bindung und erlaubte Netze werden explizit konfiguriert. Dafür ist ein privater VPN-/Netzweg vorgesehen: Eine IMEI authentifiziert keinen Tracker. Die FMB140-Zielserverkonfiguration wurde nicht umgestellt.

## ESP32 in Betrieb nehmen

Voraussetzungen: ESP32-S3, 16 MiB Flash, 8 MiB **OPI-PSRAM**. Bei einem abweichenden S3-Modul zuerst PSRAM-Typ und Pinbelegung prüfen; die Auswahl `opi` entspricht einem N16R8-Modul mit OPI-PSRAM. Keine SD, keine externe RTC. WLAN 2,4 GHz; das konkrete iPhone-SE-Modell und sein Hotspot müssen mit dem S3 getestet werden. Keine Portfreigaben im Mobilfunknetz erforderlich.

1. Arduino-ESP32 **3.3.0**, ArduinoJson **7.4.3**, Node und Python installieren. Python-Abhängigkeiten: `backend/requirements.lock.txt`, zusätzlich für Entwicklungswerkzeuge `pytest pyserial`.
2. `npm --prefix frontend ci`, dann `npm --prefix frontend run build:device`.
3. `./tools/build_firmware.ps1 -Target central`. Das Skript baut lokal unter `%LOCALAPPDATA%/goldi-dev`, nicht auf dem Netzlaufwerk. `-Target module` baut das optionale Modul. Die Partitionstabelle im Sketch ist verbindlich.
4. Die erzeugte Firmware zunächst per USB auf das **eindeutig identifizierte Board** schreiben. Für die Arduino CLI gelten dieselben FQBN-Optionen wie im Buildskript. Kein automatischer Upload auf einen geratenen COM-Port.
5. `%LOCALAPPDATA%/goldi-dev/private/device-provisioning.json` mit Hotspot-SSID und WLAN-Passwort vervollständigen. Sie enthält bereits den individuellen Gerätezugang, einen öffentlichen Server-Vertrauensanker, ein lokales TLS-Zertifikat und lokale 2FA-Konfiguration. Der Server-Vertrauensanker muss zur tatsächlich eingesetzten Zertifikatskette passen.
6. Erste Inbetriebnahme mit `python tools/provision_device.py --port COMx --config "$env:LOCALAPPDATA/goldi-dev/private/device-provisioning.json" --format`. **`--format` ausschließlich zur bewussten Erstformatierung verwenden: Ein nicht eingebundenes Flash-Dateisystem kann auch beschädigte, noch benötigte Daten enthalten.** Bei späteren Änderungen den Parameter weglassen.
7. Lokale Adresse, Passwort und TOTP-Einrichtung stehen in `%LOCALAPPDATA%/goldi-dev/private/device-provisioning.local-access.json`. Die öffentliche lokale CA `%LOCALAPPDATA%/goldi-dev/private/goldi-local-ca.pem` auf dem verwendeten Browsergerät installieren und ausdrücklich vertrauen. Der lokale HTTPS-Name lautet `goldi-<Geräte-ID-Präfix>.local`. Das Blattzertifikat gilt ein Jahr; Erneuerung über die Provisionierungsdatei vor Ablauf einplanen. Den privaten lokalen CA-Schlüssel getrennt sichern.
8. Nach dem Start wartet die Zentrale auf Internet-NTP. Anschließend beginnt HTTPS einschließlich lokaler 2FA. Der USB-Monitor zeigt den Hostnamen und die DHCP-Adresse, keine Zugangsdaten.
9. Im Kundenportal unter Geräte die vier MAC-/Instant-Readout-Schlüssel eintragen. VictronConnect muss für jedes geeignete Gerät Instant Readout bereitstellen. Die Schlüssel stammen aus dem eigenen Gerät; Bluetooth-PIN und Instant-Readout-Schlüssel sind unterschiedliche Werte. Genaue Modell-/Firmwareunterstützung am jeweiligen Gerät prüfen.

EYE-Vorlage aus der übergebenen Konfiguration: `7C:D9:F4:11:C8:2C` und `7C:D9:F4:11:00:A3`. Die Zuordnung von Sensor 1/2 zum tatsächlichen Einbauort ist noch am Fahrzeug zu prüfen. Beispielkonfiguration: `docs/sensors.example.json`. API-Mapping: IO10800/10801 mit Faktor 0,01 für Temperatur, IO10804/10805 für Feuchte, IO66 mit Faktor 0,001 für Versorgungsspannung. Fehlerwerte werden nicht als normale Messwerte angezeigt.

## Zeit und Zustellung

- Jede Minute erzeugt die Zentrale einen eigenen Datensatz mit Ereignis-ID, `measured_at`, `time_valid`, `uptime_ms`, Messwerten und Status. Sensorwerte behalten zusätzlich ihren BLE-Empfangszeitpunkt. Ein älterer Messwert wird durch eine neue Momentaufnahme nicht zu einer neuen Sensorablesung.
- Ohne gültige NTP-Zeit bleibt `measured_at=null`, `time_valid=false`. HTTPS mit Zertifikatsprüfung und lokale TOTP-Anmeldung starten erst mit gültiger Zeit. Ohne RTC lässt sich nach vollständigem Stromverlust kein verlässliches Datum für Offline-Ereignisse rekonstruieren. Dafür gibt es keinen erfundenen Zeitstempel.
- Interner LittleFS-Puffer: maximal **384 vollständige Datensätze, je maximal 8 KiB**, also höchstens 3 MiB Nutzdatenbudget. Bei einer einzigen Momentaufnahme pro Minute entspricht das rund **6 Stunden 24 Minuten**; zusätzliche Modulereignisse verkürzen den Zeitraum. Keine pauschale Mehrtagesgarantie.
- Neue Dateien werden erst fertig geschrieben und umbenannt. Nach Neustart werden fertige Dateien weiter übertragen. Unvollständige temporäre Dateien werden verworfen. Ein Dateisystemfehler löst keine automatische Formatierung aus.
- Die Zentrale löscht eine fertige Datei erst, wenn der Server **nach Datenbank-Commit** genau ihre Ereignis-ID bestätigt. Wiederholung derselben ID und desselben Inhalts erzeugt keinen zweiten Datensatz. Geänderter Inhalt unter derselben ID wird abgewiesen.
- Das Netzwerk kann Wiederholungen enthalten. Der Effekt in der Datenbank ist idempotent. Stromausfall vor dauerhaftem Schreiben, voller Flash, defekter Speicher oder dauerhaft ausgefallener Internetzugang verhindern eine absolute Verlustfreiheitsgarantie. Bei vollem Puffer bleiben bestehende Datensätze erhalten; neue Aufnahmen werden abgewiesen und `queue_full` zählt den Zustand.
- Mit endlichem Flash und gleichzeitig empfangenen BLE-Daten ist eine unbegrenzte Offline-Aufzeichnung nicht möglich. OTA/GATT-Verbindungen unterbrechen im Pilot zeitweise den Scan; aufgezeichnete Empfangszeiten und Status sollen solche Lücken erkennbar halten.

## Eigene Module

`firmware/module/module.ino` bietet ein vollständiges Pilotgrundgerüst. `%LOCALAPPDATA%/goldi-dev/private/module-provisioning.json` enthält einen erzeugten individuellen Schlüssel und deaktivierte Ein-/Ausgänge. Standardmäßig wird ein **als synthetisch markierter Wert** der Datenart `0x7F01` einmal pro Minute gesendet. Ohne bewusst eingerichteten GPIO wird kein echter Ausgang geschaltet und kein echter Sensormesswert behauptet.

Legacy-Advertising nutzt im Prototyp die Testkennung `FFFF`, Kennung `G`, Version 1, Modul-ID (16 Bit), persistenten Bootzähler (32 Bit), Sequenz (32 Bit), Datenart (16 Bit), Wert (vorzeichenbehaftet 16 Bit) und einen gekürzten HMAC-SHA256. Gesamtes Manufacturer-Feld 26 Byte, mit Flags und AD-Struktur insgesamt 31 Byte. Maßstab und Einheit legt die Datenart fest. Modul-IDs und Schlüssel müssen je Fahrzeug eindeutig sein. Das ist ein eigenes goldi-Protokoll; ein unveränderter FMB140 decodiert diese Daten nicht automatisch.

Die Zentrale prüft freigegebene MAC, Schlüssel und Zähler, schreibt das Ereignis dauerhaft in ihren Puffer und merkt sich danach den Zähler im NVS. Für direkte API-Ereignisse sind längere Werte und acht Byte lange RFID-UIDs möglich. Der kompakte Modul-Wert im aktuellen Advertising-Protokoll umfasst dagegen **zwei Byte**. Ein PN7150-Treiber und der Transport vollständiger RFID-Ereignisse über dieses Modulprotokoll gehören noch nicht zum hardwareverifizierten Pilot: Boardanschlüsse und PN7150/NCI-Integration müssen separat festgelegt werden.

Optionale GATT-Befehle nutzen individuelle Schlüssel und eine frische Challenge je Befehl. Möglich sind Status, ein ausdrücklich provisionierter Ausgang und das Meldeintervall 60–3600 Sekunden. Cloud-Befehle verfallen nach höchstens fünf Minuten. Bei Ablauf wird keine erfolgreiche Ausführung behauptet. GATT ist ein zusätzlicher Verbindungsweg; Advertising selbst hat keine Empfangsbestätigung.

Normale EYE-/iBeacon-Werbepakete können mehrere Empfänger unabhängig hören. Der aktive Scan berücksichtigt EYE-Scan-Responses. Ob ein konkreter Beacon während Konfiguration/Verbindung weiter sendet, hängt von Modell und Firmware ab. Im Pilot sind EYE-Sensor-Telemetrie und freigegebene iBeacon-Präsenz implementiert; beliebige herstellerspezifische Beaconformate benötigen einen eigenen Decoder.

## OTA

Zwei Anwendungsslots mit jeweils 4 MiB; NVS 128 KiB, restlicher interner Flash für LittleFS und Coredump. React-Assets liegen komprimiert in der Anwendung und werden gemeinsam mit der Firmware aktualisiert. Der Pilot begrenzt signierte Images zusätzlich auf 3 MiB.

Die Offline-Buildstation signiert mit ECDSA P-256/SHA-256 über `target + LF + version + LF + size + LF + sha256`. Backend, Zentrale und Modul verifizieren mit demselben öffentlichen Schlüssel über etablierte Bibliotheken. Der private OTA-Schlüssel liegt außerhalb des Projekts unter `%LOCALAPPDATA%/goldi-dev/signing/ota-private.pem` und wird **nicht auf Hetzner übertragen**. Separat sichern; sein Verlust verhindert künftige kompatible Updates.

```powershell
python tools/sign_release.py sign --key "$env:LOCALAPPDATA/goldi-dev/signing/ota-private.pem" --image "$env:LOCALAPPDATA/goldi-dev/build-central/central.ino.bin" --version 0.2.0 --out "$env:LOCALAPPDATA/goldi-dev/private/release-central.json"
```

Vor einem echten Release die Versionskonstante in der Firmware erhöhen und neu bauen. Das JSON im Adminportal hochladen und danach einen Auftrag zuweisen. Im aktuellen Portal sind ausschließlich Releases für `esp32s3-central` und ausdrücklich beauftragte Zentralen-Updates freigegeben. Modul-Updates und Modulbefehle sind in API und Zentralen-Auftragsausführung gesperrt. Der frühere Modulprototyp bleibt als Entwicklungsstand im Quellcode.

`delivered` bedeutet übertragen, `applied` bedeutet nach Neustart bestätigt. Die Zentrale bestätigt ein neues Image erst nach 30 Sekunden Betrieb und lokalen Gesundheitsprüfungen. Arduino-ESP32s vorzeitige Bestätigung wird überschrieben; das verwendete SDK aktiviert Bootloader-Rollback. Netzausfall allein ist kein Bootfehler. Für Module wird die Versionsrückmeldung nach Neustart abgefragt. Physische Stromunterbrechung, defektes Image und Rollback müssen vor Feldfreigabe am Gerät getestet werden. Hardware-Secure-Boot, Flashverschlüsselung und eFuse-Provisionierung sind noch kein Bestandteil dieses Piloten.

## Deployment, Sicherung und Betrieb

Das Docker-Image wird lokal gebaut; auf Hetzner wird kein Frontend gebaut. `deploy/Dockerfile` verwendet ein festes Basisimage und `backend/requirements.lock.txt`. Die vorhandene Maschine hat wenig freie Ressourcen: goldi ist auf 256 MiB / 0,5 CPU begrenzt. Ein größerer Rollout erfordert eine neue Kapazitätsplanung.

`deploy/install.py` dokumentiert die Ersteinrichtung, `configure-pilot.py` die Zieladresse und `finish-pilot.py` den finalen Pilotstand. Diese Skripte sind bewusste administrative Einmalmigrationen, keine beliebig wiederholbaren Neuinstallationen. Sie überschreiben keine bestehenden Bootstrap-Zugangsdaten. Container laufen unter der numerischen UID/GID von `goldi`, ohne zusätzliche Capabilities, mit schreibgeschütztem Root-Dateisystem und begrenzten Logs. TLS und Nginx liegen auf dem Host.

Nach DNS-Freigabe `deploy/activate-domain.sh` **als Host-Administrator** ausführen. Der HTTP-Host liegt bereits auf dem Server, die HTTPS-Vorlage unter `/opt/goldi/deploy/`. Das Skript fordert ein Zertifikat an, prüft Nginx und schaltet erst anschließend HTTPS frei. A und gegebenenfalls AAAA müssen korrekt auf diesen Host zeigen. Danach HTTPS und Zertifikat von einem externen Rechner prüfen. Die vorläufige Route kann nach erfolgreichem Domainwechsel entfernt werden.

Nach erfolgreicher nächtlicher Bereinigung wird genau **eine aktuelle, bereinigte Datenbanksicherung** unter `/opt/goldi/backups` behalten. Der Dump wird zunächst in eine temporäre Datei geschrieben, synchronisiert und mit `pg_restore --list` geprüft, dann atomar veröffentlicht. Ältere goldi-Dumps und liegengebliebene Teildateien werden entfernt; andere Sicherungsdateien bleiben erhalten. Auf ausdrücklichen Kundenwunsch gelten die Fristen auch bei Sicherungsfehlern: Dann bleiben keine veralteten goldi-Dumps als Rückfall erhalten und die Systemd-Unit meldet einen Fehler. Der frühere 03:40-UTC-Timer ist deaktiviert. **Lokale Sicherungen auf demselben Host ersetzen kein externes Backup.** Auch etwaige extern eingerichtete Snapshots/Backups müssen dieselben Fristen erhalten; solche externen Sicherungen werden von goldi nicht verwaltet. Den Fernet-Masterschlüssel aus `/opt/goldi/secrets/master.key` separat sichern; ohne ihn sind verschlüsselte TOTP- und Sensorschlüssel nicht wiederherstellbar. ELENA-Sicherungsrichtlinien und -Daten werden nicht verändert.

Wiederherstellung: neue leere goldi-Datenbank unter derselben Rolle anlegen, passenden Dump mit `pg_restore` einspielen, dazugehörigen Masterschlüssel und Gerätesecrets wiederherstellen, dann denselben geprüften Container starten. Erst intern prüfen, dann den Proxy freigeben. Änderungen am Datenbankschema benötigen künftig versionierte Migrationen; `create_all` ist nur das Pilot-Ausgangsschema.

Sensible Adminaktionen erfordern eine 2FA-Anmeldung, die höchstens zehn Minuten zurückliegt. Bei Bedarf abmelden und erneut mit einem neuen TOTP-Code anmelden. Gerätezugänge lassen sich über die Admin-API sperren oder rotieren. Ein verlorener Administrator-Zweitfaktor erfordert derzeit eine kontrollierte Wiederherstellung durch den Host-Administrator; es gibt keinen ungeschützten Web-Reset.

## Prüfung und offene Inbetriebnahme

Automatisierte Tests: `python -m pytest tests -q`. Enthalten sind Mandantentrennung, Passwort/TOTP-Einrichtung, Replay-Sperre, CSRF/Origin, Größenbegrenzung auch bei Chunked Transfer, API-Schlüsselzugriff, idempotente Speicherung, Ablauf von Befehlen, verschlüsselte Gerätekonfiguration und signierte Releasefreigabe sowie Codec8/8E-Längen-/CRC-Prüfung.

Browserprüfung: `tools/preview.py` startet eine getrennte Loopback-Testinstanz mit eigener Testdatenbank und realen, nur gelesenen GPS-Daten. `tools/check_ui.cjs` prüft 2FA-Anmeldung, Live-Messwerte, CRM, Desktop und 390-Pixel-Mobilansicht. Bilder: `docs/screenshots/`. Diese Testidentität wurde nicht im Produktionssystem angelegt.

Vor Fahrzeugbetrieb noch erforderlich:

- Tatsächlicher ESP32-S3-Typ, USB-Port und WLAN-Daten; Firmware aufspielen, NTP, lokales Zertifikat und lokale 2FA prüfen.
- Vier Victron-MACs und Instant-Readout-Schlüssel; Modell-/Firmwareunterstützung und Einheiten mit VictronConnect vergleichen. Orion-Tr Smart liefert in diesem Record insbesondere Ein-/Ausgangsspannung und Status, keinen erfundenen Ausgangsstrom.
- EYE-Adressen und Einbauorte am SIG JE 405 zuordnen.
- Hotspot-Ausfall, Wiederverbindung, Stromverlust beim Schreiben, voller Puffer, OTA-Abbruch und Rollback am echten Gerät testen.
- Bei echten Ein-/Ausgangsmodulen: Pinbelegung, elektrische Beschaltung, sichere Ausgangszustände und Rückmeldung prüfen. Ein gesetzter GPIO ist kein Nachweis über den tatsächlichen Zustand eines angeschlossenen Verbrauchers.

## Abweichungen zum Konzept und Quellen

Das ELENA-Vorbild wird bei React, FastAPI, PostgreSQL, getrenntem Dienstbetrieb und obligatorischer 2FA aufgegriffen. Für den kleinen Pilot wird wegen des knapp verfügbaren Serverspeichers eine eigene Passwort-/TOTP-Anmeldung mit Argon2, PyOTP und verschlüsselter Secretablage eingesetzt. Der Konzeptvorschlag OIDC/Keycloak bleibt eine spätere Integrationsoption; eine gemeinsame Identitätsverwaltung mit ELENA wird nicht vorgetäuscht. Wiederherstellung, Nutzer-Self-Service und migrationsbasierte Schemaänderungen sind vor größerem Kundenbetrieb weiter auszubauen.

Herstellerprotokolle: [Teltonika EYE](https://wiki.teltonika-gps.com/view/EYE_SENSOR_/_BTSMP1), [Teltonika Codec8/8E](https://wiki.teltonika-gps.com/view/Codec), [Victron Instant Readout](https://communityarchive.victronenergy.com/storage/attachments/extra-manufacturer-data-2022-12-14.pdf), [Espressif HTTPS-Server](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/protocols/esp_https_server.html), [ISRG-Vertrauensanker](https://letsencrypt.org/certificates/). GPS-Server-Integration basiert zusätzlich auf der gelieferten User-API-Dokumentation 1.20 und einer erfolgreichen lesenden Abfrage des ausgewählten Fahrzeugs.

Die vom GPS-Anbieter ausgelassene Sectigo-Zwischenzertifizierungsstelle wurde bis zum Stammzertifikat des Host-Vertrauensspeichers geprüft und unter `backend/certs/sectigo-dv-r36.pem` ergänzt. Zertifikatsprüfung und Hostnamenprüfung bleiben aktiv. Ein Abruf aus dem produktiven Linux-Container ist Bestandteil der Abschlussprüfung.


## Zentralen und Wartung · 0.6.1

Unter **Geräte & Module** können Kunden eigene Fahrzeugzentralen registrieren. Die erste Einheit ist aktiv, weitere werden nach Warnung als inaktive Reserve angelegt. Eine ausdrücklich aktivierte Reserve löst die bisherige Einheit ab. Datenbankindex und Fahrzeugsperre sichern genau eine aktive Einheit. Aktivierungsintervalle bleiben auch bei A → B → A erhalten. Eine abgelöste Einheit darf Daten aus ihren damaligen Intervallen nachliefern. Andere Messzeiten werden quittiert und verworfen; fehlende oder unplausible Messzeiten werden getrennt als „zeitlich ungeklärt“ gespeichert. Die exakte Ereignis-ID wird erst nach Datenbank-Commit quittiert; Wiederholungen mit anderem Inhalt werden abgewiesen. Technische Teltonika-Eingänge zählen nicht als goldi-Zentrale.

Benutzte Einheiten archivieren, unbenutzte Fehlanlagen löschen. Inaktive Einheiten bleiben für Einrichtung, Updates und Restore erreichbar. Archivierte Einheiten erhalten keine Wartungsaufträge. Die Zugangsdaten einer neuen Einheit werden nur einmal angezeigt. Bestehende Passwörter und Zweitfaktoren werden durch das Update nicht geändert.

Die variable Geräteverwaltung unterstützt mehrere SmartShunt, BMV-712 Smart, SmartSolar MPPT, Orion-Tr Smart, Teltonika EYE, iBeacon sowie Shelly BLU H&T ZB (SBHT-203C) und BLU Door/Window ZB (SBDW-103C). Shelly verwendet BTHome v2 im Bluetooth-Modus; passende Verschlüsselungsschlüssel können hinterlegt werden. Hersteller-Apps dienen zur Erstkonfiguration, MAC-Zuordnung und Aktivierung des Sendemodus. Schlüssel werden verschlüsselt gespeichert und bei Leseabfragen maskiert. Höchstens 32 Geräte und 16 KB Konfiguration; diese Obergrenzen garantieren keinen Empfang bei jeder Funklast. Empfangszeiten bleiben am Sensorwert erhalten, veraltete Werte werden nicht als neue Ereignisse dargestellt. Das maximale Messwertalter ist je Gerät einstellbar. Frisch-/Grauwasser und eigene goldi-Module bleiben bis zur Festlegung von Tankdaten bzw. Modulkonfiguration vorgemerkt.

Firmware **0.2.0** meldet Funktionen und bestätigte Konfigurationsrevisionen. Alte Firmware bekommt neue Vorlagenkonfigurationen erst nach Aktualisierung; „gespeichert“ bedeutet noch nicht „vom Gerät übernommen“. Bestätigte Revision und Firmwarefähigkeit werden getrennt angezeigt. Die bisherige Grenze von vier Victron-Geräten entfällt.

Unter **Updates & Aufträge** lädt der Administrator signierte Zentralen-Releases hoch. Kunden beauftragen Updates ihrer eigenen Zentralen ausdrücklich. Erfolg setzt einen gesunden Neustart mit der beauftragten Version voraus. Eine bloße Übermittlung ist kein Erfolgsnachweis.

Eine neue Gerätesicherung wird von der angeschlossenen Zentrale erzeugt und enthält ihren tatsächlichen WLAN-/Sensorstand. Gespeichert werden die letzten fünf erfolgreichen Sicherungen je Einheit, höchstens 365 Tage. Bereinigung täglich um 00:00 UTC. Portalablage ist serverseitig verschlüsselt; exportierte Dateien sind zusätzlich mit einem eigenen Dateipasswort über Scrypt und AES-GCM geschützt und gegen Herkunftsänderung authentifiziert. Import allein ändert kein Gerät. Restore ist auf dieselbe oder eine eigene Ersatz-Zentrale innerhalb desselben Kunden möglich und erzeugt eine neue Zielrevision. Geräte-/Serveridentität, lokaler Hostname samt Zertifikat, Passwort und TOTP des Zielgeräts bleiben bestehen. Ereignispuffer, Zähler und OTA-Zustand werden nicht aus einer Sicherung übernommen. Zurückgespielte WLAN-Daten werden mit dem unveränderten Zielzugang erprobt; ohne bestätigte Serververbindung erfolgt nach 120 Sekunden die Rückkehr zum vorherigen Stand. Ausstehende Rückmeldungen bleiben als unbekannt erkennbar.

Das vollständige Backup enthält WLAN- und Sensorgeheimnisse und wird deshalb nur nach frischer 2FA-Anmeldung zugänglich. Der Server-Masterschlüssel muss für spätere Dateiimporte erhalten bleiben. Diese fünf Gerätesicherungen sind unabhängig von der einzigen aktuellen bereinigten PostgreSQL-Sicherung.

Hardwareabnahme bleibt erforderlich: echte Shelly-/Victron-/EYE-Telegramme mit Herstelleranzeige vergleichen, WLAN-Wechsel mit Abbruch/Stromausfall, Wiederanlauf sowie OTA-Rollback testen. Solange USB-Ports und Geräte nicht zugeordnet sind, erfolgt kein Flashen. Es wurde kein automatisches OTA an das Pilotfahrzeug ausgelöst.

Bei mehreren vorhandenen Legacy-Einheiten erfolgt keine automatische Auswahl: SIG JE 405 wurde mit drei inaktiven Reserven übernommen. Vor Direkttelemetrie eine Einheit ausdrücklich aktivieren. Historische Zuordnungen bleiben erhalten.


## Telematik, Tracking und Sensoranzeige · 0.7.0

Unter **Geräte & Module** stehen neben **Zentralen & Reservegeräte** die **Telematik & Tracker**. Die Vorlage GPS-Server.net erfasst Name, Tracker-IMEI, HTTPS-Server und eigenen API-Key. Im Pilot sind bis zu acht Verbindungen pro Fahrzeug vorgesehen. Nach dem Speichern über „Verbindung prüfen“ den Fahrzeugzugriff bestätigen und bei Bedarf **Tracking aktiv** einschalten. Eine andere bisher aktive Quelle wird dabei abgelöst. Die globale Pilot-Zugangsreferenz wird geschützt übernommen; Kunden können diesen Schlüssel nicht auslesen. Eigene Schlüssel werden verschlüsselt gespeichert und beim Bearbeiten maskiert. Für einen anderen Tracker oder HTTPS-Server wird eine neue Verbindung angelegt, damit historische Daten eindeutig bleiben.

Die Sensorverwaltung befindet sich direkt an der jeweiligen Telematikverbindung. Parameter, Bezeichnung, Einheit, Faktor, Offset und ungültige Rohwerte sind einstellbar. **Eigenes Widget**, **Dein Begleiter** und **Direkte Energiedaten** können gleichzeitig aktiviert werden. Eigene Widgets werden dadurch unter **Dashboard anpassen** auswählbar und vom Benutzer selbst platziert. Es werden keine neuen Sensorwidgets automatisch in bestehende Dashboards eingefügt. Persönliche Anordnungen bleiben erhalten. Nicht mehr freigegebene Kanäle erscheinen an ihrem bisherigen Ziel nicht weiter.

Konfigurierte Bluetooth-Geräte stellen ihre bekannten Kanäle vor dem ersten Empfang bereit: Temperatur, Feuchte, Kontakte und weitere von der Vorlage unterstützte Werte sind auswählbar; zunächst erscheint „Noch kein Messwert“. Tür-/Fensterkontakte erscheinen als Offen/Geschlossen statt als nackte Zahl. Victron bleibt ausschließlich im Energie-Widget. Dort können auch freigegebene GPS-Server-Werte wie Bordnetz- und Trackerbatteriespannung erscheinen. Herkunft und ursprüngliche Empfangszeit bleiben erkennbar. Fehlende und überalterte Werte werden kenntlich gemacht. Neue Tank-/goldi-Modulprotokolle werden durch diese Portaländerung nicht ergänzt.

Nach erfolgreichem Speichern der Bluetooth-Gerätekonfiguration schließt deren Bearbeitungsansicht. Eine ausstehende Bestätigung der Zentrale bleibt in der Zentralentabelle erkennbar. Bei Speicherfehlern bleiben Eingaben und Ansicht bestehen.

**Tracking** erscheint im Menü, sobald mindestens ein zugängliches Fahrzeug eine aktive Trackingquelle besitzt. Die Auswahl dort enthält nur solche Fahrzeuge. Ohne Trackingquelle werden Standort, Strecken und Geodaten auch in anderen Ansichten und API-Ausgaben ausgeblendet; Sensor-/Energiedaten bleiben nutzbar. Es gibt keinen stillen Positionsfallback auf einen ungewählten Direkteingang. Beim Quellenwechsel bleibt die Fahrzeughistorie anhand der damaligen Aktivierungsintervalle erhalten, einschließlich A → B → A. Herkunftswechsel und Datenlücken unterbrechen die Linie. Die GPS-Server-Verbindung von SIG JE 405 wird bei der Migration mit aktiviertem Tracking übernommen. Bestehende Daten behalten ihre tatsächliche Herkunft; direkte historische Pakete werden nicht fälschlich als GPS-Server-Daten ausgewiesen.

Verbindungen, Aktivierungen und Cache-Herkunft liegen in additiven Tabellen. Vorhandene GPS-Datensätze erhalten eine Herkunftszuordnung, ohne ihre Inhalte zu verändern. Auch der erste Refresh nach Migration erkennt bereits vorhandene Datensätze. Die Fristen und der Lauf um 00:00 UTC gelten weiter. HTTPS-Ziele werden gegen interne Adressen geprüft und für die Verbindung an die aufgelöste öffentliche IP gebunden; Hostname/TLS-Prüfung bleiben erhalten. Weiterleitungen werden nicht verfolgt. Der Arbeitsspeicher-Cache ist zusätzlich nach Bytes begrenzt.

Die Migration wurde an einer temporären Kopie der produktiven PostgreSQL-Datenbank geprüft; Kopie und Testcontainer wurden danach entfernt. Für eine Rückkehr vor der ersten Nutzung neuer Verbindungen bleibt der vorherige Anwendungsstand strukturell kompatibel. Nach Nutzung mehrerer Quellen oder neuer Trackingfreigaben muss eine Rückkehr quellenbewusst erfolgen: einen korrigierten Stand dieser Version verwenden; ein unverändertes 0.6.1 berücksichtigt die neuen Quellen-/Freigaberegeln nicht. Vor einem Datenbank-Restore aktuelle Fristen und Kundenänderungen beachten. Die Firmware bleibt 0.2.0; es wurde keine Installation auf ESP32-Geräten beauftragt.


## Kompakte Sensorverwaltung und Quellen · 0.7.1

Die Sensorverwaltung öffnet als Liste mit eingeklappten Sensoren. Einträge lassen sich einzeln per Maus oder Tastatur aufklappen. Nach erfolgreicher Sensorzuordnung schließt die Verwaltung; bei Fehlern bleiben Eingaben und geöffnete Einträge erhalten. Beim erneuten Öffnen starten alle Sensoren wieder eingeklappt.

Unter „Dashboard anpassen“ zeigen Auswahl und Reihenfolge die Quelle jedes Sensorwidgets. GPS-Kanäle nennen die Trackerverbindung und IMEI. Bluetooth-Kanäle nennen Zentrale mit kurzer Kennung, Gerät, MAC beziehungsweise Beacon-UUID und Aktiv-/Reservestatus. „Noch kein Messwert“ beschreibt konfigurierte, über diese Quelle noch nicht erkannte Kanäle. Die EYE-Vorlagen der direkten Zentrale sind von den bereits erkannten GPS-Server-EYE-Kanälen unterscheidbar; es wird keine Konfiguration automatisch gelöscht.

## Gruppierte Sensor- und Geräteauswahl · 0.7.2

„Dashboard anpassen“ gruppiert Sensoren nach Quelle und Gerät. Beide Ebenen sind einzeln aufklappbar und starten geschlossen; die Gruppen zeigen Sensoranzahl und Anzahl ausgewählter Widgets. Bluetooth-Geräte werden unter „Geräte & Module“ analog als geschlossene Listenzeilen mit Bezeichnung, Vorlage, Adresse und Aktivierungsstatus angezeigt. Pflichtfeldfehler öffnen den betroffenen Eintrag beim Speichern automatisch. Persönliche Widget-Auswahl und Reihenfolge bleiben erhalten.

## Alle Gruppen auf- und einklappen · 0.7.3

Widget-Auswahl und Bluetooth-Geräteliste bieten jeweils „Alle aufklappen“ und „Alle einklappen“. Die Widget-Schaltflächen steuern beide Ebenen (Quellen und Geräte). Die Aktionen verändern nur den Öffnungszustand der Listen, die Standardansicht bleibt eingeklappt.

## Alle Telematik-Sensoren auf- und einklappen · 0.7.4

Auch die Sensorverwaltung unter „Telematik & Tracker“ bietet „Alle aufklappen“ und „Alle einklappen“. Die Schaltflächen ändern ausschließlich den Öffnungszustand der Sensorzeilen.

## Suche in Sensor- und Gerätelisten · 0.7.5

Widget-Auswahl, Telematik-Sensorverwaltung und Bluetooth-Geräte besitzen ein Suchfeld mit Trefferzahl. Die Suche berücksichtigt vorhandene Bezeichnungen, Quellen, Geräte und MAC-Adressen sowie bei Telematik auch Parameter und Tracker-IMEI. Großschreibung, Akzente und MAC-Trennzeichen sind unerheblich. Passende Widget-Gruppen öffnen automatisch; leere Suchergebnisse werden angezeigt. Die Filterung blendet Einträge aus, ohne Auswahl oder ungespeicherte Eingaben zu entfernen. Auch ausgeblendete Einstellungen werden vollständig gespeichert und validiert.

## Zentralen-Firmware 0.3.0 · lokaler Entwicklungsstand

Die Zentrale wurde um Rückfall-WLAN, lokale Anmeldung mit Browserzeit, lokale Einrichtung und Ringhistorie erweitert. Die Messdaten bleiben nach Serverbestätigung lokal erhalten; bei Platzmangel werden die ältesten Daten überschrieben und Verluste noch unbestätigter Daten gezählt. Das Aufzeichnungsintervall ist einstellbar. Lokale und Portaländerungen werden revisionsbasiert abgeglichen; widersprüchliche Änderungen verlangen eine ausdrückliche Auswahl.

Umsetzung, Buildbefehle und Abnahmegrenzen stehen in [Firmware 0.3.0](docs/firmware-central-030.md). Der Stand wurde nicht auf Geräte aufgespielt und nicht produktiv ausgerollt. Die [Bewertung des ESP32-S3 Mini mit RTC/OLED/SD](docs/esp32-s3-mini-feasibility.md) ist eine Untersuchung; dafür wurde keine Firmwareversion entwickelt.

## Kombinierbare Widget-Filter · 0.7.6

„Nur ausgewählte Widgets“ und „Nur Sensoren mit Messwerten“ lassen sich miteinander und mit der Suche kombinieren. Der Messwertfilter berücksichtigt bereits erkannte Sensoren innerhalb der Aufbewahrungsfrist; allgemeine Widgets wie Positionskarte, Verlauf und Energie sind dabei ausgeblendet. Filter verändern keine Auswahl oder Reihenfolge. Passende Gruppen öffnen automatisch; leere Schnittmengen werden angezeigt. Beim erneuten Öffnen starten beide Filter deaktiviert.


## Mini-Firmware 0.3.0-mini.1

Eigenes Hardwareprofil für 4 MiB Flash / 2 MiB QSPI-PSRAM und den B5-Träger. Entwicklung und konkrete SD-/RTC-/OLED-Größenmessung: [Mini-Bericht](docs/firmware-mini-030.md). Build ohne Upload: `tools/build_firmware.ps1 -Target mini`. Boardbelegung, Display und Betrieb unter Last müssen noch am tatsächlichen Aufbau geprüft werden.


## SD-Journal 0.4.0

Standardimage (C8) und Mini (B5) speichern neue Historie und Index auf SD. Standardbudget 1 GiB, begrenzter RAM-Puffer, Wiederanlauf und Fehlerbehandlung: [Entwicklungsbericht](docs/firmware-sd-journal-040.md). Die früher dokumentierten 2-MiB-/4.096-Grenzen betreffen ausschließlich die Mini-Version 0.3.0-mini.1.

## Flash-Rückfallpuffer 0.5.0

Bei fehlender oder fehlerhafter SD speichern beide Varianten Messdaten dauerhaft im internen Flash: 256 KiB Nutzdaten beim Standard, 32 KiB beim Mini. Die Übernahme zurück auf SD, Backup-/Restore-Platzprüfung und simulierte Stromunterbrechungen sind im [Entwicklungsbericht](docs/firmware-flash-fallback-050.md) dokumentiert. OTA-Slots und Partitionen bleiben unverändert. Die Hardwareabnahme steht aus.

## Erstinbetriebnahme 0.6.0 ohne USB

Standard und Mini bieten fabrikneu einen Assistenten über ihr Rückfall-WLAN unter `https://192.168.4.1`. Standard-WLAN-Passwort: `goldi_service#1205`. Lokales Passwort und Authenticator werden im Assistenten eingerichtet; WLAN und Portalzugang sind optional. Bestehende individuelle Zugänge bleiben erhalten. Ablauf, Wiederanlauf und Prüfgrenzen: [Einrichtungsassistent](docs/firmware-first-boot-060.md).
