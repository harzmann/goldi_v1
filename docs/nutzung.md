# Nutzung und Inbetriebnahme

Ausschließlich privat und nichtkommerziell verwenden. Die vollständige [LICENSE](../LICENSE) gilt auch für eigene Änderungen und zulässige Weitergaben. Kommerzielle Nutzung, kommerzielle Weiterentwicklung und Vermarktung erfordern vorherige ausdrückliche schriftliche Zustimmung.

1. Zusammengehörige C8-Dateien und Bauteilorientierung prüfen. Zuerst strombegrenzte 5-V-Versorgung benutzen; Kurzschluss, Schienen, Ladeende, NTC-Abschaltung und Wärme prüfen. Akku erst danach einsetzen. Akkuwahl nur bei abgetrennter Versorgung umstecken.
2. Reale ESP-/OLED-Module und USB-Kabel vor dem endgültigen Gehäusedruck auf Passung prüfen. Leitungen zugentlasten, SD-Auswurf und Antennenzone freihalten. GPIOs nicht an Bordnetzspannung anschließen.
3. Passendes Firmwareziel bauen. Ersteinrichtung gemäß Geräteanzeige durchführen, individuelle Zugangsdaten setzen und Portaladresse bewusst wählen. Zertifikats- und OTA-Signaturprüfung beibehalten.
4. Portal mit dem Einmalzugang öffnen. Eigenes Passwort setzen und Authenticator-App/TOTP einrichten. Geheimnisse außerhalb des Repositorys verwahren. Weitere Personen erhalten persönliche Konten.
5. Fahrzeug und Zentrale zuordnen, Sensoren mit eigenen MAC-Adressen und erforderlichen Schlüsseln einrichten. Ohne gültige Messung keine plausible Anzeige erwarten. Messzeit und Empfangszeit unterscheiden; ein unbestätigter GPS-Fix ist keine bestätigte aktuelle Ortung.
6. Unter Übersicht Widgets wählen. Unter Fahrzeuge Einstellungen, Sensoren und Fristen bearbeiten. Eine Reserveeinheit bewusst aktivieren; genau eine Einheit ist aktuell aktiv.
7. SD-/Flash-Zustand und unbestätigte Verluste kontrollieren. Fehlende SD wird nicht automatisch formatiert. Noch flüchtige Messdaten können bei Spannungsunterbrechung verloren gehen. Backups und Wiederherstellung am Aufbau testen.
8. Vor Wartung Datenbank und Gerätedaten sichern. Boardziel, Image und Signatur prüfen. Portalupdates installieren keine Gerätefirmware; OTA erfordert einen gesonderten Auftrag.

Positionen und Sensordaten nur mit Berechtigung erheben; passende Aufbewahrungsfristen wählen. Dies ist ein Entwicklungsprojekt ohne Freigabe für sicherheitsbezogene Fahrzeugfunktionen. Physischer Aufbau und Dauerbetrieb müssen geprüft werden.
