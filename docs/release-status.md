# Stand goldi_v1

Übernahme des aktuellen goldi-Arbeitsstands am 27.12.2026. Portalbasis 0.7.6 einschließlich der im Arbeitsbaum enthaltenen Erweiterungen der Zentralenverwaltung; Firmwarequellen 0.6.0 / 0.6.0-mini.1. Aktuelle Hardware C8 / G9. Der bisherige Pilotverlauf liegt unter `docs/history/goldi-pilot.md`.

Vorhandene Buildberichte und Screenshots sind historische Nachweise ihres Quellstands. Maßgeblich für dieses Projekt sind die erneut ausgeführten Prüfungen und `docs/goldi-v1-release.json`. CAD-Berichte dokumentieren elektronische/mechanische Modellprüfungen. Physischer Aufbau, Funk, Stromunterbrechung, Lade-/Temperaturverhalten und OTA-Rollback stehen aus.

Portaldeployment überträgt Web-UI, Backend und veröffentlichte Projektunterlagen. Es flasht kein Gerät und legt keinen OTA-Auftrag an. Konten, Geheimnisse, Standortdaten und Sicherungen gehören nicht ins Projektpaket.
