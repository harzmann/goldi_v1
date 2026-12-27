"""Draw original, labeled SVG assembly illustrations; no claim of a photographed build."""
from pathlib import Path
from html import escape

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/images'
OUT.mkdir(exist_ok=True)
INK='#253340';MUTED='#526575';GOLD='#a76811'
def text(x,y,value,size=20,color=INK,anchor='start'):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}">{escape(value)}</text>'
def box(x,y,w,h,fill='#ffffff',stroke='#c2ccd1',radius=16):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
def line(points,color,width=4):
    return f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"/>'
def dot(x,y,color):return f'<circle cx="{x}" cy="{y}" r="6" fill="{color}" stroke="white" stroke-width="2"/>'
def save(name,title,subtitle,parts,height=840):
    content=f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" role="img" aria-labelledby="title desc"><title id="title">{escape(title)}</title><desc id="desc">{escape(subtitle)}</desc><rect width="1200" height="{height}" fill="#fff9ed"/><g font-family="Arial, sans-serif">'
    content+=text(48,57,title,31)+text(48,94,subtitle,18,MUTED)+''.join(parts)
    content+=text(48,height-40,'goldi_v1 · Eigene schematische Illustration · kein erprobter Hardwareaufbau',16,MUTED)
    content+='</g></svg>'
    (OUT/name).write_text(content,encoding='utf-8')

# 1: Physical arrangement, with individual labeled header pins rather than invented hole numbers.
p=[]
for x in [80,510]:
    p+=[box(x,170,400,480,'#eff2ee'),line(f'{x+25},195 {x+375},195','#bd4542',3),line(f'{x+25},615 {x+375},615','#365c83',3)]
    for row in range(26):
        for col in range(24):
            cx=x+25+col*15;cy=225+row*14
            p.append(f'<circle cx="{cx}" cy="{cy}" r="2" fill="#b9c3c4"/>')
p+=[box(382,211,167,381,'#1b6354','#214839',5),box(405,229,122,74,'#c4cbd0','#64717a',3)]
p+=[text(466,258,'ESP32-S3',17,INK,'middle'),text(466,281,'N16R8',16,INK,'middle'),text(466,330,'DevKitC-1',17,'#ffffff','middle')]
left=['3V3','3V3','RST','4','5','6','7','15','16','17','18','8','3','46','9','10','11','12','13','14','5V','GND']
right=['GND','TX','RX','1','2','42','41','40','39','38','37','36','35','0','45','48','47','21','20','19','GND','GND']
for i,(a,b) in enumerate(zip(left,right)):
    y=264+i*14
    p+=[box(375,y-4,9,8,'#d7b765','#8d7029',1),box(548,y-4,9,8,'#d7b765','#8d7029',1),text(367,y+4,a,11,INK,'end'),text(568,y+4,b,11)]
p+=[box(432,572,68,31,'#ccd5da','#63717d',4),line('466,604 466,691 270,691','#526575',11),box(91,668,193,51),text(187,700,'USB vom Rechner',17,INK,'middle')]
p+=[box(762,251,365,167,'#fff6db','#d0b170'),text(785,284,'Nur USB einspeisen',23,GOLD),text(785,321,'Keine zusätzliche 5V-/3V3-Quelle.',17),text(785,353,'Pinreihen elektrisch trennen.',17),text(785,385,'GPIO-Aufdruck am Board prüfen.',17)]
p+=[text(91,148,'Steckbrett A',19),text(685,148,'Steckbrett B',19),text(80,755,'Anordnung symbolisch. Lochgruppen, Schienen und Boardgeometrie am eigenen Aufbau prüfen.',18)]
save('breadboard-01-basis.svg','1 · Grundaufbau für WLAN und Bluetooth','ESP32-S3-DevKitC-1 N16R8 · beide Pinreihen zugänglich · USB-Versorgung',p)

# 2: Explicit net diagram on a breadboard backdrop; no module footprint is asserted.
p=[box(48,145,1104,535,'#eef1ee')]
for x in range(72,1130,22):
    for y in range(169,664,22):p.append(f'<circle cx="{x}" cy="{y}" r="1.7" fill="#c6cfcb"/>')
p+=[box(90,198,330,414,'#1b6354','#214839'),text(120,236,'ESP32-S3 · Standard',23,'white'),text(120,267,'USB versorgt das DevKit',17,'white')]
p+=[box(795,198,325,414,'#dfe9f3','#6c8499'),text(820,236,'microSD · SPI-Breakout',22),text(820,267,'3,3 V Versorgung / Logik',17)]
nets=[('3V3','VCC / 3V3','#c63b39'),('GND','GND','#37434b'),('GPIO10','CS / SS','#c76a11'),('GPIO11','MOSI / DI','#237b4d'),('GPIO12','SCK / CLK','#2866bb'),('GPIO13','MISO / DO','#8146a8')]
for i,(a,b,c) in enumerate(nets):
    y=315+i*48
    p+=[text(120,y+6,a,21,'white'),text(840,y+6,b,21),line(f'420,{y} 795,{y}',c,5),dot(420,y,c),dot(795,y,c)]
p+=[text(70,722,'GPIO14 bleibt frei: direkt versorgtes SD-Modul hat keine schaltbare Versorgung.',19),text(70,756,'Leitungen kurz halten · SD-Pinreihenfolge symbolisch · Tabelle und Modulaufdruck sind maßgeblich.',17,MUTED)]
save('breadboard-02-sd.svg','2 · Sechs Leitungen für den SD-Speicher','Verdrahtung nach firmware/central/SDHardware.cpp · ausschließlich 3,3-V-kompatibles Modul',p)

# 3: Expansion boundaries, not an unimplemented ready-to-wire relay circuit.
p=[box(442,303,310,170,'#1b6354','#214839'),text(597,350,'Eigene Zentrale',26,'white','middle'),text(597,389,'USB + ESP32-S3 + SD',19,'white','middle'),text(597,427,'lokale Web-UI / Portal',18,'white','middle')]
cards=[(45,153,'BLE-Sensoren',['Temperatur · Feuchte · Kontakt','Unterstützte Vorlagen konfigurieren'],True),(815,153,'Victron / Telematik',['Unterstützte Energiedaten','Teltonika über separate Telematik'],True),(45,535,'Verdrahtete Eingänge',['Kontakt / Füllstand: Schutz + Anpassung','Eigener Treiber und Kalibrierung'],False),(815,535,'Relais / Beleuchtung',['3,3-V-Treiberinterface + Lastkreis','Eigene Firmware / UI erforderlich'],False)]
for x,y,title,rows,ready in cards:
    p+=[box(x,y,340,154,'#ffffff','#6b9b81' if ready else '#bd944f'),text(x+18,y+34,title,22),text(x+18,y+71,rows[0],15),text(x+18,y+99,rows[1],15),text(x+18,y+130,'Anbindung vorhanden*' if ready else 'Erweiterungsziel',16,'#2d714b' if ready else '#8b5a11')]
p+=[line('385,230 442,340','#6b9b81'),line('815,230 752,340','#6b9b81'),line('385,610 442,435','#bd944f'),line('815,610 752,435','#bd944f')]
p+=[text(48,744,'* Geräte- und Protokollunterstützung prüfen. Keine Batterie- oder Relais-Lastströme auf dem Breadboard.',17,MUTED)]
save('breadboard-03-erweiterungen.svg','3 · Individuell erweitern','Vorhandene Funk-/Serveranbindungen und eigene Hard-/Software-Erweiterungen getrennt planen',p)
print('Created three original SVG breadboard illustrations')
