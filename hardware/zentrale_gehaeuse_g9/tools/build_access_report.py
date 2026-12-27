"""Compact geometry review; all limitations follow the measured/source inputs."""
from pathlib import Path
import json
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,Image
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
O=Path(__file__).resolve().parents[1];R=O/'release';a=json.loads((O/'terminal_access_validation.json').read_text())
pdfmetrics.registerFont(TTFont('Arial','C:/Windows/Fonts/arial.ttf'));pdfmetrics.registerFont(TTFont('ArialBold','C:/Windows/Fonts/arialbd.ttf'));pdfmetrics.registerFontFamily('Arial',normal='Arial',bold='ArialBold',italic='Arial',boldItalic='ArialBold')
s=getSampleStyleSheet()
for name,size,lead in [('T',19,24),('H',12,16),('B',9,12),('C',8,10)]:s.add(ParagraphStyle(name=name,fontName='ArialBold' if name in ['T','H'] else 'Arial',fontSize=size,leading=lead,spaceAfter=7,spaceBefore=7 if name=='H' else 0))
p=lambda t,style='B':Paragraph(t,s[style])
rows=[['Prüfpunkt','Ergebnis im CAD'],['Obere Stirnöffnung','36,5 × 13,8 mm statt 36,5 × 15 mm. Unterkante Z7,1; Oberkante Z20,9 mm. 0,6 mm Reserve über der angenommenen Akkukabelhülle.'],['Klemmblock','Alle zwölf geraden Werkzeugzugänge frei. Schaft Ø3 mm × 40 mm; Griff Ø14 mm außerhalb des Gehäuses. Vorgesehene Schlitzklinge 2,0 × 0,4 mm, breite Kante senkrecht.'],['ESP-USB-Buchsen','Beide Buchsen mit dem unten genannten gewöhnlichen USB-A/C-Referenzkabel im nominalen Modell frei erreichbar. Ausschnitt unverändert 27,5 × 10,4 mm.']]
t=Table([[p(x,'C') for x in row] for row in rows],colWidths=[40*mm,132*mm]);t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8eff3')),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,0),(-1,0),.5,colors.gray)]))
imgs=Table([[Image(str(O/'output/Zentrale_G9_Obere_Stirnseite.png'),width=84*mm,height=84*850/1100*mm),Image(str(O/'output/Zentrale_G9_Front.png'),width=84*mm,height=84*850/1100*mm)]],colWidths=[86*mm,86*mm])
story=[p('G9 | Öffnungen und Werkzeugzugang','T'),p('Gehäuse geändert; Trägerplatine C8, Routing und Bestückung unverändert.'),t,Spacer(1,7),imgs,p('USB-Referenz und Rücksprung','H'),p('Same Sky CBL-UA-UC-1, Herstellerblatt vom 12.09.2024, Blatt 2: USB-C-Überformung maximal 12,4 × 6,6 mm, Überformung einschließlich Zugentlastung 31 ±0,5 mm, Kabel-Ø maximal 5,65 mm. Im Modell liegen die Buchsen 21 mm hinter der äußeren Vorderwand; rund 10 mm der Überformung/Zugentlastung ragen heraus. Es ist kein Stecker mit verlängertem Metallteil erforderlich. Sehr kurze, überbreite und abgewinkelte Gehäuse sind nicht pauschal abgedeckt.'),p('Grenzen der Prüfung','H'),p('Die KEFA-Zeichnung bemaßt die einzelnen Entriegelungsmitten und den Betätigungshub nicht vollständig. Die Werkzeugprüfung verwendet eine nominale Betätigungshöhe und bestätigt den freien Zugang durch das Gehäuse. Passende Klinge, Hub und Betätigungskraft müssen am realen Klemmblock geprüft werden. Auch die USB-Positionen des konkreten ESP-Clones sind noch nicht vermessen. Kein physischer Montage- oder Funktionstest ist erfolgt.'),p('Quellen: <link href="https://www.sameskydevices.com/product/resource/cbl-ua-uc-1.pdf" color="#237c99">Same Sky CBL-UA-UC-1</link>; <link href="https://www.lcsc.com/datasheet/lcsc_datasheet_2303171000_Cixi-Kefa-Elec-KF141R-2-54-12P_C475133.pdf" color="#237c99">KEFA KF141R-2.54</link>. Prüfwerte: terminal_access_validation.json.','C')]
SimpleDocTemplate(str(R/'G9_Zugangspruefung.pdf'),pagesize=A4,leftMargin=19*mm,rightMargin=19*mm,topMargin=17*mm,bottomMargin=18*mm,title='GOLDI G9 Zugangsprüfung').build(story)
print('G9 access report created')
