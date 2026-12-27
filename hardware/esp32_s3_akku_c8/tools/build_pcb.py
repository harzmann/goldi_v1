"""KiCad 9 pcbnew build: checked footprints, placement, power routes and router seed."""
from pathlib import Path
import json,sys,math,os
import pcbnew as p
O=Path(sys.argv[1]);C=O/'cad';d=json.loads((O/'design.json').read_text());cs=d['components'];L=C/'C8.pretty'
next(c for c in cs if c['ref']=='L1')['pins']={'1':'SW_L1','2':'SW_L2'}
b=p.BOARD();b.GetDesignSettings().SetCopperLayerCount(2);ds=b.GetDesignSettings();ds.SetAuxOrigin(p.VECTOR2I(0,p.FromMM(90)))
ds.m_MinClearance=p.FromMM(.15);ds.m_CopperEdgeClearance=p.FromMM(.3);ds.m_HoleClearance=p.FromMM(.25);ds.m_SolderMaskMinWidth=p.FromMM(.05)
nc=ds.m_NetSettings.GetDefaultNetclass();nc.SetClearance(p.FromMM(.15));nc.SetTrackWidth(p.FromMM(.2));nc.SetViaDiameter(p.FromMM(.65));nc.SetViaDrill(p.FromMM(.3))
V=lambda x,y:p.VECTOR2I(p.FromMM(x),p.FromMM(y));nets={};fs={}
def net(n):
 if n not in nets:nets[n]=p.NETINFO_ITEM(b,n);b.Add(nets[n])
 return nets[n]
positions={'J1': (68, 8.5, 180),
 'R1': (65, 13.8, 90),
 'R2': (63, 13.8, 90),
 'F1': (66, 18, 0),
 'D1': (59, 7, 90),
 'C1': (24.4, 23.5, 90),
 'U1': (20, 28, 0),
 'R3': (18, 23.5, 0),
 'R4': (25, 21, 0),
 'R5': (20, 19, 0),
 'R6': (50.5, 18, 0),
 'JP1': (42, 19.5, 0),
 'C2': (15, 28.5, 90),
 'C3': (26.5, 28, 0),
 'J2': (44, 11, 0),
 'F2': (15, 21, 0),
 'J3': (56.5, 12, 0),
 'R7': (29, 31.5, 0),
 'R8': (29.5, 24.5, 0),
 'U2': (20, 55, 0),
 'L1': (24.2, 55, 270),
 'R9': (15.5, 55.5, 0),
 'R10': (15.5, 58.5, 0),
 'C4': (19, 50.5, 180),
 'C5': (15, 52.5, 0),
 'C6': (20, 60.5, 270),
 'C7': (25, 60.5, 270),
 'SW1': (48, 87, 0),
 'R11': (15.5, 48.5, 0),
 'J4': (8, 18, 0),
 'J5': (33.5, 18, 0),
 'C8': (11.5, 68.8, 90),
 'C9': (30, 75, 0),
 'SW2': (43, 3.8, 0),
 'SW3': (52, 3.8, 0),
 'R12': (43, 7, 0),
 'R13': (52, 7, 0),
 'R14': (29, 46.5, 0),
 'R15': (29, 49.5, 0),
 'U3': (50, 45, 0),
 'R16': (46, 45, 0),
 'J6': (66, 80.8, 0),
 'R17': (56, 69.5, 0),
 'R18': (56, 72, 0),
 'R19': (64, 69.5, 0),
 'R20': (68, 69.5, 0),
 'R21': (72, 69.5, 0),
 'R22': (11.5, 61.18, 0),
 'R23': (11.5, 58.64, 0),
 'R24': (11.5, 56.1, 0),
 'C10': (54, 48.5, 0),
 'C11': (50, 49, 0),
 'U4': (47, 30, 0),
 'R25': (43, 30, 0),
 'C12': (51, 29.3, 0),
 'C13': (51, 32, 0),
 'R26': (60, 29, 0),
 'R27': (60, 32, 0),
 'JP2': (39.5, 70, 0),
 'J7': (51.19, 23.7, 90),
 'U5': (48, 62, 0),
 'R28': (43, 60, 0),
 'R29': (43, 63.5, 0),
 'BT1': (60, 62, 90),
 'R30': (55, 64.5, 90),
 'C14': (48, 58.5, 0),
 'C15': (52, 61.5, 90),
 'U6': (43.5, 55, 0),
 'C16': (43.5, 51.8, 0),
 'R31': (48, 55, 0),
 'R32': (15, 31.8, 0),
 'R33': (17, 45.5, 0),
 'R34': (15, 40, 0),
 'R35': (11.8, 35, 90),
 'R36': (11.8, 38, 90),
 'R37': (27, 33.5, 0),
 'R38': (30, 36.5, 90),
 'U8': (21.5, 40, 0),
 'D2': (24, 44.5, 0),
 'C20': (24, 35.8, 0),
 'C22': (17.2, 35.5, 90),
 'U7': (28, 66, 0),
 'C17': (20, 66.5, 270),
 'C18': (24.5, 69.5, 90),
 'C19': (28, 71.5, 90),
 'J8': (8.5, 85.5, 90),
 'BT2': (88.5, 45, 0),
 'J9': (72, 61, 0),
 'JP3': (47, 75, 0),
 'U9': (64, 39, 0),
 'C21': (64, 35, 0),
 'Q1': (38, 36, 0),
 'Q2': (30, 42, 0),
 'R44': (38, 42, 90),
 'R39': (70.5, 25, 0),
 'D3': (75.5, 25, 90),
 'R40': (70.5, 31, 0),
 'D4': (75.5, 31, 90),
 'R41': (70.5, 37, 0),
 'D5': (75.5, 37, 90),
 'R42': (70.5, 43, 0),
 'D6': (75.5, 43, 90),
 'R43': (70.5, 49, 0),
 'D7': (75.5, 49, 90)}
positions={c['ref']:(c['x'],c['y'],c.get('angle',0)) for c in cs}
assert set(positions)=={c['ref'] for c in cs},set(positions)^{c['ref'] for c in cs}
for c in cs:
 ref=c['ref'];f=p.FootprintLoad(str(L),c['footprint'].split(':')[1]);assert f,ref
 f.SetOrientationDegrees(0);f.SetPosition(V(0,0));f.SetReference(ref);f.SetValue(c['value']);f.SetFPID(p.LIB_ID('C5',c['footprint'].split(':')[1]));x,y,a=positions[ref];f.SetPosition(V(x,y));f.SetOrientationDegrees(a)
 f.SetPath(p.KIID_PATH(c['schematic_path']));f.Reference().SetPosition(f.GetPosition());f.Reference().SetLayer(p.F_Fab);f.Reference().SetTextSize(V(.8,.8));f.Reference().SetTextThickness(p.FromMM(.12));f.Reference().SetVisible(True);f.Value().SetVisible(False)
 for gr in f.GraphicalItems():
  if hasattr(gr,'SetVisible') and hasattr(gr,'GetText'):gr.SetVisible(False)
 numbered={a.GetNumber() for a in f.Pads() if a.GetNumber() and (a.GetNumber()!='MP' or 'MP' in c['pins'])}
 assert numbered==set(c['pins']),(ref,numbered,set(c['pins']))
 for pad in f.Pads():
  pin=pad.GetNumber()
  if pin in c['pins']:
   nn=c['pins'][pin]
   if nn is None:nn=f'unconnected-({ref}-Pad{pin})'
   pad.SetNet(net(nn))
  elif pin=='MP':pad.SetNet(net('GND'))
  if ref=='U1' and pin=='17':pad.SetLocalZoneConnection(p.ZONE_CONNECTION_FULL)
 b.Add(f);fs[ref]=f;c.update(x=x,y=y,angle=a)
def segment(a,z,layer=p.Edge_Cuts,width=.05):
 t=p.PCB_SHAPE(b);t.SetShape(p.SHAPE_T_SEGMENT);t.SetStart(V(*a));t.SetEnd(V(*z));t.SetLayer(layer);t.SetWidth(p.FromMM(width));b.Add(t)
for a,z in [((0,0),(100,0)),((100,0),(100,90)),((100,90),(0,90)),((0,90),(0,0))]:segment(a,z)
for i,(x,y) in enumerate([(3,3),(75,3),(3,87),(74.5,16)],1):
 f=p.FootprintLoad(str(L),'HOLE2_2');f.SetPosition(V(x,y));f.SetFPID(p.LIB_ID('C5','HOLE2_2'));f.SetReference('H'+str(i));f.SetValue('M2 2.2mm');f.Reference().SetVisible(False);f.Value().SetVisible(False);b.Add(f)
# Antenna field: keep all copper/vias/tracks away, on both layers.
z=p.ZONE(b);z.SetIsRuleArea(True);z.SetLayerSet(p.LSET.AllCuMask());z.SetDoNotAllowCopperPour(True);z.SetDoNotAllowTracks(True);z.SetDoNotAllowVias(True);z.SetDoNotAllowPads(False);z.Outline().NewOutline()
for x,y in [(0,0),(37,0),(37,16),(0,16)]:z.Outline().Append(p.FromMM(x),p.FromMM(y))
z.Outline().Outline(0).SetClosed(True)
b.Add(z)
# The inherited DM3AT footprint marks these areas only as drawing hatches.
# Enforce the contact-projection keepouts as real F.Cu rule areas.
for x0,y0,x1,y1 in [(-7.225,-7.275,-6.475,-4.025),(-7.225,-2.825,-6.475,.775),(-6.125,-1.425,-5.425,6.175),(-5.425,-2.725,3.275,-1.125),(2.925,6.975,5.475,8.325)]:
 z=p.ZONE(b);z.SetIsRuleArea(True);z.SetLayer(p.F_Cu);z.SetDoNotAllowCopperPour(True);z.SetDoNotAllowTracks(True);z.SetDoNotAllowVias(True);z.SetDoNotAllowPads(False);z.SetZoneName('DM3AT exposed contact projection')
 z.Outline().NewOutline()
 for x,y in [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]:z.Outline().Append(p.FromMM(66+x),p.FromMM(80.8+y))
 z.Outline().Outline(0).SetClosed(True);b.Add(z)
def text(s,x,y,size=1,layer=p.F_SilkS):
 t=p.PCB_TEXT(b);t.SetText(s);t.SetPosition(V(x,y));t.SetLayer(layer);t.SetTextSize(V(max(.8,size),max(.8,size)));t.SetTextThickness(p.FromMM(.15));b.Add(t)
text('ESP32-S3 AKKU C5',53,19.5,.9);text('25.5mm / 2x22',20.5,78.5,.8)
text('B1',4,43,.8);text('B2',4,57.5,.8);text('EXT + -',44,16.9,.8);text('EXT NTC',56.5,8,.8,p.Dwgs_User)
text('OLED 1 2 SCL SDA',55,26.5,.7);text('INT NTC',71,57.5,.8,p.Dwgs_User);text('100/500',42,26,.7)
text('PUSH ON/OFF',19,85.5,.8,p.Dwgs_User);text('INT',43,76,.8,p.Dwgs_User);text('EXT',43,80.1,.7);text('BAT JP3',48,72.5,.7)
for i,label in enumerate(['PWR','AKKU','LADEN','WLAN','BT']):
 t=p.PCB_TEXT(b);t.SetText(label);t.SetPosition(V(5.5,20+i*5));t.SetLayer(p.Dwgs_User);t.SetTextSize(V(.8,.8));t.SetTextThickness(p.FromMM(.12));t.SetTextAngle(p.EDA_ANGLE(90,p.DEGREES_T));b.Add(t)
for i,label in enumerate(['GND','3V3','SDA','SCL','IO1','IO2','IO39','IO40','IO41','IO42','IO47','GND']):
 t=p.PCB_TEXT(b);t.SetText(label);t.SetPosition(V(8.5+i*2.54,81.2));t.SetLayer(p.F_SilkS);t.SetTextSize(V(.8,.8));t.SetTextThickness(p.FromMM(.12));t.SetTextAngle(p.EDA_ANGLE(90,p.DEGREES_T));b.Add(t)
text('NO COPPER / ANTENNA',18.5,7,1,p.Dwgs_User)
# Display and DevKit envelopes are assembly drawing items, not copper obstacles.
for x,y,w,h in [(37.25,21.25,35.5,35.5),(6.75,15.5,28,63)]:
 for a,z in [((x,y),(x+w,y)),((x+w,y),(x+w,y+h)),((x+w,y+h),(x,y+h)),((x,y+h),(x,y))]:segment(a,z,p.Dwgs_User)
def at(ref,pin):
 a=next(a for a in fs[ref].Pads() if a.GetNumber()==str(pin));return p.ToMM(a.GetPosition().x),p.ToMM(a.GetPosition().y)
def track(nn,pts,width=.25,layer=p.F_Cu):
 for a,z in zip(pts,pts[1:]):
  t=p.PCB_TRACK(b);t.SetStart(V(*a));t.SetEnd(V(*z));t.SetWidth(p.FromMM(width));t.SetLayer(layer);t.SetNet(net(nn));b.Add(t)
def via(nn,x,y,size=.65,drill=.3):
 v=p.PCB_VIA(b);v.SetPosition(V(x,y));v.SetWidth(p.F_Cu,p.FromMM(size));v.SetDrill(p.FromMM(drill));v.SetViaType(p.VIATYPE_THROUGH);v.SetLayerPair(p.F_Cu,p.B_Cu);v.SetNet(net(nn));b.Add(v)
# Short, deterministic high-frequency switch connections are not delegated to router.
lp1=at('L1',1);lp2=at('L1',2)
# Sort by physical y to connect each switch node without crossing inductor lands.
upper,lower=sorted([('1',lp1),('2',lp2)],key=lambda a:a[1][1])
assert upper[0]=='1'
track('SW_L1',[at('U2',9),(21.8,54.5),(21.8,upper[1][1]),upper[1]],.3)
track('SW_L2',[at('U2',7),(21.8,55.5),(21.8,lower[1][1]),lower[1]],.3)
# Explicit short power-pin necks; the remaining power routing uses 0.5mm tracks.
track('VBAT',[at('U1',2),(17.6,27.75),(17.6,29.45),at('C2',1)],.25)
track('VBAT',[at('U1',3),(17.6,28.25)],.25)
track('VSYS',[at('U1',10),(22.6,28.25),(23,28),at('C3',1)],.25)
track('VSYS',[at('U1',11),(22.6,27.75),(22.6,28.25)],.25)
track('USB_FUSED',[at('U1',13),(20.75,25.3),(21.6,24.45),at('C1',1)],.25)
track('VSYS',[at('U2',10),(20.75,52.8)],.2)
track('VSYS',[(20.75,52.8),(20.75,51.3),at('C4',1)],.5)
track('ESP_5V',[at('U2',6),(20.75,57)],.25)
track('ESP_5V',[(20.75,57),(20.75,58.2),at('C6',1)],.5)
# Ground escape via pin 8; avoid filled/capped via-in-pad fabrication costs.
track('GND',[(20.75,28.3),at('U1',8),(20.75,30.5)],.25)
via('GND',20.75,30.5,.65,.3)
track('GND',[at('U2',8),(22.7,55)],.25);via('GND',22.7,55,.6,.3)
# Logic breakout prevents the PGOOD/EN1 south pads being boxed in by power/ground escapes.
track('PGOOD_N',[at('U1',7),(20.25,29.95),(19.9,30.3),(19.9,31.1)],.15);via('PGOOD_N',19.9,31.1)
track('USB_500_SEL',[at('U1',6),(19.75,29.95),(18.8,30.9),(18.8,31.4)],.15);via('USB_500_SEL',18.8,31.4)
# Large planes are filled after routing; do not obstruct router's own GND traces.
b.GetTitleBlock().SetTitle('ESP32-S3 AKKU / 3000mAh / microSD / OLED');b.GetTitleBlock().SetRevision('C5')
# Clip only body silkscreen that lies outside the manufacturable board edge.
for f in fs.values():
 for gr in list(f.GraphicalItems()):
  if gr.GetLayer()==p.F_SilkS and isinstance(gr,p.PCB_SHAPE):
   box=gr.GetBoundingBox()
   if box.GetX()<p.FromMM(.15) or box.GetY()<p.FromMM(.15) or box.GetRight()>p.FromMM(99.85) or box.GetBottom()>p.FromMM(89.85):f.Remove(gr)
for ref in ['J1','SW1','J6']:
 p.PCB_IO_MGR.PluginFind(p.PCB_IO_MGR.KICAD_SEXP).FootprintSave(str(L),fs[ref])
pro={'meta':{'filename':'esp32_akku_c8.kicad_pro','version':3},'board':{'design_settings':{'rules':{'min_clearance':.15,'min_copper_edge_clearance':.3,'min_hole_clearance':.25,'min_hole_to_hole':.25,'min_via_annular_width':.15,'min_through_hole_diameter':.2,'min_silk_clearance':.15,'min_text_height':.7,'min_text_thickness':.12}}},'net_settings':{'meta':{'version':4},'classes':[{'name':'Default','clearance':.15,'track_width':.2,'via_diameter':.65,'via_drill':.3,'bus_width':12,'wire_width':6}]}}
template=O/'references/project_template.json'
if not template.exists():template=O/'project_template.json'
if template.exists():
 full=json.loads(template.read_text());full['meta']['filename']='esp32_akku_c8.kicad_pro';full['sheets']=[];full['boards']=[];full['text_variables']={}
 full['board']['design_settings']['rules'].update(pro['board']['design_settings']['rules'])
 full['net_settings']['classes'][0].update(pro['net_settings']['classes'][0]);pro=full
powerclass=dict(pro['net_settings']['classes'][0]);powerclass.update(name='Power',priority=0,track_width=.5)
pro.setdefault('schematic',{}).update(connection_grid_size=50.0,meta={'version':1})
pro['net_settings']['classes']=[pro['net_settings']['classes'][0],powerclass]
pro['net_settings']['netclass_patterns']=[{'netclass':'Power','pattern':name} for name in ['USB_5V','USB_FUSED','PACK_PLUS','VBAT','VSYS','ESP_5V','3V3','SD_3V3','OLED_3V3','OLED_PWR1','OLED_PWR2']]
(C/'esp32_akku_c8.kicad_pro').write_text(json.dumps(pro,indent=2));(C/'seed.kicad_pro').write_text(json.dumps(pro,indent=2));(O/'design.json').write_text(json.dumps(d,indent=2));p.SaveBoard(str(C/'seed.kicad_pcb'),b)
assert p.ExportSpecctraDSN(b,str(C/'route.dsn'))
# Exported DSN classes are reproducible router settings, not DRC exclusions.
path=C/'route.dsn';s=path.read_text();start=s.index('(class kicad_default ');end=s.index('(circuit',start)
import re
power=['USB_5V','USB_FUSED','PACK_PLUS','VBAT','VSYS','ESP_5V','3V3','SD_3V3','OLED_3V3','OLED_PWR1','OLED_PWR2']
head=s[start:end]
for name in power:head=re.sub(r'(?<!\S)'+re.escape(name)+r'(?!\S)','',head)
s=s[:start]+head+s[end:]
idx=s.index('  (wiring')
new='    (class Power '+' '.join(power)+' (circuit (use_via "Via[0-1]_650:300_um")) (rule (width 500) (clearance 150)))\n'
# Insert before the closing parenthesis of the network section.
idx=s.rfind('  )',0,idx);s=s[:idx]+new+s[idx:];path.write_text(s)
print('PCB seed:',len(cs),'components,',len(nets),'nets')
os._exit(0)
