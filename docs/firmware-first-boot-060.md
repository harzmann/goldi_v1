# Erstinbetriebnahme ohne USB · 0.6.0 / 0.6.0-mini.1

Standard C8 und Mini B5 erhalten denselben lokalen Einrichtungsassistenten. Vorherige USB-Provisionierung, Internet und SD-Karte sind für die Erstkonfiguration nicht erforderlich. Bestehende individuelle Provisionierungen bleiben erhalten. Partitionen und OTA-Slots werden nicht verändert.

## Bedienung am fabrikneuen Gerät

1. Zentrale einschalten. Ohne konfiguriertes WLAN startet nach etwa 15 Sekunden ihr Rückfall-WLAN.
2. Mit **`goldi-xxxxxx-Setup`** verbinden. Die sechs Hexadezimalzeichen stammen aus dem individuellen Teil der Chip-MAC. Bereits provisionierte Geräte behalten ihren vorhandenen Namen.
3. Das Standard-WLAN-Passwort lautet auf ausdrücklichen Wunsch **`goldi_service#1205`**. Dieses Passwort gilt für das WLAN, nicht als voreingestelltes Passwort für die lokale Anmeldung. Vorhandene individuelle AP-Passwörter werden nicht überschrieben; auch das USB-Vorbereitungswerkzeug verwendet für neu erzeugte Provisionierungen jetzt diesen Standard.
4. **`https://192.168.4.1`** öffnen. Bei „Kein Internet“ die WLAN-Verbindung beibehalten; gegebenenfalls automatischen Wechsel auf Mobilfunk/andere WLANs unterbinden. Das Gerät erstellt selbst ein individuelles, selbstsigniertes HTTPS-Zertifikat. Beim ersten Besuch muss dessen Zertifikatswarnung ausdrücklich bestätigt werden. Es gibt keinen unverschlüsselten HTTP-Assistenten und keinen Captive-Portal-Zwangsumweg.
5. Im Assistenten das WLAN-Passwort bestätigen und ein eigenes lokales Passwort mit mindestens zwölf Zeichen festlegen.
6. Den angezeigten geheimen Einrichtungsschlüssel in eine Authenticator-App übernehmen oder den lokalen `otpauth`-Link verwenden. Ein sechsstelliger Code bestätigt die Einrichtung. Es wird kein externer QR-Dienst benutzt. Die Uhrzeit des Browsers muss stimmen.
7. Optional SSID und Passwort des Fahrzeugrouters/Hotspots eingeben. Ohne Angaben bleibt das eigene WLAN der Zugang. Bei einem offenen Ziel-WLAN bleibt das Passwort leer.
8. Optional die private Geräte-Zugangsdatei aus dem goldi-Portal auswählen. Es werden ausschließlich `device_id` und `device_token` übernommen, nicht Zertifikate, WLAN- oder lokale Zugangsdaten dieser Datei. Portalziel und CA bleiben firmwareseitig vorgegeben. Ohne Datei ist der lokale Betrieb möglich; die Portalzuordnung ist dann noch nicht eingerichtet. Ein späterer Portalimport über die reguläre lokale Oberfläche gehört nicht zu diesem Stand.
9. Die privaten lokalen Zugangsdaten nach Wunsch herunterladen, sicher aufbewahren und die Einrichtung abschließen. WLAN-Passwort, lokales Passwort und TOTP-Geheimnis sind getrennte Angaben. Die heruntergeladene Datei enthält diese lokalen Zugangsdaten, keinen Portal-Token und keinen privaten Zertifikatsschlüssel.
10. Zur regulären lokalen Anmeldung wechseln und dort Passwort und Authenticator-Code verwenden. Bluetooth-Geräte und Aufzeichnungsintervall werden anschließend unter „Einrichtung“ konfiguriert.

Die WLAN-Zugangsdaten werden dauerhaft gespeichert und die Verbindung wird aufgebaut. Der bestehende AP bleibt dabei erreichbar, auch wenn das Ziel-WLAN nicht erreichbar ist. Nach Neustart gelten wieder die normalen Rückfallregeln. Der Assistent bleibt nach erfolgreichem Abschluss gesperrt; es gibt keine ungeschützte Funktion zum Zurücksetzen der Einrichtung.

Das gemeinsame Standard-AP-Passwort ist bewusst kein individueller Besitznachweis. Die Erstinbetriebnahme sollte deshalb unmittelbar am eigenen Gerät erfolgen. Anschließend schützt die vorhandene lokale Anmeldung mit eigenem Passwort und TOTP die Oberfläche.

## Speicherung und Wiederanlauf

* Auf einem fabrikneuen Gerät wird eine **vollständig gelöschte** interne LittleFS-Partition erstmals formatiert. Der gesamte Bereich muss lesbar und mit `0xff` gefüllt sein. Ein unbekanntes oder beschädigtes bestehendes Dateisystem wird nicht automatisch formatiert.
* Vor dem ersten Formatieren wird eine NVS-Absichtsmarkierung gespeichert. So kann eine bei Spannungsunterbrechung unvollständige Erstformatierung fortgesetzt werden. Die Markierung muss nach erfolgreichem Mount entfernt sein, bevor reguläre Dateisystemschreibvorgänge freigegeben werden. Ein Fehler dabei sperrt die Nutzung; er führt nicht zur Freigabe mit einem gefährlich zurückgebliebenen Formatierungsauftrag.
* Das Gerät erzeugt nach Aktivierung des Funkteils ein individuelles P-256-Schlüsselpaar und ein selbstsigniertes Zertifikat mit SHA-256. Zertifikat und Schlüssel werden gemeinsam mit dem ausstehenden Einrichtungszustand im bisherigen NVS-Provisionierungswert gespeichert. Das Zertifikat enthält `192.168.4.1` sowie den eigenen `.local`-Namen als SAN; Gültigkeitszeitraum 2026 bis 2046.
* TOTP-Geheimnis und Einrichtungstoken sind während des Assistenten zunächst nur im RAM. Nach Neustart oder Neuladen kann eine neue Einrichtungssitzung begonnen werden; die vorherige Sitzung wird dann ungültig. Eine Sitzung läuft nach 30 Minuten ab.
* Das lokale Passwort wird wie bei der bisherigen USB-Provisionierung mit zufälligem 16-Byte-Salt und PBKDF2-HMAC-SHA256/100.000 Iterationen abgeleitet. Es wird nicht im Klartext auf dem Gerät gespeichert. WLAN- und Portalzugänge verbleiben wie bisher im NVS-Provisionierungswert.
* Erst nach erfolgreicher Codeprüfung und dauerhaftem Schreiben **eines gemeinsamen Provisionierungswerts** werden die neuen Zugangsdaten aktiv und der Assistent geschlossen. Ein gescheiterter Schreibversuch lässt ihn offen und kann wiederholt werden. Die Firmware legt ohne Portalzugang keine erfundene Portalidentität an und sendet keine API-Aufrufe mit leeren Gerätezugängen.

## Zugriffsschutz

`GET /setup`, `POST /setup/start` und `POST /setup/finish` sind nur während ausstehender Erstinbetriebnahme über die lokale AP-Schnittstelle zugänglich. Bereits vorhandene lokale Zugangsdaten oder Portalidentitäten verhindern ein erneutes Öffnen durch bloßes Fehlen anderer Felder. Bekannte USB-Provisionierungen werden dadurch nicht zu ungeschützten Neugeräten.

Der Start verlangt das AP-Passwort, erzeugt ein zufälliges 256-Bit-Sitzungstoken und liefert das TOTP-Geheimnis ausschließlich über die HTTPS-Verbindung. Abschluss verlangt dieses Token und einen gültigen TOTP-Code. Host und gegebenenfalls Origin müssen zur lokalen Adresse passen; fremde Browserursprünge werden abgewiesen. Start-/Abschlussversuche sind auf insgesamt drei je Minute begrenzt; nach mehreren Fehlern ist vor dem nächsten Versuch eine Minute zu warten. Antworten mit Zugangsdaten sind `no-store`; der Assistent lädt keine externen Ressourcen. Nach Abschluss werden die sensiblen Formularfelder und der Einrichtungstoken geleert.

## Prüfung

```powershell
tools/test_onboarding.ps1
node tools/check_onboarding_ui.cjs
tools/build_firmware.ps1 -Target central
tools/build_firmware.ps1 -Target mini
```

Die nativen Tests führen die produktiven Setup-Handler und die produktive Mount-/Erstformatierungslogik mit IO-/Kryptografie-Doubles aus. Sie prüfen AP-/Origin-Begrenzung, Passwort-/WLAN-/Portalvalidierung, Ablaufzeit, Versuchslimit, TOTP-Prüfschranke, fehlgeschlagenes Speichern, erfolgreichen Abschluss und gesperrte Wiedereinrichtung. Für die Dateisysteminitialisierung werden nichtleere/unlesbare Bereiche, unterbrochenes Formatieren, Wiederaufnahme und fehlgeschlagenes Löschen der Absichtsmarkierung geprüft. AddressSanitizer und UndefinedBehaviorSanitizer sind aktiviert.

Der Browsertest nutzt die tatsächlich eingebettete Assistentenseite mit synthetischem Transport und prüft Fehlerzustände, Passwortwiederholung, TOTP-Eingabe, Portaldatei, privaten Download, Speicherfehler mit Wiederholung, Abschluss und mobile Darstellung. Die Doubles prüfen weder die echte Funkverbindung noch die reale TLS-/NVS-Implementierung. Die bestehenden Kryptografieroutinen und die neue Zertifikaterzeugung werden gegen das installierte ESP32-SDK kompiliert; Laufzeitprüfung auf dem ESP32 steht aus.

Keine Hardware wurde geflasht. Erststart mit leerem NVS/Flash, Zertifikatserzeugung und Browserakzeptanz auf Handy/PC, reale Spannungsunterbrechungen, BLE/WLAN gleichzeitig und OTA-Rollback bleiben Teil der Hardwareabnahme.
