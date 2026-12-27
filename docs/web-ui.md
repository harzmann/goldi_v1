# Web-UI und Quellen

Das React-/TypeScript-Portal bietet Passwort und verpflichtende TOTP-Zweitbestätigung, Fahrzeugübersicht, Positionskarte und Tracking, Sensorhistorie, Energieanzeige, persönliche Widgets, Kunden-/Fahrzeugverwaltung, Bluetooth-Konfiguration und Zentralenwartung. Suche und kombinierbare Widgetfilter erleichtern größere Sensorlisten. Kunden- und Fahrzeugrechte werden zusätzlich in der API geprüft.

## Vier Ansichten mit realistischen Demodaten

<!-- screenshot-gallery:start -->
Vier Ansichten mit fiktiven, realitätsnahen Energiedaten und variierenden Messreihen. Portal und lokale Zentrale zeigen dasselbe Beispiel: **18,6 A Solarstrom**, **12,68 V Fahrzeugbatterie**, **13,42 V Aufbaubatterie**, **7,4 A berechneter Entnahmestrom** und **1,88 kWh geschätzte Restenergie**. Bilder anklicken, um sie in voller Größe zu öffnen.

| Übersicht: Fahrzeug, Solarstrom und Messwertverlauf | Tracking: fiktive Fahrt mit Positionsverlauf |
| --- | --- |
| [![Übersicht mit plausiblen Energiewerten und Solarstromverlauf aus 97 Messpunkten](screenshots/readme-overview.png)](screenshots/readme-overview.png) | [![Tracking mit fiktiver Fahrt zwischen Friedrichshafen und Meersburg](screenshots/readme-tracking.png)](screenshots/readme-tracking.png) |
| **Energie: Batterie- und Solardaten, Lade-/Entladeverlauf** | **Lokale Web-UI: äquivalente Werte direkt an der Zentrale** |
| [![Energieseite mit Solarstrom, Batteriespannungen, Verbrauch und variierendem Nettostrom](screenshots/readme-energy.png)](screenshots/readme-energy.png) | [![Lokale Zentrale mit BMV-712-, SmartSolar- und berechneten Energiewerten](screenshots/readme-local.png)](screenshots/readme-local.png) |

Die Berechnungen und die Abgrenzung zwischen BMV-712-Messwerten, Solarreglerdaten und eigener Energieabschätzung sind unter [Demodaten und Victron-Quellen](screenshots/README.md) dokumentiert. Die Screenshots verwenden simulierte Antworten; sie sind kein Nachweis einer vollständigen Geräteanbindung für alle dargestellten Felder.
<!-- screenshot-gallery:end -->

## Quellen und Build

| Teil | Quelle | Build |
| --- | --- | --- |
| Webportal | `frontend/src/main.tsx` und Komponenten | `npm run build` → `frontend/dist` |
| Lokale Zentrale | `frontend/src/device.tsx`, `firmware/central/local.cpp` | `npm run build:device` → `frontend/device-dist` |
| Gestaltung | `frontend/src/style.css` | Vite |
| API / Anmeldung | `backend/goldi/app.py`, `security.py` | Python / FastAPI |
| Datenbank | `backend/goldi/models.py` | SQLAlchemy / PostgreSQL |
| Geräte und Sensoren | `central_api.py`, `central_config.py`, `telemetry_api.py` | API im selben Container |

Die lokale Geräteoberfläche wird komprimiert in die Firmware eingebettet. Das Portal liefert der Python-Dienst aus. Der Docker-Container enthält Portal und Backend; ein Browser braucht keine Node-Installation.

[Installation](installation.md), [Nutzung](nutzung.md). Projektunterlagen sind im ausgelieferten Portal unter `/project/` erreichbar; Copyright und Nutzungsbedingungen sind im Portal-Fußbereich verlinkt. Die vollständigen Quellen liegen im öffentlichen GitHub-Repository `harzmann/goldi_v1`.
