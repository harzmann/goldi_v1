# Zentrale C8 / G9

Standardaufbau: C8-Träger (100 × 90 × 1,6 mm, zwei Kupferlagen), gestecktes ESP32-S3-DevKit mit 16 MiB Flash / 8 MiB OPI-PSRAM, OLED, microSD, RTC, Fuel-Gauge und G9-Gehäuse (113 × 110 × 35,4 mm). Bluetooth erfasst freigegebene Sensoren; WLAN verbindet lokale Bedienung und HTTPS-Portaltransport.

## Individueller Aufbau auf dem Breadboard

Die [bebilderte Breadboardanleitung](breadboard.md) führt vom USB-versorgten ESP32-S3-Grundaufbau zur Zentrale mit microSD. Sie enthält eine Teileliste, Verdrahtungsbilder, eine GPIO-Tabelle und Prüfungen für jede Aufbaustufe. Eigene Sensor- und Relaiserweiterungen werden mit ihren noch erforderlichen Treibern und Schutzschaltungen beschrieben.

Der bereits vorhandene [C8-Verdrahtungsplan für das Schraubklemmenboard](verdrahtung/Verdrahtungsplan_C8_Schraubklemmenboard.pdf) ist mit acht Seiten in A3 quer unverändert übernommen. Er zeigt USB-/SD-Testaufbau, vollständige Signalverdrahtung, Detailgruppen und den C8-Stromlaufplan. Ergänzend stehen die [grafische USB-/SD-Verdrahtung](verdrahtung/Verdrahtung_USB_SD.png), der [Gesamtanschluss](verdrahtung/Verdrahtung_C8_Gesamtanschluss.png) und die [Pinverbindungsliste als CSV](verdrahtung/C8_alle_Pinverbindungen.csv) zur Verfügung. Originalstand G1 vom 26.12.2026; Varianten und damalige Firmwaregrenzen beachten.

## Elektronik und Layout

- [C8-Hardwarebeschreibung und Anschlussbelegung](../hardware/esp32_s3_akku_c8/README.md)
- [Native KiCad-Dateien](../hardware/esp32_s3_akku_c8/cad/)
- [Stromlaufplan A3](../hardware/esp32_s3_akku_c8/release/stromlaufplan_A3.pdf)
- [Kupferlagen / Layout](../hardware/esp32_s3_akku_c8/release/Kupferlagen_C8.pdf)
- [Bestückungsplan](../hardware/esp32_s3_akku_c8/release/Bestueckung_C8.pdf)
- [Gerber](../hardware/esp32_s3_akku_c8/release/Gerber_C8.zip), [BOM](../hardware/esp32_s3_akku_c8/release/JLCPCB_BOM.csv), [CPL](../hardware/esp32_s3_akku_c8/release/JLCPCB_CPL.csv)

USB-C Power erwartet 5 V. BQ24074 mit PowerPath lädt eine geschützte 1S-18650-Zelle; TPS63802 versorgt das ESP-Modul. Interner und externer Akku sind Alternativen, keine parallel zu verbindenden Zellen. NTC und Jumperstellung entsprechend der Hardwarebeschreibung prüfen. Die zwölfpolige KF141R-Klemme führt Masse, 3,3 V, I²C und sieben Benutzer-GPIOs. GPIOs sind ausschließlich 3,3-V-Logik.

## Gehäuse, 3D und Montage

- [Interaktive Offline-3D-Ansicht](../hardware/zentrale_gehaeuse_g9/release/GOLDI_Zentrale_G9_Interaktiv.html): Maus/Touch, Zoom, Blickrichtungen, Deckel und Elektronik ausblenden, Explosionsregler.
- [Explosionszeichnung A3](../hardware/zentrale_gehaeuse_g9/release/G9_Explosionszeichnung_A3.pdf)
- [Druck und Montage](../hardware/zentrale_gehaeuse_g9/release/G9_Druck_und_Montage.pdf)
- [STL](../hardware/zentrale_gehaeuse_g9/release/G9_STL_Druckdateien.zip), [STEP](../hardware/zentrale_gehaeuse_g9/release/G9_STEP_Einzelteile.zip)
- [G9-Beschreibung und Prüfungen](../hardware/zentrale_gehaeuse_g9/README.md)

Zwei Druckteile; gemeinsame obere Öffnung für Power-USB, SD und externe Akku-/NTC-Leitungen. ESP-Service-USB und GPIO-Klemme liegen gegenüber. Die 3D-Baugruppe nutzt vereinfachte Elektronik-Referenzhüllen. Reale Modul-, Kabel- und Drucktoleranzen am Aufbau prüfen.

## Firmware und Build

`firmware/central` enthält BLE, WLAN, HTTPS, lokale Oberfläche, RTC/SD, signierte OTA-Verarbeitung und SD-/Flash-Journal. `firmware/mini` ergänzt das abweichende 4-MiB-/2-MiB-QSPI-Profil; `firmware/module` ist ein separates Modulprojekt. Die Ziele sind nicht austauschbar.

Die übernommenen Quellen tragen **0.6.0 / 0.6.0-mini.1** und enthalten Ersteinrichtungslogik. Vorhandene 0.5.0-Buildberichte gelten ausschließlich für ihre damaligen Prüfsummen. [Speicherkonzept und Grenzen](firmware-flash-fallback-050.md), [Konfiguration](firmware-central-030.md).

```powershell
cd frontend
npm ci
npm run build
cd ..
./tools/build_firmware.ps1 -Target central
# separat: -Target mini oder -Target module
```

Das Windows-Skript erwartet Arduino CLI aus der Arduino-IDE-Installation, Arduino-ESP32 und Bibliotheken des eingerichteten Entwicklerprofils. `tools/build_mini_firmware.py` nennt die zusätzlichen Bibliotheken. `tools/build_assets.py` bettet den Geräte-Webbuild ein. Die generierte `web_assets.h` gehört nicht ins Repository. Der OTA-Public-Key ist ein öffentlicher Vertrauensanker; private Signaturschlüssel und Gerätegeheimnisse separat verwahren.

Build ist kein Upload. Vor Installation Board und Zielprofil prüfen. Veröffentlichung im Portal und OTA-Auftrag sind gesonderte Schritte. Physische Hardwareabnahme steht aus.

## PDF zur Erstinbetriebnahme

Die vorhandene [Anleitung zu Flashen und Erstinbetriebnahme](inbetriebnahme/goldi_flashen_erstinbetriebnahme_060.pdf) ist unverändert übernommen (14 Seiten, Standard 0.6.0 / Mini 0.6.0-mini.1). Sie behandelt Varianten, Flashen, Einrichtungsassistent und Funktionstest. Beschriebene Hilfsskripte und Binärdateien gehören zum ursprünglichen USB-Flashpaket; die PDF allein ist kein vollständiges Flashpaket. Dateizuordnung und Prüfsummen mit dem tatsächlich verwendeten Build abgleichen.
