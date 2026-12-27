# SD-Journal 0.4.0 für Standardzentrale und Mini

Historischer Entwicklungsstand. Ab 0.5.0 ergänzt ein dauerhafter [Flash-Rückfallpuffer](firmware-flash-fallback-050.md) die hier beschriebene RAM-Fehlerbehandlung.

Beide Varianten verwenden jetzt dieselbe SD-Journalverwaltung. Standard: C8 mit ESP32-S3 DevKitC-1, 16 MiB Flash / 8 MiB OPI-PSRAM. Mini: bisheriger B5-Träger mit S3-Zero/FH4R2-Steckbild, 4 MiB Flash / 2 MiB QSPI-PSRAM. Die Verwendung von C8 für das Standardimage wurde ausdrücklich bestätigt. Ein Flashen oder produktives Bereitstellen erfolgt nicht durch die Buildskripte.

## Speicherbudget und RAM

- Historienbudget ab Werk **1.024 MiB Datensegmente**, über die USB-Provisionierung `sd_history_mib` zwischen 16 und 8.192 MiB einstellbar. `tools/prepare_device.py --history-mib 1024` setzt den Wert. Budgetänderungen greifen nach Neustart; eine Verkleinerung wird vor dem nächsten Schreiben durch Eviktion umgesetzt.
- Je Datensegment maximal **1 MiB**, mit separatem Dateikopf und geprüften Datensätzen. Keine einzelne Datei muss größer als 1 MiB werden. Indexdateien sind auf je 256 Einträge à 32 Byte, also 8 KiB, aufgeteilt.
- Der Index liegt auf SD. Seine anfängliche Kapazität passt sich der Kartengröße an: mindestens 4.096, maximal **1.048.576 Datensätze**, berechnet aus dem verfügbaren Dateisystemumfang. Das ist eine begrenzte SD-Indexfläche von maximal 32 MiB, keine RAM-Liste. Bei sehr kleinen Karten kann daher weiterhin ein kleineres Datensatzlimit greifen. Die Indexkapazität einer bestehenden Historie bleibt beim Neustart unverändert.
- Es gilt die zuerst erreichte Grenze aus Datensegmentbudget, SD-Indexkapazität und physischem freien Platz. Der Index und die FAT-Verwaltung kommen zum Datensegmentbudget hinzu. Ein freier Sicherheitsbereich von **1 MiB** wird für laufende Dateisystemoperationen angestrebt. Das Budget reserviert nicht vorab die ganze SD.
- Konstant großer Journal-Kontrollzustand, ein **512-Byte-Indexcache** und ein **256-Byte-Prüfpuffer** für Wiederaufbau. Kein `vector` mit einem Eintrag für jede Messung. Payloads bleiben wie bisher auf 8.192 Byte begrenzt; API-Historienseiten enthalten maximal zehn Datensätze, aktuell fünf in der Oberfläche.
- Der getrennte RAM-Puffer enthält höchstens **acht Datensätze und zusammen 32 KiB Nutzdaten**. Verwaltungsdaten, String-Kapazitäten, temporäre Payload-/JSON-Puffer und SDK-Dateihandles kommen hinzu. Auch diese wachsen nicht mit der gespeicherten Historie. Tests am realen 2-MiB-PSRAM-Aufbau müssen den tatsächlichen Heap-Spitzenbedarf bestätigen.

## Dateiformat und Wiederanlauf

Unter `/goldi/journal-v2` liegen `segments`, `index` und zwei 128-Byte-Checkpoints. Die Sequenznummer adressiert direkt einen zyklischen Indexplatz auf SD. Ein Indexeintrag enthält Sequenz, Segment, Offset, Länge, ursprünglichen Bestätigungsstatus und CRC. Die Messdatei enthält ebenfalls Sequenz, Flags und eine CRC über Header und Payload.

Beim Schreiben werden zuerst Daten, dann Index, dann der nächste Checkpoint synchronisiert. Die wechselnden Checkpoints enthalten unter anderem Kopf-/Endsequenz, aktives Segment, bestätigten Uploadstand, Anzahl ausstehender Messungen, Verlustzähler und eine ausstehende Löschung. Ein durch Checkpoint noch nicht zugesagter Datentail wird beim Wiederanlauf verworfen. Rückwärtsbewegung eines Uploadstandes kann zu einer erneuten Übertragung führen; die bisherigen Ereignis-IDs und die Idempotenz des Backends bleiben erhalten.

Vor dem Löschen eines alten Segments wird die Eviktion einschließlich verlorener unbestätigter Datensätze im Checkpoint festgeschrieben. Eine separate Löschmarkierung erlaubt den Wiederanlauf nach einem Reset zwischen Checkpoint und Dateilöschung. Bestätigte Datensätze bleiben bis zur regulären Eviktion in der Historie. Im RAM bereits vom Portal bestätigte Daten werden nach Wiederkehr der SD mit ihrem Bestätigungsstatus übernommen.

Ein normaler Neustart liest die Checkpoints und den aktiven Tail, **nicht sämtliche Messdaten**. Fehlt ein Indexeintrag oder stimmt seine CRC nicht, wird das zugehörige Segment über seine Dateiköpfe gefunden und dessen Index aus den Daten neu erzeugt. Das benötigt maximal ein Segment als I/O-Arbeit, aber keinen entsprechend großen RAM-Puffer. Indexreparaturen synchronisieren seitenweise. Beschädigte Messdaten werden dabei nicht als gültig übernommen.

CRC und `fsync` sichern das Anwendungsprotokoll ab; sie garantieren allein keinen Schutz gegen sämtliche FAT-/Controllerfehler oder Stromausfälle auf einer realen Karte. Physische Kartenentnahme- und Spannungsunterbrechungstests bleiben erforderlich.

## Fehlermodell

| Zustand | Verhalten |
| --- | --- |
| `starting` | Initialisierung im Hintergrund; WLAN/AP, BLE und lokale Oberfläche können bereits starten. |
| `ready` | Schreiben, Übertragen und lokale Historie verfügbar. |
| `missing_or_unreadable` | Mounten fehlgeschlagen: Karte fehlt, ist nicht lesbar oder das Format wird nicht unterstützt. Kein automatisches Formatieren. Erneute Versuche mit wachsendem Abstand von 5 bis höchstens 60 Sekunden. |
| `io_error` | Dateihandles schließen, Karte aushängen und Wiederanlauf versuchen. Neueste Messungen bleiben begrenzt im RAM. |
| `full` | Alte **eigene** Datensegmente dürfen vorzeitig weichen; unbestätigte Verluste werden gezählt. Reicht das nicht aus oder lässt sich die Verwaltung nicht mehr schreiben, wird pausiert und später erneut geprüft. Fremde Dateien werden nicht entfernt. |
| `corrupt` | Beschädigte Daten oder unbrauchbare Verwaltungsdaten: Schreibstopp, keine automatische Neuinitialisierung. Explizit erneut prüfen, nach externer Reparatur wieder einsetzen oder leere Ersatzkarte verwenden. |
| `foreign_card` | Andere oder nicht zugeordnete Historie abweisen. Originalkarte wieder einsetzen oder leere Ersatzkarte ausdrücklich bestätigen. |
| `paused` | Über die Oberfläche angeforderter Stopp: Handles schließen, SD aushängen; keine automatischen Wiederanlaufversuche bis zur nächsten Benutzeraktion. |

Eine Rohsektorprobe prüft die Ansprechbarkeit und einen Fingerabdruck des Bootsektors; Karte und Journal werden zusätzlich über eine Kartenkennung mit NVS-Bindung zugeordnet. Beide Träger besitzen für diese Firmware keinen angeschlossenen Karten-Detect. Eine beliebige Kartenentnahme kann daher erst beim nächsten I/O beziehungsweise der periodischen Prüfung erkannt werden; austauschen soll man über **SD aushängen** und erst nach angezeigtem Zustand `SD ausgehängt`.

Bei nicht nutzbarer SD wird weiterhin im RAM aufgezeichnet. Bei Internet und gültiger Zeit kann der RAM-Puffer direkt zum Portal senden. Am Pufferlimit werden die ältesten nicht gerade übertragenen Einträge entfernt; neuere bleiben erhalten. Nicht bestätigte Übertragungsverluste und zusätzlich verworfene lokale Historie werden getrennt gezählt. **Der RAM-Puffer ist flüchtig**: Noch nicht auf SD geschriebene RAM-Daten können bei jedem Neustart/Stromverlust verloren gehen, auch während der kurzen Schreibwarteschlange bei sonst bereiter Karte. RAM-Verlustzähler und bekannte SD-Zähler werden in Abständen im NVS gespiegelt; die Abrechnung nach vollständigem Kartenausfall oder Ersatzkarte ist deshalb teilweise eine ausdrücklich ausgewiesene Schätzung.

Eine Ersatzkarte wird nur nach bestätigter Benutzeraktion und nur ohne bestehende goldi-Historie übernommen. Kartenbindung und übernommene Zähler werden gemeinsam in einem NVS-Wert gespeichert. Es wird keine Karte formatiert, keine fremde Historie importiert und keine alte Karte gelöscht. Ein fehlerhaftes Bindungsobjekt wird ebenfalls nicht still zurückgesetzt.

## Lokale Bedienung und OTA

`GET /local/status` meldet SD-Zustand, freien Platz, Historienbudget, RAM-Puffer, Verluste und Migration. `POST /local/storage` unterstützt `retry`, `eject` und `replace`; Ersatz benötigt zusätzlich `confirm: true`. Die bestehenden lokale Anmeldung mit Passwort/TOTP und Bearer-Autorisierung gelten auch hier. Die Historien-API liefert bei nicht verfügbarer Karte oder besetzter Speicherverwaltung einen erklärten Fehler statt leerer, scheinbar vollständiger Historie.

Die lokale Oberfläche bietet SD-Prüfung, Aushängen und bestätigte Ersatzkartenübernahme an. Livewerte und Einrichtung hängen nicht vom Karten-Mount ab. Beide Varianten behandeln eine fehlende SD **nicht** als Grund für OTA-Rollback. Internes LittleFS bleibt für Backup-/Restore-Transaktionen erforderlich. Die bestehenden A/B-Partitionen und OTA-Zielnamen bleiben unverändert; Images müssen weiterhin vollständig in den internen Flash-Slot passen.

## Anbindung der Hardware

| Profil | CS | MOSI | SCK | MISO | Versorgung |
| --- | ---: | ---: | ---: | ---: | --- |
| Standard C8 / DevKitC-1 | GPIO10 | GPIO11 | GPIO12 | GPIO13 | GPIO14, TPS22919 ON, zunächst LOW und dann HIGH |
| Mini B5 / S3-Zero | GPIO44 | GPIO9 | GPIO8 | GPIO7 | TCA9535 P11; bestehende sichere LED-/B2-Behandlung bleibt |

SD wird mit SPI und zunächst 4 MHz betrieben. Bei `eject` wird die Karte ausgehängt; ihre Versorgung bleibt eingeschaltet. USB-Formatierung betrifft weiterhin ausschließlich ein nicht mountbares internes LittleFS. Mini-RTC/OLED bleiben erhalten. Zusätzliche C8-Funktionen wie dessen RTC-/Ladeelektronik wurden mit diesem SD-Auftrag nicht neu implementiert.

## Migration und Grenzen

Vorhandene V1-Segmente werden im Hintergrund datensatzweise übernommen: Standard aus LittleFS `/ring`, Mini aus SD `/goldi/ring`; zusätzlich vorhandene alte LittleFS-JSON-Outboxdateien. CRC, Eviktionsstand und ACK-Protokoll werden berücksichtigt, Ereignis-ID und ursprünglicher Inhalt bleiben erhalten. Der Cursor wird erst nach erfolgreichem neuen Checkpoint gespeichert. Nach einem Reset wird die letzte Übernahme auf Gleichheit geprüft. Es entsteht keine Liste aller Altdatensätze im RAM.

Das Backend verwendet bei SD-V2 die aktuelle Fähigkeitsmeldung als Firmware-Nachweis; unveränderte historische Pakete dürfen den Firmwarestand oder die gemeldeten Fähigkeiten nicht zurücksetzen. Die Idempotenz bleibt unverändert.

Originaldateien und alte Verlustzähler bleiben erhalten, damit ein Rollback die ursprüngliche Historie lesen kann. Alte Firmware kann das neue V2-Journal nicht lesen. Ein ungültiger Altdatensatz oder Migrationscursor stoppt die Migration sichtbar; neue Aufzeichnung und Übertragung laufen weiter. Eine solche Altlast muss gezielt geprüft werden und wird nicht automatisch gelöscht. Während der Migration entspricht die lokale Reihenfolge der Übernahmereihenfolge; die ursprünglichen Messzeiten bleiben erhalten.

## Prüfung

- Native Journaltests mit AddressSanitizer/UndefinedBehaviorSanitizer: mehr als 4.096 Datensätze, konstante Größe des Kontrollobjekts, kurzer Neustart ohne Datenscan, Indexreparatur, Bestätigungen, beide Ringgrenzen, Metadaten-/Index-/Daten-Schreibabbrüche, Resets bei Eviktion und RAM-Überlauf.
- Derselbe POSIX-Dateiadapter mit echten Dateien und neu erzeugtem Index geprüft. Zusätzlich wird ein begrenztes Testdateisystem bis zu echtem `ENOSPC` gefüllt; fremde Testdatei bleibt unverändert, nach Freigabe von Platz wird fortgesetzt.
- Bestehende V1-Journaltests und die bisherige Backendtestsuite bestanden; zusätzliche Tests prüfen mandantenbeschränkte SD-Diagnosen und historische Wiederübertragung nach einem Firmwarewechsel. TypeScript und Geräteoberfläche gebaut; Browserprüfung umfasst SD-Prüfung, Aushängen, Ersatzkarte, flüchtigen Puffer und mobile Ansicht.
- Firmware-Builds und Größen werden getrennt in den 0.4.0-Buildmanifesten dokumentiert. Keine Aussage über getestete Hardwarefunktionen: SD-Karten, Funklast, Heapminimum, physische Entnahme, Stromausfall und echtes A/B-OTA sind am Aufbau noch zu prüfen.

Die Backend-/Portaländerungen sind lokal umgesetzt und geprüft, nicht produktiv ausgerollt. Für einen Einsatz der neuen Firmware sind sie vorab bereitzustellen.


## Abgeschlossene Builds

| Ziel | Binärimage | OTA-Slot | Freie Reserve pro Slot |
| --- | ---: | ---: | ---: |
| Standard 0.4.0 / C8 | 1.621.824 Byte | 4.194.304 Byte | 2.572.480 Byte (2,45 MiB) |
| Mini 0.4.0-mini.1 / B5 | 1.650.960 Byte | 1.835.008 Byte | 184.048 Byte (179,73 KiB) |

Die Standardzentrale hat zusätzlich weiterhin die softwareseitige OTA-Obergrenze von 3 MiB. Beide Images liegen darunter beziehungsweise innerhalb ihres Mini-Slots. Statische globale Daten: Standard 58.184 Byte, Mini 59.248 Byte; das sind keine gemessenen dynamischen Heap-Spitzen.

Quellen, Hashes und lokale Artefaktpfade: [Standardmanifest](firmware-central-040-build.json) und [Mini-Manifest](firmware-mini-040-build.json). Beide finalen Quellstände wurden gegen die Buildverzeichnisse geprüft. Abschließende Backendprüfung: 99 Tests bestanden; zusätzliche Diagnoseprüfung nach der letzten Statusfeld-Ergänzung ebenfalls bestanden. Keine Hardware programmiert.
