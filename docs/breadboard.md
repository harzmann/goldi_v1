# Eigene Zentrale auf dem Breadboard

Diese Anleitung beschreibt einen modularen Tischaufbau für DIY-Anwender: zuerst ESP32-S3 mit USB, WLAN und Bluetooth, danach microSD als dauerhafter Messdatenspeicher. Er verwendet das vorhandene **Standard-Firmwareziel `central`**. C8-Platine, Akku-Lader und G9-Gehäuse werden dafür nicht benötigt. Der Aufbau ist eine dokumentierte Verdrahtungsvariante, noch kein physisch erprobter Referenzaufbau. Die Bilder sind eigene schematische Illustrationen, keine Fotos eines getesteten Geräts.

## Vorhandener A3-Verdrahtungsplan

[Original-Verdrahtungsplan C8 / Schraubklemmenboard als PDF herunterladen](verdrahtung/Verdrahtungsplan_C8_Schraubklemmenboard.pdf) – **8 Seiten, A3 quer (420 × 297 mm)**, unverändert aus dem bisherigen Projekt übernommen, Stand G1 vom 26.12.2026. Für A3-Ausgabe im Druckdialog das tatsächliche Papierformat wählen; verkleinerter A4-Druck ist nur eine Übersicht.

![Vorhandene grafische USB-/SD-Verdrahtung des C8-Testaufbaus](verdrahtung/Verdrahtung_USB_SD.png)

Der Plan enthält auf Seite 1 den USB-/SD-Aufbau am Schraubklemmenadapter, auf Seite 2 die vollständige C8-Signalverdrahtung, auf Seiten 3–7 die Detailgruppen und auf Seite 8 den ursprünglichen Stromlaufplan. [Gesamtanschluss als Grafik](verdrahtung/Verdrahtung_C8_Gesamtanschluss.png) und [alle Pinverbindungen als CSV](verdrahtung/C8_alle_Pinverbindungen.csv) liegen ebenfalls bei. Die unveränderten Dateiprüfsummen stehen im [Quellenvermerk](verdrahtung/source-manifest.json).

**Die Varianten getrennt aufbauen:** Der A3-Plan zeigt den C8-gerechten SD-Zweig mit U3/TPS22919, Pull-ups, Serienwiderständen und geschalteter Versorgung über GPIO14. Die unten beschriebene vereinfachte Variante verwendet dagegen ein geeignetes, fertig beschaltetes 3,3-V-SD-Breakout direkt an 3V3; GPIO14 bleibt dabei frei. Die vollständige C8-Versorgung einschließlich Lader und Akkuwahl gehört auf geeignete gelötete Platinen. Die Pläne sind keine Freigabe für lose Verdrahtung der Leistungsschaltungen auf dem Breadboard. Angaben zur unveränderten damaligen Firmware 0.5.0 sind historische Funktionsgrenzen, kein Testnachweis der späteren 0.6.0-Firmware.

## Teile und Vorbereitung

| Teil | Auswahl / Zweck |
| --- | --- |
| ESP32-S3-DevKitC-1 mit Stiftleisten | N16R8: 16 MiB Flash, 8 MiB OPI-PSRAM, passend zum Standardziel |
| Zwei seitlich angeordnete Breadboards oder geeigneter Breakout-Adapter | Beide Pinreihen müssen erreichbar sein; ein breites DevKit verdeckt auf einem einzelnen Steckbrett oft die Anschlusslöcher |
| USB-Datenkabel und USB-Versorgung | Für Programmierung und Betrieb am Tisch; zum tatsächlichen Board passende Buchse wählen |
| Kurze Jumperleitungen und Multimeter | Verbindungen und Versorgung vor dem Einschalten prüfen |
| Optional: microSD-SPI-Breakout und microSD-Karte | Ausdrücklich für **3,3 V Versorgung und 3,3 V Logik** geeignet; keine ungeprüfte 5-V-Adapterplatine mit vorgeschaltetem Spannungsregler verwenden |
| Optional: 100 nF keramisch und etwa 47–100 µF Stützkondensator | Nahe am SD-Modul zwischen 3V3 und GND, sofern nicht bereits ausreichend vorhanden; beim Elko Polarität beachten |
| Optional: unterstützte Bluetooth-Sensoren | Ohne zusätzliche GPIO-Verdrahtung, nach Gerätevorlage einrichten |

Board-Aufdruck, Modulvariante und tatsächliche Pinbelegung prüfen. Ein ESP32, ESP32-C3 oder ESP32-S3 mit anderem Speicherprofil ist kein austauschbarer Ersatz. Die nachfolgenden Zahlen sind **GPIO-Nummern**, keine Breadboard-Reihen und keine fortlaufenden Stiftleistennummern. Hersteller und Clones können abweichende Geometrien und USB-Buchsen besitzen.

## 1. Grundaufbau mit USB

![Grundaufbau mit zwei Steckbrettern und USB-versorgtem ESP32-S3](images/breadboard-01-basis.svg)

1. USB abziehen. Beide Breadboards stabil nebeneinander befestigen. Das DevKit so einsetzen beziehungsweise über einen Breakout anschließen, dass seine Pinreihen elektrisch getrennt und erreichbar sind. Nicht beide Reihen auf dieselbe intern verbundene Kontaktgruppe setzen. Antennenbereich freihalten.
2. Noch keine externen Module anschließen. USB ist in dieser Aufbaustufe die einzige Einspeisung. 5V- und 3V3-Stiftleistenpins nicht zusätzlich speisen. Plus-/Minus-Markierungen auf Breadboards legen keine Spannung fest; manche Stromschienen sind in der Mitte unterbrochen. Verbindungen mit dem Multimeter prüfen.
3. Standard-Firmware nach [Zentralenbeschreibung](zentrale.md#firmware-und-build) bauen. Beim Flashen die zum Build gehörenden Bootloader-, Partitions- und Anwendungsdateien mit ihren tatsächlichen Build-Offsets verwenden; die Anwendungs-BIN nicht als vollständiges Image ab Adresse 0 schreiben. Das Buildskript selbst führt keinen Upload aus. Flashen erst nach Prüfung der Modulvariante mit Arduino IDE/CLI oder dem zum Build passenden ESP-Flashtool.
4. USB anschließen und die Ersteinrichtung gemäß Geräteoberfläche durchführen: WLAN-Zugang, individuelles lokales Passwort und Zweitfaktor, optional Portalzuordnung. Geheimnisse außerhalb von Git sichern. Details: [Nutzung](nutzung.md).
5. Lokale Anmeldung und Erkennung eines unterstützten BLE-Sensors prüfen. Ohne SD ist die SD-Historie nicht verfügbar; die Firmware meldet den fehlenden primären Speicher und verwendet bei funktionsfähigem internen Dateisystem ihren begrenzten Flash-Rückfallpuffer. Das ist keine SD-Vollfunktion.

**Prüfpunkt:** Das Board startet ohne Neustartschleife, die lokale Oberfläche ist erreichbar, 3V3 gegen GND ist plausibel und vorhandene Messwerte sind nachvollziehbar. Eine Firmwarekompilierung beweist noch keinen funktionierenden Aufbau.

## 2. microSD nach Standard-Firmwarebelegung

![Breadboard-Erweiterung mit den sechs Verbindungen zum 3,3-V-microSD-SPI-Modul](images/breadboard-02-sd.svg)

Die farbigen Leitungen zeigen elektrische Netze. Die SD-Pinreihenfolge ist symbolisch: **immer die Beschriftung des konkreten Breakouts verwenden**, nicht seine Position im Bild übernehmen. Die durchgezogenen Linien innerhalb des Steckbretts stellen keine intern verbundenen Breadboard-Kontaktgruppen dar; maßgeblich sind Tabelle und Durchgangsmessung.

| ESP32-S3-Anschluss | SD-Breakout | Farbe im Bild | Bedeutung |
| --- | --- | --- | --- |
| 3V3 | VCC / 3V3 | Rot | Versorgung vom DevKit-Regler |
| GND | GND | Dunkelgrau | Gemeinsame Masse |
| GPIO10 | CS / SS | Orange | Chip-Auswahl |
| GPIO11 | MOSI / DI / CMD | Grün | Daten vom ESP zur Karte |
| GPIO12 | SCK / CLK | Blau | SPI-Takt |
| GPIO13 | MISO / DO / DAT0 | Violett | Daten von der Karte zum ESP |

1. USB abziehen. Zuerst Masse, danach 3V3 und die vier SPI-Leitungen verbinden. Leitungen kurz halten und neben den GPIO-Nummern die Modulsignale markieren. Bei Verwendung von Stromschienen deren Unterbrechungen berücksichtigen.
2. Falls nötig die Stützkondensatoren direkt am SD-Modul einsetzen. Den maximalen Ausgangsstrom des tatsächlichen DevKit-Reglers und die Stromspitzen von Funk und SD berücksichtigen. Keine beliebige zusätzliche Last aus 3V3 versorgen. Bei unzureichender Versorgung zuerst den Aufbau korrigieren, nicht mehrere Reglerausgänge miteinander verbinden.
3. Falls das gewählte SD-Breakout keine geeignete Beschaltung besitzt, erforderliche Pull-ups anhand seiner Schaltung und der Karten-/ESP-Dokumentation ergänzen. Ein nackter microSD-Sockel ohne passende Beschaltung ist nicht die hier beschriebene Modulvariante.
4. Eine vorbereitete, vom verwendeten ESP32-SD-Treiber unterstützte FAT-formatierte Karte einsetzen und USB wieder verbinden. Die Firmware formatiert keine fehlende oder unlesbare Karte automatisch.
5. In der lokalen Oberfläche SD-Bereitschaft, Messaufzeichnung und Historie prüfen. Nach einem geordneten Neustart müssen dauerhaft geschriebene Messungen weiter vorhanden sein. Erst danach die Übertragung zum Portal und deren Bestätigungen kontrollieren.

Die Belegung stammt aus [`firmware/central/SDHardware.cpp`](../firmware/central/SDHardware.cpp): `setupSDInterface(12,13,11,10,true)`, SPI-Start mit SCK, MISO, MOSI, CS; der SD-Treiber startet mit 4 MHz. **GPIO14** schaltet auf C8 den TPS22919 für die SD-Versorgung. Beim hier gezeigten direkt mit 3V3 versorgten Breakout bleibt GPIO14 unbeschaltet. Damit gibt es keine softwaregesteuerte SD-Stromabschaltung. GPIO14 niemals direkt als Stromversorgung für die Karte benutzen.

**Prüfpunkt:** Keine Kurzschlüsse, stabile Versorgung unter WLAN/BLE/SD-Last, Status „SD bereit“, neue Historieneinträge und erfolgreicher Wiederanlauf. Karte über die lokale Speicherbedienung geordnet auswerfen; Verdrahtung ausschließlich bei abgezogenem USB ändern.

## 3. Eigene Sensoren und Schaltausgänge planen

![Erweiterungsübersicht: Bluetooth sofort konfigurierbar, verdrahtete Eingänge und Relais mit zusätzlicher Hard- und Software](images/breadboard-03-erweiterungen.svg)

| Erweiterung | Aufbau und aktueller Softwarestand |
| --- | --- |
| Temperatur / Luftfeuchtigkeit / Kontakt über Bluetooth | Unterstützte Gerätevorlage, MAC-Adresse und gegebenenfalls Schlüssel einrichten. Kein Draht an die Zentrale nötig; nicht jedes beliebige BLE-Gerät wird automatisch unterstützt. |
| Victron-Energiemonitoring | Unterstützte Gerätetypen und Datensätze verwenden. Verfügbarkeit von Batterie-, Lade- und Solarwerten am jeweiligen Gerät prüfen. Kein direkter Batterieanschluss am Breadboard. |
| Tracking mit Teltonika | Separater Tracker mit geeigneter eigener Versorgung und konfiguriertem Telematik-/Serverzugang. Die Zentrale allein erhält durch den Breadboardaufbau keinen GNSS-Empfänger oder Mobilfunkanschluss. |
| Verdrahteter Kontakt, etwa Türschalter | Beispielsweise GPIO1 für einen eigenen Eingang vorsehen. Nur potentialfreien Kontakt mit geeigneter 3,3-V-Beschaltung und definiertem Pegel verwenden; Treiber, Entprellung und Messwertzuordnung müssen ergänzt werden. Die Standardfirmware liest diesen GPIO nicht automatisch als Kontaktsensor. |
| Füllstandsgeber | Gebertyp zuerst festlegen: Widerstand, 0–10 V, 4–20 mA oder digital benötigen unterschiedliche Eingangsschaltungen und Auswertung. Keine universelle Direktverdrahtung zum GPIO; eigene Anpassung und Kalibrierung erforderlich. |
| Relais / Schalter, etwa Licht | Beispielsweise GPIO2 als Logikausgang für ein geeignetes, 3,3-V-kompatibles Treiberinterface planen. Relaisversorgung, Freilauf-/Überspannungsschutz und abgesicherter Lastkreis gehören in eine dafür geeignete Schaltung außerhalb des Steckbretts. Eigene Firmwaretreiber, sicherer AUS-Zustand beim Start und Portal-/UI-Bedienung fehlen für eine allgemeine Relaissteuerung noch. |
| OLED / RTC über I²C | System-I²C/RTC liegt bei C8 auf GPIO8/SDA und GPIO9/SCL; OLED hat GPIO17/SDA, GPIO18/SCL und GPIO15/OLED_EN. Geräte nur mit passenden Logikpegeln und Pull-ups planen. Die Standardvariante initialisiert diese Erweiterungen derzeit nicht wie das abweichende Mini-Profil; eigene Treiberintegration ist nötig. |

Das Mini-Ziel hat eine andere Belegung und erwartet weitere B5-Hardware. Es ist kein Ersatzimage für diesen Standardaufbau. GPIO35–37 sind beim hier vorgesehenen OPI-Speicherprofil für Flash/PSRAM reserviert und bleiben unbenutzt. USB-, Boot- und sonstige intern verwendete Pins ebenfalls nicht ungeprüft umwidmen.

## Vom Tischaufbau zum Fahrzeug

Das Breadboard dient der Entwicklung am Tisch. Lose Jumper und Steckkontakte sind kein dauerhaft vibrationsfester Fahrzeugeinbau. Für den Einsatz im Wohnmobil oder Wohnwagen eine gelötete oder gefertigte Platine, befestigte Steckverbinder, Zugentlastung und ein geeignetes Gehäuse vorsehen. Fahrzeug- und Aufbaubatterie, Solarleitungen, Relais-Laststrom sowie Akku-Ladeschaltungen gehören nicht auf die Steckbrett-Stromschienen. Eine spätere Bordnetzversorgung benötigt eine abgesicherte, für die tatsächlichen Bordnetzbedingungen ausgelegte Versorgung und separate Erprobung. Das C8-Ladekonzept wird durch den USB-Breadboardaufbau nicht nachgebildet.

## Quellen und Bilddateien

- [Espressif: ESP32-S3-DevKitC-1 v1.1, Speicherprofile, Stiftleisten und Versorgung](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html). Maßgeblich für die Variante N16R8 und die benannten Anschlüsse; bei Clones deren eigene Unterlagen zusätzlich prüfen.
- [Eigene Standard-SD-Anbindung](../firmware/central/SDHardware.cpp), [Speicherverhalten](firmware-flash-fallback-050.md), [Mini-Pins zum Vergleich](../firmware/mini/MiniPins.h).
- Die drei SVG-Illustrationen liegen unter `docs/images/breadboard-*.svg`. Sie lassen sich im Browser öffnen und drucken. Der Generator `tools/draw_breadboard.py` erhält die Bilder als bearbeitbare Projektquellen.
- Es wurde kein physischer Aufbau durchgeführt. Alle offenen Hardwareprüfungen bleiben Bestandteil der eigenen Inbetriebnahme. Für Texte und eigene Bilder gelten [Copyright und Nutzungsbedingungen](../LICENSE).

## PDF zur Erstinbetriebnahme

Die vorhandene [Anleitung zu Flashen und Erstinbetriebnahme](inbetriebnahme/goldi_flashen_erstinbetriebnahme_060.pdf) ist unverändert übernommen (14 Seiten, Standard 0.6.0 / Mini 0.6.0-mini.1). Sie behandelt Varianten, Flashen, Einrichtungsassistent und Funktionstest. Beschriebene Hilfsskripte und Binärdateien gehören zum ursprünglichen USB-Flashpaket; die PDF allein ist kein vollständiges Flashpaket. Dateizuordnung und Prüfsummen mit dem tatsächlich verwendeten Build abgleichen.
