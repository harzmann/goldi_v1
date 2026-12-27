# Drittbestandteile

Die GOLDI-Bedingungen gelten für eigene Materialien. Drittlizenzen bleiben unberührt. Wegen der Beschränkungen eigener Materialien ist dies keine uneingeschränkte Open-Source-Freigabe.

- Three.js 0.158.0: MIT, vollständiger Text unter `hardware/zentrale_gehaeuse_g9/viewer/THREE_LICENSE.txt` und in der eigenständigen 3D-HTML-Datei.
- KiCad-Bibliotheksableitungen: Hinweise unter `hardware/esp32_s3_akku_c8/references/footprint_library_LICENSE.md` und den CAD-Bibliotheken erhalten.
- Frontend-Abhängigkeiten einschließlich React, Vite, TypeScript, Leaflet, lucide-react und qrcode.react: Versionen in `frontend/package-lock.json`. Original-Lizenzdateien werden mit `npm ci` in den Paketen installiert und behalten ihre Gültigkeit.
- Python-Abhängigkeiten: `backend/requirements.lock.txt`, Lizenzdateien in den installierten Distributionen. Der Container enthält die Paketmetadaten.
- Arduino-ESP32/ESP-IDF, NimBLE-Arduino, ArduinoJson und Hardwarebibliotheken behalten ihre jeweiligen Lizenzen. Buildskripte und Buildmanifeste dokumentieren die Versionen.
- OpenStreetMap-Attribution muss erhalten bleiben. Karten- und Anbieterdaten sind keine eigenen GOLDI-Inhalte.
- Herstellerdatenblätter, Modelle und Referenzunterlagen behalten ihre Quellen- und Rechteangaben; diese Bedingungen erteilen keine zusätzlichen Verbreitungsrechte.

Bei neuen Binärpaketen die tatsächlich enthaltenen Abhängigkeiten und deren Lizenzpflichten berücksichtigen.
