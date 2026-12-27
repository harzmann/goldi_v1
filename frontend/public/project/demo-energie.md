# README-Demonstration: Energie und Tracking

Die vier `readme-*.png` zeigen die tatsächlichen React-Oberflächen mit isolierten, synthetischen HTTP-Antworten. Sie sind keine Aufnahmen eines angeschlossenen Fahrzeugs und kein Nachweis bereits implementierter Victron-Telemetrie für sämtliche dargestellten Felder. `tools/capture_readme_demo.cjs` erzeugt alle vier Bilder reproduzierbar in 1600 × 1480 Pixeln. Es werden keine Produktionszugänge oder realen Fahrten verwendet.

## Was der BMV-712 liefert

Nach dem [Victron-Handbuch, Bedienung und Messwertübersicht](https://www.victronenergy.com/media/pg/BMV-712_Smart/en/operation.html) zeigt der Batteriemonitor Spannung, Nettostrom, Leistung, verbrauchte Ah, Ladezustand und geschätzte Restlaufzeit. Positiver Strom bedeutet Laden, negativer Strom Entladen. Der AUX-Eingang kann alternativ Starterbatteriespannung, Mittelpunktspannung oder mit entsprechendem Sensor Temperatur erfassen; im Beispiel ist Starterbatteriespannung gewählt. Restlaufzeit hängt von Last und eingestellter Entladegrenze ab. Sie ist keine direkte Restenergieangabe in kWh.

Der Solar-Ladestrom gehört zum Solarregler. Die [SmartSolar-Dokumentation](https://www.victronenergy.com/media/pg/Manual_SmartSolar_MPPT_75-10_up_to_100-20/en/monitoring.html) beschreibt Solarleistung, Batteriespannung und Ladestrom sowie den Tagesertrag. PV-Leistung und batterieseitige Ladeleistung sind durch Umwandlungsverluste nicht identisch. Die Beispieldaten verwenden einen SmartSolar MPPT 100/30.

Gerätefähigkeiten, VictronConnect-Anzeige und tatsächlich über ein bestimmtes Protokoll verfügbare Daten sind zu unterscheiden. Der vorhandene goldi-BLE-Decoder liest bei Batteriemonitoren aktuell Spannung, Strom und SOC; er wird durch diese Dokumentationsänderung nicht um weitere Victron-Datensatzfelder erweitert. Die lokale Web-UI kann die zusätzlichen, ausdrücklich gelieferten Energiefelder anzeigen. Die Vorführantworten stellen sie bereit; Berechnungen und sonstige Felder werden nicht automatisch durch neue Firmwaretreiber erzeugt.

## Gemeinsames Beispiel für Portal und lokale Zentrale

Fiktiver Sommernachmittag, 18.06.2026 um 14:30 MESZ. Aufbaubatterie als vereinfachtes LiFePO4-Modell mit 200 Ah und 12,8 V Nennspannung. Im gezeigten Bilanzzeitpunkt ist Solar die einzige Ladequelle; keine zusätzliche Landstrom- oder DC/DC-Ladung.

| Größe | Beispiel | Herkunft / Rechnung |
| --- | ---: | --- |
| Solar-Ladestrom, batterieseitig | 18,6 A | SmartSolar-Demo |
| Fahrzeugbatterie | 12,68 V | BMV-712 AUX-Demo |
| Aufbaubatterie | 13,42 V | BMV-712 Hauptbatterie-Demo |
| Nettostrom Aufbaubatterie | +11,2 A | BMV-712-Demo, Laden |
| Entnahmestrom | 7,4 A | berechnet: 18,6 − 11,2 |
| Ladezustand | 73,5 % | BMV-712-Demo |
| Verbleibende Kapazität | 147 Ah | vereinfachte Rechnung: 200 × 0,735 |
| Rechnerische Restenergie | 1,88 kWh | 200 Ah × 12,8 V × 0,735 / 1000 |
| Verbrauchte Kapazität | −53 Ah | vereinfachter Bezug auf 200 Ah voll |
| Nettoleistung Batterie | +150,3 W | 13,42 V × 11,2 A |
| PV-Leistung | 263 W | Demo, mit rund 5 % Umwandlungsverlust gegenüber 249,6 W Ladeleistung |

Die Energieabschätzung verwendet Nennspannung und SOC. Sie ist weder eine direkte BMV-Messung noch eine Garantie nutzbarer Energie bis zu einer bestimmten Abschaltgrenze. Batteriealterung, Temperatur, BMS, Wirkungsgrade und Verbraucher-Abschaltgrenzen sind im vereinfachten Modell nicht berücksichtigt. Entnahmestrom ist nur unter der genannten Systemgrenze aus den beiden Strömen bestimmbar.

## Messreihen und Aufnahme

97 Werte im 15-Minuten-Raster über 24 Stunden zeigen Tageslicht, wechselnde Solarleistung, Nachtverbrauch und Lade-/Entladephasen. SOC wird rückwärts aus dem integrierten Nettostrom und der angenommenen Kapazität gebildet. Der Solar-Tagesertrag wird aus der PV-Leistungsreihe integriert. Fahrzeugbatteriespannung steigt während der fiktiven Fahrt auf Alternatorniveau und fällt anschließend auf Ruhespannung. Die Tracking-Karte verwendet einen schematischen Demoverlauf bei Friedrichshafen und Meersburg; keine real aufgezeichnete oder straßengenau geprüfte Fahrt.

Alle Zahlen und Reihen stehen in [`../readme-demo-data.json`](../readme-demo-data.json). Bilder und Messdaten sind ausschließlich Demonstrationsmaterial.

```powershell
npm --prefix frontend run build
npm --prefix frontend run build:device
node tools/capture_readme_demo.cjs
```
