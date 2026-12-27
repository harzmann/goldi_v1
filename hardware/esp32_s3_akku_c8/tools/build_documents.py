"""Build readable assembly documentation from the final native KiCad plots."""
from pathlib import Path
import re,html,json
import pymupdf as fitz
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4,landscape
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
O=Path(__file__).resolve().parents[1];R=O/'release'
pdfmetrics.registerFont(TTFont('Arial','C:/Windows/Fonts/arial.ttf'))
pdfmetrics.registerFont(TTFont('ArialBold','C:/Windows/Fonts/arialbd.ttf'))
pdfmetrics.registerFontFamily('Arial',normal='Arial',bold='ArialBold',italic='Arial',boldItalic='ArialBold')
ss=getSampleStyleSheet()
for name,size,lead in [('B',9,12),('H',13,17),('T',21,26),('Cell',8,10)]:
 ss.add(ParagraphStyle(name=name,fontName='ArialBold' if name in ['H','T'] else 'Arial',fontSize=size,leading=lead,spaceAfter=7,spaceBefore=10 if name=='H' else 0,keepWithNext=name in ['H','T']))
def inline(s):
 s=html.escape(s);s=re.sub(r'\[([^]]+)\]\((https?://[^)]+)\)',r'<link href="\2" color="#16445c">\1</link>',s)
 return re.sub(r'\*\*(.*?)\*\*',r'<b>\1</b>',s).replace('`','')
story=[];para=[];table=[]
def flush():
 if para:story.append(Paragraph(inline(' '.join(para)),ss['B']));para.clear()
def flush_table():
 if not table:return
 rows=[[Paragraph(inline(c.strip()),ss['Cell']) for c in r.strip('|').split('|')] for r in table if not re.match(r'^\|[\s:|\-]+\|$',r)]
 t=Table(rows,colWidths=[77*mm,22*mm,65*mm],repeatRows=1,hAlign='LEFT')
 t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e4edf1')),('VALIGN',(0,0),(-1,-1),'TOP'),('GRID',(0,0),(-1,-1),.3,colors.HexColor('#b8cbd3')),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]))
 story.extend([t,Spacer(1,8)]);table.clear()
for line in (O/'README.md').read_text(encoding='utf-8-sig').splitlines():
 if line.startswith('|'):flush();table.append(line);continue
 flush_table()
 if not line.strip():flush();continue
 if line.startswith('# '):flush();story.append(Paragraph(inline(line[2:]),ss['T']));continue
 if line.startswith('## '):flush();story.append(Paragraph(inline(line[3:]),ss['H']));continue
 if line.startswith('- '):flush();story.append(Paragraph('• '+inline(line[2:]),ss['B']));continue
 para.append(line)
flush();flush_table()
def footer(c,d):
 c.saveState();c.setFont('Arial',7);c.drawString(21*mm,12*mm,'C8 | Gerouteter Prototyp | Physisch noch nicht erprobt');c.drawRightString(189*mm,12*mm,str(d.page));c.restoreState()
SimpleDocTemplate(str(R/'Fertigungs_und_Aufbauhinweise_C8.pdf'),pagesize=A4,leftMargin=21*mm,rightMargin=21*mm,topMargin=20*mm,bottomMargin=23*mm,title='ESP32-S3 Akku-Traeger C8').build(story,onFirstPage=footer,onLaterPages=footer)
d=json.loads((O/'design.json').read_text(encoding='utf-8'));by={c['ref']:c for c in d['components']}
c=canvas.Canvas(str(R/'mechanik_1zu1_C8.pdf'),pagesize=landscape(A4));w,h=landscape(A4)
c.setFont('ArialBold',17);c.drawString(18*mm,h-18*mm,'C8 | Mechanische Passprobe 1:1')
c.setFont('Arial',9);c.drawString(18*mm,h-26*mm,'100 % drucken, keine Seitenanpassung. Kontrollmass zuerst mit Lineal pruefen.')
ox=18*mm;oy=49*mm
def xy(x,y):return ox+x*mm,oy+(90-y)*mm
c.rect(ox,oy,100*mm,90*mm);c.setFont('Arial',6)
import csv
with (R/'pad_net_map.csv').open(encoding='utf-8-sig',newline='') as f:pads=list(csv.DictReader(f))
for a in pads:
 if a['Ref'] not in ['J4','J5','J6','J2','J3','JP1','J7','J8','JP3','BT2','SW1','SW2','SW3']:continue
 x=float(a['X_mm_top_left']);y=float(a['Y_mm_top_left']);dr=float(a['Drill_mm'])
 px,py=xy(x,y);c.circle(px,py,max(.3,dr/2)*mm)
 if a['Pin']:c.drawString(px+1*mm,py+.5*mm,a['Pin'])
for x,y in [(3,3),(75,3),(3,87),(74.5,16)]:px,py=xy(x,y);c.circle(px,py,1.1*mm)
c.setDash(3,2)
for x,y,ww,hh in [(6.75,15.5,28,63),(37.25,21.25,35.5,35.5),(80.04,3.645,20.92,82.71),(45.05,79.58,33.02,13.60),(44.875,.875,13.85,15.95)]:
 px,py=xy(x,y+hh);c.rect(px,py,ww*mm,hh*mm)
c.setDash();c.setFont('Arial',9)
lines=['Traeger: 100 x 90 mm, FR4 1,6 mm, 2 Lagen.',
 'ESP-Sockel: 2 x 22, P2,54 mm, Reihe 25,5 mm.',
 'OLED: nominale Referenz 35,5 x 35,5 mm.',
 'OLED Pin 1: x51,19 / y23,70 mm.',
 'Nominale Sockelhoehe 8,5 mm; Modulboden 11,04 mm.',
 '',
 'BT2: MPD BH-18650-PC-E, verlaengerte Ausfuehrung.',
 'Koerper 82,71 x 20,92 mm; Hoehe 21,29 mm.',
 'Anschluesse 72,52 mm; Bohrung 1,7 mm.',
 'Halterbefestigung 55,63 mm; NPTH 3,2 mm.',
 'Geschuetzte Zelle maximal 70 mm lang.',
 'Plus oben, Minus unten.',
 'SD oben: J6 x51,80 / y9,00 mm, 180 Grad.',
 '',
 'Vier M2-Lochmitten ab oberem linken Eck:',
 '(3/3), (75/3), (3/87), (74,5/16) mm; Bohrung 2,2 mm.',
 'Unterseite wegen THT-Loetstellen freistellen.',
 'Keine Bauteile unter dem Akkuhalter.',
 '',
 'Vor Bestellung am konkreten Clone, Display und',
 'Akkuhalter pruefen. OLED-Lochbild vorerst weggelassen.']
for i,t in enumerate(lines):c.drawString(131*mm,h-(44+i*5)*mm,t)
c.line(131*mm,39*mm,181*mm,39*mm)
for x in [131,181]:c.line(x*mm,37*mm,x*mm,41*mm)
c.setFont('ArialBold',9);c.drawString(131*mm,31*mm,'Kontrollmass: genau 50 mm')
c.setFont('Arial',8);c.drawString(18*mm,22*mm,'Passprobe, keine Fertigungszeichnung. Leiterplattenfertigung nach Gerber_C8.zip.');c.save()

def native_document(filename,layers,title):
 doc=fitz.open()
 for layer in layers:
  src=fitz.open(R/'pcb_layers.pdf'/('esp32_akku_c8-'+layer+'.pdf'))
  page=doc.new_page(width=210*mm,height=297*mm)
  page.insert_text((15*mm,20*mm),title+' | '+layer,fontsize=15)
  page.show_pdf_page(fitz.Rect(15*mm,35*mm,195*mm,206*mm),src,0,clip=fitz.Rect(0,0,100*mm,95*mm))
  for i,t in enumerate(['Ansicht von oben. B.Cu ist nicht gespiegelt. Massstab 1,8:1.',
                       'Alle Bauteile oben. J8 durch JLCPCB; uebrige THT anschliessend von Hand.',
                       'Akkuwahl JP3: INT 1-3 + 2-4; EXT 3-5 + 4-6.',
                       'ESP und OLED gesteckt. Freien Antennenbereich erhalten.',
                       'C8: CAD geprueft, physisch noch nicht erprobt.']):
   page.insert_text((15*mm,(216+6*i)*mm),t,fontsize=9)
  src.close()
 doc.save(R/filename,garbage=4,deflate=True);doc.close()
native_document('Bestueckung_C8.pdf',['F_Fab','F_Silkscreen'],'C8 | Bestueckung')
native_document('Kupferlagen_C8.pdf',['F_Cu','B_Cu'],'C8 | Kupferlagen')
print('C8 build guide, mechanics and native assembly/copper PDFs created')
