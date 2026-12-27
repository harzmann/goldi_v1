# Installation und Docker

Voraussetzungen: Git, Node.js mit npm, Python 3 für die Umgebungsdatei und Docker mit Compose. Befehle im Repositoryverzeichnis ausführen. Für lokale API-Entwicklung Python 3.13 passend zum vorhandenen Containerbasisimage verwenden; Abhängigkeiten stehen in `backend/requirements.lock.txt`.

## Eigene lokale Installation

```powershell
git clone https://github.com/harzmann/goldi_v1.git
cd goldi_v1
cd frontend
npm ci
npm run build
cd ..
python deploy/init_local.py
docker compose --env-file .env -f deploy/compose.yaml up -d --build
```

Das Repository ist öffentlich zugänglich. `init_local.py` erstellt einmalig `.env` mit zufälligem Datenbankpasswort und Fernet-Schlüssel; vorhandene Dateien werden nicht überschrieben. Datei nicht committen. Docker enthält Backend und fertiges Portal. PostgreSQL hat keinen veröffentlichten Port; das Portal bindet ausschließlich `127.0.0.1:8097`.

Ersten Administrator ohne Pilotfahrzeuge anlegen:

```powershell
docker compose --env-file .env -f deploy/compose.yaml exec api python /app/bootstrap_admin.py --email dein-konto@example.org
docker compose --env-file .env -f deploy/compose.yaml exec api cat /data/initial-access.json
```

Den letzten Befehl nur privat ausführen: Ausgabe enthält das Einmalpasswort. Unter `http://127.0.0.1:8097` anmelden, Passwort wechseln und TOTP einrichten. Danach Kunde, Fahrzeug und Geräte bewusst anlegen. Nicht `goldi.cli bootstrap` verwenden: dieser ältere Pilotbefehl legt feste Demonstrationsstammdaten an.

Health: `http://127.0.0.1:8097/api/health`. Projektunterlagen: `http://127.0.0.1:8097/project/`.

## HTTPS-Betrieb

In `.env` `GOLDI_ENV=production` und `GOLDI_PUBLIC_URL=https://dein-host.example` setzen. TLS-Reverse-Proxy vor den Loopback-Port schalten; Beispiele liegen in `deploy/goldi-https.conf`. Eigene Domain und Zertifikate einsetzen. Nach Konfigurationsänderungen `docker compose --env-file .env -f deploy/compose.yaml up -d` ausführen. Keine Entwicklungs-HTTP-Konfiguration öffentlich exponieren.

`GPS_SERVER_KEY` ist optional; ohne gültigen Anbieterzugang keine GPS-Server-Daten. Geräte für direkten Transport getrennt provisionieren. OTA benötigt den passenden öffentlichen Vertrauensanker und separat verwahrte private Signaturschlüssel. Die mitgelieferten öffentlichen Schlüssel gehören zum übernommenen Pilotstand und müssen bei einer unabhängigen eigenen Installation durch eigene Vertrauensanker ersetzt werden.

## Dokumentation neu erzeugen

Nach Änderungen an Projekttexten `python -m pip install -r tools/requirements-docs.txt` und `python tools/build_project_docs.py` ausführen, anschließend den Portalbuild erneuern. Der Gerätebuild übernimmt keine öffentlichen Projektdateien.

## Betrieb und Aktualisierung

Datenbank und `/data` liegen in benannten Docker-Volumes. `.env` mit dem Verschlüsselungsschlüssel zusammen mit Datenbank und Gerätedaten sichern. `docker compose ... down` erhält Volumes; `down -v` würde sie löschen. Vor Updates PostgreSQL-Dump und Wiederherstellbarkeit prüfen. Anschließend Portal neu bauen und `up -d --build` ausführen. Additive Datenbankinitialisierung erfolgt beim API-Start. Bei Fehlern vor Schreibbetrieb zum gesicherten Stand zurückkehren.

Aufbewahrung und GPS-Cache benötigen geplante Aufrufe von `python -m goldi.cli housekeeping` (täglich) und `python -m goldi.cli sync-cache` (viertelstündlich). Die vorhandenen systemd-Dateien sind Vorlagen für den bisherigen Host und müssen bei einer eigenen Compose-Installation angepasst werden.

## Bestehendes goldi-Portal

Die bisherige Installation unter `https://goldi.fleeton.info` wird mit ihrem bestehenden Geheimnisverzeichnis, Datenbankzugang und Port aktualisiert. Sie wird nicht durch die lokale Compose-Installation ersetzt. `deploy/deploy_current.py` überträgt das geprüfte Image per SSH, sichert die Datenbank, übernimmt die Containerkonfiguration und prüft ausgelieferte Dateien. Für SSH werden `GOLDI_SSH_CONFIG` und optional `GOLDI_SSH_HOST` verwendet. Bestehende Konten und 2FA bleiben erhalten; es wird kein Geräteupdate angelegt.

## PDF zur Erstinbetriebnahme

Die vorhandene [Anleitung zu Flashen und Erstinbetriebnahme](inbetriebnahme/goldi_flashen_erstinbetriebnahme_060.pdf) ist unverändert übernommen (14 Seiten, Standard 0.6.0 / Mini 0.6.0-mini.1). Sie behandelt Varianten, Flashen, Einrichtungsassistent und Funktionstest. Beschriebene Hilfsskripte und Binärdateien gehören zum ursprünglichen USB-Flashpaket; die PDF allein ist kein vollständiges Flashpaket. Dateizuordnung und Prüfsummen mit dem tatsächlich verwendeten Build abgleichen.
