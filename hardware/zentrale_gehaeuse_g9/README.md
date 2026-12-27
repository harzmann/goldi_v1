# GOLDI Zentrale G9 mit Trägerplatine C8

G9 verkleinert die obere Stirnöffnung gegenüber G8 um 1,2 mm Höhe. Die Trägerplatine C8 bleibt unverändert. G9 verwendet C8 mit microSD an der oberen Stirnseite neben USB-C Power und den externen Akku-/NTC-Kabeln. Diese Anschlüsse teilen sich eine rechteckige Öffnung. Gegenüber ist die ESP-USB-Serviceöffnung deutlich kleiner. Der 10-mm-Steg zur GPIO-Klemme bleibt erhalten. G8 bleibt als Vorversion erhalten. Außenmaße weiterhin 113 × 110 × 35,4 mm, genau zwei Druckteile und keine zusätzlichen OLED-Befestigungslöcher.

## Verstärkte Ausführung

Wände, Boden und Dach sind nominell 2,5 mm dick. Die Auflage der Schlüsselloch-Schraubenköpfe bleibt lokal 2,0 mm stark. Die Zentrierung am Deckel erfolgt über kurze, rechteckig endende 2,0-mm-Führungen. Ausschnitte und Schraubdome werden von den Führungen ausgespart, damit keine dünnen Restkeile entstehen. Die Deckel-Schraubdome haben jetzt 4,8 mm Außenradius. Die Kabelbinder-Schlitze gehen vollständig durch den stärkeren Boden.

Die STL-Druckdateien werden aus den nativen STEP-Körpern mit einer konformen Gmsh-Oberflächenvernetzung erzeugt. mesh_validation.json prüft geschlossene, konsistent orientierte Netze und eine Volumenabweichung unter 0,1 Prozent. Lange, schmale Dreiecke des früheren STL-Exports wurden vermieden. Geometrie und JLC3DP-Status beziehen sich auf die dokumentierten Dateiprüfsummen; keine Warnung wurde durch Risikoakzeptanz übergangen.

## Anschlüsse und Bedienung

Obere Stirnseite, Koordinatenursprung hinten links: gemeinsame Öffnung X39,0–75,5 mm und Z7,1–20,9 mm, somit 36,5 × 13,8 mm. Von links nach rechts liegen externe Akku-/NTC-Kabel, microSD und USB-C Power. Der SD-Sockel ist um 180° gedreht, der Kartenweg zeigt durch diese Öffnung. Die konservative Kartenhülle endet bei Y4 mm, nominell 1,5 mm hinter der inneren Rückwand. Akku-Leitungen links vom SD-Sockel, dünne NTC-Leitungen darüber führen und an den vorhandenen Schlitzen zugentlasten; Kartenauswurf freihalten. Die Öffnung ist nicht abgedichtet.

Gegenüber: ESP-USB-Serviceöffnung X9,5–37,0 mm, Z18,0–28,4 mm, somit 27,5 × 10,4 mm statt bisher 30 × 23,2 mm. Berücksichtigt sind zwei USB-Steckergehäuse bis jeweils 13,5 mm Breite und 8,0 mm Höhe. Dickere oder abgewinkelte Stecker können mehr Platz benötigen; reale Stecker am Prototyp prüfen. Die Öffnung beginnt an der Gehäusetrennung, damit der Deckel ohne lange Brücke gedruckt werden kann.

Die GPIO-Klemme öffnet unverändert nach vorn: Ausschnitt X47,0–82,5 mm, Z9,3–22,1 mm, somit 35,5 × 12,8 mm. Der Steg zur ESP-USB-Öffnung bleibt 10 mm breit. Gesamte Klemmenfront X48,05–81,07 mm, Y103,18 mm, Z9,60–20,60 mm frei zugänglich. J8 ist eine feste KF141R-Federklemme; keine abziehbare Kabelhälfte. Alle sieben Benutzer-GPIOs, 3,3 V und I²C bleiben unverändert.

B1/B2, rastender Hauptschalter und fünf LED-Öffnungen bleiben links unverändert. ESP und OLED bleiben gesteckt, das ESP-Board unverändert. Keine Schutzscheibe, separate Tastkappen oder Lichtleiter.

## Druckteile und Drucklage

| Datei | Anzahl | Drucklage |
|---|---:|---|
| G9_Unterschale.stl | 1 | flacher Boden auf dem Bett |
| G9_Oberteil_einteilig.stl | 1 | äußere Deckelfläche auf dem Bett |

Die STL-Dateien liegen bereits mit Unterkante Z0 in Drucklage. Nicht die gesamte STEP-Baugruppe drucken. Der Displaytrichter wächst beim umgedrehten Deckeldruck schräg nach innen. Die Zentrierführungen wachsen über geneigte Übergänge an. Tasteröffnungen haben abgeschrägte Dächer. Die LED-Fenster benötigen nur kurze Brücken von 3,6 mm; kleine Schriftvertiefungen ebenfalls kurze Brücken bis ungefähr 3,2 mm.

FDM-Startprofil: PETG, Düse 0,4 mm, Schicht 0,2 mm, drei Außenlinien, 20 Prozent Füllung, fünf geschlossene Boden-/Deckelschichten. Stützen und Raft deaktivieren; Brim nach Bedarf. PLA eignet sich für eine erste Passprobe. print_layer_audit.json dokumentiert keine frei beginnenden Inseln; die verbleibenden Überhänge sind kleine Schriftvertiefungen und die fünf kurzen LED-Brücken. Kein physischer Druck oder getesteter G-Code ist damit ersetzt. Ein industrieller SLA-Auftrag wird durch den Anbieter ausgerichtet und nachbearbeitet; die FDM-Stützfreiheit ist kein Verbot temporärer Prozessstützen beim Dienstleister.

## Resin und schwarze Oberfläche

JLC3DP bietet weißen 9600-Resin-Druck und schwarze Resin-Sorten an. Aktuell geprüfte Mengenpreise und DFM-Nachweise stehen in G9_JLC3DP_Kostenpruefung.pdf und JLC3DP_Angebote.json. Für JLC3DP die beiden endgültigen STL aus G9_STL_Druckdateien.zip verwenden; genau diese Dateien wurden warnungsfrei geprüft. Native STEP-Einzelteile liegen zusätzlich in G9_STEP_Einzelteile.zip. Keine Bestellung wurde aufgegeben.

9600 kann anschließend schwarz lackiert werden. JLC3DP bewirbt Spritzlackierung für dieses Material; im aktuellen Kalkulator ließ sich für diese Anfrage kein zusätzlicher Lackierpreis bestätigen. Eigenes Lackieren ist eine Alternative zum teureren schwarzen Resin. Führungen, Schraubenbohrungen und Auflageflächen beim Lackieren freihalten, damit die Passungen erhalten bleiben. Ein weißer Grundkörper bleibt bei Beschädigung der Lackschicht sichtbar.

Resin ist nicht mit ABS gleichzusetzen. Der Hersteller empfiehlt die betrachteten Standard-Resine für Innenräume. Temperatur, Haltbarkeit der Schraubverbindungen und Wärmeentwicklung der bestückten Zentrale sind am Prototyp zu prüfen. Preisangaben enthalten keinen Versand, Steuern, Schrauben oder Elektronik und sind bis zur Anbieterprüfung unverbindlich.

## Platine und Freiräume

C8 liegt bei X3/Y10 mm, PCB-Unterseite Z8,0 und Oberseite Z9,6. Der Akkuhalter ist um 2 mm nach rechts versetzt. Der Kunststoffkörper überragt den rechten PCB-Rand um 0,96 mm und liegt vollständig innerhalb des Gehäuses; seine Kontakte und Befestigungsbohrungen bleiben auf der Platine. Die Steckmodule bleiben unverändert. Die konservative Klemmenhülle hat nominell 10,3 mm horizontalen Abstand zum ESP und 27,85 mm Abstand zum Hauptschalter. Reale Sockelhöhen, Stecker, Federbetätigung und Modultoleranzen sind durch eine Passprobe abzugleichen. JP3 bleibt bei geöffnetem Gehäuse erreichbar. Die OLED-Referenzhülle und die Steckbefestigung bleiben unverändert; eine verifizierte mechanische OLED-Zeichnung liegt weiterhin nicht vor.

## Gehäuse- und Platinenschrauben

| Teil | Anzahl | Verwendung |
|---|---:|---|
| M3 × 25, 90-Grad-Senkkopf, Kopf-Ø maximal 6,0 mm | 4 | Oberteil an Unterschale |
| M2 × 6, Nylon, Kopf-Ø maximal 3,6 mm | 4 | Platine an gedruckten Auflagen |
| M4 ISO 7380-1, Kopf-Ø maximal 7,6 mm, Höhe maximal 2,2 mm | 4 optional | Wand-/Plattenaufhängung |

Pilotbohrungen sind mitgedruckt: M3 Ø2,5 mm, M2 Ø1,6 mm. Für den Gehäuseverschluss sind alternativ gewindeformende PLASTITE-45-Schrauben 3,0 × 25 mit 90-Grad-Senkkopf und Kopf-Ø maximal 6,0 mm vorgesehen. Bei metrischen Schrauben ohne Elektronik vorsichtig von Hand vorformen, wieder lösen und Späne entfernen. Schraubenlängen und Restboden prüfen. Die vier Nylonschrauben der Platine bleiben erhalten. Im Antennenbereich keine weiteren Metallteile ergänzen.

## Schlüssellöcher im 75 × 75-mm-Raster

Schraubenmittelpunkte ab hinten links: X19/94 und Y17,5/92,5 mm. Einführöffnung Ø8,8 mm jeweils 7 mm unter dem schmalen Sitz, Schlitzbreite 4,6 mm. Vorgesehen sind flache M4-Linsenköpfe ISO 7380-1, Kopf-Ø maximal 7,6 mm, Höhe maximal 2,2 mm. Keine Senkköpfe oder hohen Zylinderköpfe verwenden. Schraubenlänge und Dübel passend zur Wand bzw. Montageplatte wählen; bei offenen Platten Gegenmuttern verwenden.

Kopfunterseite 2,2 bis 2,4 mm von der Wand abstehen lassen. Das vollständig montierte Gehäuse über die Köpfe setzen und 7 mm absenken. Zum Abnehmen 7 mm anheben und nach vorn abziehen. Platine und Akku bleiben eingebaut. Oberhalb mindestens 10 mm Platz und ausreichendes Kabelspiel vorsehen. Es handelt sich um eine Schwerkraftaufhängung ohne zusätzliche Verriegelung.

Lötenden und Anschlussdrähte auf maximal 2,5 mm unter der Platine kürzen. Der gesamte Einführ- und Schiebeweg ist gegen die nominale Elektronik und diese Anschlussenden kollisionsfrei geprüft; nominelle vertikale Restluft mindestens 0,9 mm. Reale Schrauben, Drucktoleranzen, Halt und Traglast sind noch nicht getestet. Die A4-Bohrschablone bezeichnet die sitzenden Schraubenmittelpunkte, nicht die unteren Einführöffnungen. Mit 100 Prozent ohne Seitenanpassung drucken und das 50-mm-Kontrollmaß prüfen.

## Montage und Inbetriebnahme

1. Druckteile entgraten; Brücken über den LED-Fenstern und alle Bohrungen prüfen. Schrauben gegebenenfalls vorformen, Späne entfernen.
2. C8 elektrisch prüfen und die übrigen zwölf DIY-THT-Positionen montieren. Klemmen-, Schalter- und Modulpassung kontrollieren; alle Lötenden auf höchstens 2,5 mm Überstand kürzen.
3. Platine ohne Akku und USB mit vier Nylonschrauben befestigen. OLED/ESP-Abstände, Hauptschalter, Klemmenbetätigung, USB-Stecker und SD-Auswurf prüfen. NTC an der Zelle befestigen und Leitungen isolieren/sichern.
4. Zwei JP3-Brücken zum internen oder externen Akku/NTC passend setzen. Geschützte 18650 mit maximal 70 mm Gesamtlänge richtig gepolt einsetzen. Erst danach Deckel mit vier passenden Schrauben vorsichtig schließen.
5. Vor Wandmontage Versorgung, Ladung, NTC-Abschaltung, beide Akkuwahllagen, Schalter/Taster und Anzeigen prüfen. Wärmeentwicklung und Funkempfang im geschlossenen Gehäuse erproben.

## Prüfnachweise und Dateien

validation.json: CAD-Körper, elektronische Referenzhüllen, Schlüsselloch-Schiebeweg, zwei gedruckte Teile. terminal_access_validation.json: freie Klemmenfront, gemeinsame obere Stirnöffnung und nominale USB-, SD- und Kabelzugänge. mesh_validation.json: endgültige STL-Netze. print_layer_audit.json: Drucklage und Überhänge. viewer_validation.json: interaktive Ansicht ohne Laufzeitfehler bei schmalen und breiten Ansichten. C8 enthält eigene ERC-/DRC-/Netzlisten-/Footprint-/Fertigungsprüfungen. Kein Dokument behauptet eine physische Erprobung.

Offline-Ansicht: GOLDI_Zentrale_G9_Interaktiv.html. Explosionszeichnung auf A3, Bohrschablone 1:1, STL für FDM und native STEP-Einzelteile für den Dienstleister liegen im release-Verzeichnis. Die STEP-Baugruppe enthält vereinfachte Referenzhüllen; sie ist keine vollständige Detailkonstruktion aller Elektronikbauteile. C8-Fertigung nur mit den zugehörigen C8-Gerbern und kombinierten JLC-BOM-/CPL-Dateien bestellen.

Reproduktion: CadQuery 2.8, Gmsh 5.0, trimesh/shapely, Three.js 0.158.0. Nach einem CAD-Neuaufbau mesh_print_files.py ausführen, anschließend Druckschichten, Frontzugang und Viewer prüfen. Jede Geometrieänderung erfordert eine neue Anbieterprüfung und neue Preise. Die Three.js-MIT-Lizenz liegt bei.

## Ergänzte Zugangsprüfung G9

Für zwölf Entriegelungen ist ein gerader Zugang mit einem konservativen Schraubendreherschaft Ø3 mm, Länge 40 mm und einem außerhalb des Gehäuses liegenden Griff Ø14 mm geprüft. Vorgesehen ist eine flache Klinge 2,0 × 0,4 mm mit der breiten Kante senkrecht. Die einzelnen Entriegelungsmitten und der Betätigungshub sind in der KEFA-Zeichnung nicht vollständig bemaßt; Positionen und passende Klinge am tatsächlichen Teil prüfen. Die CAD-Prüfung bestätigt den Gehäusezugang, keinen physischen Funktionstest.

Als gewöhnliches USB-A-auf-USB-C-Kabel ist Same Sky CBL-UA-UC-1 nach Herstellerblatt geprüft: USB-C-Überformung maximal 12,4 × 6,6 mm, Überformung einschließlich Zugentlastung 31 ±0,5 mm. Beide ESP-Buchsen sind mit diesem Referenzkabel im nominalen Modell kollisionsfrei erreichbar. Die Buchsen liegen nominal 21 mm hinter der äußeren Vorderwand; rund 10 mm der Überformung/Zugentlastung ragen heraus. Breitere, sehr kurze oder abgewinkelte Stecker sind damit nicht pauschal abgedeckt. Geometrie des tatsächlichen ESP-Clones und reales Kabel vor der endgültigen Druckfreigabe prüfen.

Zur oberen Kabelhülle bis Z20,3 mm bleiben 0,6 mm Höhenreserve. Eine weitere Verkleinerung der Öffnung würde diese Reserve für Kabel, Druck- und Montagetoleranzen reduzieren. Bauteile, Routing und C8-Fertigungsdaten bleiben unverändert.
