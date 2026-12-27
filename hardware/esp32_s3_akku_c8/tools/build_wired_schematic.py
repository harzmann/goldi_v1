"""One-sheet A3 circuit drawing with real local wiring; identical PCB netlist.
Layout coordinates use 1.27mm grid; UUIDs and PCB paths remain stable.
"""
from pathlib import Path
import json,uuid,collections
O=Path(__file__).resolve().parents[1];C=O/'cad';d=json.loads((O/'design.json').read_text(encoding='utf-8'));cs=d['components'];by={c['ref']:c for c in cs}
uid=lambda s:str(uuid.uuid5(uuid.NAMESPACE_URL,'goldi/c5/'+s));root=uid('root');q=lambda x:json.dumps(str(x),ensure_ascii=False)
SCALE=.8
def mm(x):return round(x*1.27*SCALE,6)
libs=[];body=[];parts={};points={};segments=[];power_count=0;labels=[]
def text(s,x,y,size=1):body.append(f'(text {q(s)} (at {mm(x)} {mm(y)} 0) (effects (font (size {size} {size})) (justify left)) (uuid {uid("text"+s+str(x)+str(y))}))')
def stroke(pts,width=.2):return '(polyline (pts '+' '.join(f'(xy {mm(x)} {mm(y)})' for x,y in pts)+f') (stroke (width {width}) (type default)) (fill (type none)))'
def divider(title,x0,x1,y):
 text(title,x0,y-2,1.3);body.append(f'(polyline (pts (xy {mm(x0)} {mm(y)}) (xy {mm(x1)} {mm(y)})) (stroke (width .15) (type default)) (uuid {uid(title+"rule")}))')
def local(net,pt,angle=0):
 x,y=pt;labels.append((net,pt))
 tag='global_label';shape='(shape passive)'
 body.append(f'({tag} {q(net)} {shape} (at {mm(x)} {mm(y)} {angle}) (effects (font (size .95 .95)) (justify left bottom)) (uuid {uid("label"+net+str(pt)+str(angle))}))')
def wire(net,pts):
 for a,b in zip(pts,pts[1:]):
  a=tuple(round(v*SCALE)/SCALE for v in a);b=tuple(round(v*SCALE)/SCALE for v in b)
  if a==b:continue
  if a[0]!=b[0] and a[1]!=b[1]:
   wire(net,[a,(b[0],a[1]),b]);continue
  if (net,a,b) not in segments and (net,b,a) not in segments:segments.append((net,a,b))
def P(ref,pin):return points[ref,str(pin)][0]
def N(ref,pin):return by[ref]['pins'][str(pin)]
def link(a,b,via=()):
 net=N(*a);assert net==N(*b),(a,b,net,N(*b));wire(net,[P(*a),*via,P(*b)])
def branch(net,terminals,y):
 ps=[P(*p) for p in terminals];assert all(N(*p)==net for p in terminals)
 for p in ps:wire(net,[p,(p[0],y)])
 wire(net,[(min(p[0] for p in ps),y),(max(p[0] for p in ps),y)]);return min(p[0] for p in ps),y
def endlabel(ref,pin,dx=0,dy=0):
 p=P(ref,pin);e=(p[0]+dx,p[1]+dy);wire(N(ref,pin),[p,e]);local(N(ref,pin),e,90 if dy and not dx else 0)
def ground(pt):
 global power_count
 power_count+=1;x,y=pt;ref=f'#PWR{power_count:03}';sid=uid(ref)
 body.append(f'(symbol (lib_id "C8:GND") (at {mm(x)} {mm(y)} 0) (unit 1) (in_bom no) (on_board no) (dnp no) (uuid {sid}) (property "Reference" {q(ref)} (at {mm(x)} {mm(y)} 0) (effects (font (size 1 1)) hide)) (property "Value" "GND" (at {mm(x)} {mm(y+3)} 0) (effects (font (size .9 .9)))) (instances (project "esp32_akku_c8" (path {q("/"+root)} (reference {q(ref)}) (unit 1)))))')
def gnd(ref,pin,dy=3,dx=0):
 assert N(ref,pin)=='GND';a=P(ref,pin);b=(a[0]+dx,a[1]+dy);wire('GND',[a,(b[0],a[1]),b]);ground(b)
def chip(ref,x,y,w,h,layout):
 assert ref not in parts;c=by[ref];pin_defs={}
 for side,items in layout.items():
  for num,off in items:
   if side=='L':xx=-w/2-3;yy=off;angle=0
   elif side=='R':xx=w/2+3;yy=off;angle=180
   elif side=='T':xx=off;yy=-h/2-3;angle=270
   else:xx=off;yy=h/2+3;angle=90
   pin_defs[str(num)]=(xx,yy,angle)
 assert set(pin_defs)==set(c['pins']),(ref,set(pin_defs)^set(c['pins']))
 graphic=f'(rectangle (start {mm(-w/2)} {mm(h/2)}) (end {mm(w/2)} {mm(-h/2)}) (stroke (width .2) (type default)) (fill (type background)))'
 place(c,x,y,pin_defs,graphic,h)
def passive(ref,x,y,vertical=False,flip=False):
 c=by[ref];nums=list(c['pins']);assert len(nums)==2,ref
 defs={nums[0]:(0,-4,270),nums[1]:(0,4,90)} if vertical else {nums[0]:(-4,0,0),nums[1]:(4,0,180)}
 if flip:defs={nums[0]:defs[nums[1]],nums[1]:defs[nums[0]]}
 if vertical:
  graphic=f'(rectangle (start {mm(-.65)} {mm(1.5)}) (end {mm(.65)} {mm(-1.5)}) (stroke (width .2) (type default)) (fill (type none)))'
  if ref.startswith('C'):graphic=stroke([(-1.6,-.4),(1.6,-.4)])+stroke([(-1.6,.4),(1.6,.4)])+stroke([(0,-1.5),(0,-.4)])+stroke([(0,.4),(0,1.5)])
  elif ref.startswith('D'):graphic=stroke([(-1,-1),(1,-1)])+stroke([(-1,1),(0,-1),(1,1),(-1,1)])+stroke([(0,-1.5),(0,-1)])+stroke([(0,1),(0,1.5)])
  elif ref.startswith('L'):graphic=stroke([(0,-1.5),(0,-1),(-.8,-.6),(0,-.2),(-.8,.2),(0,.6),(-.8,1),(0,1),(0,1.5)])
 else:
  graphic=f'(rectangle (start {mm(-1.5)} {mm(.65)}) (end {mm(1.5)} {mm(-.65)}) (stroke (width .2) (type default)) (fill (type none)))'
  if ref.startswith('SW'):graphic=stroke([(-1.5,0),(-1,0),(1,-1)])+stroke([(1,0),(1.5,0)])
  if ref.startswith('BT'):
   long=.4 if flip else -.4;short=-long
   graphic=stroke([(long,-1.7),(long,1.7)])+stroke([(short,-.9),(short,.9)])+stroke([(-1.5,0),(-.4,0)])+stroke([(.4,0),(1.5,0)])
  if ref.startswith('JP'):
   graphic=''.join(f'(circle (center {mm(xx)} 0) (radius {mm(.5)}) (stroke (width .2) (type default)) (fill (type none)))' for xx in [-1,1])
 place(c,x,y,defs,graphic,0,vertical)
def place(c,x,y,defs,graphic,h,vertical=False):
 ref=c['ref'];pins=[];parts[ref]=(x,y)
 for num,(px,py,a) in defs.items():
  simple=len(c['pins'])==2 and ref.startswith(('R','C','F','L','SW','D','BT'));name='~' if simple else c['names'].get(num,num)
  hide='hide' if ref=='J1' and num in ['A9','B4','B9','A1','A12','B1','B12'] else ''
  if ref=='J1' and num=='A4':name='VBUS'
  if ref=='J1' and num=='S1':name='GND/SHIELD'
  pins.append(f'(pin {c["types"].get(num,"passive")} line (at {mm(px)} {mm(-py)} {a}) (length {mm(2.5 if simple else 3)}) {hide} (name {q(name)} (effects (font (size .9 .9)))) (number {q(num)} (effects (font (size .8 .8)))))')
  points[ref,num]=(((round(x*SCALE)+round(px*SCALE))/SCALE,(round(y*SCALE)+round(py*SCALE))/SCALE),a)
  if c['pins'][num] is None:body.append(f'(no_connect (at {mm(points[ref,num][0][0])} {mm(points[ref,num][0][1])}) (uuid {uid(ref+num+"nc")}))')
 lib='C8:'+ref
 libs.append(f'(symbol {q(lib)} (pin_names (offset .508)) (in_bom yes) (on_board yes) (property "Reference" {q(ref)} (at 0 0 0) (effects (font (size 1 1)))) (property "Value" {q(c["value"])} (at 0 0 0) (effects (font (size 1 1)))) (symbol {q(ref+"_0_1")} {graphic}) (symbol {q(ref+"_1_1")} {" ".join(pins)}))')
 value=c['value']
 if ref.startswith('C'):value=value.replace(' X7R','').replace(' X5R','').replace(' C0G','')
 if ref=='J4':value='ESP LEFT'
 if ref=='J5':value='ESP RIGHT'
 if vertical:rx,ry=x+2.5,y-1.5;vx,vy=x+2.5,y+.7;justify='(justify left)'
 else:rx,ry=x,y-h/2-3.4;vx,vy=x,y-h/2-1.5;justify=''
 if vertical and x>=315:rx=vx=x-2.5;justify='(justify right)'
 if ref=='U6':rx=vx=306;ry=155.8;vy=157.8
 if ref=='U8':rx=vx=x-6
 if ref=='R31':rx=vx=x-2.5;ry=y-4;justify='(justify right)'
 body.append(f'(symbol (lib_id {q(lib)}) (at {mm(x)} {mm(y)} 0) (unit 1) (in_bom yes) (on_board yes) (dnp {"yes" if c.get("dnp") else "no"}) (uuid {uid(ref)}) (property "Reference" {q(ref)} (at {mm(rx)} {mm(ry)} 0) (effects (font (size 1 1)) {justify})) (property "Value" {q(value)} (at {mm(vx)} {mm(vy)} 0) (effects (font (size .9 .9)) {justify})) (property "Footprint" {q(c["footprint"])} (at {mm(x)} {mm(y)} 0) (effects (font (size 1 1)) hide)) (instances (project "esp32_akku_c8" (path {q("/"+root)} (reference {q(ref)}) (unit 1)))))')

text('ESP32-S3 AKKU / C8 / 100 x 90 mm / gestecktes DevKit und OLED',9,6,1.2)
for title,x0,x1,y in [('01  USB-C / Power-Path-Lader / geschuetzte 18650',8,110,14),('02  5-V-Wandler / 3,3-V-Peripherie',118,219,14),('04  microSD / SPI / schaltbare Versorgung',226,323,14),('03  ESP32-S3 / 2 x 22 Pins / 25,5 mm',118,219,112),('05  OLED / Versorgung und Steckerpolung',226,323,101),('06  RTC / CR1220 / Ladezustandsmessung',226,323,154),('07  NTC-Fenster / Laden nur bei ca. 6 bis 38 Grad C',8,110,112)]:divider(title,x0,x1,y)

# 01 USB and charger. USB contacts of the same supply are stacked.
chip('J1',19,38,14,24,{'L':[(p,o) for p,o in zip(['A6','A7','A8','B6','B7','B8'],[-5,-3,-1,1,3,5])],'R':[(p,-8) for p in ['A4','A9','B4','B9']]+[('A5',0),('B5',5)],'B':[(p,0) for p in ['A1','A12','B1','B12','S1']]})

passive('F1',45,30);passive('R1',37,56,True);passive('R2',30,56,True)
for p in ['A4','A9','B4','B9']:link(('J1',p),('F1','1'),[(34,30)])

gnd('J1','S1',4)
link(('J1','A5'),('R1','1'),[(37,38)]);link(('J1','B5'),('R2','1'),[(30,43)])
pt=branch('GND',[('R1','2'),('R2','2')],63);ground(pt)
chip('U1',76,47,24,24,{'L':[('13',-10),('6',8),('4',4),('1',10)],'R':[('10',-10),('11',-8),('2',-2),('3',0),('7',6),('9',8),('15',10)],'B':[('16',-8),('12',-4),('14',0),('5',4),('8',7),('17',10)]})
passive('D1',40,41,True);passive('C1',52,41,True)
link(('F1','2'),('U1','13'),[(57,30),(57,37)])
branch('USB_FUSED',[('D1','1'),('C1','1'),('U1','13')],37);local('USB_FUSED',(48,37))
pt=branch('GND',[('D1','2'),('C1','2')],46);ground(pt)
for ref,x in [('R3',64),('R4',75),('R5',86)]:passive(ref,x,70,True)
link(('U1','16'),('R3','1'),[(68,64),(64,64)])
link(('U1','12'),('R4','1'),[(72,64),(75,64)])
link(('U1','14'),('R5','1'),[(76,64),(86,64)])
passive('R32',53,68,True);link(('U1','1'),('R32','1'),[(53,57)])
branch('GND',[('R3','2'),('R4','2'),('R5','2'),('R32','2')],78);ground((93,78))
branch('GND',[('U1','5'),('U1','8'),('U1','17')],63)
wire('GND',[(86,63),(93,63),(93,78),(86,78)])
passive('C3',102,26,True)
link(('U1','10'),('U1','11'),[(96,37),(96,39)]);link(('U1','10'),('C3','1'),[(107,37),(107,22)])
local('VSYS',(99,37));gnd('C3','2')
link(('U1','2'),('U1','3'),[(94,45),(94,47)]);endlabel('U1','2',10)
endlabel('U1','4',-9);endlabel('U1','6',-10);endlabel('U1','7',10);endlabel('U1','9',10)
chip('J2',18,76,14,6,{'R':[('1',-1),('2',1)]})
passive('F2',34,75);passive('C2',47,79,True)
endlabel('J2','1',0,-3);endlabel('F2','1',0,3);link(('F2','2'),('C2','1'));local('VBAT',(42,75));gnd('J2','2');gnd('C2','2')
passive('JP1',25,88);passive('R6',36,94,True)
endlabel('JP1','1',-7);link(('JP1','2'),('R6','1'),[(36,88)]);local('USB_500_SEL',(36,88));gnd('R6','2')
for ref,x in [('R7',64),('R8',88)]:passive(ref,x,93,True);endlabel(ref,'1',0,-4);endlabel(ref,'2',0,4)
text('JP1 offen: 100 mA; geschlossen: 500 mA an geeigneter USB-Quelle.',9,105,.95)
text('USB-C J1 laedt; ESP unveraendert. Akkuwahl: JP3 (unten).',9,108,.95)

# 02 Converter, capacitor banks, feedback and peripheral LDO.
chip('U2',158,44,20,22,{'L':[('10',-8),('1',0),('2',6),('3',8)],'R':[('9',-6),('7',0),('6',6),('4',10)],'B':[('8',0),('5',6)]})
passive('C4',123,28,True);passive('C5',134,28,True)
pt=branch('VSYS',[('C4','1'),('C5','1')],23);local('VSYS',pt)
link(('U2','10'),('C5','1'),[(140,36),(140,23),(134,23)])
pt=branch('GND',[('C4','2'),('C5','2')],35);ground(pt)
link(('U2','2'),('U2','3'),[(140,50),(140,52)]);gnd('U2','3',4,-5);gnd('U2','8',3)
passive('L1',181,41,True)
link(('U2','9'),('L1','1'),[(181,38)]);link(('U2','7'),('L1','2'),[(181,44)])
for ref,x in [('C6',183),('C7',194),('C17',205)]:passive(ref,x,56,True)
branch('ESP_5V',[('U2','6'),('C6','1'),('C7','1'),('C17','1')],50);local('ESP_5V',(203,50))
pt=branch('GND',[('C6','2'),('C7','2'),('C17','2')],64);ground(pt)
passive('R9',201,74,True);passive('R10',201,86,True)
link(('U2','6'),('R9','1'),[(215,50),(215,70)]);link(('R9','2'),('R10','1'))
link(('U2','4'),('R10','1'),[(174,54),(174,80),(201,80)]);gnd('R10','2');local('FB',(195,80))
chip('SW1',130,67,14,8,{'L':[('1',-2),('3',2)],'R':[('2',0)],'T':[('4',-4),('5',0),('6',4)]})
passive('R11',144,79,True)
link(('SW1','2'),('R11','1'),[(144,67)]);local('SYS_EN',(144,67));endlabel('U2','1',-10)
endlabel('SW1','1',-3);gnd('SW1','3');gnd('R11','2')
chip('U7',164,81,18,12,{'L':[('1',-2),('3',2)],'R':[('5',0),('4',4)],'B':[('2',0)]})
passive('C18',152,95,True);passive('C19',184,91,True)
link(('U7','1'),('U7','3'),[(149,79),(149,83)])
link(('U7','1'),('C18','1'),[(149,79),(149,91)]);local('ESP_5V',(149,79))
link(('U7','5'),('C19','1'),[(184,81)]);local('3V3',(182,81))
pt=branch('GND',[('U7','2'),('C18','2'),('C19','2')],102);ground(pt)
text('5,0 V zum DevKit-Vin; 3,3 V nur fuer die Traeger-Peripherie.',119,107,.95)

# 03 DevKit pin headers, buttons and I2C pullups.
chip('J4',145,154,16,48,{'L':[(str(i),-21+(i-1)*2) for i in range(1,23)]})
chip('J5',195,154,16,48,{'R':[(str(i),-21+(i-1)*2) for i in range(1,23)]})
passive('C8',127,187,True);link(('J4','21'),('C8','1'),[(127,173)])
pt=branch('GND',[('J4','22'),('C8','2')],195);ground(pt);local('ESP_5V',(127,173))
gnd('J5','1',4,7);pt=branch('GND',[('J5','21'),('J5','22')],178);ground(pt)
for ref,x in [('R12',143),('R13',165),('C9',185),('R14',201),('R15',214)]:passive(ref,x,193,True)
pt=branch('3V3',[(r,'1') for r in ['R12','R13','C9','R14','R15']],185);local('3V3',pt)
passive('SW2',143,206);passive('SW3',165,206)
link(('R12','2'),('SW2','1'),[(143,200),(139,200)]);local('B1_N',(139,200))
link(('R13','2'),('SW3','1'),[(165,200),(161,200)]);local('B2_N',(161,200))
gnd('SW2','2');gnd('SW3','2');gnd('C9','2');endlabel('R14','2',0,5);endlabel('R15','2',0,5)
text('GPIO35/36/37: Octal-PSRAM; USB19/20 und Strapping-Pins frei.',119,216,.95)

# 04 SD supply, pullup bank and SPI series resistors.
chip('U3',243,32,16,14,{'L':[('1',-4),('3',2)],'R':[('5',-4),('6',-2),('4',4)],'B':[('2',0)]})
chip('J6',308,57,20,42,{'L':[('1',-15),('2',-9),('3',-3),('5',3),('7',9),('8',15)],'R':[('9',-3),('10',3)],'T':[('4',0)],'B':[('6',-2),('11',2)]})
endlabel('U3','1',-5);endlabel('U3','3',-5);gnd('U3','2')
for ref,x in [('R17',290),('R18',283),('R19',276),('R21',269),('R20',262)]:passive(ref,x,33,True)
branch('SD_3V3',[(r,'1') for r in ['R17','R18','R19','R20','R21']]+[('J6','4')],22)
link(('U3','5'),('U3','6'))
link(('U3','5'),('J6','4'),[(260,28),(260,22),(308,22)]);local('SD_3V3',(270,22))
for ref,p in [('R17','1'),('R18','2'),('R19','3'),('R21','7'),('R20','8')]:
 a=P(ref,'2');b=P('J6',p);link((ref,'2'),('J6',p),[(a[0],b[1])])
for ref,p,y in [('R24','2',48),('R23','3',54),('R22','5',60)]:passive(ref,252,y);link((ref,'2'),('J6',p));endlabel(ref,'1',-16)
endlabel('J6','7',-58)
pt=branch('GND',[('J6','6'),('J6','11')],86);ground(pt)
passive('R16',241,82,True);endlabel('R16','1',0,-4)
for ref,x in [('C10',258),('C11',273)]:passive(ref,x,82,True)
pt=branch('SD_3V3',[('C10','1'),('C11','1')],75);local('SD_3V3',pt)
pt=branch('GND',[('R16','2'),('C10','2'),('C11','2')],90);ground(pt)
text('Vor SD-Aus: flush/unmount; SPI-Ausgaenge LOW, MISO ohne Pull-up.',227,96,.9)

# 05 OLED: supply switch, polarity selection and connector wires.
chip('U4',241,117,16,14,{'L':[('1',-4),('3',2)],'R':[('5',-4),('6',-2),('4',4)],'B':[('2',0)]})
chip('JP2',303,116,14,12,{'L':[('1',-4),('3',0),('5',4)],'R':[('2',-4),('4',0),('6',4)]})
chip('J7',309,140,14,14,{'L':[('1',-4),('3',0),('4',4)],'R':[('2',-2)]})
endlabel('U4','1',-5);endlabel('U4','3',-5);gnd('U4','2')
link(('U4','5'),('U4','6'))
for ref,x in [('R26',278),('R27',284)]:passive(ref,x,120,True)
branch('OLED_3V3',[('R26','1'),('R27','1'),('JP2','1')],108)
link(('U4','5'),('JP2','1'),[(260,113),(260,108),(293,108)])
link(('JP2','1'),('JP2','6'),[(293,108),(321,108),(321,120)])
local('OLED_3V3',(268,108));gnd('JP2','2',3,7);gnd('JP2','5',3,-2)
link(('JP2','3'),('J7','1'),[(288,116),(288,136)])
link(('JP2','4'),('J7','2'),[(320,116),(320,138)])
link(('R26','2'),('J7','4'),[(278,144)]);link(('R27','2'),('J7','3'),[(284,140)])
local('OLED_SDA',(278,144));local('OLED_SCL',(284,140))
passive('R25',235,137,True);endlabel('R25','1',0,-3);gnd('R25','2')
for ref,x in [('C12',253),('C13',264)]:passive(ref,x,138,True)
pt=branch('OLED_3V3',[('C12','1'),('C13','1')],130);local('OLED_3V3',pt)
pt=branch('GND',[('C12','2'),('C13','2')],146);ground(pt)
text('JP2: 1-3 + 2-4 = VCC/GND; alternativ 3-5 + 4-6.',227,150,.9)

# 06 RTC backup source and battery measurement.
chip('U5',247,177,16,18,{'L':[('3',-4),('4',0),('2',4)],'R':[('6',-6),('7',-2),('8',2),('1',6)],'B':[('5',0)]})
chip('U6',306,177,16,20,{'T':[('2',-3),('3',1)],'L':[('7',-4),('8',0)],'R':[('5',0)],'B':[('1',-6),('4',-2),('6',2),('9',6)]})
passive('BT1',268,160,False,True);passive('R30',285,160)
link(('BT1','1'),('R30','1'));gnd('BT1','2',4)
passive('C15',270,177,True)
link(('R30','2'),('U5','6'),[(289,168),(267,168),(267,171)])
link(('U5','6'),('C15','1'),[(270,171)])
gnd('C15','2');gnd('U5','5',4);endlabel('U5','7',6)
passive('R28',227,177,True);endlabel('R28','1',0,-3);link(('R28','2'),('U5','2'));local('RTC_INT_N',(227,181))
passive('C14',267,190,True);endlabel('C14','1',0,-3);gnd('C14','2')
passive('R29',285,188,True);endlabel('R29','1',0,-3);gnd('R29','2')
pt=branch('VBAT',[('U6','2'),('U6','3')],161);local('VBAT',pt)
passive('C16',318,165,True);link(('U6','2'),('C16','1'),[(303,161)]);gnd('C16','2')
pt=branch('GND',[('U6','1'),('U6','4'),('U6','6'),('U6','9')],193);ground(pt)
passive('R31',294,190,True);endlabel('R31','1',0,-3)
link(('U6','5'),('R31','2'),[(322,177),(322,198),(294,198)]);local('FG_ALRT_N',(310,198))
text('RTC: LSM-Backup; Trickle Charger AUS (CR1220-Primaerzelle).',227,199,.9)

# 07 Hardware temperature window: sensor and threshold dividers wired.
chip('J3',19,135,16,10,{'R':[('1',-2),('2',2)],'B':[('MP',0)]})
endlabel('J3','1',6);gnd('J3','MP')
chip('U8',68,151,24,28,{'L':[('2',-10),('3',-4),('5',4),('6',10)],'R':[('1',-7),('7',7)],'T':[('8',0)],'B':[('4',0)]})
passive('R34',40,152,True);passive('C22',29,152,True)
endlabel('J3','2',2);endlabel('R34','1',0,-2);link(('R34','1'),('C22','1'))
link(('R34','1'),('U8','3'),[(40,145),(49,145),(49,147)])
link(('U8','3'),('U8','6'),[(49,147),(49,161)]);local('CELL_TEMP',(40,145))
pt=branch('GND',[('R34','2'),('C22','2')],161);ground(pt)
for top,bottom,x in [('R35','R36',33),('R37','R38',58)]:
 passive(top,x,181,True);passive(bottom,x,193,True);link((top,'2'),(bottom,'1'));gnd(bottom,'2')
pt=branch('USB_FUSED',[('R35','1'),('R37','1')],173);local('USB_FUSED',pt)
link(('R35','2'),('U8','2'),[(33,187),(10,187),(10,125),(46,125),(46,141)])
link(('R37','2'),('U8','5'),[(58,187),(44,187),(44,155)])
local('TEMP_HOT',(33,187));local('TEMP_COLD',(58,187))
chip('D2',102,151,10,16,{'L':[('1',-7),('2',7)],'R':[('3',0)]})
link(('U8','1'),('D2','1'));link(('U8','7'),('D2','2'));endlabel('D2','3',2)
gnd('U8','4',4);endlabel('U8','8',0,-5)
passive('R33',96,184,True);endlabel('R33','1',0,-5);gnd('R33','2')
passive('C20',78,187,True);endlabel('C20','1',0,-5);gnd('C20','2')
text('NTC: Semitec 103AT-2, J3 extern / J9 intern, potentialfreie Leitungen.',9,207,1)
text('NTC an der Zelle befestigen. Offen/kurz: Ladung gesperrt.',9,211,1)
text('R32 am internen TS-Pin gehoert zur externen U8-Ueberwachung.',9,215,.95)


# Move existing raw geometry to its physical, compressed coordinate system.
points={k:((round(pt[0]*SCALE),round(pt[1]*SCALE)),a) for k,(pt,a) in points.items()}
segments=[(n,tuple(round(v*SCALE) for v in a),tuple(round(v*SCALE) for v in b)) for n,a,b in segments]
labels=[(n,tuple(round(v*SCALE) for v in pt)) for n,pt in labels]
SCALE=1
# 08 Status lamps, explicit series resistors and I2C expander.
divider('08  Status / I2C 0x41',260,323,14)
chip('U9',286,40,20,20,{'L':[('7',-6),('6',-2),('5',6)],'R':[('1',-6),('2',0),('3',6)],'T':[('8',0)],'B':[('4',0)]})
passive('C21',315,26,True);endlabel('C21','1',0,-3);gnd('C21','2')
for pin in ['7','6','5']:endlabel('U9',pin,-3)
endlabel('U9','8',0,-4);gnd('U9','4')
for led,res,x,y in [('D3','R39',271,68),('D4','R40',290,68),('D5','R41',311,68),('D6','R42',280,99),('D7','R43',306,99)]:
 passive(res,x,y,True);passive(led,x,y+12,True)
 link((res,'2'),(led,'2'),[(x+6,y+4),(x+6,y+16),(x,y+16)])
 endlabel(res,'1',0,-3);endlabel(led,'1',-3)
chip('Q1',278,133,12,12,{'L':[('2',0)],'R':[('3',0)],'T':[('1',0)]})
chip('Q2',308,159,12,12,{'L':[('1',0)],'T':[('3',0)],'B':[('2',0)]})
for pin in ['1','2','3']:endlabel('Q1',pin,**({'dy':-4} if pin=='1' else {'dx':-3 if pin=='2' else 3}))
passive('R44',284,159,True);endlabel('R44','1',0,-3);endlabel('R44','2',0,3)
endlabel('Q2','1',-3);endlabel('Q2','3',0,-3);gnd('Q2','2')
text('POWER: 3V3; LADEN: Hardware CHG.',260,178,.9)
text('AKKU: voll = an; Laden = 1 Hz;',260,182,.9)
text('erkannter Fehler = 4 Hz (Firmware).',260,186,.9)
text('WLAN / BT: Firmware-Verbindungsstatus.',260,190,.9)
# 09 Battery and temperature selection, electrically paired shunts.
divider('09  Akkuwahl: zwei Jumper gemeinsam umstecken',8,181,180)
passive('BT2',24,196);endlabel('BT2','1',-4);gnd('BT2','2')
chip('J9',59,196,16,10,{'L':[('1',-2),('2',2)],'B':[('MP',0)]})
endlabel('J9','1',-4);endlabel('J9','2',-4);gnd('J9','MP')
chip('JP3',117,196,24,16,{'L':[('1',-6),('3',0),('5',6)],'R':[('2',-6),('4',0),('6',6)]})
for pin in ['1','3','5']:endlabel('JP3',pin,-3)
for pin in ['2','4','6']:endlabel('JP3',pin,3)
text('INT: 1-3 und 2-4; EXT: 3-5 und 4-6.',8,214,.95)
text('Nur spannungsfrei umstecken. Jeweils passende Zell-NTC verwenden.',8,218,.9)
divider('10  GPIO / Federklemme',190,250,180)
chip('J8',205,202,18,26,{'R':[(str(i),-11+(i-1)*2) for i in range(1,13)]})
for i in range(1,13):endlabel('J8',str(i),3)

def on(a,b,p):return (a[0]==b[0]==p[0] and min(a[1],b[1])<=p[1]<=max(a[1],b[1])) or (a[1]==b[1]==p[1] and min(a[0],b[0])<=p[0]<=max(a[0],b[0]))
# Cross-block pins receive short labelled stubs; local connections above stay wires.
for c in cs:
 for pin,net in c['pins'].items():
  if net is None:continue
  p,a=points[c['ref'],pin]
  if any(n==net and on(s,e,p) for n,s,e in segments) or any(n==net and p==pt for n,pt in labels):continue
  if net=='GND':gnd(c['ref'],pin)
  else:
   dx,dy={0:(-5,0),180:(5,0),270:(0,-4),90:(0,4)}[a];endlabel(c['ref'],pin,dx,dy)

# Merge collinear wires. Same-net T intersections receive explicit junction dots.
named={n for n,pt in labels}|{'GND'}
for net in sorted({n for c in cs for n in c['pins'].values() if n is not None}-named):
 candidates=[(a,b) for n,a,b in segments if n==net]
 a,b=max(candidates,key=lambda ab:(ab[0][1]==ab[1][1],abs(ab[0][0]-ab[1][0])+abs(ab[0][1]-ab[1][1])))
 if a[1]==b[1]:local(net,(min(a[0],b[0]),a[1]))
 else:local(net,(a[0],min(a[1],b[1])),90)
changed=True
while changed:
 changed=False
 for i,(net,a,b) in enumerate(segments):
  for j in range(i+1,len(segments)):
   n,c,e=segments[j]
   if net!=n:continue
   horizontal=a[1]==b[1]==c[1]==e[1];vertical=a[0]==b[0]==c[0]==e[0]
   if not (horizontal or vertical):continue
   k=0 if horizontal else 1
   if max(min(a[k],b[k]),min(c[k],e[k]))<=min(max(a[k],b[k]),max(c[k],e[k])):
    ps=sorted([a,b,c,e],key=lambda p:p[k]);segments[i]=(net,ps[0],ps[-1]);segments.pop(j);changed=True;break
  if changed:break
conflicts=[]
for i,(net,a,b) in enumerate(segments):
 for n,c,e in segments[i+1:]:
  if n==net:continue
  for p in [a,b]:
   if on(c,e,p):conflicts.append((net,n,p))
  for p in [c,e]:
   if on(a,b,p):conflicts.append((net,n,p))
for (ref,pin),(p,a) in points.items():
 n=N(ref,pin)
 for net,s,e in segments:
  if net!=n and on(s,e,p):conflicts.append((ref+':'+pin,n,net,p))
(O/'output/development').mkdir(parents=True,exist_ok=True)
if conflicts:
 (O/'output/development/schematic_geometry_conflicts.json').write_text(json.dumps(conflicts,indent=2));print('Geometry conflicts:',len(conflicts));print(json.dumps(conflicts[:30],indent=2))
assert not conflicts,'Resolve unintended wire/pin contacts before generating the schematic.'
junctions=set();ends=collections.defaultdict(set)
for net,a,b in segments:
 for pt in [a,b]:ends[net].add(pt)
for i,(net,a,b) in enumerate(segments):
 for n,c,e in segments[i+1:]:
  if n!=net:continue
  if a[1]==b[1] and c[0]==e[0]:pt=(c[0],a[1])
  elif a[0]==b[0] and c[1]==e[1]:pt=(a[0],c[1])
  else:continue
  if on(a,b,pt) and on(c,e,pt):ends[net].add(pt)
for net,ps in ends.items():
 for pt in ps:
  rays=set()
  for n,s,e in segments:
   if n!=net or not on(s,e,pt):continue
   for p in [s,e]:
    if p!=pt:rays.add((0 if p[0]==pt[0] else (1 if p[0]>pt[0] else -1),0 if p[1]==pt[1] else (1 if p[1]>pt[1] else -1)))
  if len(rays)>=3:junctions.add(pt)
split_segments=[]
for net,a,b in segments:
 k=0 if a[1]==b[1] else 1
 cuts={a,b}|{p for p in junctions if on(a,b,p)}|{p for n,p in labels if n==net and on(a,b,p)}|{p for (r,pin),(p,ang) in points.items() if N(r,pin)==net and on(a,b,p)}
 cuts=sorted(cuts,key=lambda p:p[k]);split_segments.extend((net,s,e) for s,e in zip(cuts,cuts[1:]) if s!=e)
for net,a,b in split_segments:body.append(f'(wire (pts (xy {mm(a[0])} {mm(a[1])}) (xy {mm(b[0])} {mm(b[1])})) (stroke (width 0) (type default)) (uuid {uid("wire"+net+str(a)+str(b))}))')
for pt in sorted(junctions):body.append(f'(junction (at {mm(pt[0])} {mm(pt[1])}) (diameter 0) (color 0 0 0 0) (uuid {uid("junction"+str(pt))}))')
libs.append('(symbol "C8:GND" (power) (pin_names (offset 0) hide) (in_bom no) (on_board no) (property "Reference" "#PWR" (at 0 0 0) (effects (font (size 1 1)) hide)) (property "Value" "GND" (at 0 -3.81 0) (effects (font (size .9 .9)))) (symbol "GND_0_1" (polyline (pts (xy 0 0) (xy 0 -1.27) (xy -1.27 -1.27) (xy 0 -2.54) (xy 1.27 -1.27) (xy 0 -1.27)) (stroke (width .15) (type default)) (fill (type none)))) (symbol "GND_1_1" (pin power_in line (at 0 0 90) (length 0) (name "GND" (effects (font (size 1 1)))) (number "1" (effects (font (size 1 1)))))))')
for i,net in enumerate(['GND','USB_FUSED','VBAT']):
 if i==0:libs.append('(symbol "C8:PWRFLAG" (power) (pin_names (offset 0) hide) (in_bom no) (on_board no) (property "Reference" "#FLG" (at 0 0 0) (effects (font (size 1 1)) hide)) (property "Value" "PWR_FLAG" (at 0 0 0) (effects (font (size 1 1)) hide)) (symbol "PWRFLAG_1_1" (pin power_out line (at 0 0 90) (length 0) (name "pwr" (effects (font (size 1 1)))) (number "1" (effects (font (size 1 1)))))))')
 x=14+i*27;y=221
 body.append(f'(symbol (lib_id "C8:PWRFLAG") (at {mm(x)} {mm(y)} 0) (unit 1) (in_bom no) (on_board no) (dnp no) (uuid {uid("flag"+str(i))}) (property "Reference" "#FLG0{i+1}" (at {mm(x)} {mm(y)} 0) (effects (font (size 1 1)) hide)) (property "Value" "PWR_FLAG" (at {mm(x)} {mm(y)} 0) (effects (font (size 1 1)) hide)) (instances (project "esp32_akku_c8" (path {q("/"+root)} (reference "#FLG0{i+1}") (unit 1)))))')
 local(net,(x,y))
text('C8: Links direkt bedienbar; zweite Schalterebene NC. Gleiche Netznamen verbinden Bloecke. Firmware fuer Status-LEDs erforderlich. Prototyp ungeprueft.',9,224,.9)
assert set(parts)==set(by),set(parts)^set(by)
title='(title_block (title "ESP32-S3 / Akku / microSD / OLED") (rev "C7") (comment 1 "Verdrahtete Funktionsbloecke / A3 / Prototyp C8"))'
import re
snap=lambda v:round(round(float(v)/1.27)*1.27,6)
def snap_at(s,xy=False):
 tags='at|xy' if xy else 'at'
 return re.sub(r'\((' + tags + r') (-?[0-9.]+) (-?[0-9.]+)',lambda m:'('+m[1]+' '+str(snap(m[2]))+' '+str(snap(m[3])),s)
body=[snap_at(s,True) for s in body]
libs=[snap_at(s) for s in libs]
(C/'esp32_akku_c8.kicad_sch').write_text(f'(kicad_sch (version 20250114) (generator "eeschema") (uuid {root}) (paper "A3") {title} (lib_symbols {" ".join(libs)}) {" ".join(body)})',encoding='utf-8')
(C/'C8.kicad_sym').write_text('(kicad_symbol_lib (version 20231120) (generator "kicad_symbol_editor") '+' '.join(libs).replace('"C8:','"')+')',encoding='utf-8')
summary={'components':len(parts),'wire_segments':len(segments),'junctions':len(junctions),'local_labels':len(labels),'geometry_conflicts':len(conflicts),'paper':'A3','layout_revision':'wired-1'}
(O/'output/development/schematic_layout.json').write_text(json.dumps(summary,indent=2));print(summary)
