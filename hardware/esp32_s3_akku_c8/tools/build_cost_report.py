"""Readable cost/stock report for the five-board Economy prototype order."""
from pathlib import Path
import json,html
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
O=Path(__file__).resolve().parents[1];R=O/'release';m=json.loads((R/'JLCPCB_Economy_5_Kosten.json').read_text());lo,hi=m['budget_total_before_shipping_tax_manual_parts_USD']
n=json.loads((R/'Neue_Bauteile_Pruefung_5.json').read_text(encoding='utf-8'))
fees=m['fees_usd'];rows=[['SMT-Bauteile inkl. Mehrmengen',f"{m['material_usd']:.2f}"],['Einrichten und Schablone',f"{fees['setup']+fees['stencil']:.2f}"],['17 kostenpflichtige Extended-Typen',f"{fees['extended_feeders']:.2f}"],['1300 SMT-Loetstellen',f"{fees['SMT_solder_joints']:.2f}"],['Bestaetigung der Bestueckungslage',f"{fees['placement_confirmation']:.2f}"],['Leiterplatten: Budget, kein Einzelangebot','2.00 - 5.00'],['Roentgenpruefung: Budget, siehe Hinweis','16.40 - 32.80'],['Summe fuer 5 Platinen',f'{lo:.2f} - {hi:.2f}'],['Je Platine',f'{lo/5:.2f} - {hi/5:.2f}']]
md='# JLCPCB Economy: C5, fünf Platinen\n\nStand '+m['checked_UTC'][:10]+'. Öffentliche Katalogkalkulation in USD; kein verbindliches Angebot, keine Bestellung und keine Bestandsreservierung.\n\n| Posten | USD für 5 Platinen |\n|---|---:|\n'+'\n'.join('| '+r[0]+' | '+r[1]+' |' for r in rows)+'\n\nAlle 43 SMT-Zeilen / 91 Platzierungen sind mit eindeutigen LCSC-Kennungen belegt und für fünf Platinen einschließlich angesetzter Mehrmengen verfügbar. 25 Basic-Zeilen, eine Preferred-Extended-Zeile ohne Rüstgebühr (BAT54C,215), 17 kostenpflichtige Extended-Zeilen.\n\n'
md+='Nicht enthalten: Versand, Umsatz-/Einfuhrsteuern, die 13 separat von Hand bestückten THT-Positionen, ESP- und OLED-Steckmodule, 18650, NTC/Kabel, microSD und Gehäuse.\n\n'
md+='Bei Röntgenprüfung wurden vier verdeckt gelötete IC-Typen mit je fünf Exemplaren budgetiert. Die Spanne bildet eine gemeinsame Preisstaffel für 20 Bauteile beziehungsweise getrennte Staffeln pro IC-Typ ab. Der Katalogwert xrayFlag=false ist keine Zusicherung gebührenfreier Prüfung. Leiterplattenpreis und tatsächlich berechnete Röntgenpositionen bleiben im JLC-Angebot zu bestätigen.\n\n'
md+='Die Bestellung sollte mit Gerber_C5.zip, JLCPCB_BOM_SMT.csv und JLCPCB_CPL_SMT.csv erfolgen: 100×90mm, 2 Lagen, 1,6mm, grün, 1oz, bleifreies HASL, nur TOP-SMT. THT-Bauteile einschließlich nicht reflowfestem Akkuhalter danach manuell montieren.\n\n'
md+='Kostenoptimierung: DFE201612E-R47M=P2 statt XFL4015; aktive, lieferbare PCA9536DGKR und RV3028-QC; Basic-Widerstände, Basic-Kondensatoren und farbige 0805-LEDs (vier Basic, eine Extended). NTC-Grenzen, Ladestrom und 5-V-Rückkopplung sind mit den neuen Werten neu berechnet. Neue Spulen-, LED- und Portbaustein-Footprints sind geroutet und geprüft.\n\n'
md+='Quellen: [JLC-PCBA-Gebühren](https://jlcpcb.com/help/article/pcb-assembly-price), [Preferred Extended](https://jlcpcb.com/help/article/pcb-assembly-faqs), [Leiterplatten-Einstiegspreis](https://jlcpcb.com/help/article/how-do-i-place-an-order). Einzelquellen stehen in der CSV und den JSON-Katalogabzügen unter references/jlc.\n'
md+='\n## Neue Bedienteile und farbige LEDs\n\n| Funktion | MPN / LCSC | Bedarf für 5 | JLC-Bestand | Montage |\n|---|---|---:|---:|---|\n'+'\n'.join(f"| {p['function']} | {p['MPN']} / {p['code']} | {p['needed_5']} | {p['stock']} | {p['assembly']} |" for p in n['parts'])+'\n\n'
md+='Die zehn Taster und fünf Hauptschalter haben einen reinen JLC-Katalogmaterialwert von 1,55 USD ohne Mehrmengen. Das ist kein Einzelteil-Kaufangebot: JLC liefert diese Katalogteile nicht lose aus. Für die vorgesehene Handbestückung bleibt der externe Teilekauf einschließlich Versand separat zu kalkulieren; er ist nicht in der oben genannten SMT-Summe enthalten.\n\n'
md+='Footprintkorrektur: SW1-Kontaktbohrungen von 1,0 auf 1,3 mm vergrößert, Padmitten und Routing unverändert. Tasterraster und acht eingebettete Bedienteil-/LED-Footprints gegen Zeichnungen bzw. Bibliothek geprüft. Blau C2293 bleibt Extended; der Katalog nennt KT-0805B, das verknüpfte PDF XL-0805QBC. Das 0805-Landpattern passt zur gezeigten Geometrie, die genaue Typzuordnung muss bei der Bestückungsfreigabe geklärt werden. Reale Passprobe ausstehend.\n'
(R/'JLCPCB_Economy_5_Kosten.md').write_text(md,encoding='utf-8')
pdfmetrics.registerFont(TTFont('Arial','C:/Windows/Fonts/arial.ttf'));pdfmetrics.registerFont(TTFont('ArialBold','C:/Windows/Fonts/arialbd.ttf'))
ss=getSampleStyleSheet();ss.add(ParagraphStyle(name='B',fontName='Arial',fontSize=9,leading=12,spaceAfter=8));ss.add(ParagraphStyle(name='H',fontName='ArialBold',fontSize=16,leading=20,spaceAfter=12));ss.add(ParagraphStyle(name='Cell',fontName='Arial',fontSize=7.5,leading=9.5));ss.add(ParagraphStyle(name='Small',fontName='Arial',fontSize=8,leading=10,spaceAfter=8))
story=[Paragraph('C5 | JLCPCB Economy, 5 Platinen',ss['H']),Paragraph('Stand '+m['checked_UTC'][:10]+' | USD | Katalogkalkulation, kein verbindliches Angebot.',ss['B'])]
def table(data,widths,repeat=1):
 t=Table([[Paragraph(html.escape(str(x)),ss['Cell']) for x in r] for r in data],colWidths=[v*mm for v in widths],repeatRows=repeat,hAlign='LEFT');t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#dce9ef')),('VALIGN',(0,0),(-1,-1),'TOP'),('GRID',(0,0),(-1,-1),.3,colors.HexColor('#b5c5ce')),('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4)]));return t
story.extend([table([['Posten','USD fuer 5 Platinen']]+rows,[126,42]),Spacer(1,12)])
for t in ['43 von 43 SMT-Zeilen und alle 91 Platzierungen sind eindeutig zugeordnet. Bestand ausreichend fuer fuenf Platinen einschliesslich angesetzter Mehrmengen. 25 Basic-Zeilen, eine gebuehrenfreie Preferred-Extended-Zeile und 17 kostenpflichtige Extended-Zeilen.',
 'Nicht enthalten: Versand, Steuern, Handbestueckungsteile und Arbeitszeit, ESP-/OLED-Module, Akku, NTC/Kabel, microSD und Gehaeuse. Kein Auftrag erteilt; Bestand nicht reserviert.',
 'Roentgenbudget fuer BQ24074, TPS63802, MAX17048 und RV3028: insgesamt20 Bauteile. Die Spanne beruecksichtigt gemeinsame bzw. getrennte Preisstaffelung. Ob und welche ICs berechnet werden, ist erst im Bestellangebot bestaetigt. xrayFlag=false im Katalog wurde nicht als Gebuehrenbefreiung interpretiert.',
 'Die wichtigsten Einsparungen sind die von TI empfohlene Murata-Spule, Basic-Widerstandswerte, Basic-Kondensatoren und fuenf farbige 0805-LEDs (vier Basic, eine Extended). Die neuen Footprints sind in C5 enthalten.',
 'Alle Bauteile oben. 13 THT-Positionen anschliessend selbst bestuecken; insbesondere den 18650-Halter erst nach dem Reflow montieren. Der reale Aufbau ist noch nicht erprobt.']:
 story.append(Paragraph(t,ss['B']))
story.append(Paragraph('Quellen: <link href="https://jlcpcb.com/help/article/pcb-assembly-price" color="#16445c">JLC-PCBA-Gebuehren</link>, <link href="https://jlcpcb.com/help/article/pcb-assembly-faqs" color="#16445c">Preferred Extended</link>, <link href="https://jlcpcb.com/help/article/how-do-i-place-an-order" color="#16445c">PCB-Einstiegspreis</link>. Detailkatalog und CSV liegen bei.',ss['Small']))
story.extend([PageBreak(),Paragraph('Neue Bedienteile und farbige LEDs',ss['H']),Paragraph('Erneute Pruefung am '+n['checked_UTC'][:10]+'. Oeffentliche JLC-Katalogbestaende, nicht reserviert. Bedarf ohne Ersatzteile; SMT-Mindest- und Verlustmengen sind im Gesamtmodell beruecksichtigt.',ss['Small'])])
data=[['Funktion','MPN / LCSC','Bedarf 5','Bestand','Montage','Bibliothek']]
for p in n['parts']:data.append([p['function'],p['MPN']+' / '+p['code'],p['needed_5'],p['stock'],p['assembly'],p['library']])
story.extend([table(data,[29,49,13,25,24,28]),Spacer(1,12)])
for text in ['Taster TC-6615-9.5-260G: Signalraster4,5mm, mechanisch7,0mm, Reihenversatz2,5mm; Bohrungen1,0 bzw.1,3mm. Schalter PS-22F02LA: Kontaktraster3,2x3,0mm, mechanische Bohrungen1,6mm. Die sechs Kontaktbohrungen wurden von1,0 auf1,3mm fuer Einsteckspiel der flachen Kontaktzungen vergroessert. Padgroesse1,8mm und Routing bleiben unveraendert. Neue Bohrdaten liegen bei.',
 'Alle acht eingebetteten Footprints SW1/SW2/SW3 und D3 bis D7 stimmen hinsichtlich Padpositionen, -groessen und Bohrungen mit der lokalen Bibliothek ueberein. Vier LED-Typen sind Basic, Blau C2293 ist Extended und verursacht im Kostenmodell3,07USD Ruestkosten fuer den gesamten Auftrag.',
 'Offene Dokumentzuordnung: Blau C2293 wird als KT-0805B gefuehrt, das aktuelle verknuepfte PDF nennt XL-0805QBC. Das generische0805-Landpattern ist mit der gezeigten Geometrie kompatibel; eine identische Herstellerspezifikation ist nicht abschliessend belegt. Herstellerrolle und Kathodenrichtung vor Bestueckungsfreigabe abgleichen. Reale Passprobe und LED-Helligkeit sind noch zu pruefen.',
 'Zehn Taster plus fuenf Hauptschalter: reiner JLC-Katalogmaterialwert1,55USD ohne Mehrmengen. Kein loses Einzelteilangebot: JLC-Teile bleiben fuer PCBA im Teilelager und werden nicht separat verschickt. Die Bedienteile bleiben Hand-THT. Externer Kaufpreis, Versand und die uebrigen THT-Teile sind separat und nicht in der SMT-Kostensumme enthalten.',
 'Die sieben aktuellen Datenblaetter samt Pruefsummen liegen unter references/recheck_2026-12-25. Die CSV Neue_Bauteile_Verfuegbarkeit_5 enthaelt Einzelquellen und Abfragezeitpunkte. Taster-/Schalterkataloge beschreiben THT, keine automatische SMT-Bestueckung.']:
 story.append(Paragraph(text,ss['B']))
story.extend([PageBreak(),Paragraph('Teilezuordnung und Bestandspruefung',ss['H']),Paragraph('Bedarf = bestueckte Menge fuer 5 Platinen; Kauf = geschaetzte Menge inklusive Katalog-Verlustmenge und Mindestmengen. Einzelpreise gelten fuer die angesetzte Kaufstaffel. CSV enthaelt alle Einzelkosten und Quellenlinks.',ss['Small'])])
data=[['LCSC','Positionen','Herstellerteilenummer','Bedarf / Kauf','Bestand','USD / Stk.']]
for x in m['lines']:
 data.append([x['code'],x['refs'].replace(',',', '),x['MPN'],f"{x['placed']} / {x['purchase_estimate']}",str(x['stock']),f"{x['unit_usd_at_purchase_tier']:.4f}"])
story.append(table(data,[21,35,57,18,20,17]))
def footer(c,d):c.setFont('Arial',7);c.drawString(20*mm,12*mm,'C5 | Keine Bestellung / keine Bestandsreservierung');c.drawRightString(190*mm,12*mm,str(d.page))
SimpleDocTemplate(str(R/'JLCPCB_Economy_5_Kosten.pdf'),pagesize=A4,leftMargin=20*mm,rightMargin=20*mm,topMargin=18*mm,bottomMargin=20*mm).build(story,onFirstPage=footer,onLaterPages=footer)
print('Created cost report PDF and Markdown')
