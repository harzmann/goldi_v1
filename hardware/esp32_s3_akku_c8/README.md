# ESP32-S3 Akku-Träger C8

C8 übernimmt die Bauteile und elektrischen Funktionen von C7. Der microSD-Sockel ist an die obere Stirnseite zu USB-C Power und dem externen Akku verlegt und um 180° gedreht. Die Platine bleibt 100 × 90 × 1,6 mm groß, zweilagig und einseitig bestückt. C7/G7 bleiben unverändert als Vorversion erhalten. C8 ist ein geprüfter CAD-Prototyp; physische Erprobung steht aus. Zusätzliche OLED-Befestigungslöcher bleiben vorerst weg.

## Änderung und Fertigungsdaten

J6 liegt bei X51,80/Y9,00 mm mit 180° Drehung. Karte und Auswurf zeigen zur oberen Stirnseite. Sämtliche fünf SD-Kontakt-Kupfersperren sind um denselben Winkel und Versatz transformiert; das Landmuster und die Kontakte bleiben unverändert. Die SD-Courtyard behält die in C7 dokumentierte Mindestzugabe von 0,25 mm zu Körper und Pads.

J2 (externer Akku) liegt bei X39,20/Y9,00, J3 (externer NTC) bei X46,00/Y21,60, JP1 bei X39,00/Y24,00 mm. R12: X42,00/Y15,50; R13: X57,20/Y19,80; R6: X53,50/Y19,80; D1: X60,90/Y11,30 mm. Die ursprünglichen Bauteiltypen, Werte und Netzzuordnungen sind erhalten. Alle übrigen Bauteilpositionen bleiben wie C7. J6-CPL: Körpermittelpunkt X51,80/Y8,85 mm in der Draufsicht, entsprechend JLC-X51,80/Y81,15 mm, Rotation 180°; der um 0,15 mm versetzte Körpermittelpunkt ist berücksichtigt. Leitungen des externen Akkus links vom SD-Sockel und NTC-Leitungen oberhalb des SD-Sockels nach hinten führen und zugentlasten, ohne den Kartenweg zu blockieren.

J8 bleibt mit Pin 1 bei X46,00/Y82,60 mm. Zwölf Kontakte in 2,54-mm-X-Abständen, abwechselnd auf Y82,60 und Y87,68 mm. Bohrungen Ø1,20 mm, Pads Ø1,90 mm. KEFA KF141R-2.54-12P, C475133, Körper 33,02 × 13,60 × 11,00 mm. Das Modell KF141V darf nicht eingesetzt werden. CPL-Körpermittelpunkt X61,56/Y86,38 mm in der PCB-Draufsicht, entsprechend JLC-Y3,62 mm; Rotation 0°. Leiteröffnung nach vorn und Pin-1-Lage im Anbieter-Bestückungsbild prüfen.

BT2 bleibt bei X90,50/Y45,00 mm. Der Kunststoffkörper überragt den rechten PCB-Rand um 0,96 mm innerhalb des unveränderten Gehäuses; Kontakte und Befestigungsbohrungen bleiben auf der Platine. JP3 bleibt bei X47,00/Y71,50 mm. Die sieben Benutzer-GPIOs und deren Klemmenbelegung bleiben erhalten.

Für JLCPCB Gerber_C8.zip, JLCPCB_BOM.csv und JLCPCB_CPL.csv gemeinsam verwenden. Die kombinierten Dateien enthalten 91 SMT-Platzierungen und J8 als THT-Platzierung. Nur TOP bestücken, 2 Lagen, FR4 1,6 mm, 1 oz, bleifreies HASL, grün. Dateien mit Suffix _SMT lassen J8 aus. Manual_THT_BOM.csv enthält die übrigen zwölf DIY-THT-Positionen. Steckmodule, Akku und Kabel sind separat. J8 ist im eingefrorenen Katalogabzug als Wave Soldering für Economic/Standard geführt; keine neue Lieferzusage.

## J8-Belegung und Leitungen

| Pin | Signal | Verwendung |
|---|---|---|
| 1 | GND | Masse |
| 2 | 3V3 | geschaltete 3,3-V-Versorgung |
| 3 | SDA / GPIO8 | gemeinsamer I²C-Bus |
| 4 | SCL / GPIO9 | gemeinsamer I²C-Bus |
| 5 | GPIO1 | Benutzer |
| 6 | GPIO2 | Benutzer |
| 7 | GPIO39 | Benutzer / externes JTAG |
| 8 | GPIO40 | Benutzer / externes JTAG |
| 9 | GPIO41 | Benutzer / externes JTAG |
| 10 | GPIO42 | Benutzer / externes JTAG |
| 11 | GPIO47 | Benutzer |
| 12 | GND | Masse |

Alle GPIOs sind 3,3-V-Logik. Eine Klemmen-Stromangabe erhöht nicht die zulässige GPIO-Belastung oder verfügbare Systemleistung. GPIO39–42 stehen bei externem JTAG nicht gleichzeitig für andere Funktionen zur Verfügung. Leitungen nach KF141R-Datenblatt: 26–20 AWG, Leiterquerschnitt bis 0,5 mm², Abisolierung 11 mm. Feder mit passendem schmalem Werkzeug betätigen; keine pauschale werkzeuglose Klemmung beliebiger Litzen annehmen. Leitungen zugentlasten. Unterseite der Klemme trägt die Signalbeschriftung und Kontaktnummern.

## Module und Akku

ESP32-S3-DevKit mit 44 Pins, zwei Reihen zu 22 im Raster 2,54 mm, Reihenabstand 25,50 mm. ESP und vorhandenes OLED werden gesteckt. Nominale Sockelhöhe 8,5 mm; reale Clone- und Displaymaße zuerst mit der Passprobe kontrollieren. Die USB-Buchsen des ESP bleiben unverändert und dienen weiterhin als Serviceanschlüsse.

Eigene USB-C-Buchse auf der Trägerplatine, 5 V; keine höhere USB-PD-Spannung anlegen. BQ24074 mit PowerPath lädt eine geschützte 1S-18650-Zelle, circa 3000 mAh, 4,2 V Ladeschluss, maximal 70 mm lang im MPD BH-18650-PC-E. Separater, elektrisch isolierter NTC gemäß 103AT-2-Annahme; keine blanken NTC-Anschlüsse am Zellmantel. TPS63802 erzeugt die ESP-Versorgung. Externer Akku und NTC sind alternativ über die vorgesehenen Anschlüsse nutzbar.

JP3 intern: Brücken 1–3 und 2–4. Extern: 3–5 und 4–6. Akku-Plus und passender NTC werden gemeinsam ausgewählt, Minus bleibt gemeinsam. Vor dem Umstecken USB trennen und System ausschalten. Kein automatischer Akkuumschalter; nie zwei Zellen parallel verbinden.

## Bedienung und Anzeigen

B1/B2: TC-6615-9.5-260G. Rastender Ein/Aus-Schalter: PS-22F02LA, nur Kontaktebene 1–2–3 verwenden; 4–5–6 bleiben unbeschaltet. Bedienung links ohne zusätzliche Kappen. Einschalten gibt die Systemversorgung frei; der Lader bleibt über die eigene USB-Einspeisung nutzbar. ESP-USB kann das ESP-Modul unabhängig vom Hauptschalter versorgen; dieses akzeptierte DIY-Verhalten bleibt bestehen.

Fünf LEDs am linken Rand: Power rot, Akku grün, Laden gelb, WLAN weiß, Bluetooth mit dem unverändert beibehaltenen Typ C2293. Akku: dauerhaft bei bestätigtem Ladeende, 1 Hz beim Laden, 4 Hz bei erkanntem Fehler. Akku-, WLAN- und Bluetooth-Anzeigen benötigen die integrierte Firmware; LED-Helligkeit und Statusverhalten wurden nicht an Hardware gemessen. Die bekannte widersprüchliche Datenblattzuordnung für C2293 bleibt dokumentiert. microSD, RTC mit CR1220 und Fuel-Gauge bleiben erhalten; Smartcard und RS232 entfallen weiterhin.

## Prüfungen und Inbetriebnahme

ERC, DRC einschließlich Schaltplanvergleich und offene Verbindungen müssen jeweils null melden. Die Footprint-Prüfung vergleicht auch die zwölf versetzten J8-Pads mit der Bibliothek. Sämtliche 327 Pin-/Netz-Zuordnungen werden zwischen Manifest, Stromlaufplan und Platine verglichen. Bohrdaten, Lagen, Modul-Sockel und NTC-B-Modell sind separat geprüft. Es bestehen keine DRC-Ausnahmen für J8. Die Bestückungslage muss vor Fertigung geprüft werden.

Vor Betrieb mit Akku: Kurzschlussprüfung, 5-V-Einspeisung mit Strombegrenzung, 3,3-/5-V-Schienen, Ladeende, NTC-Abschaltung, beide Akkuwahllagen, Schalter/Taster, SD und Anzeigen prüfen. Wärmeentwicklung und Rückspeisung an den tatsächlichen Steckmodulen erproben. Kein Hardwaretest oder Sicherheitsnachweis ist durch CAD-Prüfungen ersetzt.

Die Antennenzone bleibt kupferfrei. Das zugehörige G8-Gehäuse hat eine gemeinsame obere Stirnöffnung für USB-C Power, SD und externe Akku-/NTC-Kabel. Gegenüber liegt die verkleinerte ESP-USB-Serviceöffnung 27,5 × 10,4 mm mit weiterhin 10 mm Steg zur Klemmenöffnung. Nominale USB-Steckergehäuse bis 13,5 × 8,0 mm sind berücksichtigt; reale Stecker zuerst prüfen. Lötenden einschließlich J8 auf höchstens 2,5 mm Überstand unter der Platine kürzen, damit der Schlüsselloch-Einhängeweg frei bleibt. Bauteile oben; keine nachträglichen Metallteile im Antennenbereich.

## Kostenbasis

Die bisherige SMT-Katalogkalkulation beträgt 167,55–186,95 USD für fünf Platinen einschließlich PCB-/Röntgenbudget. Dazu kommen für fünf J8 circa 5,21 USD Material und 4,56 USD reine THT-Lötarbeit. Mit einer Reserve von 0–3,07 USD für zusätzliche Typ-/Handhabungsgebühren ergibt sich **177,32–199,79 USD für fünf Platinen**. Dies ist ein unverbindliches Budget, kein hochgeladenes Bestückungsangebot. Versand, Steuern, die zwölf DIY-THT-Positionen, Steckmodule, Akku, NTC/Kabel, microSD und Gehäuse sind ausgeschlossen. Katalogbestand aus dem C6-Vergleich: 100 Stück, nicht reserviert und für C8 nicht erneut abgefragt. Keine neue Kosten- oder Verfügbarkeitszusage; Nachprüfung vor Bestellung. Die Layoutänderung fügt keine Bauteile hinzu.

## Dateien und Reproduktion

Native KiCad-Dateien und lokale Footprints unter cad, A3-Stromlaufplan und Fertigungsdaten unter release. Mit prepare_c8.py wird die neue Platzierung vorbereitet, Freerouting 2.6.0 erzeugt die SES-Datei. finish_board.py importiert und füllt; clean_c8.py entfernt ausschließlich DRC-gemeldete Sackgassen bis zur vollständigen DRC-Freiheit, export_board.py aktualisiert die Tabellen. Jeder Reproduktionslauf muss erneut ohne offene Verbindungen bestehen. export_release.ps1 erzeugt die Fertigungsausgaben. validation.json und SHA256SUMS dokumentieren den geprüften Stand. Für eine erneute Bestellung ausschließlich die zusammengehörigen C8-Dateien verwenden.

C8-Routing: Nach prepare_c8.py und dem ersten Routerlauf erzeugt refine_supply_c8.py die Versorgungskorrektur; Router mit --router.neck_width_um=250 --router.automatic_neckdown=false verwenden. route_sd_supply_c8.py schließt die verbleibende SD-Versorgung mit 0,5 mm Leiterbahnen und geprüftem Zweilagenpfad. clean_c8.py normalisiert minimale Endpunktrundungen und entfernt DRC-gemeldete Sackgassen. Die Versorgung enthält keine 0,15-mm-Abschnitte; kurze 0,25-mm-Zuführungen bleiben erhalten. Jede Stufe muss abschließend mit KiCad DRC und ohne offene Verbindungen bestehen.
