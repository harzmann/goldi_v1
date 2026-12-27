# goldi_v1

goldi richtet sich an **DIY-Anwender**, die die Überwachung ihres **Wohnmobils oder Wohnwagens** selbst aufbauen, anpassen und erweitern möchten. Eine ESP32-S3-Zentrale verbindet Sensoren und Fahrzeugtechnik mit einer lokalen Weboberfläche und einem Webportal. Der eigene Aufbau kann mit einem USB-versorgten [Breadboard-Prototyp](docs/breadboard.md) beginnen; C8-Trägerplatine und G9-Gehäuse bilden die weiter ausgearbeitete Hardwarevariante.

Im Mittelpunkt stehen Temperatur, Luftfeuchtigkeit, Füllstände und Kontaktschalter, beispielsweise für Innenraum, Staufächer, Wasserbehälter, Türen und Fenster. Das Energiemonitoring soll Fahrzeugversorgung, Aufbaubatterie und Solaranlage zusammenführen, etwa über passende Victron-Geräte. Telematik, beispielsweise mit Teltonika-Trackern, ergänzt Positionsanzeige und Tracking. Als Erweiterungsziel ist die Steuerung von Relais und Schaltern vorgesehen, etwa zum Schalten der Beleuchtung.

Der vorhandene Stand umfasst Bluetooth-Empfang für unterstützte Sensortypen und Victron-Datensätze, GPS-Server-/Teltonika-Anbindung, Messhistorie und Geräteverwaltung. Welche Werte tatsächlich verfügbar sind, hängt vom jeweiligen Gerät, Protokoll und der Konfiguration ab. Individuelle verdrahtete Füllstandsgeber, Kontaktschalter und Relaisausgänge benötigen passende elektrische Schnittstellen sowie eigene Firmwaretreiber und Bedienlogik; eine allgemeine Relaissteuerung ist noch nicht fertig implementiert. Die Beschreibung benennt damit auch die Ausbauziele des Projekts.

SD-/Flash-Zwischenspeicher hält Messungen für die bestätigte HTTPS-Übertragung vor. React/TypeScript und eine mandantengetrennte FastAPI-Anwendung verbinden Fahrzeugansicht, Tracking, Sensorhistorie und Geräteverwaltung.

## Einblicke ins Projekt

### Zentrale C8 / G9

CAD-Ansichten der Zentrale mit Gehäuse, Display und Anschlüssen sowie ihrer Baugruppen. Die Darstellungen zeigen den Konstruktionsstand; eine physische Erprobung steht noch aus. Bilder anklicken, um sie in voller Größe zu öffnen.

| Zusammengebautes Gehäuse | Explosionsansicht |
| --- | --- |
| [![Zentrale G9 mit Display, Tastern, Statusanzeigen und Anschlüssen](hardware/zentrale_gehaeuse_g9/release/Zentrale_G9_Zusammenbau.png)](hardware/zentrale_gehaeuse_g9/release/Zentrale_G9_Zusammenbau.png) | [![Explosionsansicht mit Deckel, Akku, Elektronik und Unterschale](hardware/zentrale_gehaeuse_g9/release/Zentrale_G9_Explosionsansicht.png)](hardware/zentrale_gehaeuse_g9/release/Zentrale_G9_Explosionsansicht.png) |

[Interaktive 3D-Ansicht](https://goldi.fleeton.info/project/GOLDI_Zentrale_G9_Interaktiv.html) · [Hardware- und Montageunterlagen](docs/zentrale.md)

### Vorschau des A3-Verdrahtungsplans

Die Vorschau zeigt den USB-/SD-Testaufbau am Schraubklemmenboard. Ein Klick öffnet den vollständigen **Verdrahtungsplan mit acht Seiten in A3 quer**, einschließlich der übrigen C8-Signalgruppen und des Stromlaufplans.

[![Vorschau des C8-Verdrahtungsplans: ESP32-S3, SD-Lastschalter, Widerstände und microSD-Anschlüsse](docs/verdrahtung/Verdrahtung_USB_SD.png)](docs/verdrahtung/Verdrahtungsplan_C8_Schraubklemmenboard.pdf)

[A3-Verdrahtungsplan als PDF](docs/verdrahtung/Verdrahtungsplan_C8_Schraubklemmenboard.pdf) · [Bebilderte Breadboardanleitung](docs/breadboard.md)

### Web-UI im Überblick

Vier Ansichten mit fiktiven, realitätsnahen Energiedaten und variierenden Messreihen. Portal und lokale Zentrale zeigen dasselbe Beispiel: **18,6 A Solarstrom**, **12,68 V Fahrzeugbatterie**, **13,42 V Aufbaubatterie**, **7,4 A berechneter Entnahmestrom** und **1,88 kWh geschätzte Restenergie**. Bilder anklicken, um sie in voller Größe zu öffnen.

| Übersicht: Fahrzeug, Solarstrom und Messwertverlauf | Tracking: fiktive Fahrt mit Positionsverlauf |
| --- | --- |
| [![Übersicht mit plausiblen Energiewerten und Solarstromverlauf aus 97 Messpunkten](docs/screenshots/readme-overview.png)](docs/screenshots/readme-overview.png) | [![Tracking mit fiktiver Fahrt zwischen Friedrichshafen und Meersburg](docs/screenshots/readme-tracking.png)](docs/screenshots/readme-tracking.png) |
| **Energie: Batterie- und Solardaten, Lade-/Entladeverlauf** | **Lokale Web-UI: äquivalente Werte direkt an der Zentrale** |
| [![Energieseite mit Solarstrom, Batteriespannungen, Verbrauch und variierendem Nettostrom](docs/screenshots/readme-energy.png)](docs/screenshots/readme-energy.png) | [![Lokale Zentrale mit BMV-712-, SmartSolar- und berechneten Energiewerten](docs/screenshots/readme-local.png)](docs/screenshots/readme-local.png) |

Die Berechnungen und die Abgrenzung zwischen BMV-712-Messwerten, Solarreglerdaten und eigener Energieabschätzung sind unter [Demodaten und Victron-Quellen](docs/screenshots/README.md) dokumentiert. Die Screenshots verwenden simulierte Antworten; sie sind kein Nachweis einer vollständigen Geräteanbindung für alle dargestellten Felder.

[Beschreibung der Web-UI](docs/web-ui.md) · [Installationsanleitung](docs/installation.md)

## Einstieg

- [Zentrale: Beschreibung, Layout, Stromlaufplan, Gehäuse und Firmware](docs/zentrale.md)
- [Bebilderter Breadboardaufbau für die eigene Zentrale](docs/breadboard.md)
- [PDF: Flashen und Erstinbetriebnahme, Standard/Mini 0.6.0](docs/inbetriebnahme/goldi_flashen_erstinbetriebnahme_060.pdf)
- [Vorhandener C8-Verdrahtungsplan: 8 Seiten A3 quer](docs/verdrahtung/Verdrahtungsplan_C8_Schraubklemmenboard.pdf)
- [Interaktive 3D-Ansicht mit Explosionsregler](hardware/zentrale_gehaeuse_g9/release/GOLDI_Zentrale_G9_Interaktiv.html) – herunterladen und im Browser öffnen; GitHub führt HTML nicht aus.
- [Explosionszeichnung A3](hardware/zentrale_gehaeuse_g9/release/G9_Explosionszeichnung_A3.pdf)
- [Web-UI und Quellen](docs/web-ui.md)
- [Installation und Docker](docs/installation.md)
- [Entwicklungsstand und Prüfgrenzen](docs/release-status.md)
- [Prüf- und Deploymentnachweise](docs/goldi-v1-verification.md)

## Projektstruktur

| Verzeichnis | Inhalt |
| --- | --- |
| `hardware/esp32_s3_akku_c8` | aktuelle KiCad-Quellen, Layout, A3-Schaltplan, Gerber, BOM/CPL, Prüfberichte |
| `hardware/zentrale_gehaeuse_g9` | CAD, STEP, STL, Montage, interaktives 3D und Explosionszeichnung |
| `firmware/central`, `firmware/mini`, `firmware/module` | Zentralen-, Mini-Profil- und Modulquellen |
| `frontend/src` | React/TypeScript-Portal und lokale Geräteoberfläche |
| `backend/goldi` | FastAPI, Anmeldung/2FA, Datenhaltung und Gerätekommunikation |
| `deploy` | Dockerfile, Compose und Betriebswerkzeuge |
| `tests`, `tools`, `docs` | Prüfungen, Builds und technische Unterlagen |

Eigenständige Übernahme des aktuellen goldi-Arbeitsstands. Historische C1–C7-/G1–G8-Entwürfe sind nicht Teil dieses aktuellen Hardwarepakets. Der Mini-B5-Träger wird nicht als CAD mitgeliefert. Geheimnisse, private Arbeitsverzeichnisse und installierte Abhängigkeiten gehören nicht ins Repository. Das bisherige Pilotprotokoll liegt unter `docs/history`.

Hardware ist ein CAD-Prototyp ohne physische Abnahme. Firmwarebuilds und Simulationen ersetzen keinen Test am realen Board. Portaldeployment und Firmwareinstallation sind getrennte Vorgänge.

## Nutzungshinweise und Copyright

[Nutzung und Inbetriebnahme](docs/nutzung.md) vor dem Aufbau und Betrieb lesen.

**Ausschließlich zur privaten, nichtkommerziellen Verwendung bestimmt.** Kommerzielle Nutzung, kommerzielle Weiterentwicklung, gewerbliche Herstellung und Vermarktung sind ohne vorherige ausdrückliche schriftliche Zustimmung von Jörg Harzmann untersagt. Private nichtkommerzielle Bearbeitung und Weitergabe sind unter den Bedingungen der [LICENSE](LICENSE) erlaubt. [Copyright](COPYRIGHT.md) und [Drittbestandteile](THIRD_PARTY_NOTICES.md) beachten.
