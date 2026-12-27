# goldi Mini 0.3.0-mini.1

**Historischer Entwicklungsstand.** Die Nachfolgeversion [0.4.0 mit SD-basiertem Index](firmware-sd-journal-040.md) ersetzt die hier beschriebenen 2-MiB-/4.096-Grenzen und verwendet auch beim Standardimage SD.

Eigene Firmwarevariante als Hardwareprofil `esp32s3-mini`, mit gemeinsamem Zentralen-Code und eigenen Dateien unter `firmware/mini`. Ziel: 4 MiB Flash, 2 MiB Quad-SPI-PSRAM, B5-Träger. Kein Gerät wurde programmiert; keine Hardwarefreigabe.

## Build und konkrete Bibliotheken

`tools/build_mini_firmware.py` baut die eigene Mini-Anwendung mit Arduino-ESP32 3.3.0, `PSRAM=enabled` (QSPI) und der Mini-Partitionstabelle. Es lädt zwei nach SHA-256 geprüfte Bibliotheksarchive in einen isolierten lokalen Bibliotheksordner. Die eingebettete Browseroberfläche stammt aus `firmware/central/web_assets.h`; bei UI-Änderungen zuvor `npm run build:device` in `frontend` und `tools/build_assets.py` ausführen.

| Funktion | Bibliothek | Verwendeter Umfang |
| --- | --- | --- |
| SD | Arduino-ESP32 SD 3.3.0 | SPI, FS, FatFS, keine SDMMC-Vierbitanbindung; kein automatisches Formatieren |
| RTC | Rtc by Makuna 2.5.0 | Nur `RtcPCF8563<TwoWire>`, Gültigkeit/Laufzustand, UTC lesen und schreiben |
| OLED | SSD1306Ascii 1.3.5 | Textausgabe, Schrift System5x7, SSD1306 oder SH1106 128×64; kein Vollbildpuffer |
| Expander | Wire aus Arduino-ESP32 3.3.0 | Wenige direkte TCA9535-Registerzugriffe, keine weitere Bibliothek |

Die getrennte Vergleichsmessung `tools/measure_hardware_libraries.py` verwendet die eingefrorene 0.3.0-Zentrale zweimal: mit identischen Messhaken ohne Hardwaretreiber sowie mit tatsächlich aufgerufenen SD-/RTC-/OLED-Funktionen. Sie ist kein Mini-Release und darf nicht geflasht werden. Ihr Mehrbedarf enthält auch Wire, SPI, FatFS, Schrift und die kleinen Aufruf-/Expanderfunktionen. Der abgeschlossene Messbericht liegt in [hardware-library-footprint.json](hardware-library-footprint.json); der tatsächliche Mini-Build wird getrennt in `firmware-mini-030-build.json` protokolliert.

## Gemessener gemeinsamer Mehrbedarf

| Vergleichsimage | Binärgröße |
| --- | ---: |
| Eingefrorene Zentrale mit identischen Messhaken, ohne Hardwaretreiber | 1.569.152 Byte |
| Dasselbe Image mit SD, RTC und OLED samt Aufrufen | 1.632.112 Byte |
| **Mehrbedarf zusammen** | **62.960 Byte = 61,48 KiB** |
| Vorgesehenes Treiberbudget | 163.840 Byte = 160 KiB |
| **Rest innerhalb dieses Budgets** | **100.880 Byte = 98,52 KiB** |

Damit passen die ausgewählten Treiber zusammen in die 160 KiB. Dies ist ein reproduzierbarer Compile-/Link-Vergleich, keine Addition von Archiv- oder Headergrößen. Statische globale Daten steigen von 56.984 auf 58.544 Byte, also um 1.560 Byte; dynamische Heapspitzen sind darin nicht enthalten. Die Messhaken selbst verursachen im Basisimage 144 Byte gegenüber dem ursprünglichen 0.3.0-Binärimage. Die endgültige OTA-Reserve ergibt sich aus dem gesonderten Mini-Image, nicht aus diesem 16-MiB-Vergleichsimage.

## Erfolgreicher vollständiger Mini-Build

Die eigene Version **0.3.0-mini.1** wurde mit 4 MiB Flash und 2 MiB QSPI-PSRAM erfolgreich gebaut:

| Größe | Ergebnis |
| --- | ---: |
| Vollständiges Anwendungsimage | **1.632.720 Byte** |
| Ein OTA-Slot | 1.835.008 Byte = 1,75 MiB |
| **Reserve je OTA-Slot** | **202.288 Byte = 197,55 KiB (11,02 %)** |
| Compiler: Anwendungsbelegung | 1.632.567 Byte |
| Compiler: statische globale Daten | 58.184 Byte |

Die verbleibende OTA-Reserve berücksichtigt das gesamte Mini-Image einschließlich SD-Historie, RTC, OLED und Browseroberfläche. Sie ist von den 98,52 KiB Rest innerhalb des gesonderten 160-KiB-Treiberbudgets zu unterscheiden. Die Binärdatei wurde nicht auf Hardware getestet.

[Mini-Buildmanifest mit Quellenprüfsummen und Artefaktpfad](firmware-mini-030-build.json). Die Quellen im Workspace stimmen mit dem dokumentierten Build überein. Das separate 16-MiB-Ziel wurde anschließend ebenfalls erfolgreich geprüft: 1.569.328 Byte Binärgröße, dokumentiert im [Regressionsmanifest](firmware-central-mini-regression-build.json). Das ursprüngliche 0.3.0-Manifest bleibt als eingefrorene Vergleichsbasis erhalten.

## Implementierter Umfang

- A/B-OTA im internen Flash mit je 1.835.008 Byte Slotgröße; eigenes signiertes Ziel `esp32s3-mini`. Backend prüft das Ziel bei Auftragserstellung, Zustellung und Download; die Portalansicht bietet passende Releases an.
- SD wird nach sicherer Initialisierung von TCA9535 P11 eingeschaltet. SPI zunächst 4 MHz. Es wird keine Karte formatiert.
- Eigenes SD-Verzeichnis `/goldi/ring`, Segmentjournal mit CRC und separaten Bestätigungen. Schreibvorgänge und ACK-Reparaturen nutzen `fsync`. Aufbewahrung bis zu 64 × 32 KiB Nutzsegmenten **oder** 4.096 Datensätzen, je nachdem, welche Grenze zuerst erreicht wird. ACK-Dateien und FAT-Verwaltung kommen hinzu. Begrenzung schützt den kleineren RAM; die gesamte SD-Kapazität wird nicht indiziert.
- Älteste Segmente werden einschließlich unübertragener Messungen überschrieben; Verluste werden im NVS gezählt. Bestätigte Daten bleiben bis zum Überschreiben erhalten. Kartenkennung verhindert, dass das Eviktionsprotokoll auf eine andere Karte angewendet wird.
- Fehlende/abweichende Karte oder Schreibfehler: dauerhafte Historie aus, Live-Betrieb und lokales HTTPS bleiben möglich. OTA-Gesundheitsprüfung verlangt internes Dateisystem und passende Flash-/PSRAM-Größe, keine SD-Karte. Karte wieder einsetzen und neu starten; automatischer Kartenwechsel im laufenden Betrieb ist noch nicht implementiert.
- PCF8563: gültige, laufende RTC liefert beim Start UTC vor WLAN und lokaler 2FA-Anmeldung. VL-Flag, I2C-Fehler und ungültiges Datum werden abgewiesen. NTP und authentifizierte Browserzeit aktualisieren die RTC im Hauptprogramm, spätestens bei der nächsten 60-Sekunden-Prüfung. Kein I2C im NTP-Callback.
- OLED zeigt WLAN/AP, SD-Zustand, Zeitquelle, Puffer und BLE-Bereitschaft. Provisionierung `mini_oled`: `ssd1306` (Standard), `sh1106` oder `off`. Adresse 0x3C/0x3D wird geprüft. Kein Passwort oder Zugangsschlüssel auf dem Display.
- Aktive LOW-LEDs werden mit einem gemeinsamen Registerabbild geschaltet; SD_EN bleibt erhalten und B2 bleibt Eingang. Smartcard-/RS232-Funktionen sind nicht Bestandteil dieser Firmware.

## Die beiden internen Speicherbereiche

**256 KiB LittleFS:** Kleine, stromausfallübergreifende Einstellungen-Transaktionen. Konkret `/settings-restore.json` mit vorheriger/gewünschter Konfiguration und Wiederanlaufphase sowie `/settings-backup.json` mit noch nicht bestätigter Sicherungsantwort. Dazu temporäre `.tmp`-Dateien für atomaren Austausch und Dateisystemreserve. WLAN, Geräteidentität und aktive Sensorkonfiguration liegen überwiegend im **separaten 128-KiB-NVS**. Historie liegt bei der Mini auf SD, die Browseroberfläche im Anwendungsimage. Die USB-Operation `format` formatiert ausschließlich ein nicht mountbares internes LittleFS, keine SD-Karte.

**64 KiB am Flash-Anfang:** Reservierung bis zur ersten Anwendung bei `0x10000`. Darin liegen der Flash-Bootloader bei `0x0000`, die Partitionstabelle bei `0x8000` und 8 KiB OTA-Auswahldaten bei `0xE000`; dazwischen liegen Freiräume/Ausrichtung. Nicht alle 64 KiB sind belegt. OTA-Auswahldaten speichern Slotwahl und Boot-/Rollback-Zustand, kein Firmwareimage. Die beiden Images liegen in den gesonderten A/B-Slots. Der erste Bootloader befindet sich im Chip-ROM.

## Noch ausstehende Hardwareprüfung

Die GPIO-Zuordnung in `MiniPins.h` setzt das S3-Zero/FH4R2-Steckbild voraus: SDA12, SCL11, SD-CS44, MISO7, SCK8, MOSI9. Die genaue Mini-Platine und der tatsächliche OLED-Controller sind noch zu bestätigen; der Stromlaufplan bestimmt sie nicht vollständig. J5-Versorgungspolarität/JP1 prüfen.

Vor Einsatz: Funk und internes Heapminimum bei gleichzeitigem BLE/HTTPS/SD messen; RTC-Neustart mit/ohne Batterie und Drift testen; echte OTA-Rollback-Tests auf beiden Slots; Kartenentnahme und Spannungsunterbrechungen mit der vorgesehenen SD prüfen. CRC, `fsync` und Wiederanlaufregeln garantieren allein noch kein verlustfreies FAT-Dateisystem bei abruptem Stromausfall. Eine beschädigte Kartenkennung oder bewusst andere Karte erfordert manuelle Wartung; kein stilles Zurücksetzen des Verlustzählers.


## Softwareprüfung

- Gesamte Backendtestsuite: 97 bestanden. Danach zusätzlich der vierte Zieltest für einen Versionswechsel geprüft; alle vier Mini-Zieltests bestanden (insgesamt 98 unterschiedliche Backendtests abgedeckt).
- Native Segmentjournaltests mit AddressSanitizer/UndefinedBehaviorSanitizer: bestanden, einschließlich früher Eviktion am RAM-Limit und Ablehnung einer zu großen Historie beim Start.
- TypeScript, Portal-Produktionsbuild und Geräteoberflächenbuild: bestanden. Bestehende Vite-Warnung zur Portal-Bündelgröße bleibt; dieses Portal-Bündel wird nicht in die Gerätefirmware eingebettet.
- Browserprüfung mit echter lokaler API und wegwerfbarer Datenbank: Konfliktauflösung, Intervall und mobiles Layout sowie passende Firmwareauswahl beim Wechsel zwischen Mini und Standardzentrale bestanden.
- Zugangsdatenprüfung: keine bekannten bereitgestellten Geheimnisse in den geprüften veröffentlichbaren Dateien.

Die Backend-/Portaländerungen wurden ausschließlich lokal geprüft und nicht produktiv bereitgestellt. Auch die Mini-Binärdatei wird nicht automatisch signiert, veröffentlicht oder auf ein Gerät übertragen.
