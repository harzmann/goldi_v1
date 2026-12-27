# Machbarkeit: goldi auf ESP32-S3 Mini mit 4 MiB Flash und 2 MiB PSRAM

**Ergebnis: technisch plausibel, aber mit anderer Speicheraufteilung und zusätzlicher Hardwareanbindung. Das vorhandene 16-MiB-Image ist dafür nicht geeignet.** Die SD-Karte müsste die Messhistorie übernehmen; RTC und OLED sind sinnvoll nutzbar. Diese Erstbewertung entstand vor dem späteren Auftrag zur eigenen Mini-Firmware. Der aktuelle Entwicklungsstand und die konkreten Messungen werden in [Mini-Firmware 0.3.0-mini.1](firmware-mini-030.md) dokumentiert.

**Aktuelle Weiterentwicklung:** [SD-Journal 0.4.0](firmware-sd-journal-040.md) für beide Hardwareprofile. Die nachfolgenden Budgetrechnungen sind die ursprüngliche Machbarkeitsbewertung.

## Grundlage und Grenzen

Untersucht wurden der vom Nutzer genannte [A3-Stromlaufplan B5](Z:/Entwicklung/dtco_download/dtco_download_pico/hardware/esp32_s3_tda8035_carrier_b5/release/stromlaufplan_A3.pdf), dessen gerenderte Gesamtansicht sowie die zugehörigen lokalen Dateien `release/design.json` und `release/README.md`. Das Blatt bezeichnet sich als Entwicklungsprototyp ohne physische Freigabe. Diese Bewertung ist keine elektrische oder mechanische Abnahme.

Die Kombination 4 MiB Flash / 2 MiB PSRAM passt unter anderem zum ESP32-S3FH4R2 beziehungsweise Waveshare ESP32-S3-Zero. Die Bezeichnung „Mini“ allein bestimmt das tatsächliche Modul und seine Pinbelegung nicht. Die mechanischen Steckpositionen des B5-Trägers müssen mit dem konkret vorhandenen Board abgeglichen werden. [Waveshare: ESP32-S3-Zero](https://docs.waveshare.com/ESP32-S3-Zero)

## Was aus goldi übertragbar wäre

| Funktion | Bewertung |
| --- | --- |
| BLE-Empfang für SmartShunt, SmartSolar, Shelly und EYE | Gleiche Prozessorfamilie; vorhandene Parser und Datenverträge sind grundsätzlich wiederverwendbar. Funk- und Lasttest bleibt erforderlich. |
| Portal, Geräteidentität und Konfigurationskonflikte | Prinzip und Backendvertrag können erhalten bleiben. |
| Lokales HTTPS und React-Oberfläche | Möglich erscheinend, aber TLS und BLE benötigen auch internen Heap. Spitzenverbrauch und Fragmentierung sind auf dem 2-MiB-Modell zu messen. |
| Zwei interne OTA-Slots mit Rollback | Bei ausreichend kleinem Image möglich; vorhandene 4-MiB-Slots passen nicht in 4 MiB Gesamtflash. |
| Ringpuffer und lokale Historie | Auf SD verlagern. Journalprinzip beibehalten, Dateisystem- und Ausfallbehandlung an SD anpassen. |
| Uhrzeit nach Stromverlust | PCF8563 mit Batterie nutzen; Browserzeit bleibt ein möglicher Serviceweg. |
| OLED, LEDs und Taster | Zusätzliche Treiber und kleine Statusansicht erforderlich. Kein Ersatz der Browseroberfläche nötig. |

Der bisherige Build aktiviert OPI-PSRAM und verlangt bei der Startprüfung mindestens 8 MiB PSRAM und 16 MiB Flash. Der FH4R2 besitzt dagegen 2 MiB **Quad-SPI-PSRAM**. Eine spätere Portierung müsste diese Zielparameter und die Gesundheitsprüfung passend definieren. Nur die Mindestgrößenprüfung zu entfernen reicht nicht. [Espressif: Flash und PSRAM](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html#flash-and-psram)

## Flash: ein rechnerisches Budget für 4 MiB

Diese zunächst rechnerische Aufteilung wird inzwischen auch in `firmware/mini/partitions.csv` verwendet:

| Bereich | Größe |
| --- | ---: |
| Anwendung A | 1,75 MiB |
| Anwendung B | 1,75 MiB |
| NVS / Einstellungen | 128 KiB |
| Internes Dateisystem für kleine Transaktionen | 256 KiB |
| Boot-/Partition-/OTA-Verwaltung am Anfang | 64 KiB |
| Coredump | 64 KiB |
| **Gesamt** | **4 MiB** |

Ein Slot wäre damit 1.835.008 Byte groß. Die ursprüngliche goldi-0.2.0-Anwendung wurde hier mit 1.510.455 Byte gebaut. Das abschließend gebaute Binärimage der neuen 16-MiB-Firmware 0.3.0 ist 1.569.008 Byte groß und hätte rechnerisch 266.000 Byte Abstand zu dieser Grenze. Maßgeblich für eine spätere Portierung wäre jedoch das dann vollständige Image einschließlich SD-, RTC- und Displayanbindung. Diese ursprüngliche Größenmessung am 16-MiB-Ziel ist kein Nachweis eines Mini-Builds. Der gesonderte Mini-Build und die Bibliotheksmessung sind im verlinkten Entwicklungsbericht aufgeführt.

Für reguläres OTA mit Rollback bleiben beide Anwendungen im **internen Flash**. Die SD-Karte vergrößert keinen direkt bootfähigen Anwendungsslot. Eine Updatekopie auf SD würde die Notwendigkeit der beiden internen Slots bei diesem Verfahren nicht beseitigen. Die neue Anwendung muss einschließlich Reserve in den kleineren Slot passen. [Espressif: OTA-Prozess](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/system/ota.html), [Partitionierung und Ausrichtung](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-guides/partition-tables.html)

Die eingebettete Weboberfläche sollte im Image bleiben: Dann kann die Zentrale auch bei fehlender oder fehlerhafter SD-Karte noch Diagnose und Einrichtung anbieten. Kleine Restore-/Konfigurationstransaktionen brauchen weiterhin ein reserviertes internes Budget. Der bisherige feste Ring mit rund 6 MiB passt nicht in den verbleibenden internen Bereich.

## Was der B5-Stromlaufplan tatsächlich bereitstellt

| Teil | Verbindung im Stromlaufplan | Konsequenz für eine spätere Portierung |
| --- | --- | --- |
| I2C | `I2C_SCL` an J2/J4 Pin 7, `I2C_SDA` an Pin 8; Pull-ups R1/R2 je 4,7 kΩ | Ein gemeinsam verwalteter Bus für Expander, RTC und OLED. Konkrete ESP-GPIOs erst am tatsächlichen Modul bestätigen. |
| Portexpander U1 | TCA9535, A0/A1/A2 an GND; `EXP_INT_N` an J2/J4 Pin 9 | Adresse 0x20. Gemeinsames Registerabbild und Buszugriff verhindern, dass LED-Schreiben andere Ausgänge verändert. |
| SD J7 | `SD_CS` J2/J4 Pin 2, MISO Pin 3, SCK Pin 4, MOSI Pin 5 | SPI-Betrieb; kein aus dem Blatt abgeleiteter SDMMC-Vierbitbetrieb. |
| SD-Versorgung U3 | TLV75533, Eingang VBUS; Enable `SD_EN` über TCA9535 **P11** (Port 1, Bit 1); R11 zieht Enable nach GND | SD ist beim Start zunächst ausgeschaltet. Expander sicher initialisieren, SD einschalten und erst danach mounten. |
| SD-Erkennung | J7 DETECT_A/DETECT_B sind NC | Kein verdrahteter Karten-Detect. Entnahme und Fehler über Speicherzugriffe beziehungsweise Prüfversuche erkennen. |
| RTC U5 | PCF8563T/5, 32,768-kHz-Quarz, CR1220 über BAV70; RTC-Interrupt an U1 P07 | RTC am I2C-Bus lesen; 7-Bit-Adresse 0x51. Uhrintegrität und Batterieausfall berücksichtigen. |
| OLED J5 | Pin 3 SCL, Pin 4 SDA; Pin 1/2 Versorgung über JP1 umschaltbar; Pin 5 NC | Tatsächlichen Controller, Auflösung und Adresse am Display prüfen. Das Blatt selbst nennt keinen SSD1306-/SH1106-Typ. |
| B1 / B2 | TCA9535 P06 und P10, aktiv LOW | Taster entprellen; für lokale Status-/Servicebedienung verwendbar. |
| Status-LEDs | P12–P17, aktiv LOW; WLAN P16, BT P17 | LED-Maske 0xFC im Port 1; SD_EN an Bit 1 und B2 an Bit 0 nicht überschreiben. |

Der TCA9535 startet mit Eingängen. Vor dem Umschalten auf Ausgänge müssen sichere Ausgangspegel vorbereitet werden. Für Interruptbehandlung müssen die betroffenen Eingangsregister gelesen werden; der RTC-Interrupt ist zusätzlich in der RTC zu quittieren. [TI: TCA9535](https://www.ti.com/product/TCA9535)

Die Karte darf erst nach abgeschlossenem Schreiben und Unmounten stromlos geschaltet werden. Bei abgeschalteter SD-Versorgung müssen auch die SPI-Pegel berücksichtigt werden, damit die Karte nicht über Signalleitungen teilversorgt wird. GPIO44 ist beim üblichen S3-Zero UART0-RX; bei passender Steckbelegung kann dieser Anschluss hier stattdessen SD-CS führen. USB-CDC und UART0 dürfen daher bei der Pinprüfung nicht gleichgesetzt werden.

Die Träger-README fordert für JP1 eine spannungsfreie Anpassung an die tatsächliche OLED-Pinfolge. Sie nennt J5 Pin 1–4 für das Display und Pin 5 als unbenutzt. Diese Details sind vor dem Aufstecken maßgeblich; die Versorgung wird dadurch nicht automatisch erkannt.

## RTC, SD und RAM im Betrieb

**RTC:** Beim Start Datum und Integritätsstatus prüfen. Ist die RTC gültig, kann sie die Systemzeit vor Netzverbindung und lokaler 2FA-Anmeldung liefern. NTP korrigiert später die Uhr und kann die RTC aktualisieren. Bei gesetztem VL-Flag ist die Uhrinformation nicht verlässlich; dann bleiben Zeitstatus und Messdaten ungeklärt, bis ein gültiger Abgleich erfolgt. Die CR1220 ist eine Primärzelle und wird laut Schaltplan nicht geladen. [NXP: PCF8563, VL_seconds und Zeitversorgung](https://www.nxp.com/docs/en/data-sheet/PCF8563.pdf)

Eine gepufferte Uhr garantiert noch keine ausreichende Genauigkeit über lange Offlinephasen. Die Drift des konkreten Quarzes und Aufbaus ist insbesondere für die lokale 2FA-Anmeldung über den vorgesehenen Temperatur- und Zeitbereich zu prüfen.

**SD:** Das Segmentjournal ist als Prinzip wiederverwendbar, aber LittleFS-Dauerhaftigkeit darf nicht auf FAT-Dateien übertragen werden. Benötigt würden vorallokierte oder klar begrenzte Segmente, ausdrückliche Synchronisation, bestätigte Wiederanlaufregeln und Tests mit der tatsächlichen Karte. Bei fehlender SD sollte die Zentrale als eingeschränkt nutzbar melden, dass keine dauerhafte Historie verfügbar ist; ein solcher Zustand darf nicht pauschal als fehlerhafte neue Firmware zum OTA-Rollback führen.

**2 MiB PSRAM:** Die geringere Größe ist kein grundsätzlicher Ausschluss. Eine große SD-Historie darf jedoch nicht vollständig in RAM indiziert werden. Sinnvoll wären begrenzte Segmentverzeichnisse und nachgeladene Indexseiten; TLS, BLE, Konfiguration und HTTP benötigen feste Obergrenzen. Maßgeblich sind minimaler freier interner Heap und größter zusammenhängender Block während gleichzeitiger Funk-, HTTPS-, SD- und Historiennutzung. Statische Compilerwerte allein weisen diese Reserve nicht nach.

**OLED:** Für ein tatsächliches monochromes 128×64-Display wären 1.024 Byte Vollbildspeicher nötig; eine seitenweise Ausgabe braucht noch weniger. Eine kleine Ansicht für WLAN/AP, BLE-Empfang, RTC-Status, SD-Status, Puffer und Übertragungsverluste ist plausibel. Das ist eine Funktionsidee, keine implementierte Anzeige.

## Weitere Grenzen des Trägers

Das Blatt ist ein Smartcard-Träger mit TDA8035 und MAX3232. Der TDA8035 ist kein PN7150 und stellt keinen NFC-/RFID-Leser bereit. Diese Hardware ersetzt deshalb nicht ohne Weiteres einen später vorgesehenen RFID-Baustein. Für die goldi-Bluetoothzentrale werden Smartcard- und RS232-Funktionen nicht vorausgesetzt; ihre unbenutzten Anschlüsse müssen in sicheren Startzuständen bleiben.

Der Träger führt VBUS und 3V3. Eine vollständige Versorgung und Schutzbeschaltung für unmittelbaren Anschluss an ein 12-/24-V-Fahrzeugnetz ist daraus nicht nachgewiesen. Vor einem Fahrzeugaufbau sind Versorgung, Einschaltspitzen, gemeinsame Masse und Antennenfreiraum am realen Aufbau zu prüfen.

## Entscheidung und noch nötige Nachweise

Die Kombination ist als spätere alternative Hardwarebasis geeignet erscheinend, **wenn** das vollständige Image unter das gewählte Slotbudget passt und die 2-MiB-RAM-Lastprüfung besteht. Die SD-Karte löst den Historienplatz, und die gepufferte RTC verbessert den Offline-Neustart. Die Portierung wäre mehr als eine Änderung der Buildoptionen.

Für die Hardwarefreigabe bleiben nötig: genaue Modulbezeichnung und Steckpinabgleich, Displaytyp, Messung des endgültigen Image- und Spitzen-RAM-Bedarfs, sichere Expanderinitialisierung, SD-Ausfall-/Stromunterbrechungstests, RTC-Test mit leerer beziehungsweise entnommener Batterie sowie OTA-Rollback auf den kleineren Slots. Diese Bewertung ändert die aktuelle Firmware für 16 MiB Flash und 8 MiB PSRAM nicht.
