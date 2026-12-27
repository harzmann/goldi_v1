# Web-UI und Quellen

Das React-/TypeScript-Portal bietet Passwort und verpflichtende TOTP-Zweitbestätigung, Fahrzeugübersicht, Positionskarte und Tracking, Sensorhistorie, Energieanzeige, persönliche Widgets, Kunden-/Fahrzeugverwaltung, Bluetooth-Konfiguration und Zentralenwartung. Suche und kombinierbare Widgetfilter erleichtern größere Sensorlisten. Kunden- und Fahrzeugrechte werden zusätzlich in der API geprüft.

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
