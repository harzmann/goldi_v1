from pathlib import Path
import json,re,html,csv,shutil,hashlib,zipfile
import pymupdf
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A3,A4,landscape
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
O=Path(__file__).resolve().parents[1];R=O/'release';V=json.loads((O/'validation.json').read_text())
pdfmetrics.registerFont(TTFont('Arial','C:/Windows/Fonts/arial.ttf'));pdfmetrics.registerFont(TTFont('ArialBold','C:/Windows/Fonts/arialbd.ttf'))
pdfmetrics.registerFontFamily('Arial',normal='Arial',bold='ArialBold',italic='Arial',boldItalic='ArialBold')
INK=colors.HexColor('#243b50');ACCENT=colors.HexColor('#237c99');MUTED=colors.HexColor('#657789');PALE=colors.HexColor('#eef3f6')
def header(c,title,sub):
 c.setFillColor(INK);c.setFont('ArialBold',21);c.drawString(14*mm,278*mm,title);c.setFont('Arial',9);c.setFillColor(MUTED);c.drawString(14*mm,270*mm,sub)
def footer(c,page):
 c.setStrokeColor(colors.HexColor('#c8d2da'));c.line(14*mm,15*mm,406*mm,15*mm)
 c.setFont('Arial',7);c.setFillColor(MUTED);c.drawString(14*mm,10*mm,'G9 / C8 | Mechanischer Prototyp | Maße in mm | Physische Passprobe ausstehend');c.drawRightString(406*mm,10*mm,str(page))

# A3 assembly illustration, using the exact same meshes as the interactive scene.
c=canvas.Canvas(str(R/'G9_Explosionszeichnung_A3.pdf'),pagesize=landscape(A3));c.setTitle('GOLDI G9 - Explosionszeichnung')
header(c,'GOLDI Zentrale G9 | Explosionszeichnung','KF141R an der Front; verstärkte Wandung. Explosionsabstände zur Lesbarkeit überhöht.')
ix,iy,iw,ih=12*mm,30*mm,270*mm,270*850/1100*mm
c.drawImage(str(O/'output/Zentrale_G9_Explosionsansicht.png'),ix,iy,iw,ih)
anchors=json.loads((O/'output/explosion_anchors.json').read_text())
# Short numbered leaders, alternating left/right; labels remain in the legend.
offsets={1:(12,0),2:(12,7),3:(14,1),4:(15,3),5:(15,-3),6:(-15,5),7:(-20,-4),8:(-17,7),9:(-14,4),10:(16,-5)}
for a in anchors:
 x=ix+a['x']*iw;y=iy+(1-a['y'])*ih;dx,dy=offsets[a['number']];cx=x+dx*mm;cy=y+dy*mm
 c.setStrokeColor(ACCENT);c.setLineWidth(.8);c.line(x,y,cx,cy);c.setFillColor(colors.white);c.circle(cx,cy,3.2*mm,fill=1,stroke=1);c.setFillColor(INK);c.setFont('ArialBold',8);c.drawCentredString(cx,cy-2.7,str(a['number']))
c.drawImage(str(O/'output/Zentrale_G9_Zusammenbau.png'),290*mm,178*mm,115*mm,115*850/1100*mm)
c.setFillColor(INK);c.setFont('ArialBold',11);c.drawString(291*mm,170*mm,'Bauteile und Montagegruppen')
for i,a in enumerate(anchors):
 yy=(160-i*7.6)*mm;c.setFont('ArialBold',9);c.setFillColor(ACCENT);c.drawString(292*mm,yy,f"{a['number']:02d}");c.setFillColor(INK);c.setFont('Arial',9);c.drawString(301*mm,yy,a['label'])
c.setFont('Arial',8);c.setFillColor(MUTED)
for i,t in enumerate(['Körper 113 × 110 × 35,4 mm ohne Betätiger.','Zwei Druckteile; Displaytrichter im Oberteil integriert.','Links: B1 / B2 / rastender Hauptschalter.','SMD-LEDs rot / grün / gelb / weiß / blau.','Keine Schutzscheibe, Kappen oder Lichtleiter.']):c.drawString(291*mm,(48-i*5)*mm,t)
footer(c,1);c.save()

# Actual-size mounting template, generated from the same authoritative parameters.
par=json.loads((O/'parameters.json').read_text());mount=par['wall_mount'];pw,ph=A4
c=canvas.Canvas(str(R/'G9_VESA75_Bohrplan_1zu1.pdf'),pagesize=A4);c.setTitle('GOLDI G9 VESA75 Bohrplan 1:1')
c.setFillColor(INK);c.setFont('ArialBold',18);c.drawString(17*mm,278*mm,'G9 | VESA 75 × 75 mm')
c.setFont('Arial',9)
for i,s in enumerate(['Bohrschablone 1:1: mit 100 % ohne Seitenanpassung drucken.','Lochmitten prüfen; Bohrdurchmesser im Untergrund nach Befestigung wählen.','Gehäuse: Schlüssellöcher Ø8,8 / Schlitz 4,6 mm, Einhängeweg 7 mm.']):c.drawString(17*mm,(268-i*5)*mm,s)
ox,oy=48.5*mm,110*mm
def xy(x,y):return ox+x*mm,oy+(110-y)*mm
c.setLineWidth(.7);c.setStrokeColor(INK);c.roundRect(ox,oy,113*mm,110*mm,5*mm)
c.setFont('Arial',8);c.drawCentredString(105*mm,225*mm,'Hinten / USB-C-Einspeisung')
for x,y in mount['seated_screw_centres_xy_mm']:
 px,py=xy(x,y);c.circle(px,py,2.3*mm);c.circle(px,py-7*mm,4.4*mm);c.line(px-2.3*mm,py,px-2.3*mm,py-7*mm);c.line(px+2.3*mm,py,px+2.3*mm,py-7*mm)
 c.line(px-4*mm,py,px+4*mm,py);c.line(px,py-4*mm,px,py+4*mm)
 c.setFont('Arial',7);c.drawString(px+5*mm,py+3*mm,f'{x:g} / {y:g}')
def tick(x,y,vertical=False):
 if vertical:c.line(x-1.6*mm,y,x+1.6*mm,y)
 else:c.line(x,y-1.6*mm,x,y+1.6*mm)
x1,y1=xy(19,17.5);x2,y2=xy(94,92.5);dy=100*mm;dx=37*mm
c.line(x1,dy,x2,dy);tick(x1,dy);tick(x2,dy);c.setFont('ArialBold',10);c.drawCentredString((x1+x2)/2,dy-5*mm,'75 mm')
c.line(dx,y2,dx,y1);tick(dx,y2,True);tick(dx,y1,True);c.saveState();c.translate(dx-5*mm,(y1+y2)/2);c.rotate(90);c.drawCentredString(0,0,'75 mm');c.restoreState()
c.setFont('Arial',8)
for i,s in enumerate(['Schraubenmitten ab hinten links: X19/94 und Y17,5/92,5 mm.','M4 ISO 7380-1: Kopf-Ø ≤7,6 mm, Kopfhöhe ≤2,2 mm. Keine Senkköpfe.','Kopfunterseite 2,2–2,4 mm von Wand/Platte abstehen lassen.','Aufsetzen und 7 mm absenken; zum Abnehmen 7 mm anheben.','Platine bleibt eingebaut. THT-Überstand ≤2,5 mm; oben ≥10 mm Platz.','Druck, Passung und Traglast sind am Prototyp noch zu prüfen.']):c.drawString(17*mm,(82-i*5)*mm,s)
c.setStrokeColor(ACCENT);c.line(17*mm,36*mm,67*mm,36*mm);tick(17*mm,36*mm);tick(67*mm,36*mm)
c.setFont('ArialBold',9);c.drawString(17*mm,29*mm,'Kontrollmaß: genau 50 mm')
c.setFillColor(MUTED);c.setFont('Arial',7);c.drawString(17*mm,13*mm,'GOLDI G9 / C8 | Zentriertes Lochbild | Maße in mm | Ansicht von innen');c.save()

# Assembly guide, typeset from the maintained README.
ss=getSampleStyleSheet()
for name,size,lead in [('Body',9,11.5),('Head',13,17),('DocTitle',20,25),('Cell',8,10.5)]:ss.add(ParagraphStyle(name=name,fontName='ArialBold' if name in ['Head','DocTitle'] else 'Arial',fontSize=size,leading=lead,spaceAfter=6,spaceBefore=7 if name=='Head' else 0,keepWithNext=name in ['Head','DocTitle']))
def inline(t):return re.sub(r'`([^`]+)`',r'\1',html.escape(t))
story=[];para=[];table=[]
def flush():
 if para:story.append(Paragraph(inline(' '.join(para)),ss['Body']));para.clear()
def flush_table():
 if not table:return
 rows=[[Paragraph(inline(v.strip()),ss['Cell']) for v in x.strip('|').split('|')] for x in table if not re.match(r'^\|[\s:|\-]+\|$',x)]
 widths=[54*mm,15*mm,98*mm] if len(rows[0])==3 else None
 t=Table(rows,colWidths=widths,repeatRows=1,hAlign='LEFT');t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),PALE),('LINEBELOW',(0,0),(-1,0),.5,MUTED),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]));story.extend([t,Spacer(1,8)]);table.clear()
for line in (O/'README.md').read_text(encoding='utf-8').splitlines():
 if line.startswith('|'):flush();table.append(line);continue
 flush_table()
 if not line.strip():flush();continue
 if line.startswith('# '):flush();story.append(Paragraph(inline(line[2:]),ss['DocTitle']));continue
 if line.startswith('## '):flush();story.append(Paragraph(inline(line[3:]),ss['Head']));continue
 if line.startswith('- ') or re.match(r'^\d+\. ',line):flush();story.append(Paragraph(inline(line),ss['Body']));continue
 para.append(line)
flush();flush_table()
def foot(c,d):
 c.setFont('Arial',7);c.setFillColor(MUTED);c.drawString(21*mm,12*mm,'GOLDI G9 / C8 | Aufbauhinweise | Physisch noch nicht erprobt');c.drawRightString(189*mm,12*mm,str(d.page))
SimpleDocTemplate(str(R/'G9_Druck_und_Montage.pdf'),pagesize=A4,leftMargin=21*mm,rightMargin=21*mm,topMargin=20*mm,bottomMargin=23*mm,title='GOLDI G9 Druck- und Montagehinweise').build(story,onFirstPage=foot,onLaterPages=foot)

# Small, reproducible bill for enclosure purchasing/printing.
rows=[['G9_Unterschale.stl',1,'PETG','Drucken'],['G9_Oberteil_einteilig.stl',1,'PETG','Drucken'],['M3x25 Senkkopf 90deg D<=6mm',4,'Metall','Zukauf'],['M2x6 Kopf <=3.6mm',4,'Nylon','Zukauf'],['M4 ISO7380-1 Linsenkopf D<=7.6mm H<=2.2mm, Laenge nach Untergrund',4,'Metall','Optional Wand/Platte'],['Fuesse und Kabelbinder',1,'Kunststoff','Optional']]
with (R/'G9_Mechanik_BOM.csv').open('w',newline='',encoding='utf-8-sig') as f:w=csv.writer(f);w.writerow(['Teil','Menge','Material','Beschaffung']);w.writerows(rows)
for name in ['Zentrale_G9_Zusammenbau.png','Zentrale_G9_Explosionsansicht.png','Zentrale_G9_Offen.png','Zentrale_G9_LED_Seite.png','Zentrale_G9_Unterseite.png','Zentrale_G9_Unterschale_Innen.png','Zentrale_G9_Front.png','Zentrale_G9_Obere_Stirnseite.png']:shutil.copy2(O/'output'/name,R/name)
preview=O/'output/pdf_review';preview.mkdir(exist_ok=True)
pages=[]
for file in R.glob('*.pdf'):
 doc=pymupdf.open(file)
 for i,p in enumerate(doc):
  assert p.get_text().strip();p.get_pixmap(matrix=pymupdf.Matrix(1,1)).save(preview/f'{file.stem}_{i+1}.png')
 pages.append({'file':file.name,'pages':len(doc)})
print(json.dumps(pages,indent=2))
