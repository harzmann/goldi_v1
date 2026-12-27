# Flash-Rückfallpuffer · Firmware 0.5.0 / 0.5.0-mini.1

Entwicklungsstand vom 26.12.2026. Standard verwendet weiterhin C8, Mini weiterhin B5. SD bleibt der primäre Historien- und Übertragungsspeicher. Bei nicht verfügbarer SD werden Messdaten im internen LittleFS dauerhaft gepuffert. Keine neue Partition, kein veränderter OTA-Slot, kein Upload auf Hardware.

## Nutzdaten und tatsächlicher Platzbedarf

| Bereich | Standard | Mini |
| --- | ---: | ---: |
| LittleFS-Partition, unverändert | 7,75 MiB | 256 KiB |
| Flash-Messdaten, maximale reine JSON-Nutzdaten | 256 KiB | 32 KiB |
| Begrenzte Zahl der Datensätze | 3.072 | 384 |
| Zwei Journalbänke einschließlich Verwaltungsdaten, logisches Budget | 2 × 336 KiB | 2 × 48 KiB |
| Gemeinsames Budget Backup/Restore einschließlich temporärer Kopie | 112 KiB | 112 KiB |
| Mindestfreiraum bei Schreibfreigabe | 64 KiB | 32 KiB |

Die Nutzdatenkapazität ist kein einzelnes vorab reserviertes Binärfile. Die Journalbänke enthalten zusätzlich Datensatzrahmen, Prüfsummen, Commitmarkierungen und Zustandsänderungen. Beim Verdichten existieren die letzte gültige Bank und die neue Bank gleichzeitig. Die bisherige inaktive Bank wird dafür entfernt; die aktive Bank bleibt unangetastet. Die ausstehende neue Bank trägt zunächst den Namen `/fallback-pending.bin` und wird erst nach Synchronisierung veröffentlicht. Ein vollständiger neuer Snapshot enthält 96 Byte Header, 24 Byte pro Datensatz und 32 Byte Footer. Einzelne spätere Änderungen benötigen 24 Byte Rahmen plus 8 Byte Commitmarkierung zusätzlich zu ihren Nutzdaten.

Die Indexgröße im RAM wächst nicht mit Betriebsdauer oder SD-Kapazität: höchstens 384 beziehungsweise 3.072 Deskriptoren. Der Index wird beim Start dynamisch nach Aktivierung der PSRAM-Allokation angelegt; ein fehlgeschlagenes Anlegen wird als `memory_error` gemeldet. Die eigentliche dauerhafte Ablage liegt im Flash.

### Backup und Restore

Das interne Dateisystem speichert bereits die Wiederanlaufzustände der Einstellungsaufträge. Die eigentlichen aktiven Einstellungen und Identitäten verbleiben im bisherigen NVS. Für Restore enthält `/settings-restore.json` sowohl die vorgesehenen Einstellungen als auch den vorherigen Zustand für die Rücknahme. Bei Aktualisierung wird zuerst `.tmp` geschrieben, synchronisiert und atomar umbenannt. Daher müssen alte und neue Datei gleichzeitig Platz haben:

| Vorgang | Obergrenze pro Datei | Gleichzeitige Dateien, auf 4-KiB-Blöcke gerundet |
| --- | ---: | ---: |
| Restore | 50.000 Byte | 2 × 53.248 = 106.496 Byte = 104 KiB |
| Backup-Antwort bis zur Portalbestätigung | unter 40.000 Byte | 2 × 40.960 = 81.920 Byte = 80 KiB |

Die 112 KiB sind ein gemeinsames Budget, da neue Backup-/Restore-Aufträge bereits gegenseitig gesperrt sind. Sollten nach einer Unterbrechung beide veröffentlichten Dateien vorhanden sein, wird zuerst die Backup-Antwort bestätigt und freigegeben. Eine zusätzliche Restore-Kopie kann bis dahin wegen des Budgets abgewiesen werden; gültige Dateien werden dafür nicht gelöscht. Beim Start werden ausschließlich unveröffentlichte Backup-/Restore-`.tmp`-Dateien aufgeräumt.

Eine gemeinsame Dateisystemsperre serialisiert Journal und Transaktionen. Jede geschützte Schreibfreigabe berücksichtigt den tatsächlichen freien LittleFS-Platz, die blockweise gerundeten Dateigrößen, die noch nicht belegte Reservierung des jeweils anderen Bereichs und den Sicherheitsabstand. LittleFS benötigt darüber hinaus Metadaten und Copy-on-write-Blöcke: Die logischen Budgets allein sind deshalb kein Platznachweis.

Der Test mit der zum installierten SDK gehörenden LittleFS-Version auf einer **256-KiB-Partition** betreibt 900 Messdatenschreibvorgänge einschließlich wiederholter Verdichtung bei nahezu vollem 32-KiB-Puffer und gleichzeitig zwei Restore-Dateien zu je 50.000 Byte. Die höchste gemessene erreichbare Belegung beträgt **221.184 Byte = 216 KiB**, verbleibend **40 KiB**. Auch beide Backup-Kopien und die Budgetabweisung bei konkurrierenden veröffentlichten Transaktionen wurden geprüft. Dieser Nachweis gilt für die getestete Dateibelegung. Große alte `/ring`-Archive oder fremde Dateien können den Platz zusätzlich belegen; sie werden nicht automatisch gelöscht. In diesem Fall wird die Schreibfreigabe verweigert und der Zustand angezeigt.

Für das Standardlayout prüft derselbe LittleFS-Test die 7,75-MiB-Partition mit vollen 256 KiB Nutzdaten, wiederholter Verdichtung, zwei Restore-Dateien zu je 50.000 Byte und anschließendem Mount/Wiederanlauf mit identischem Inhalt.

## Ablauf bei SD-Ausfall und Rückkehr

* Ist die SD als nicht bereit bekannt, schreibt die Aufzeichnung unmittelbar in den Flash-Puffer. Auch ein drohender Überlauf der SD-RAM-Warteschlange nutzt den Flash. Bereits im RAM wartende Einträge werden bei erkanntem SD-Ausfall vom Speicherworker in den Flash übernommen.
* Bei vollem Flash-Nutzdatenpuffer weicht der älteste Datensatz zugunsten des neuesten. Noch unbestätigte Verluste werden dauerhaft gezählt. Bestätigte Messdaten bleiben bis zur Überschreibung oder erfolgreichen SD-Übernahme erhalten.
* Bei Internetzugang können unbestätigte Flash-Daten unmittelbar zum Portal gesendet werden. Die Portalbestätigung wird als synchronisierte Journaländerung gespeichert. Originaler JSON-Inhalt und `event_id` bleiben erhalten.
* Bei wieder verfügbarer SD schreibt der Worker zuerst den ältesten Flash-Datensatz in das SD-Journal. Derselbe SD-Commit enthält Flash-Epoche, Flash-Sequenz und SD-Zielsequenz. Erst danach wird der Flash-Datensatz dauerhaft ausgetragen.
* Bei Neustart nach dem SD-Commit, aber vor dem Flash-Austrag, beweist diese Kennung die bereits erfolgte Übernahme. Ein inzwischen auf SD überschriebenes Ziel gilt nicht mehr als Beweis und wird erneut übernommen. Normale SD-Schreibvorgänge erhalten die zuletzt gespeicherte Kennung. Portalbestätigungen werden bei der Übernahme mitgeführt.

Die neuen Transferfelder verwenden zuvor reservierte Bytes der vorhandenen SD-Verwaltungsdatei; bestehende 0.4.0-SD-Journale bleiben lesbar. Ein Fehler einer SD-Schreiboperation lässt den Flash-Datensatz unangetastet. Die native Handoff-Prüfung testet auch Unterbrechung, normale zwischenzeitliche SD-Schreibvorgänge und ein bereits überschriebenes SD-Ziel.

## Stromausfall und Grenzen

Flash-Datensätze erhalten CRC-Prüfungen und eine Commitmarkierung; Schreibvorgänge werden mit `fsync` abgeschlossen. RAM-Zustand und Verlustzählung werden erst nach erfolgreichem Commit geändert. Beim Wiederanlauf wird die neueste gültige Snapshotgeneration verwendet und der gültige Änderungsverlauf eingelesen. Ein nicht vollständig geschriebener Endabschnitt wird verworfen. Ein bereits vollständiger, aber noch nicht umbenannter neuer Snapshot kann wiederaufgenommen werden. Beschädigte veröffentlichte Journalbänke werden nicht automatisch neu initialisiert oder formatiert.

Die Simulation unterbricht Seitenprogrammierung und Blocklöschen jeweils nach der Hälfte sowie an Synchronisierungspunkten. Geprüft sind 82 Unterbrechungspositionen bei Bankverdichtung, 18 bei Delta-Schreiben/Portalbestätigung/Austrag und 119 beim Austausch der Restore-Datei. Nach Mount und Neustart entsprechen sämtliche geprüften Messdaten und Verwaltungszustände exakt dem alten oder neuen gültigen Zustand; Restore enthält vollständig die alte oder neue 50.000-Byte-Datei. Die nativen Tests laufen zusätzlich mit AddressSanitizer und UndefinedBehaviorSanitizer.

**Die Zusage beginnt beim erfolgreich abgeschlossenen dauerhaften Schreibvorgang.** Bei gesunder SD arbeitet weiterhin eine kurze RAM-Warteschlange. Noch nicht auf SD oder Flash geschriebene Messungen können bei sofortiger Spannungsunterbrechung verloren gehen. Gleiches gilt zwischen physischem SD-Ausfall und dessen Erkennung/Übernahme der RAM-Einträge. Es gibt keine energiereservierte Abschaltung. Ein unmountbares oder physisch defektes internes Flash kann durch Software nicht abgesichert werden. Sind beide dauerhaften Speicher nicht nutzbar, bleibt die begrenzte flüchtige RAM-Warteschlange und eine ausdrückliche Warnung.

Physische Spannungsunterbrechungen am tatsächlichen Aufbau, SD-Controllerverhalten, Boot unter Last, gleichzeitiges BLE/WLAN/Display und OTA-Rollback sind noch am Gerät zu prüfen. Die simulierten Tests ersetzen diese Abnahme nicht. Eine SD wird weiterhin niemals automatisch formatiert.

## Diagnose und Nachweis

Die lokale Oberfläche zeigt Flash-Verfügbarkeit, Datensatzanzahl, Nutzdatenbelegung und unbestätigte Überschreibungen. Bei SD-Ausfall unterscheidet sie dauerhaften Flash-Betrieb vom vollständigen Ausfall beider Speicher. `/local/status` und die freigegebenen Portaldiagnosen enthalten `flash_*` und `internal_*` sowie das Transaktionsbudget. Zustände: `ready`, `full_or_reserved`, `corrupt`, `memory_error`, `unavailable`. Die lokale Historienansicht bleibt die SD-Historie; der Flash ist über Status und Übertragung angebunden. Bereits vorhandene unveränderte Messpakete älterer Firmware ersetzen beim Nachsenden nicht die aktuellen Speicherdiagnosen.

Prüfungen:

```powershell
tools/test_flash_journal.ps1
tools/test_flash_littlefs.ps1
tools/test_sd_journal.ps1
node tools/check_device_ui.cjs
python -m pytest -q
```

`tools/prepare_littlefs_tests.py` lädt die per SHA-256 festgelegten Quelldateien des LittleFS-Commits [8e251dd](https://github.com/littlefs-project/littlefs/tree/8e251dd675da00342d45dac78b6f627f119aed03), des Submoduls von [esp_littlefs 1.20.1](https://github.com/joltwallet/esp_littlefs/tree/v1.20.1). Getestete SDK-Parameter: Block 4.096, Lesen/Programmieren 128, Cache 512, Lookahead 128, Blockzyklen 512. Es wird keine zusätzliche Laufzeitbibliothek in die Firmware aufgenommen.

Ergebnis des aktuellen Durchlaufs: **100 Backendtests bestanden**, native Flash-/SD-/LittleFS-Tests bestanden, TypeScript-Prüfung und Browserprüfung der lokalen Oberfläche bestanden. Die Backendprüfung umfasst die Freigabe der Flash-Diagnosen, Mandantentrennung und den Erhalt aktueller Speicherdiagnosen beim Nachsenden unveränderter 0.3.0-/0.4.0-Messpakete. Die Browserprüfung deckt beide Ausfallwarnungen, Speicheraktionen und die mobile Darstellung ab.

Die Buildnachweise stehen in [Standard](firmware-central-050-build.json) und [Mini](firmware-mini-050-build.json). Beide enthalten Quell- und Binärprüfsummen. Die Partitionsdateien stimmen mit den 0.4.0-Nachweisen überein: Standard weiterhin zwei 4-MiB-Slots, Mini weiterhin zwei 1,75-MiB-Slots. Das zusätzliche Journal und die Oberfläche müssen innerhalb dieser bisherigen Slots passen.

Beide Firmware-Builds sind erfolgreich, Quellstände und eingebettete Versionskennungen wurden geprüft. Auch die erzeugten Partitionsimages sind SHA-256-identisch zum jeweiligen 0.4.0-Build.

| Build | Image einschließlich Imageabschluss | Reserve im bisherigen Slot |
| --- | ---: | ---: |
| Standard 0.5.0 | 1.639.472 Byte | 2.554.832 Byte |
| Mini 0.5.0-mini.1 | 1.668.160 Byte | 166.848 Byte ≈ 162,9 KiB |

Der Standard hat zusätzlich zur physischen 4-MiB-Slotgrenze weiterhin die bestehende 3-MiB-Softwaregrenze im OTA-Weg; auch darunter bleiben 1.506.256 Byte frei. Die Images wurden ausschließlich lokal archiviert, nicht aufgespielt und nicht veröffentlicht.
