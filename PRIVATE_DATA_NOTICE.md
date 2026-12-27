# Private Daten

`goldi_v1` enthaelt keine uebernommene `.private`-Ablage. Geheimnisse, Provisionierung, private Signaturschluessel und Datenbanksicherungen bleiben ausserhalb von Git.

Die eingerichteten Windows-Entwicklungswerkzeuge verwenden `%LOCALAPPDATA%/goldi-dev/private` oder `GOLDI_PRIVATE_DIR`. Eine lokale Compose-Installation erstellt eine ignorierte `.env`; sie enthaelt Datenbankpasswort und Verschluesselungsschluessel und ist privat zu sichern. Zugriffe auf diese Dateien einschraenken.

Das bisherige Projektlaufwerk kann weiterhin eine alte private Arbeitskopie enthalten. Diese wurde nicht in goldi_v1 uebernommen. Hinweise im historischen Pilotprotokoll beziehen sich auf das damalige Projekt.
