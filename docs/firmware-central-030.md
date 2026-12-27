# goldi-Zentrale: Firmware 0.3.0 als Entwicklungsstand

Die Pilot-Firmware für ESP32-S3 mit 16 MiB Flash und 8 MiB OPI-PSRAM ist um Offlinezugang, lokale Einrichtung, Ringhistorie und Konfigurationsabgleich erweitert. Sie wurde lokal entwickelt; eine Installation auf Geräten oder ein produktives Deployment gehört nicht zu diesem Prüfstand.

## Verhalten

- Nach 15 Sekunden ohne Fahrzeug-WLAN steht ein geschützter eigener WLAN-AP bereit. Ein aktivierter AP bleibt bis zum Neustart eingeschaltet, damit eine wiederkehrende Routerverbindung die lokale Einrichtung nicht abbricht. Es gibt keine automatische Portfreigabe und keinen zusätzlichen externen Zugang.
- Die lokale HTTPS-Oberfläche startet ohne NTP. Nach fehlgeschlagenem Dienststart wird alle zehn Sekunden erneut versucht.
- Die Anmeldung verlangt weiterhin Passwort und TOTP. Solange keine NTP-Zeit vorliegt, wird die Browserzeit nur für die konkrete Anmeldung geprüft und erst nach vollständiger erfolgreicher Anmeldung übernommen. Der letzte verwendete TOTP-Schritt wird dauerhaft gespeichert. Sitzungen laufen über monotone Laufzeit ab.
- NTP hat bei verfügbarer Verbindung Vorrang. Status und Messpakete nennen die Zeitquelle. Bereits gespeicherte Messpakete werden bei Zeitkorrekturen nicht umgeschrieben; unbekannte Zeiten bleiben unbekannt.
- Livewerte, lokale Historie, WLAN, Bluetooth-Geräte und Aufzeichnungsintervall sind über die lokale Oberfläche verfügbar. Überalterte Livewerte werden gekennzeichnet. Die Anzeige hängt nicht am Speicherintervall.
- Das Intervall startet mit 60 Sekunden und ist von 10 bis 3.600 Sekunden einstellbar. Kontakt-, Bewegungs-, Batterie- und unterstützte Betriebszustandswechsel werden zusätzlich gespeichert.
- Cloudübertragung läuft in einer eigenen Aufgabe. BLE-Warteschlangenverluste werden gezählt. Wartungsoperationen und echte Funkkoexistenz müssen trotzdem am Gerät unter Last gemessen werden.

## Ringpuffer

`SegmentJournal.h` enthält den vom Speichermedium getrennten Journal-Kern. Die ESP32-Anbindung verwendet LittleFS mit bis zu 192 Segmenten zu jeweils 32 KiB, also rund 6 MiB nominellem Datenbereich innerhalb der 7,75-MiB-Partition.

Jeder Datensatz hat eine laufende Reihenfolge, eine Ereignis-ID und eine Prüfsumme über Kopf und Inhalt. Serverbestätigungen stehen in einer getrennten, ebenfalls geprüften Folge. Nach Bestätigung bleibt der Datensatz für die lokale Historie vorhanden. Er wird nicht erneut übertragen, solange seine Bestätigung dauerhaft vorliegt.

Bei Platzmangel wird das älteste Segment verdrängt. Noch unbestätigte Datensätze darin erhöhen den dauerhaften Verlustzähler. Die Verdrängungsabsicht und der Verluststand werden vor dem Löschen gespeichert, sodass ein Neustart den Verlust weder doppelt zählt noch bereits verdrängte Daten wieder aktiviert. Segmentweises Verdrängen gibt den ältesten Bereich frei; der aktive Schreibbereich bleibt erhalten.

Unvollständige Schreibenden werden erkannt. Ein beschädigter Datenteil wird nicht automatisch formatiert; gesunde spätere Segmente bleiben nutzbar. Fehlende beziehungsweise unvollständige Bestätigungen führen höchstens zur erneuten Übertragung derselben unveränderten Ereignis-ID. Die bestehende Backend-Deduplizierung übernimmt diesen Fall.

Das ältere `/outbox`-Journal wird beim Start unter Erhalt der IDs und Inhalte kopiert. Die alten Dateien bleiben während der OTA-Startprüfung erhalten, sodass ein frühes Rollback auf 0.2.0 dessen bisherigen Puffer noch vorfindet. Erst nach erfolgreicher Startbestätigung werden bereits übernommene alte Dateien entfernt. Der Übernahmepfad prüft vorhandene Inhalte, damit ein Neustart zwischen Schreiben und Entfernen keine zweite Historienkopie erzeugt.

Die Historie wird in Seiten zu fünf Datensätzen geladen. Verwaltungsdaten, Bestätigungen, ungenutzte Segmentenden und zusätzliche Zustandsereignisse reduzieren die effektive Nutzkapazität. Die tatsächliche Reichweite wird am Pilotaufbau gemessen; eine pauschale Mehrtageszusage wird nicht abgeleitet.

## Lokale Einrichtung und Portal

Die aktive Sensorkonfiguration einschließlich Intervall, Portal-Ausgangsrevision und lokaler Änderungskennung wird als ein zusammengehöriger NVS-Wert gespeichert. Lokale Einstellungen bleiben dadurch nach Neustart erkennbar ausstehend und werden nicht durch die nächste Portalabfrage überschrieben.

Der neue Geräteendpunkt `/api/device/config-sync` nimmt lokale Änderungen mit Ausgangsrevision und Änderungs-ID entgegen. Wiederholungen derselben Änderung sind idempotent. Veränderte Inhalte unter derselben ID werden abgewiesen. Das bestehende Portal verwendet für neue Formulare eine erwartete Revision, damit veraltete Bearbeitungsstände erkannt werden.

Wurde seit der Ausgangsrevision auch im Portal geändert, bleibt der lokale angewendete Stand aktiv. Die Verwaltung zeigt beide Intervalle und Gerätebestände sowie betroffene Felder. Änderungen an Schlüsseln werden als solche benannt, ohne die Schlüsselwerte offenzulegen. Eine ausdrückliche Auswahl erzeugt einen neuen Portalstand; erst die nachfolgende Gerätebestätigung weist die tatsächliche Übernahme nach.

Die additive Tabelle `central_config_changes` hält verschlüsselte Vorschläge und Ergebnisse. Noch offene Konflikte bleiben erhalten. Abgeschlossene und abgelöste Änderungsbelege werden nach 365 Tagen bereinigt. Bestehende Geräte und ältere Konfigurationseingänge bleiben lesbar.

Bei einer späteren Auslieferung zuerst den zusammengehörigen Backend-/Portalstand bereitstellen und danach die Geräte aktualisieren: ältere Backends kennen den neuen Rückkanal und die zusätzlichen Statusfelder noch nicht. Nach bereits bestätigter Nutzung des Ringformats kann eine unveränderte Firmware 0.2.0 diese neue Historie nicht nachliefern. Dafür ist ein kompatibler korrigierter Firmwarestand oder eine gesondert geprüfte Rückmigration erforderlich; die neue Historie darf nicht durch Formatieren beseitigt werden.

Ein lokaler WLAN-Wechsel wird zunächst getrennt geprüft. Verbindung zum neuen WLAN genügt; Internet wird dafür nicht verlangt. Nach erfolglosem Versuch wird nach 60 Sekunden zum bisherigen Stand zurückgekehrt. Bei Neustart während des Versuchs werden die bisherigen dauerhaft gespeicherten WLAN-Einstellungen verwendet. Die bestehende serverbestätigte Sicherungswiederherstellung bleibt ein gesonderter Ablauf und wurde an den neuen aktiven Konfigurationsspeicher angebunden.

Trifft ein Restore-Auftrag ein, während eine lokale Konfigurationsänderung aussteht, wird die Wiederherstellung ausdrücklich abgewiesen. Die lokale Änderung bleibt erhalten und der Auftrag kann nach deren Klärung neu erteilt werden. Die Rückkehr zu vorherigen Einstellungen verwendet die Revision aus dem gemeinsam gespeicherten aktiven Konfigurationsstand.

## Inbetriebnahme und Build

`tools/prepare_device.py` erzeugt für neue Provisionierungen einen individuellen AP-Namen und ein zufälliges AP-Passwort. Die private Zugangsdatei enthält auch `https://192.168.4.1`; das neu erzeugte lokale Zertifikat schließt diese IP als Subject Alternative Name ein. Bestehende Zertifikate ohne IP-Eintrag müssen weiterhin über den passenden Hostnamen genutzt oder bei der autorisierten Inbetriebnahme erneuert werden.

Bei älteren Provisionierungen ohne AP-Zugang wird ein individueller Zugang auf dem Gerät angelegt. Über die physische USB-Verbindung kann er mit einer ausdrücklichen JSON-Anfrage `{"op":"ap_access"}` abgerufen werden. Der normale Bootlog gibt das Passwort nicht aus. Diese Ausgabe ist wie die private Zugangsdatei vertraulich zu behandeln.

Build aus dem Projektordner:

```powershell
.\tools\build_firmware.ps1 -Target central
```

Das Skript baut die Geräte-Weboberfläche neu, bettet sie ein und kompiliert lokal außerhalb des Netzlaufwerks mit höchstens vier Compilerprozessen. Die zwei 4-MiB-OTA-Slots und die bisherige 16-MiB-Partitionierung bleiben bestehen. Die Firmwareversion der Zentrale ist 0.3.0; Modulfirmware und ein alternatives Mini-Ziel wurden nicht entwickelt.

Die genaue Imagegröße und die Hashwerte des abschließend gebauten Stands werden separat in `firmware-central-030-build.json` festgehalten. Ein freigegebenes signiertes Release oder ein OTA-Auftrag wird durch einen lokalen Build nicht erzeugt.

Der abschließende Build erzeugt ein Binärimage mit **1.569.008 Byte**. Der Compiler meldet 1.568.867 Byte Anwendung und 56.984 Byte statische globale Variablen. Die erzeugte binäre Partitionstabelle wurde zurückgelesen: zwei 4-MiB-Anwendungen, 128 KiB NVS, 7,75 MiB LittleFS und 64 KiB Coredump entsprechen dem vorgesehenen 16-MiB-Ziel. Alle 17 relevanten Firmware-Quelldateien und eingebetteten Assets stimmen per Hash mit der zum Build kopierten Quelle überein.

## Lokale Prüfung

- Vor Änderung: 89 Backendtests und ein Firmwarebuild 0.2.0 mit 1.510.455 Byte Anwendung und 56.680 Byte statischen globalen Variablen bestanden.
- Neuer Backendstand: vollständiger Lauf mit 94 bestandenen Tests. Ergänzende Prüfungen decken lokale Änderungswiederholung, Konflikte, explizite Auswahl, Revisionen, Mandantentrennung, verdeckte Schlüssel, deaktivierte Geräte, Intervallgrenzen und Erkennung tatsächlich verwendeter Geräte ab.
- Nativer Journal-Kern mit AddressSanitizer und UndefinedBehaviorSanitizer: wiederholter Umlauf, dauerhafte Bestätigung, sämtliche Schreibabbruchpositionen eines Datensatzes, abgebrochene Bestätigungen, beschädigte Köpfe/Inhalte, Fehler beim Verdrängungsbeleg sowie zufällige Neustartfolgen bestanden. Ausführbar mit `tools/test_firmware_journal.ps1`; das Skript verwendet das lokal vorhandene Testcontainerimage und keinen Netzwerkzugriff.
- TypeScript-Prüfung sowie Portal- und Geräte-Webbuild bestanden. Der Portalbuild meldet weiterhin den vorhandenen Hinweis auf ein großes JavaScript-Bündel.
- `tools/check_device_ui.cjs`: Geräteoberfläche gegen einen synthetischen Transport geprüft, einschließlich Browserzeitübergabe, Nullwert, Historienseiten, verdeckten Schlüsseln, WLAN-Eingabe, Logout und 390-Pixel-Ansicht.
- `tools/check_pilot_portal.py`: tatsächliche lokale Backend-API mit kurzlebiger SQLite-Datenbank und synthetischen Konten geprüft. Offlinekonflikt, Anzeige der betroffenen Felder, ausdrückliche Auswahl und Intervallübernahme sowie 390-Pixel-Ansicht bestanden. Die Testdatenbank wird danach entfernt.
- `tools/check_config_sync_postgres.py`: gleichzeitige Portaländerungen mit derselben Ausgangsrevision, doppelte lokale Änderungsanfragen und konkurrierende Portal-/Geräteänderungen in einem eigenen kurzlebigen PostgreSQL-Container geprüft. Genau ein Portalstand gewinnt; doppelte lokale Anfragen erhöhen die Revision nur einmal. Der Container wird danach entfernt.

Oberflächenbilder in `docs/screenshots/device-pilot-*.png` und `pilot-config-conflict*.png` enthalten ausschließlich Testwerte. Die Browserprüfungen sind kein Nachweis des Funkempfangs oder des ESP32-HTTPS-Betriebs.

## Vor der Feldfreigabe offen

Die Softwareprüfungen ersetzen nicht die sechs Abnahmeetappen des freigegebenen Plans. Die genaue ESP32-S3-Boardvariante, USB-Zuordnung und Stromversorgung müssen bestätigt werden. Danach bleiben echte SmartShunt-/SmartSolar-/Shelly-/EYE-Vergleiche, Lastmessung bei gleichzeitigem WLAN/BLE/HTTPS, tatsächliche Stromunterbrechungen, OTA-/Restore-Abbruch und Rollback sowie der vorgeschlagene 24-Stunden-Dauerlauf am Fahrzeug durchzuführen.

Insbesondere Peak-Heap, längste Bearbeitungspause, Warteschlangenverluste, Schreibdauer und tatsächlich nutzbare Historienlänge sind bisher nicht am Gerät gemessen. Der lokale Stand ist ein Entwicklungsartefakt und noch keine Hardware- oder Feldfreigabe.

Die separate [Mini-Machbarkeitsbewertung](esp32-s3-mini-feasibility.md) untersucht ausschließlich den angefragten B5-Träger. Sie beinhaltet keine alternative Firmwareversion.


## Ergänzung: gemeinsamer Code mit Mini-Profil

Nach Einführung des getrennten Mini-Hardwareprofils wurde die 16-MiB-Zentrale erneut erfolgreich gebaut: 1.569.328 Byte Binärgröße, 56.992 Byte statische globale Daten. Quellen, Prüfsummen und eigener Artefaktpfad: [Regressionsmanifest](firmware-central-mini-regression-build.json). Das ursprüngliche Buildmanifest bleibt als eingefrorene Basis der [SD-/RTC-/OLED-Vergleichsmessung](firmware-mini-030.md) erhalten. Kein Gerät wurde programmiert.
