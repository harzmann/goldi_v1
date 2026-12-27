# goldi – Umsetzungskonzept V0.1

**Stand:** 23.12.2026  
**Status:** Technische Planungsgrundlage; keine bereits implementierte oder produktiv freigegebene Lösung.  
**Ziel:** Modulare Fahrzeugtelemetrie für Wohnmobile und vergleichbare Fahrzeuge, mit lokaler Bedienung, Kundenportal und zentraler Geräteverwaltung.

## 1. Festlegungen und Zielbild

goldi besteht aus einer ESP32-S3-Fahrzeugeinheit, optionalen Funkmodulen und einer eigenen Webanwendung auf Hetzner. Ein WLAN-Mobilfunkrouter stellt den Internetzugang bereit. Die Fahrzeugeinheit erfasst Victron-Daten, RFID-Ereignisse und Modulwerte, hält sie lokal vor und überträgt sie über HTTPS.

Die Fahrzeugeinheit stellt eine lokale React-Weboberfläche bereit. HTML, JavaScript und CSS liegen auf dem ESP32; React wird im Browser ausgeführt. Ein Node.js-Server ist auf dem Mikrocontroller nicht erforderlich. Die lokale Oberfläche bleibt bei ausgefallenem Internet nutzbar.

Fahrzeugmodule senden Messwerte standardmäßig über BLE Legacy Advertising. Optionale GATT-Verbindungen bilden einen separaten Kanal für Konfiguration, quittierte Ereignisse, Befehle und Firmwareübertragung. Advertising allein ist kein bestätigter Befehls- oder Updatekanal.

Die Serveranwendung unterstützt drei Eingangswege:

1. HTTPS direkt von goldi-Fahrzeugeinheiten.
2. Teltonika-Protokoll direkt von FMB140, mit FMB001 als zusätzlichem Kompatibilitätsziel.
3. Serverseitige Abfrage von GPS-Server.net mit API-Key.

Diese Wege werden je Fahrzeug und Datenbereich konfiguriert. Für denselben Messwert wird eine führende Quelle festgelegt. Die Kombination „Energie direkt von goldi, Position von GPS-Server.net“ ist ausdrücklich vorgesehen.

Kunden sehen ausschließlich freigegebene eigene Fahrzeuge. Ein administratives CRM verwaltet Kunden, Ansprechpartner, Fahrzeuge, Geräte und Servicefälle. **2FA ist für sämtliche menschlichen Kunden-, Administrator- und Serviceanmeldungen obligatorisch.**

## 2. ELENA als Vorlage und Abgrenzung

Im vorhandenen Projekt pico_notruf_datenlogger wurden folgende Grundlagen geprüft:

- webzentrale/README.md: React/TypeScript/Material UI, FastAPI, PostgreSQL, Worker, OIDC/Keycloak, Geräteidentitäten und bestätigte Übernahme mit Dublettenerkennung.
- firmware/scripts/embed_service_web.py: deterministisches Einbetten komprimierter Webressourcen.
- firmware/include/service_web23.h: lokale HTTP-Serviceoberfläche.
- firmware/partitions.csv: geprüfter Stand mit einer Factory-App-Partition, ohne zwei OTA-App-Slots.

Übernommen werden Architekturprinzipien, Oberflächenbausteine nach Prüfung, Ressourcenbegrenzung und nachweisbare Releaseprozesse. Eine vorhandene vollständige lokale React-UI oder fertige OTA-Funktion in dieser ELENA-Firmware wird damit nicht behauptet.

goldi erhält eigene Geräteprofile, Datenmodelle, Releases, Tests, Datenbank und Deployment-Konfiguration. ELENA-Notruf-, Telefonie- und Echtzeitfunktionen sind kein Bestandteil. Gemeinsame Infrastruktur wie Reverse Proxy und Identity Provider kann nach Kapazitäts- und Berechtigungsprüfung genutzt werden. Der bestehende ELENA-Betrieb wird nicht automatisch umkonfiguriert.

Bei tatsächlicher Codeübernahme sind Herkunftskennzeichnungen, Lizenzen und die geltenden ELENA-Build-/Veröffentlichungsvorgaben zu beachten. Dieses Konzept löst keinen Deploy und keine Veröffentlichung aus.

## 3. Gesamtarchitektur

~~~mermaid
flowchart TB
  subgraph Fahrzeug
    VIC[Victron SmartShunt / SmartSolar / Orion-Tr Smart]
    NFC[PN7150 RFID]
    MOD[ESP32-S3 Sensor- und I/O-Module]
    BEA[Standard-BLE-Beacons, z.B. Teltonika EYE]
    G[goldi Fahrzeugeinheit / ESP32-S3]
    R[WLAN-Mobilfunkrouter]
    L[Lokaler Browser mit React-UI]
    F[Teltonika FMB140 / optional FMB001]
    VIC -->|BLE Instant Readout| G
    NFC -->|I2C| G
    MOD -->|Advertising: Messwerte| G
    G <-->|GATT: optional Befehle, ACK und OTA| MOD
    BEA -->|Advertising / ggf. Scan Response| G
    BEA -->|Unabhängiger Empfang| F
    L <-->|Lokale API| G
    G <-->|WLAN| R
  end
  subgraph Hetzner
    API[goldi HTTPS-API und Geräteverwaltung]
    RX[Separater Teltonika TCP-Listener]
    WORK[Adapter / Worker / Auswertung]
    DB[(PostgreSQL)]
    OTA[Signierte Firmware-Artefakte]
    IAM[Keycloak / OIDC / verpflichtende 2FA]
    WEB[Kundenportal und Admin-CRM / React]
    API --> DB
    RX --> DB
    WORK --> DB
    WEB --> API
    WEB --> IAM
    API --> OTA
  end
  R <-->|Ausgehendes HTTPS 443| API
  F -->|Teltonika Codec 8/8E über TCP, TLS sofern unterstützt| RX
  F --> GS[GPS-Server.net]
  WORK -->|HTTPS-API mit Key| GS
~~~

Die beiden vom FMB ausgehenden Pfeile kennzeichnen alternative beziehungsweise ausdrücklich konfigurierte Betriebsarten. Sie bedeuten keine standardmäßige Doppelübertragung.

Für goldi-HTTPS sind keine eingehenden Routerfreigaben und keine öffentliche Fahrzeug-IP nötig. Fernbedienung erfolgt über Aufträge, die die Fahrzeugeinheit über ihre ausgehende Verbindung abholt. Zugriff auf die lokale Oberfläche von außen ist eine gesonderte spätere Funktion, kein öffentlich freigegebener ESP32-Webserver.

## 4. Hardware und Kapazitätsziele

| Komponente | Planungsprofil | Noch zu verifizieren |
|---|---|---|
| Fahrzeugeinheit | ESP32-S3, bevorzugt 16 MB Flash und 8 MB PSRAM | Exakte vorhandene Boardvariante, Antenne, Spannungsversorgung |
| Sensor-/I/O-Modul | ESP32-S3, vorzugsweise mindestens 8 MB Flash bei OTA | Energiebedarf, Ein-/Ausgangspegel, Gehäuse, OTA-Imagegröße |
| RFID | PN7150 über I2C, IRQ und VEN | Boardpegel, tatsächliche UID-Bytefolge, Kartenentfernungserkennung |
| Zeitbasis | NTP im Onlinebetrieb, gepufferte RTC für Offlinebetrieb | RTC-Baustein und Pufferung |
| Speicher | Begrenztes Flash-Journal; optional SD für lange Offlinehistorie | Flashbudget und gewünschte Offlinezeit |
| Router | Dauerhaft versorgter WLAN-Router mit Mobilfunk | 2,4-GHz-WLAN, Tarif-/Roamingverhalten, Wiederanlauf |
| Tracker | FMB140; FMB001 zusätzlich prüfen | Firmware, TLS-Optionen, Sensorprofile und I/O-Felder |

Die Fahrzeugversorgung braucht einen geeigneten 12-/24-V-auf-Logikspannungswandler und definiertes Verhalten bei Unterspannung. Energiebedarf der ständig scannenden Zentrale und des Routers ist für Standbetrieb zu messen.

Pilotziel: zehn Fahrzeuge, bis zu zwanzig Funkmodule je Fahrzeug, ein minütlicher Sammelupload je Zentrale. Das sind Auslegungs- und Testziele, keine bereits nachgewiesenen Funkkapazitäten. BLE-Verbindungsanzahl, reale Funkumgebung und Gleichzeitigkeit werden vor Serienausbau vermessen.

Batteriemodule senden in konfigurierbaren Intervallen und öffnen nur zeitweise ein Verbindungsfenster. Dauerndes WLAN und dauerhaftes GATT-Listening sind nicht Voraussetzung. Netzversorgte Module dürfen kürzere Befehlslatenzen anbieten.

## 5. Firmware der Fahrzeugeinheit

Die Firmware wird in klar getrennte Aufgaben zerlegt:

- BLE-Empfang mit Gerätezuordnung, Parsern und Aktualitätsüberwachung.
- PN7150-Leser und Ereigniserfassung mit Entprellung.
- Sensorregister, Kalibrierung, Einheiten und Qualitätsmerkmale.
- Persistentes Journal mit Ereignis-IDs und Quittierungszustand.
- WLAN, Zeitsynchronisation und HTTPS-Client.
- Lokale API und komprimierte React-Ressourcen.
- Befehlsvermittlung und Modulverwaltung.
- OTA-Manager, Watchdog, Diagnosen und Versionsinformation.

BLE-Callbacks erledigen nur kurze Prüfungen und Übergaben an begrenzte Warteschlangen. Parsing, Dateizugriffe und HTTPS werden außerhalb der Funkcallbacks verarbeitet. Warteschlangen, HTTP-Größen und gleichzeitige Verbindungen erhalten feste Grenzen.

Für reguläre Releases wird eine festgeschriebene ESP-IDF-/Arduino-Komponentenbasis verwendet. Die Entscheidung zwischen reinem ESP-IDF und Arduino als ESP-IDF-Komponente fällt nach dem ersten Speicher-/Koexistenztest; erforderliche Bootloader- und Rollbackoptionen müssen tatsächlich im SDK-Build aktiv sein.

## 6. Lokale React-Weboberfläche

Die lokale Anwendung wird mit React, TypeScript und Vite gebaut. Sie enthält eine reduzierte Auswahl gemeinsamer goldi-Komponenten und wird komprimiert in das Firmwareimage eingebettet. Große Auswertungsbibliotheken und umfangreiche Karten gehören in das Serverportal.

Vorgesehene Ansichten:

- Fahrzeugstatus: Batterie, Laden, Solar, Füllstände, I/O und Datenalter.
- Geräte und Module: Zuordnung, Signalstärke als Diagnose, Firmware und letzte Meldung.
- Einrichtung: WLAN, Geräteaktivierung und Victron-Parameter.
- Ereignisse und Journal: letzte Buchungen, ausstehende Bestätigungen, Speicherzustand.
- Service: Konfiguration, Diagnoseexport und autorisierter lokaler Firmwareupload.

Die UI fragt kleine lokale REST-Endpunkte ab. Für Livewerte reichen Polling oder Server-Sent Events. Browser und API werden unter derselben lokalen Herkunft ausgeliefert. Der produktive lokale Zugang verwendet HTTPS; Geräteadresse, Zertifikatsbereitstellung und die Vertrauensstellung auf den vorgesehenen Handys/Browsern werden im Pilot verbindlich erprobt. Eine Zertifikatswarnung zu umgehen oder Passwörter/TOTP über ungeschütztes HTTP zu übertragen ist kein vorgesehener Einrichtungsweg. Assets funktionieren ohne CDN und ohne Internet.

Konfigurationsänderungen sind versioniert. Die UI zeigt getrennt, ob eine Einstellung lokal gespeichert, an ein Modul zugestellt oder vom Modul angewendet wurde.

Ein Service-AP wird durch lokale Bedienung zeitlich begrenzt aktiviert. Zugang und administrativer Zugriff sind getrennt. Es gibt keinen ungeschützten Konfigurationsendpunkt im Service-AP.

## 7. Modulfamilie und Fähigkeiten

Jedes Modul meldet bei der Aufnahme eine dauerhafte Gerätekennung, Hardwareprofil, Firmwareversion und Capability-Liste. Beispiele:

| Modulklasse | Advertising | Optionaler Rückkanal |
|---|---|---|
| Füllstand | Rohwert, skalierter Füllstand, Batterie, Status | Kalibrierung, Messintervall, OTA |
| Temperatur/Feuchte | Messwert, Fehler-/Batteriestatus | Messintervall, Grenzwerte, OTA |
| Digitale Eingänge | Zustandsmaske, Ereigniszähler | Entprellung, Polarität, OTA |
| Analoge Eingänge | Messwert und Kanalzuordnung | Skalierung, Kalibrierung, OTA |
| Digitale Ausgänge | Rückgemeldeter Zustand, Fehler | Explizite Schaltbefehle, OTA |

Capability-Beispiele: telemetry.advertising, event.gatt_ack, command.output_set, config.write, ota.ble, ota.wifi. Das Portal bietet nur Funktionen an, die die konkret installierte Hardware/Firmware unterstützt.

Ein reines Advertising-Modul bleibt ohne Befehle und OTA über Funk vollwertig integrierbar. Ein fehlender Rückkanal wird im Portal angezeigt und nicht als Störung ausgegeben.

### 7.1 Advertising-Profil

Für gemeinsame Kompatibilität mit älteren Teltonika-Trackern wird zunächst Legacy Advertising verwendet. Ein Paket hat maximal 31 Advertising-Bytes; Protokollköpfe verbrauchen einen Teil davon. Extended Advertising wird nicht als FMB140-/FMB001-Voraussetzung angenommen.

Das heutige FS-V2-Demoformat bleibt ein eigener unterstützter Adapter. Ein neues, versioniertes goldi-Modulprofil berücksichtigt zusätzlich eine Modulkennung. Damit gilt die bisherige 14-Byte-Nutzlast nicht automatisch für neue Module.

Als unverschlüsseltes Laborprofil ist folgende Budgetierung vorgesehen:

| Bestandteil | Bytes |
|---|---:|
| Flags-AD-Struktur | 3 |
| Manufacturer-AD-Länge und Typ | 2 |
| Company ID | 2 |
| Protokollversion | 1 |
| Nachrichtentyp | 1 |
| Datenart | 2 |
| Fahrzeuglokale Modul-Kurzkennung | 4 |
| Sequenznummer | 4 |
| Flags und Nutzwertlänge | 2 |
| Nutzwert | bis zu 10 |
| Summe | bis zu 31 |

Kurzkennungen werden beim Provisionieren zugeteilt und auf eine vollständige Modulidentität abgebildet. Gerätewechsel, Counter-Wrap und Rücksetzen des persistenten Zählers erzeugen eine neue Zuordnungsepoche. Sonst könnten alte Ereignisse verwechselt werden. Eine BLE-MAC dient nur als Empfangshinweis, nicht als einzige dauerhafte Identität.

Der Rahmen wird vor Implementierung als Protokollspezifikation mit Testvektoren fixiert. Eine gültige Herstellerkennung ist für ein Serienprofil festzulegen. Die bisherige Testkennung FFFF ist kein Serienkonzept.

Sensordaten können mehrere Messgrößen enthalten. Größere Datenmengen werden auf eindeutig unterscheidbare Datentypen verteilt oder über GATT abgefragt. Advertising-Fragmentierung wird für den ersten Ausbau vermieden.

### 7.2 Verlässlichkeit und Schutz

Advertising-Messungen sind wiederholbare Beobachtungen. Ein nicht empfangenes Paket wird über Datenalter und Sequenzlücken erkennbar. Daraus entsteht keine Zustellgarantie.

Wichtige Ereignisse werden auf dem Modul dauerhaft gespeichert. Ein Modul mit Rückkanal liefert sie per GATT aus und behält sie bis zur festgelegten Quittierungsstufe. Für solche Ereignisse wird zwischen „von Zentrale dauerhaft gespeichert“ und „auf Server dauerhaft gespeichert“ unterschieden. Welche Stufe das Moduljournal freigibt, ist explizit konfiguriert.

Das obige Laborprofil hat keine kryptografische Authentisierung. Es ist nicht alleinige Grundlage für Berechtigungsentscheidungen oder das Schalten von Ausgängen. Ein optional geschütztes Advertising-Profil wird nur auf Basis einer etablierten Bibliothek und eines separat versionierten, geprüften Protokolls eingeführt. Dessen Zusatzdaten verringern das Nutzlastbudget; sie werden nicht zusätzlich in die bereits vollen 31 Bytes gerechnet. Eine Entschlüsselung durch Teltonika wird dafür nicht vorausgesetzt.

Befehle, Schlüsselübertragung und Updates laufen ausschließlich über einen authentisierten Rückkanal. Physisches Einschreiben, gebundene Geräteidentitäten und individuelle Berechtigungen verhindern die automatische Aufnahme beliebiger fremder Module. Für Module ohne geeignete Anzeige ist ein bewusstes Out-of-Band-Provisionieren vorzusehen; bloßes Pairing ohne verifizierte Identität genügt nicht.

## 8. Befehle an Module

Ein Befehl enthält mindestens command_id, Zielgerät, Operation, Parameter, Ausstellungszeit, Ablaufzeit und erwartete Konfigurationsversion. Der Server prüft Kunden-/Fahrzeugrechte und Capability. Die Fahrzeugeinheit prüft Auftrag, Zielzuordnung und Ablauf nochmals.

Lebenszyklus: queued -> delivered_to_gateway -> delivered_to_module -> applied -> confirmed. Alternativen: rejected, expired, failed, unknown. Ein verlorener Rückkanal darf nicht als erfolgreicher Schaltvorgang erscheinen.

Zustandssetzende Befehle wie „Ausgang 2 = EIN“ werden gegenüber „Ausgang umschalten“ bevorzugt. Module erkennen bereits verarbeitete command_ids und führen Wiederholungen nicht als neue Schaltung aus. Die Rückmeldung unterscheidet den gesetzten Softwarezustand von einem tatsächlich gemessenen Ausgangszustand.

Für Ausgänge werden Einschaltzustand, Unterspannungsverhalten, maximale Einschaltdauer und Verhalten bei Verbindungsverlust pro Hardwareprofil festgelegt. Offline aufgelaufene Befehle werden nach Ablauf verworfen. Lokale und entfernte Bedienung verwenden dieselben Berechtigungs- und Konfliktregeln.

Bei Schlafmodulen zeigt das Portal den nächsten möglichen Empfangszeitpunkt beziehungsweise eine erwartete Latenz an. Eine sofortige Ausführung wird nicht versprochen.

## 9. Standardbeacons und Victron

### 9.1 Mehrere Empfänger

Ein ausgesendetes Advertising-Paket kann grundsätzlich von mehreren unabhängigen Scannern empfangen werden. Ein Beacon muss dafür nicht abwechselnd mit FMB140 und goldi verbunden werden. Ob die benötigten Messwerte in den normalen Advertising-Daten oder erst in Scan-Responses stehen, wird pro Produktprofil geprüft.

Bei Teltonika EYE sind je nach gewähltem Protokoll Active-Scan-Anfragen nötig, um zusätzliche Sensordaten zu erhalten. Daher darf die bisherige rein passive Victron-Scanlogik nicht unverändert als vollständiger EYE-Sensoradapter übernommen werden. [S1]

goldi unterstützt Geräteprofile für:
- iBeacon/Eddystone: Identität und Empfangsbeobachtung; daraus entstehen nicht automatisch Temperatur- oder Füllstandswerte.
- Teltonika EYE Sensor: dokumentierte Sensordaten des konkreten Profils.
- Victron Instant Readout: Messwerte mit gerätespezifischem exportiertem Schlüssel.
- Eigenes goldi-Profil.

FMB und goldi können denselben Beacon gleichzeitig beobachten. Das ist keine Garantie für identische Messintervalle oder lückenlosen Empfang. Tests umfassen Active Scan beider Empfänger und gegebenenfalls zeitweise Hersteller-App-Verbindungen.

Firmwareupdates und Befehle für Standardbeacons werden nur umgesetzt, wenn der Hersteller sie dokumentiert und die Geräte dies erlauben. Die generische goldi-Modul-OTA wird nicht auf Teltonika oder Victron übertragen.

### 9.2 Messwertquellen

Victron bleibt zunächst lesend: SmartShunt, SmartSolar und Orion-Tr Smart. Eine spätere Steuerung ist ein eigener Ausbau. Der Orion-Tr Smart stellt im vorgesehenen Instant-Readout-Profil keine Ausgangsstrommessung bereit; diese wird nicht aus Spannungen geschätzt.

RFID-Ereignisse enthalten eine binäre ICODE-SLI-UID von acht Bytes und eine Ereignis-ID. Karte-liegenlassen erzeugt keine neue Buchung. Derselbe Tag nach Entfernen und erneutem Auflegen darf ein neues Ereignis erzeugen.

### 9.3 Funkplanung

WLAN und BLE teilen sich Funkressourcen. Normale Erfassung, Modul-GATT und OTA erhalten getrennte Zeitbudgets. Es wird jeweils nur ein Modul aktualisiert. Updatefenster dürfen die zentralen Puffer nicht überlaufen lassen.

Erfasst werden unter anderem letzte Empfangszeit, verworfene Pakete, Sequenzlücken, Queue-Auslastung und Modul-Antwortlatenz. RSSI allein ist kein zuverlässiger Abstandssensor.

## 10. HTTPS-Datenübertragung und Zeit

Die Zentrale sendet standardmäßig einmal pro Minute ein Sammelpaket. Wichtige Ereignisse können sofort gesendet werden. Dauerhafte Verbindungen und begrenzte Batches reduzieren Verbindungsaufwand.

Vorgeschlagene Schnittstellen:

| Endpoint | Zweck |
|---|---|
| POST /api/v1/device/batches | Telemetrie und Ereignisse, idempotente Übernahme |
| POST /api/v1/device/heartbeat | Firmware, Zustand, Speicher, Aktualitätsdaten |
| GET /api/v1/device/jobs | Befehle und Updatefreigaben abholen |
| POST /api/v1/device/jobs/{id}/result | Ergebnis und Fehler berichten |
| GET /api/v1/device/releases/{id}/manifest | Autorisiertes Firmwaremanifest |
| GET /api/v1/device/releases/{id}/image | Download des passenden Artefakts |

Jedes Gerät besitzt individuelle Maschinenzugänge. Der Server leitet Kunde und Fahrzeug aus der autorisierten Zuordnung ab, nicht aus ungeprüften tenant_id-/vehicle_id-Angaben im Payload. Zertifikatsprüfung ist aktiv. Rotation und Sperrung einzelner Geräte sind vorgesehen.

Ein normalisierter Datensatz führt:
tenant_id, vehicle_id, device_id, module_id, source, source_event_id, metric, value, unit, quality, measured_at, observed_at, received_at und schema_version.

measured_at ist die Quellzeit, sofern vertrauenswürdig vorhanden; observed_at die Empfangszeit an der Zentrale; received_at die Serverübernahme. UTC wird gespeichert, die Anzeige erfolgt in der Benutzerzeitzone. Ungültige Uhrzeit wird gekennzeichnet. Bei FMB-Daten beschreibt der AVL-Zeitstempel die Datensatzerstellung, nicht exakt die Kartenlesung.

Der Server bestätigt einen Batch erst nach dauerhaftem Commit. Wiederholungen mit identischer ID liefern dasselbe Ergebnis. Die Zentrale entfernt Ereignisse erst nach bestätigter Übernahme.

Kapazitätsannahme für die erste Dimensionierung: 3 KiB pro Minutenbatch ergeben rund 4,2 MiB pro Tag; 72 Stunden Offlinepuffer benötigen damit etwa 12,7 MiB vor Verwaltungsreserve. Das passt nicht in einen kleinen internen Journalbereich. Für dieses Profil ist SD/externer Speicher erforderlich; andernfalls wird die garantierte Offlinezeit deutlich reduziert und im Portal ausgewiesen.

Bei Speichermangel werden zunächst ersetzbare Messreihen verdichtet. Kritische Ereignisse erhalten reservierten Speicher. Jeder Verlust und jede Verdichtung wird sichtbar; stilles Überschreiben wichtiger Buchungen ist nicht vorgesehen.

## 11. Servereingänge und Datenführerschaft

### 11.1 Direkt von goldi

Eigene Speicherung von normalisierten Rohdaten und Ereignissen in PostgreSQL. Die Zentrale benötigt einen Internetweg über Router/WLAN. Befehle und OTA sind über denselben HTTPS-Gerätekanal möglich.

### 11.2 Direkt von FMB140/FMB001

Ein eigener, begrenzter TCP-Listener verarbeitet IMEI-Anmeldung und Codec 8/8 Extended. Er ist kein gewöhnlicher FastAPI-HTTP-Endpunkt. Ein HTTPS-Reverse-Proxy allein kann dieses Protokoll nicht übernehmen. Paketlängen, Prüfsummen, Zähler und Quittungen werden geprüft. Die AVL-Bestätigung erfolgt erst nach dauerhafter Ablage.

TLS-Unterstützung und tatsächliche Server-/Geräteauthentisierung müssen am konkreten Modell/Firmwarestand geprüft werden. IMEI ist eine Kennung, kein Passwort. Für einen nicht hinreichend geschützten Trackerpfad ist vor Produktivfreigabe ein geeigneter geschützter Transport, z.B. ein privater APN, festzulegen. Ein Router-VPN schützt nicht automatisch einen Tracker, der seine eigene SIM nutzt.

FMB140-Zweitserver/Duplicate-Modi sind herstellerseitig vorgesehen. Sie werden nur explizit eingerichtet; Betrieb beider Empfänger kann auch Quittierungsabhängigkeiten und weiteres Datenvolumen erzeugen. Das Umstellen des Hauptservers kann bestehende GPS-Server.net-Funktionen betreffen. [S2]

Die goldi-Webanwendung kann Trackerwerte anzeigen. Daraus folgt keine Möglichkeit, eigene ESP32-Module über den FMB beliebig zu steuern oder zu aktualisieren. Dafür bleibt die goldi-Fahrzeugeinheit mit ihrem HTTPS-/GATT-Kanal erforderlich.

### 11.3 GPS-Server.net als externe Datenquelle

Der API-Key liegt ausschließlich verschlüsselt beziehungsweise secret-geschützt im Backend. Der Browser und ESP32 erhalten ihn nicht. Je Kunde wird nach Möglichkeit ein begrenzter Zugang verwendet; beim Anbieter werden IP-Beschränkungen auf den Hetzner-Ausgang eingerichtet, sofern verfügbar.

Ein Adapter übersetzt die externe API in das interne Lesemodell. Historische Nachrichten müssen die benötigten Sensorparameter vollständig enthalten. Ein Last-Value-Endpunkt allein reicht für Ereignisse nicht. Freischaltung, aktuelle Dokumentation, Limits, Zeitzone, Historienumfang und tatsächliche Rohdaten werden mit dem vorhandenen Account geprüft. [S3, S4]

Webhooks dürfen eine Abfrage anstoßen. Da die öffentliche Webhookbeschreibung keine beliebigen Rohsensorfelder und keine belastbare Nachliefergarantie zusichert, ersetzen sie zunächst keine Historienabfrage. [S5]

### 11.4 Keine redundante Rohdatenhaltung: bewusste Betriebsart

| Datenbestand | Direktbetrieb | GPS-Referenzmodus | GPS-Importmodus |
|---|---|---|---|
| Rohtelemetrie / Routen | goldi | nur GPS-Server.net | GPS-Server.net und goldi |
| Kurzlebiger Abfragecache | optional | ja, begrenzt/abschaltbar | optional |
| Dauerhafte Aggregate | goldi | optional; abgeleitete lokale Daten | goldi |
| Kunden, Fahrzeuge, Rechte, CRM | goldi | goldi | goldi |
| Konfiguration, Befehle, Updates, Audit | goldi | goldi | goldi |

**GPS-Referenzmodus ist der Standard für eine Integration ohne zweite Rohhistorie.** Er reduziert lokale Telemetriespeicherung, bindet Verfügbarkeit und Historienauswertungen aber an Anbieter, API-Limits und Aufbewahrung. Vollständig lokale Langzeitberichte oder dauerhaft eigene RFID-Buchungsnachweise können zusätzliche Speicherung verlangen. Das ist eine bewusste Anforderungskollision und wird nicht als „keine Datenhaltung“ bezeichnet.

Für langfristig reproduzierbare Berichte wird optional der Importmodus angeboten. Er verwendet überlappende Abruffenster, Cursor/Checkpoints, idempotente Ablage und einen begrenzten Nachlauf für verspätete Daten. Wiederholungen und Rate-Limits werden mit Backoff behandelt. Im Referenzmodus dienen überlappende Fenster nur der korrekten Abfrage beziehungsweise begrenztem Cache; es wird kein heimliches Dauerarchiv aufgebaut.

Die öffentlich beschriebene Location-Messages-Ansicht hat eine begrenzte Historie; daraus folgt keine Zusage einer vollständigen Jahres-API-Historie. Eine Jahresauswertung ohne eigene Rohdaten ist erst nach Nachweis der tatsächlichen API-Aufbewahrung zusagbar. [S6]

### 11.5 Quellenkonflikte

Quellenregeln gelten pro Fahrzeug, Messgröße und Zeitabschnitt. Beispiel: battery.soc von goldi, location von GPS-Server.net. Beobachten ESP32 und FMB denselben Beacon, sind das zwei Beobachtungen derselben Quelle. Vorhandene native Ereigniszähler werden zur Zusammenführung genutzt.

Ohne Quell-ID/Zähler ist eine heuristische Zusammenführung anhand Zeit und Inhalt nur eine Näherung. Sie darf wichtige wiederholte RFID-Ereignisse nicht unbeabsichtigt verschlucken. Bei direktem Trackerempfang wird ein kanonischer Datensatzfingerabdruck nur dort als Rückfall verwendet, wo keine bessere Ereigniskennung verfügbar ist; seine Grenzen bleiben dokumentiert.

## 12. OTA für Zentrale und Module

### 12.1 Zentrale

Flashlayout von Beginn an: otadata, zwei ausreichend große App-Slots und getrennte Konfigurations-/Journalbereiche. Webressourcen sind Teil des App-Images. Die Aufteilung wird am tatsächlichen Flash und maximalen Releaseimage bemessen.

Releaseablauf: lokal/CI bauen -> testen -> Artefakt signieren -> versioniert ablegen -> Pilotgerät freigeben -> erfolgreicher Funktionsnachweis -> weitere Fahrzeuge freigeben.

Ein Manifest enthält Hardwareprofil, Firmware-/Protokollversion, Imagegröße, Hash, Signatur-/Schlüsselkennung, Downloadreferenz und Kompatibilitätsbedingungen. Kein privater Signierschlüssel liegt auf Hetzner oder einem ESP32.

Das Gerät lädt über HTTPS in den inaktiven Slot, prüft das Image und startet neu. Rollback muss im Bootloader aktiviert sein. Der Selbsttest prüft lokale Grundfunktionen, Datenhaltung und Betriebsfähigkeit; ein vorübergehender Internetausfall allein macht eine ansonsten funktionsfähige Firmware nicht ungültig. Der Servererfolg ist eine getrennte Freigabestufe. [S7, S8]

Abbruch oder Spannungsverlust beim Download lässt das bisherige Image bootfähig. Updates werden bei unzureichender Versorgung verschoben. Konfigurationsmigrationen müssen während des Rückfallfensters rückwärtsverträglich bleiben.

Wiederaufnahme abgebrochener Downloads wird nur verwendet, wenn die gewählte SDK-Version und Implementierung sie tatsächlich unterstützen. USB-Recovery bleibt vorgesehen; Flashlayout und Bootloader werden nicht im normalen App-OTA geändert.

### 12.2 Module

Bevorzugt lädt ein WLAN-fähiges Modul im autorisierten Wartungsfenster selbst über HTTPS. WLAN-Zugangsdaten werden nur über einen verifizierten Provisionierungs-/GATT-Kanal übertragen.

Für Module ohne WLAN lädt die Zentrale das signierte Image herunter und überträgt es über GATT in Blöcken. Das Protokoll enthält Update-ID, Zielprofil, Imagegröße, Offset, Fortschritt und Wiederaufnahmezustand. Das Modul prüft das vollständige Image selbst und verwendet ebenfalls zwei Slots mit Rollback.

Die Zentrale benötigt genug Staging-Speicher oder einen begrenzten, wiederaufnehmbaren Übertragungsweg. Mehrere große Moduleimages werden nicht ungeprüft im RAM gehalten. BLE-OTA ist langsamer und wird nacheinander abgearbeitet.

Standardbeacons bleiben für Firmwareupdates beim Herstellerverfahren, solange kein dokumentierter kompatibler Weg integriert wurde.

## 13. Kundenportal und Fahrzeugauswertung

React/TypeScript und ein komponentenbasiertes Layout nach ELENA-Vorbild. Desktop, Tablet und Smartphone werden unterstützt.

Kundensicht:
- Fahrzeugliste mit Onlinezustand, Datenalter und Warnungen.
- Fahrzeugdetails mit getrennten Bereichen Energie, Tanks, Umgebung, I/O, Ereignisse und Position.
- Zeitreihen für Tag/Woche/Monat, gemeinsame Zeitachse und sichtbare Datenlücken.
- Solarertrag, Batterie-Lade-/Entladeverlauf und konfigurierbare Grenzwertmeldungen.
- Geräte-/Firmwareübersicht sowie erlaubte Serviceaktionen.
- CSV-Export; PDF-Berichte als separater Workerauftrag.

Füllstand benötigt ein hinterlegtes Behälter-/Sensormodell. Prozentwerte werden nicht ohne bekannte Geometrie in Liter umgerechnet. Energie aus Strom/Spannung wird nur über gültige Zeitabschnitte integriert. Tagesertragszähler dürfen bei wiederholter Übertragung nicht mehrfach summiert werden; Resets und Tageswechsel werden behandelt.

Jede Darstellung zeigt die Datenquelle und Aktualität. „Offline“, „unbekannt“, „kein Messwert“ und „0“ sind unterschiedliche Zustände. Geschätzte Werte werden als solche angezeigt.

## 14. CRM, Rollen, Mandanten und 2FA

### 14.1 Kleines Kunden-CRM

MVP-Umfang: Kunde/Organisation, Ansprechpartner, Kontaktdaten, Status, interne Notizen, Fahrzeug-/Gerätebestand, Servicefälle, Zuständigkeit und Bearbeitungsverlauf. Optional Vertrags-/Servicepaket und Ablaufdatum als Stammdaten. Keine vollständige Buchhaltung, kein automatischer Mailversand und kein Marketingautomatismus.

Interne CRM-Notizen sind nicht Teil der Kundenansicht. Eine Kundenadresse ist keine automatische Freigabe zur Übermittlung oder zum Versand.

### 14.2 Rollen

| Rolle | Zugriff |
|---|---|
| Kundenleser | freigegebene Fahrzeuge und Berichte des eigenen Kunden |
| Kundenverwalter | eigene Benutzer/Fahrzeuge innerhalb zugewiesener Rechte |
| Service | explizit zeitlich begrenzte Fahrzeugfreigabe und Diagnose |
| CRM-Mitarbeiter | Kunden-/Service-Stammdaten gemäß Aufgabenbereich |
| Plattformadministrator | Mandanten, Gerätezuordnung und technische Administration |
| Releaseverantwortlicher | Firmwarefreigaben; nicht automatisch alle Kundendaten |

Jede relevante Tabelle enthält tenant_id oder eine eindeutig autorisierte Zuordnung. Serverseitige Filter gelten für Einzelabrufe, Listen, Exporte, Livekanäle, Jobs und Downloads. PostgreSQL Row Level Security wird als zusätzliche Schranke vorgesehen; der normale Anwendungsnutzer darf sie nicht als Datenbankbesitzer umgehen.

Ein Benutzer kann ausdrücklich Mitglied mehrerer Mandanten sein. Ein Wechsel des aktiven Mandanten erzeugt einen neuen geprüften Kontext. Fahrzeug-/Geräteübertragungen sind historisiert; der neue Kunde erhält nicht automatisch die Historie des bisherigen Eigentümers.

### 14.3 Verbindliche 2FA

Keycloak/OIDC übernimmt zentrale menschliche Anmeldung. Ein Login benötigt Passwort plus TOTP oder Passwort plus registrierten WebAuthn-Sicherheitsschlüssel. Ein bloßer erforderlicher Einrichtungsdialog genügt nicht: Der produktive Browserflow muss den zweiten Faktor bei jeder neuen Anmeldung erzwingen. Passwortlose Varianten gelten nur nach gesondertem Nachweis der geforderten Zwei-Faktor-Eigenschaft. [S9]

Nicht vollständig eingerichtete Benutzer erhalten keinen Portalzugriff. Wiederherstellungscodes sind einmalig. Faktorwechsel, neue Faktoren, Entzug und Wiederherstellung werden geprüft und auditiert. Sensible Aktionen wie Ausgänge schalten, Schlüsselwechsel oder Firmwarefreigabe verlangen eine frische erhöhte Anmeldung.

Die Webanwendung verwendet OIDC Authorization Code Flow mit PKCE und bevorzugt einen Backend-for-Frontend-Ansatz mit geschützten HttpOnly-/Secure-Cookies. CSRF-Schutz, Sitzungsablauf und serverseitige Rechteprüfung sind Pflicht.

Für die lokale Oberfläche ist verpflichtende 2FA ebenfalls einzuplanen: individuelles Gerätepasswort plus eigener lokaler TOTP-Faktor, mit gepufferter gültiger Uhrzeit. Dieser Faktor ist vom Keycloak-Faktor getrennt. Erstinbetriebnahme erfolgt mit lokalem Besitznachweis und abgeschlossener Faktoreinrichtung. Bei verlorener Uhrzeit wird kein ungeschützter administrativer Ersatzlogin geöffnet. Das Wiederherstellungsverfahren ist Teil des Provisionierungstests.

Maschinenidentitäten für ESP32, Trackeradapter und API-Connectoren verwenden eigene technische Credentials. Interaktive TOTP-Abfragen sind für diese automatischen Datenkanäle nicht sinnvoll; sie erhalten eng begrenzte Rechte und rotierbare Zugänge.

## 15. Serverbetrieb und Datenmodell

Getrennte Compose-Anwendung mit Reverse Proxy, FastAPI/BFF, Worker, PostgreSQL, optional Teltonika-Listener und Zugang zum Identity Provider. Kein Build auf dem produktiven Hetzner-Host. Abhängigkeiten und Images werden versioniert.

Wesentliche Entitäten:
tenants, users/memberships, contacts, vehicles, device_assignments mit Gültigkeitszeitraum, modules/capabilities, sensor_definitions, source_bindings, telemetry_batches, observations/events, aggregates, commands, firmware_releases, update_jobs, service_cases und audit_entries.

Rohtelemetrie ist in der Datenbank nur für entsprechend konfigurierte Datenführerschaft aktiv. JSONB-Batches und normalisierte Ereignisse werden gegen einen unnötigen Datensatz je Feld abgewogen. Für größere Datenmengen: zeitbasierte Partitionierung und Aggregationsjobs; eine zusätzliche Zeitreihendatenbank ist keine MVP-Voraussetzung.

Kapazitätsstart für eine getrennte kleine Pilotinstanz: 4 vCPU, 8 GB RAM als zu prüfender Planungswert. Soll derselbe bestehende ELENA-Server genutzt werden, sind aktuelle Last, Speicherreserve, Ressourcenlimits und Datenbankbudget vorher zu prüfen. Aus den vorhandenen ELENA-Pilotwerten folgt keine freie Kapazität für goldi.

Backups umfassen Stammdaten, Telemetrie soweit lokal geführt, Identitätsdaten, Konfiguration und Update-Metadaten. Signierschlüssel und Betriebszugänge werden gesondert verwaltet. Externe verschlüsselte Sicherungen und ein echter Restoretest gehören zur Betriebsfreigabe. Für lokal geführte Produktivdaten werden als zu prüfende Ziele RPO 15 Minuten und RTO vier Stunden angesetzt; dafür sind beispielsweise tägliche Basissicherungen und externe PostgreSQL-WAL-Archivierung notwendig. Ein Datenbank-Commit allein ist noch kein Schutz gegen vollständigen Serververlust. Der tatsächlich erreichte Wiederherstellungsstand wird getestet und dokumentiert. Referenzdaten bei GPS-Server.net werden durch ein goldi-Backup nicht automatisch mitgesichert.

Monitoring zeigt Uploadalter, Journalbelegung, Modul-Funklücken, Updatefehler, API-Limits, Worker-Verzug und Backupzustand. Credentials, vollständige RFID-UIDs und Kundendaten werden nicht wahllos in technischen Logs vervielfältigt.

## 16. Umsetzung in sechs Arbeitspaketen

| Paket | Ergebnis | Abschlusskriterium |
|---|---|---|
| A: Grundlagen | Hardware-/Flashinventar, Quellenregeln, Protokolltestvektoren, aktuelle GPS-API-Doku | Entscheidungen und benötigte Feldzugriffe nachgewiesen |
| B: Fahrzeugeinheit | lokale React-UI, Victron/PN7150, HTTPS, Journal, Zentrale-OTA | Offline-/Neustart-/Updateversuche auf realer Hardware bestanden |
| C: Serverbasis | Kunden-/Fahrzeugmodell, 2FA, CRM, Direkt-HTTPS | Mandantentrennung und Ende-zu-Ende-Quittierung getestet |
| D: Module | Füllstand/I/O-Prototyp, Advertising, GATT-Befehle | Mehrmodulebetrieb und Befehlswiederholungen korrekt |
| E: Integrationen | EYE-Profile, Teltonika-Listener, GPS-Referenz-/Importadapter | tatsächliche Sensorwerte und Historienzugriff nachgewiesen |
| F: Betriebsfreigabe | Modul-OTA, Rollback, Last-/Langzeittest, Sicherung und Restore | dokumentierte Abnahme ohne offene kritische Fehler |

Ergebnisse werden schrittweise auf Pilotgeräten freigegeben. Ein Stand mit ausschließlich synthetischen Daten ist als Demo gekennzeichnet und kein Nachweis der realen Funk- oder Fahrzeugfunktion.

## 17. Abnahmetests

| ID | Test | Erwartetes Ergebnis |
|---|---|---|
| T01 | Kunde A greift auf Fahrzeug, Export oder Job von Kunde B zu | Zugriff serverseitig verweigert, keine Datenleckage |
| T02 | Passwort korrekt, zweiter Faktor fehlt | Kein Kunden-/Admin-/Servicezugriff |
| T03 | Lokale UI ohne Internet, gültige RTC | Anmeldung mit lokalem zweiten Faktor und lokale Bedienung funktionieren |
| T04 | Uhrenverlust/ungültige Zeit | Sichtbare Zeitqualität, kein 2FA-Bypass |
| T05 | Doppelte Übertragung, verlorene Serverquittung | Eine Ereignisablage, identische Quittierung bei Wiederholung |
| T06 | Kartenwechsel, gleiche Karte erneut auflegen | Korrekte Zahl unterschiedlicher Ereignisse |
| T07 | 72 Stunden offline mit vereinbartem Speicherprofil | Geordnete Nachlieferung; kritische Ereignisse bleiben erhalten |
| T08 | Journal voll | Explizite Warnung und dokumentierte Priorisierung, kein stiller kritischer Verlust |
| T09 | Modul im Schlaf, abgelaufener Befehl | Kein verspätetes unerwartetes Schalten |
| T10 | Wiederholter Schaltbefehl nach ACK-Verlust | Kein zweites Toggle; aktueller Zustand korrekt rückgemeldet |
| T11 | Falsches Firmwareziel, ungültige Signatur | Image wird nicht aktiviert |
| T12 | Stromverlust bei OTA/defekter Neustart | Altes Image oder überprüfter Rollback startet |
| T13 | Modul-OTA bei laufendem BLE/WLAN | Geordneter Transfer, begrenzter Ausfall, sichtbarer Fortschritt |
| T14 | EYE Sensor gleichzeitig an FMB und goldi | Beide empfangen benötigte Felder im gewählten Scanprofil |
| T15 | GPS-API-Limit, verspätete Daten, externe Störung | Rückoff, sichtbare Lücke, keine erfundenen Messwerte |
| T16 | Referenzmodus über längeren Zeitraum | Keine unbeabsichtigte dauerhafte zweite Rohhistorie |
| T17 | Quellenwechsel und Doppelbeobachtung | Keine doppelte Ertrags-/Ereigniszählung, nachvollziehbare Herkunft |
| T18 | Fahrzeug wechselt Kunden | Rechte und historische Sicht folgen festgelegter Übertragungsregel |
| T19 | Zehn Fahrzeuge / zwanzig Module je Fahrzeug als Lastprofil | Begrenzte Ressourcen und dokumentierte Ende-zu-Ende-Latenz |
| T20 | Wiederherstellung auf frischer Umgebung | Benutzer, Zuordnungen, Einstellungen und geführte Daten konsistent |

## 18. Offene Entscheidungen vor Implementierungsbeginn

1. Tatsächlicher ESP32-S3-Typ mit Flash/PSRAM, Routermodell und Strombudget.
2. Dauer und Umfang der Offlinehistorie; SD ja/nein.
3. GPS-Server.net: API-Dokumentation des Accounts, historische Rohparameter, Limits und Jahresaufbewahrung.
4. Führende Quelle je Datenbereich und Fahrzeug; Pflichtarchiv für RFID-Ereignisse ja/nein.
5. Exakte Teltonika-/EYE-Modelle, Firmware und Sendeprofile.
6. Erstes Modulprofil, Eingangstypen, Ausgangslasten und zulässige Befehlslatenz.
7. Eigene Hetzner-Instanz oder begrenzte Mitnutzung bestehender Infrastruktur.
8. Lokales HTTPS-Zertifikats-/Vertrauensmodell, 2FA-Provisionieren, RTC und Wiederherstellung im Servicefall.
9. Aufbewahrung, Exportrechte und gewünschte CRM-Felder.

Diese Punkte verhindern die Konzepterstellung nicht. Sie werden vor der jeweiligen Implementierungs-/Hardwareentscheidung geschlossen.

## 19. Quellen und Nachweise

Die Quellen belegen Geräte-/Plattformfähigkeiten; die goldi-Architektur und ihre Auslegungswerte sind hier vorgeschlagene Entscheidungen.

- **S1:** Teltonika EYE Sensor/BTSMP1, Advertising und Scan Response: https://wiki.teltonika-gps.com/index.php?mobileaction=toggle_view_mobile&title=EYE_SENSOR_%2F_BTSMP1
- **S2:** FMB140 GPRS-/Servermodi: https://wiki.teltonika-gps.com/view/FMB140_GPRS_settings
- **S3:** GPS-Server.net API-Verwaltung und Dokumentationsdownload: https://docs.gps-server.net/control_panel/api.html
- **S4:** GPS-Server.net API-Freischaltung und Nutzungslimits im Account: https://docs.gps-server.net/top_panel/my_account.html
- **S5:** GPS-Server.net Webhooks: https://docs.gps-server.net/top_panel/events_webhook.html
- **S6:** GPS-Server.net History / Location messages: https://docs.gps-server.net/side_panel/side_panel_history.html
- **S7:** Espressif ESP32-S3 OTA, App-Slots und Rollback: https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/system/ota.html
- **S8:** Espressif HTTPS-OTA und Signaturprüfung: https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/system/esp_https_ota.html
- **S9:** Keycloak-Administrationshandbuch, Authentifizierungsflows/OTP/WebAuthn: https://www.keycloak.org/docs/latest/server_admin/index.html
- **S10:** Teltonika Codec 8/8E: https://wiki.teltonika-gps.com/view/Codec
- **Lokale ELENA-Vorlage:** \\qnap\Entwicklung\Entwicklung\pico_notruf_datenlogger; geprüfte Dateien siehe Abschnitt 2.
