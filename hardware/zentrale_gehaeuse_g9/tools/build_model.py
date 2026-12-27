"""G9: exactly two printed parts, integrated open display well, direct C8 controls."""

from pathlib import Path

import json,base64,struct,hashlib,csv,math

import cadquery as cq

import trimesh

O=Path(__file__).resolve().parents[1];C=O.parent/'esp32_s3_akku_c8'

for n in ['cad','stl','viewer','release','output']:(O/n).mkdir(parents=True,exist_ok=True)

D=json.loads((C/'design.json').read_text(encoding='utf-8'));B={a['ref']:a for a in D['components']}

W,H,Z=113.,110.,35.4;PT=9.6;OX,OY=3.,10.

MOUNTS=[(OX+x,OY+y) for x,y in [(3,3),(75,3),(3,87),(74.5,16)]]

SCREWS=[(5.5,5.5),(W-5.5,5.5),(W-5.5,H-5.5),(5.5,H-5.5)]

VESA=[(W/2+dx,H/2+dy) for dx in [-37.5,37.5] for dy in [-37.5,37.5]]

LEDS=[(OX+B['D'+str(i)]['x'],OY+B['D'+str(i)]['y']) for i in range(3,8)]

P={'revision':'G9','PCB':'C8','body_mm':[W,H,Z],'wall_mm':2.5,'floor_mm':2.5,'pcb_offset_mm':[OX,OY],'pcb_bottom_mm':8,'printed_part_types':2,'support_material':False,'display_cover':False,'separate_actuators':False,'lightpipes':False}

(O/'parameters.json').write_text(json.dumps(P,indent=2))

P['wall_mount']={'hole_pattern_mm':[75,75],'centred':True,'seated_screw_centres_xy_mm':VESA,'entry_offset_y_mm':7,'entry_hole_diameter_mm':8.8,'neck_width_mm':4.6,'inner_head_guide_width_mm':9.2,'bearing_floor_mm':2,'reinforcement_width_mm':14,'reinforced_floor_top_Z_mm':4.2,'screw':'M4 ISO7380-1 low button head; diameter7.6mm, height2.2mm max','screw_head_underface_from_wall_mm':[2.2,2.4],'screw_head_max_top_Z_mm':4.6,'female_threads':False,'PCB_underside_max_tail_projection_mm':2.5,'nominal_head_to_tail_clearance_mm':.9,'certified_VESA_interface':False}

(O/'parameters.json').write_text(json.dumps(P,indent=2))

def box(x,y,z,a,b,c):return cq.Workplane('XY').box(a,b,c,centered=(False,False,False)).translate((x,y,z))

def cyl(x,y,z,r,h):return cq.Workplane('XY').circle(r).extrude(h).translate((x,y,z))

def rr(x,y,z,a,b,c,r):return box(x,y,z,a,b,c).edges('|Z').fillet(r)

def compound(xs):return cq.Compound.makeCompound([a.val() if hasattr(a,'val') else a for a in xs])

def union(xs):

 a=xs[0]

 for b in xs[1:]:a=a.union(b)

 return a



def capsule(x,y,z,r,h):return cyl(x,y,z,r,h).union(cyl(x,y+7,z,r,h)).union(box(x-r,y,z,2*r,7,h))

def sidehole(y,z,r):

 a=cq.Workplane('YZ').center(y,z).circle(r).extrude(6).translate((-1,0,0))

 q=r/2**.5

 t=cq.Workplane('YZ').polyline([(y-q,z+q),(y+q,z+q),(y,z+r*2**.5)]).close().extrude(6).translate((-1,0,0))

 return a.union(t)

def cuts(a):

 # Back USB-C, front DevKit USB plus original GPIO access, and microSD.

 for q in [(39,-1,7.1,36.5,25,13.8),(47,101,9.3,35.5,10,12.8),(9.5,86,18,27.5,25,10.4)]:a=a.cut(box(*q))

 for r in ['SW2','SW3']:a=a.cut(sidehole(OY+B[r]['y'],PT+4.,2.2))

 a=a.cut(sidehole(OY+B['SW1']['y'],PT+4.2,4.0))

 # Top-emitting Basic 0805 LEDs are seen directly through individual side windows.

 # 3.6mm short bridges; opening permits a downward side viewing angle.

 for x,y in LEDS:a=a.cut(box(-1,y-1.8,9.3,6,3.6,5.3))

 return a

print('G9 base and one-piece lid',flush=True)

base=rr(0,0,0,W,H,18,5).cut(rr(2.5,2.5,2.5,W-5,H-5,20,2.5))

for x,y in SCREWS:base=base.union(cyl(x,y,2,3.8,16)).cut(cyl(x,y,6,1.25,13))

for x,y in MOUNTS:base=base.union(cyl(x,y,2,2.4,6)).cut(cyl(x,y,3.2,.8,5))

for x in [42,53]:base=base.cut(box(x,3.2,-.1,2.4,1.4,2.8))

for x,y in VESA:

 base=base.union(capsule(x,y,2,7,2.2))

 base=base.cut(capsule(x,y,-.1,2.3,4.7)).cut(cyl(x,y+7,-.1,4.4,4.7))

 base=base.cut(capsule(x,y,2,4.6,2.6))

base=cuts(base).clean()

lid=rr(0,0,18.2,W,H,Z-18.2,5).cut(rr(2.5,2.5,18.1,W-5,H-5,14.8,2.5))

# Robust 2mm centring guides, squared ends; keep clear of apertures/bosses.

segments=[('left',10,53),('right',10,100),('back',10,37),('back',78,103),('front',80,103)]

for side,a,b in segments:

 if side in ['left','right']:

  x=2.8 if side=='left' else W-4.8

  guide=box(x,a,16.2,2.,b-a,3.3)

  shoulder=box(2.4 if side=='left' else W-4.8,a,18.3,2.4,b-a,1.2)

  loft=cq.Solid.makeLoft([cq.Workplane('XY').rect(2.4,b-a).val().translate(cq.Vector((2.4+4.8)/2 if side=='left' else W-(2.4+4.8)/2,(a+b)/2,19.5)),cq.Workplane('XY').rect(.1,b-a).val().translate(cq.Vector(2.45 if side=='left' else W-2.45,(a+b)/2,21.8))])

 else:

  y=2.8 if side=='back' else H-4.8

  guide=box(a,y,16.2,b-a,2.,3.3)

  shoulder=box(a,2.4 if side=='back' else H-4.8,18.3,b-a,2.4,1.2)

  loft=cq.Solid.makeLoft([cq.Workplane('XY').rect(b-a,2.4).val().translate(cq.Vector((a+b)/2,(2.4+4.8)/2 if side=='back' else H-(2.4+4.8)/2,19.5)),cq.Workplane('XY').rect(b-a,.1).val().translate(cq.Vector((a+b)/2,2.45 if side=='back' else H-2.45,21.8))])

 lid=lid.union(guide).union(shoulder).union(loft)

for x,y in SCREWS:lid=lid.union(cyl(x,y,18.2,4.8,15.2)).cut(cyl(x,y,17.9,1.65,19)).cut(cq.Solid.makeCone(1.65,3.15,1.5,cq.Vector(x,y,33.9)))

# A continuous through-loft eliminates the former glass seat and horizontal window ledge.

well=cq.Workplane('XY').workplane(offset=25.9).center(57.875,49).rect(38.05,38.3).workplane(offset=9.5).center(-2.625,0).rect(42.4,53.6).loft()

cavity=cq.Workplane('XY').workplane(offset=25.8).center(58,49).rect(33.5,33.5).workplane(offset=9.7).center(-2.625,0).rect(38.75,48.8).loft()

lid=lid.union(well).cut(cavity)

lid=cuts(lid)

def engrave(a,t,x,y,size=2):

 s=cq.Workplane('XY').text(t,size,.4,font='Arial',halign='left',valign='center');bb=s.val().BoundingBox();cx=(bb.xmin+bb.xmax)/2;cy=(bb.ymin+bb.ymax)/2

 return a.cut(s.rotate((cx,cy,0),(cx,cy,1),180).translate((x,y,35.05)))

for t,x,y,s in [('GOLDI',75,38,5),('ZENTRALE',75,44,2),('AKKU / SD / USB-C',40,7,1.7),('ESP USB',12,105,1.8),('GPIO / I2C',49,105,2),('B1',6,59,2),('B2',6,73.5,2),('I / O',6,91.8,2)]:lid=engrave(lid,t,x,y,s)

# Function names are readable from above next to the left-side apertures.

for t,(x,y) in zip(['PWR','AKKU','LADEN','WLAN','BT'],LEDS):lid=engrave(lid,t,6,y,1.7)

lid=lid.clean()

printed={'G9_Unterschale':base,'G9_Oberteil_einteilig':lid}

for name,a in printed.items():

 pr=a.rotate((0,0,0),(1,0,0),180) if 'Oberteil' in name else a

 bb=pr.val().BoundingBox();pr=pr.translate((-bb.xmin,-bb.ymin,-bb.zmin))

 cq.exporters.export(pr,str(O/'stl'/f'{name}.stl'),tolerance=.06,angularTolerance=.15)

 cq.exporters.export(a,str(O/'cad'/f'{name}.step'))

parts=[]

def add(n,a,k,color,e,detail):parts.append({'id':n,'shape':a.val() if hasattr(a,'val') else a,'kind':k,'color':color,'explode':e,'detail':detail})

pcb=box(OX,OY,8,100,90,1.6)

for x,y in MOUNTS:pcb=pcb.cut(cyl(x,y,7.9,1.1,2))

add('Unterschale',base,'shell','#b3bac4',0,'Vier Schlüssellöcher im 75×75-mm-Raster. Über M4-ISO7380-1-Köpfe setzen und7mm absenken; zum Abnehmen7mm anheben. Platine bleibt eingebaut. Kopfspalt zur Wand2,2–2,4mm; keine Senkkopfschrauben.')

add('Trägerplatine C8',pcb,'pcb','#23766c',18,'100 × 90 mm, 2 Lagen, TOP-Bestückung. Gleiche Funktionen und Benutzer-GPIOs wie C4.')

socket=union([box(OX+x-1.27,OY+18-1.27,PT,2.54,55.88,8.5) for x in [8,33.5]]+[box(OX+49.92,OY+22.43,PT,10.16,2.54,8.5)])

add('Sockel',socket,'electronics','#272c36',18,'ESP und OLED bleiben gesteckt; ursprüngliche Sockelgeometrie.')

esp=box(OX+6.75,OY+15.5,20.64,28,63,1.6);add('ESP32-S3',esp,'esp','#233b3d',38,'Unverändertes 44-Pin-DevKit; USB-Geometrie des Clones am Aufbau prüfen.')

add('ESP Abschirmung',box(OX+11.5,OY+26,22.24,18,21,3.2),'esp','#acb4bf',38,'Nominale Referenzhülle.')

add('ESP Antenne',box(OX+11.5,OY+15.5,22.24,18,10,1),'esp','#282e37',38,'Kunststoffgehäuse; keine zusätzlichen Metallteile im Antennenbereich.')

usb=union([box(OX+x,82.5,22.24,9,6.5,3.3) for x in [9.25,22.25]]);add('ESP USB',usb,'esp','#b9bec5',38,'Verkleinerte Serviceöffnung 27,5 × 10,4 mm. Für Steckergehäuse bis 13,5 × 8,0 mm vorgesehen; reale Stecker prüfen.')

oled=box(OX+37.25,31.25,20.64,35.5,35.5,1.6);glass=box(OX+39.5,36,22.24,31,28,2.5)

add('OLED-Platine',oled,'oled','#264a61',48,'Bisheriges OLED, unverändert aufgesteckt.')

add('OLED Glas',glass,'oled','#14232f',48,'Direkt hinter der offenen Sichtöffnung; keine zusätzliche Schutzscheibe.')

add('OLED Anzeige',box(OX+41.5,38,24.74,27,24,.08),'oled','#43d4d7',48,'Nominale Referenzfläche; aktive Glasfläche am vorhandenen Modul prüfen.')

hx=OX+B['BT2']['x']-10.46

holder=box(hx,13.645,PT,20.92,82.71,2.3)

for yy in [13.645,93.755]:holder=holder.union(box(hx,yy,PT,20.92,2.6,21.29))

for xx in [hx,hx+19.72]:holder=holder.union(box(xx,16.245,PT,1.2,77.51,7))

add('18650-Halter',holder,'battery','#303945',18,'MPD BH-18650-PC-E in C8 um 2 mm nach rechts versetzt; Kunststoffkörper ragt 0,96 mm über den PCB-Rand.')

cell=cq.Workplane('XZ').circle(9.3).extrude(70).translate((OX+B['BT2']['x'],90,21.3));add('18650 Akku',cell,'cell','#407d9c',44,'Geschützte 1S-18650, ca. 3000 mAh, Länge maximal 70 mm; NTC am Zellmantel.')

add('USB-C 5V',box(OX+60.55,9.89,PT,8.95,9.17,4.55),'electronics','#b9bec5',18,'Eigene USB-C-Versorgung und Ladung, unverändert.')

sdc=B['J6']
sd=box(-6.925,-7.825,PT,13.85,15.95,1.68).rotate((0,0,0),(0,0,1),180).translate((OX+sdc['x'],OY+sdc['y'],0))
add('microSD-Sockel',sd,'electronics','#aeb5bf',18,'Hirose-Sockel um 180° gedreht an der oberen Stirnseite, gemeinsam mit USB-C Power und externen Akkukabeln erreichbar.')
card=box(-5.425,8,PT+.4,11,7,.8).rotate((0,0,0),(0,0,1),180).translate((OX+sdc['x'],OY+sdc['y'],0))
add('microSD-Karte',card,'electronics','#252b35',28,'Karte wird durch die gemeinsame obere Stirnöffnung eingesetzt; vorderes Kartenende nominal 1,5 mm hinter der Innenwand.')
j=B['J8'];jx=OX+j['x'];jy=OY+j['y']

# Conservative envelope: rear 10.2mm high, front 5.5mm strip full11mm.

terminal=box(jx-.95,jy-3.02,PT,33.02,13.6,10.2).union(box(jx-.95,jy+5.08,PT,33.02,5.5,11.))

add('GPIO-Federklemme',terminal,'electronics','#348562',18,'KEFA KF141R-2.54-12P / C475133. Zwölf frontseitige Leiteranschlüsse und Federentriegelungen; versetzte Lötstifte, Ø1,2mm-Bohrung. Keine abziehbare Kabelhälfte.')

controlshapes=[]

for ref in ['SW2','SW3']:

 c=B[ref];x=OX+c['x'];y=OY+c['y'];body=box(x+.15,y-3.75,PT,3.5,7.5,7)

 stem=cq.Workplane('YZ').center(y,PT+4).circle(1.75).extrude(6.).translate((x-5.85,0,0));a=body.union(stem)

 controlshapes.append(a);add('Taster '+('B1' if ref=='SW2' else 'B2'),a,'electronics','#303945',18,'TC-6615-9.5-260G, Ø3,5-mm-Betätigung, direkt von links, ohne gedruckte Kappe.')

c=B['SW1'];sx=OX+c['x'];sy=OY+c['y'];switch=box(sx-2.9,sy-3.85,PT,12.2,7.7,10)

switch=switch.union(box(sx-15.8,sy-1.65,PT+4.2-1.65,12.9,3.3,3.3))

add('Hauptschalter',switch,'electronics','#303945',18,'PS-22F02LA, rastend; direkt drücken zum Ein-/Ausschalten. Zweite Kontaktgruppe unbeschaltet.')

colors=['#ed3e43','#46c878','#efce43','#ebeff7','#4c8ee8'];names=['Power rot','Akku grün','Laden gelb','WLAN weiß','Bluetooth blau']

for i,((x,y),color,n) in enumerate(zip(LEDS,colors,names)):

 add(n,box(x-.6,y-1.,PT,1.2,2.,.8),'led',color,18,'SMD-LED am linken Platinenrand, direkt durch kleines Fenster sichtbar. Keine Lichtleiter. Sichtbarkeit am Prototyp prüfen.')

skip={'J1','J4','J5','J6','J7','J8','BT2','SW1','SW2','SW3','D3','D4','D5','D6','D7'};misc=[]

for c in D['components']:

 if c['ref'] in skip:continue

 fp=c['footprint'].split(':')[1];dx,dy,dz={'R0603':(1.6,.8,.55),'C0603':(1.6,.8,.8),'C0805':(2,1.25,1.2),'C1210':(3.2,2.5,2.5),'SOIC8':(5,6,1.75),'CR1220':(13,13,4),'JUMPER6':(5.1,7.6,8),'JUMPER2':(2.54,5.08,8),'JST_PH2':(6,5,7),'JST_SH2':(4,3,2.9)}.get(fp,(3,3,1.2))

 if abs(c.get('angle',0))%180==90:dx,dy=dy,dx

 cx,cy=c['x'],c['y']
 if c['ref']=='J2':cx+=1.;cy+=.55
 if c['ref']=='J3':cy+=.45
 misc.append(box(OX+cx-dx/2,OY+cy-dy/2,PT,dx,dy,dz))

miscsolid=compound(misc);add('SMD und RTC',miscsolid,'electronics','#364251',18,'Referenzhüllen an den echten C8-Positionen; Elektrik und Funk-/Ladefunktionen wie C4.')

add('Oberteil einteilig',lid,'lid','#b3bac4',130,'Ein Druckteil einschließlich Displaymulde. Keine Schutzscheibe, Lichtleiter, Tastkappen, Schieber oder separate GPIO-Abdeckung.')

screws=[]

for x,y in SCREWS:screws.extend([cyl(x,y,10.25,1.5,23.65),cq.Workplane('XY').add(cq.Solid.makeCone(1.5,2.85,1.35,cq.Vector(x,y,33.9)))])

add('Deckelschrauben',compound(screws),'fasteners','#62717d',165,'4 × M3 × 25, 90°-Senkkopf, Ø maximal 6 mm.')

mounts=[]

for x,y in MOUNTS:mounts.extend([cyl(x,y,3.6,1,6),cyl(x,y,9.6,1.8,1.4)])

add('Platinenschrauben',compound(mounts),'fasteners','#d3c8ac',18,'4 × M2 × 6 Nylon; integrierte Auflagen.')

print('G9 export and collision checks',flush=True)

assy=cq.Assembly(name='GOLDI_G9_C8');data=[]

for a in parts:

 assy.add(a['shape'],name=a['id'].replace(' ','_'),color=cq.Color(a['color']));v,f=a['shape'].tessellate(.22,.22)

 nums=[round(k*100) for q in v for k in q.toTuple()];idx=[n for q in f for n in q];assert len(v)<65536

 d={k:v for k,v in a.items() if k!='shape'};d['v']=base64.b64encode(struct.pack('<'+'h'*len(nums),*nums)).decode();d['i']=base64.b64encode(struct.pack('<'+'H'*len(idx),*idx)).decode();data.append(d)

(O/'viewer/scene.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8');assy.save(str(O/'cad/GOLDI_Zentrale_G9.step'))

validation={'printed_part_types':2,'support_material':False,'display_cover':False,'separate_printed_small_parts':False,'physical_tested':False,'body_mm':[W,H,Z],'printed_parts':{},'case_to_electronics_collision_mm3':{},'PCB_design_sha256':hashlib.sha256((C/'design.json').read_bytes()).hexdigest()}

for name,a in printed.items():

 m=trimesh.load(O/'stl'/f'{name}.stl',force='mesh');s=a.val();validation['printed_parts'][name]={'CAD_valid':s.isValid(),'solids':len(s.Solids()),'watertight':bool(m.is_watertight),'volume_mm3':round(s.Volume(),2),'print_bbox_mm':[round(float(x),2) for x in m.extents]};assert s.isValid() and len(s.Solids())==1 and m.is_watertight

for a in parts:

 if a['kind'] not in ['pcb','electronics','oled','esp','battery','cell','led']:continue

 for n,sh in [('base',base),('lid',lid)]:validation['case_to_electronics_collision_mm3'][n+'_'+a['id']]=round(sh.val().intersect(a['shape']).Volume(),5)

validation['case_parts_collision_mm3']=round(base.val().intersect(lid.val()).Volume(),5)

# Complete keyhole insertion/sliding envelopes with the PCB installed.

wall_checks={}

with (C/'release/pad_net_map.csv').open(encoding='utf-8-sig',newline='') as f:pad_rows=list(csv.DictReader(f))

tails=[]

for q in pad_rows:

 if float(q['Drill_mm'])<=0 or not q['Pin']:continue

 tails.append(cyl(OX+float(q['X_mm_top_left']),OY+float(q['Y_mm_top_left']),5.5,.9,2.5))

tail_shape=compound(tails)

for i,(x,y) in enumerate(VESA,1):

 head_path=capsule(x,y,2.4,3.8,2.2)

 shaft_path=capsule(x,y,-1,2,3.4)

 entry_path=cyl(x,y+7,-3,3.8,7.6)

 moving=head_path.union(shaft_path).union(entry_path)

 wall_checks[str(i)]={'seated_centre_xy_mm':[x,y],'entry_centre_xy_mm':[x,y+7],'moving_screw_to_base_collision_mm3':round(base.val().intersect(moving.val()).Volume(),5),'moving_screw_to_PCB_collision_mm3':round(pcb.val().intersect(moving.val()).Volume(),5),'moving_screw_to_trimmed_THT_tails_collision_mm3':round(tail_shape.intersect(moving.val()).Volume(),5)}

assert all(not q[k] for q in wall_checks.values() for k in q if k.endswith('_mm3')),wall_checks

validation['wall_mount']={'pattern_mm':[75,75],'centred':True,'keyhole_entry_mm':8.8,'neck_mm':4.6,'slide_mm':7,'no_thread_in_case':True,'head_and_tool_envelopes':wall_checks,'PCB_tail_projection_limit_mm':2.5,'head_to_tail_vertical_clearance_mm':.9,'installation_before_PCB':False,'PCB_can_remain_installed':True,'screw_head_max_height_mm':2.2,'screw_head_max_diameter_mm':7.6,'load_tested':False}

validation['wall_and_roof_mm']=2.5

validation['centring_guide_thickness_mm']=2.0

validation['J8_to_ESP_horizontal_gap_mm']=round((jx-.95)-(OX+34.75),2)

validation['OLED_mounting_holes_added']=False

validation['front_terminal_opening_mm']={'x':47.,'width':35.5,'z':9.3,'height':12.8,'web_to_USB_mm':10.}
validation['ESP_USB_service_opening_mm']={'x':9.5,'z':18.,'width':27.5,'height':10.4,'nominal_plug_body_max_mm':[13.5,8.0]}
validation['upper_shared_opening_mm']={'x':39.,'z':7.1,'width':36.5,'height':13.8,'functions':['USB-C Power','microSD','external battery and NTC cables']}

validation['component_pair_collision_mm3']={'terminal_SD':round(terminal.val().intersect(sd.val()).Volume(),6),'terminal_ESP':round(terminal.val().intersect(esp.val()).Volume(),6),'SD_switch':round(sd.val().intersect(switch.val()).Volume(),6),'SD_misc':round(sd.val().intersect(miscsolid).Volume(),6),'terminal_holder':round(terminal.val().intersect(holder.val()).Volume(),6),'SD_ESP':round(sd.val().intersect(esp.val()).Volume(),6)}

assert not any(validation['component_pair_collision_mm3'].values())

validation['J8_body_vs_main_switch_clearance_mm']=round((jx-.95)-(sx+9.3),2)

validation['PCB_native_sha256']=hashlib.sha256((C/'cad/esp32_akku_c8.kicad_pcb').read_bytes()).hexdigest()
validation['supplier_thin_wall_warning_checked']=False

(O/'validation.json').write_text(json.dumps(validation,indent=2))

assert max(validation['case_to_electronics_collision_mm3'].values())<.01 and validation['case_parts_collision_mm3']<.01,validation

print(json.dumps(validation,indent=2),flush=True)

