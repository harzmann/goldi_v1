# OLED-Lochbild: Recherche und Freigabestatus

## Verbindlicher Stand

Das vom Benutzer bereitgestellte Binghe-Produktbild nennt 36 × 34 mm Außenmaß und 31 mm horizontalen Lochmittenabstand. Vier Eckbohrungen sind sichtbar. Vertikaler Lochmittenabstand, Bohrdurchmesser und Bezug der Stiftleiste zum Lochbild fehlen. Die Abbildung enthält keine Maßtoleranzen. Aus Bildpixeln wurden keine Fertigungsmaße abgeleitet.

Für ASIN B0DFCH21S2 wurde kein eindeutig zugeordnetes mechanisches Datenblatt mit den fehlenden Maßen gefunden. Die OLED-Befestigungsbohrungen sind daher weiterhin nicht zur Fertigung freigegeben. Die OLED-Bohrungen werden gemäß anschließender Benutzerentscheidung in C7/G7 vorerst weggelassen; diese Recherche blockiert die Freigabe der übrigen Layoutänderung nicht.

## Gefundene Unterlagen

- Binghe, exakte ASIN B0DFCH21S2: https://www.desertcart.co.uk/products/663570216-oled-display-module-binghe-3-pcs-1-3-lcd-oled — bestätigt Produktidentität/SH1106/I2C, enthält kein vollständiges Lochbild.
- AZ-Delivery, 1,3-Zoll-I2C: https://www.az-delivery.de/products/1-3zoll-i2c-oled-display?variant=6571890737179 — 36 × 34 × 3 mm, VDD/GND/SCK/SDA. Verlinktes neunseitiges Datenblatt und separates Pinout lokal archiviert. Kein bemaßtes Lochbild, daher kein Beleg mechanischer Austauschbarkeit.
- AZ-Datenblatt: https://cdn.shopify.com/s/files/1/1509/1638/files/1_3_Zoll_Display_Datenblatt_AZ-Delivery_Vertriebs_GmbH_rev.pdf?v=1606164520
- AZ-Pinout: https://cdn.shopify.com/s/files/1/1509/1638/files/1.3_inch_OLED_I2C_Display_-_pinout.pdf?v=1592850629
- Keyestudio KS0532: https://www.keyestudio.com/products/keyestudio-13-128x64-oled-display-with-iic-ports-lcd-display-module-for-arduino — nennt 30,5 × 29 mm Lochabstand, abweichend vom Binghe-Bild. Nicht übernommen.
- EastRising ER-OLEDM013-1: https://www.buydisplay.com/download/manual/ER-OLEDM013-1_Datasheet.pdf — enthält mechanische Zeichnung, aber anderes Modulmaß/Lochbild. Nicht übernommen.
- Joy-IT SBC-OLED01.3: https://joy-it.net/files/files/Produkte/SBC-OLED01.3/SBC-OLED01.3_Datenblatt_2023-07-14.pdf — ebenfalls 36 × 34 mm, jedoch SPI/umlötbar auf I2C und ohne vollständige Lochbemaßung. Kein mechanischer Nachweis für Binghe.

## Noch erforderlich

Vertikaler Lochmittenabstand, Bohrdurchmesser sowie horizontale und vertikale Lage der oberen linken Lochmitte relativ zur Mitte von Pin 1 (VCC). Erforderlich ist eine eindeutig zugeordnete Herstellerzeichnung oder eine Messung des tatsächlich verwendeten Moduls. Gleiche Displaydiagonale oder gleicher Controller reichen nicht aus.
