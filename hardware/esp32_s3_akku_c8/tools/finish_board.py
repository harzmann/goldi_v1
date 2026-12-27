"""Import final Specctra session, fill both GND planes, export audit and placement."""
from pathlib import Path
import json,sys,csv,math,os,collections,xml.etree.ElementTree as ET
import gc
gc.disable()
import pcbnew as p
from shapely.geometry import Point,LineString,box
O=Path(sys.argv[1]);C=O/'cad';d=json.loads((O/'design.json').read_text());cs=d['components']
print('finish stage 0',flush=True)
b=p.LoadBoard(str(C/'seed.kicad_pcb'))
print('finish stage 1',flush=True)
# Native project is loaded by CLI checks; keep Python board ownership local.
settings=b.GetDesignSettings();settings.m_MinClearance=p.FromMM(.15)
b.GetDesignSettings().m_NetSettings.GetDefaultNetclass().SetClearance(p.FromMM(.15))
ses=Path(sys.argv[2]) if len(sys.argv)>2 else C/'release_v2.ses'
print('finish stage 2',flush=True)
assert p.ImportSpecctraSES(b,str(ses)),'Specctra import failed'
print('finish stage 3',flush=True)
V=lambda x,y:p.VECTOR2I(p.FromMM(x),p.FromMM(y));mm=p.ToMM
for t in b.GetTracks():
 if isinstance(t,p.PCB_VIA):t.SetFrontTentingMode(p.TENTING_MODE_TENTED);t.SetBackTentingMode(p.TENTING_MODE_TENTED)
 elif t.GetWidth()<p.FromMM(.15):t.SetWidth(p.FromMM(.15))
print('finish stage 4',flush=True)
gnd=b.FindNet('GND')
netxml=ET.parse(O/'release/schematic.net.xml').getroot()
symbol_values={c.attrib['ref']:c.findtext('value') for c in netxml.findall('./components/comp')}
nc_names={(n.attrib['ref'],n.attrib['pin']):net.attrib['name'] for net in netxml.findall('./nets/net') if net.attrib['name'].startswith('unconnected-') for n in net.findall('node')}
new_nets={}
print('finish stage 5',flush=True)
for f in b.GetFootprints():
 if f.GetReference() in ['SW1','SW2','SW3']:
  rx,ry={'SW1':(22,76.8),'SW2':(9,49),'SW3':(9,63.5)}[f.GetReference()]
  f.Reference().SetPosition(V(rx,ry));f.Reference().SetTextAngle(p.EDA_ANGLE(0,p.DEGREES_T))
 if f.GetReference() in symbol_values:f.SetValue(symbol_values[f.GetReference()])
 if f.GetReference() in {c['ref'] for c in cs}:
  flag=next(c.get('dnp',False) for c in cs if c['ref']==f.GetReference())
  f.SetAttributes((f.GetAttributes() & ~p.FP_DNP) | (p.FP_DNP if flag else 0))
 for a in f.Pads():
  key=(f.GetReference(),a.GetNumber())
  if key in nc_names:
   nn=nc_names[key]
   if nn not in new_nets:new_nets[nn]=p.NETINFO_ITEM(b,nn);b.Add(new_nets[nn])
   a.SetNet(new_nets[nn])
  if a.GetNetname()=='GND' and (a.GetAttribute()==p.PAD_ATTRIB_SMD or f.GetReference() in ['J1','J2','J5']):a.SetLocalZoneConnection(p.ZONE_CONNECTION_FULL)
print('finish stage 6',flush=True)
for layer in [p.F_Cu,p.B_Cu]:
 z=p.ZONE(b);z.SetLayer(layer);z.SetNet(gnd);z.SetLocalClearance(p.FromMM(.15));z.SetMinThickness(p.FromMM(.15));z.SetThermalReliefGap(p.FromMM(.2));z.SetThermalReliefSpokeWidth(p.FromMM(.25));z.SetPadConnection(p.ZONE_CONNECTION_THERMAL)
 z.SetIslandRemovalMode(p.ISLAND_REMOVAL_MODE_ALWAYS);z.Outline().NewOutline()
 for x,y in [(.3,.3),(99.7,.3),(99.7,89.7),(.3,89.7)]:z.Outline().Append(p.FromMM(x),p.FromMM(y))
 z.Outline().Outline(0).SetClosed(True);b.Add(z)
stitched=[]
print('finish stage 7',flush=True)
assert p.ZONE_FILLER(b).Fill(b.Zones()),'Copper fill failed'
print('finish stage 8',flush=True)
p.SaveBoard(str(C/'esp32_akku_c8.kicad_pcb'),b)
fs={f.GetReference():f for f in b.GetFootprints()}
expected={(c['ref'],pin):net for c in cs for pin,net in c['pins'].items() if net is not None}
actual={(f.GetReference(),a.GetNumber()):a.GetNetname() for f in b.GetFootprints() for a in f.Pads() if a.GetNumber() and a.GetNetname() and not a.GetNetname().startswith('unconnected-')}
assert actual==expected,('PCB-manifest mismatch',set(actual.items())^set(expected.items()))
for c in cs:assert fs[c['ref']].GetPath().AsString()==c['schematic_path'],c['ref']
assert abs(mm(fs['J5'].GetPosition().x-fs['J4'].GetPosition().x)-25.5)<1e-6
assert all(len(list(fs[r].Pads()))==22 for r in ['J4','J5'])
R=O/'release';R.mkdir(exist_ok=True)
def write(name,fields,rows):
 with (R/name).open('w',newline='',encoding='utf-8-sig') as f:w=csv.writer(f);w.writerow(fields);w.writerows(rows)
variants={'Standard_USB':[]}
for name,dnp in variants.items():
 parts=[c for c in cs if c['ref'] not in dnp]
 write(name+'_BOM.csv',['Designator','Value','MPN_or_specification','Footprint','Assembly'],[[c['ref'],c['value'],c['mpn'],c['footprint'],c['method']] for c in parts])
 positions=[]
 for c in parts:
  if c['method']!='SMT':continue
  f=fs[c['ref']];bb=f.GetBoundingBox(False,False);x=mm(f.GetPosition().x);y=mm(f.GetPosition().y)
  if c['ref']=='J6':
   x+=.15*math.sin(math.radians(f.GetOrientationDegrees()));y+=.15*math.cos(math.radians(f.GetOrientationDegrees()))
  if c['ref'] in ['J3','J9']:y+=.45 # SH connector's plastic body center versus KiCad anchor.
  positions.append([c['ref'],f'{x:.4f}',f'{90-y:.4f}','Top',f'{f.GetOrientationDegrees()%360:.2f}'])
 write(name+'_CPL_SMT.csv',['Designator','Mid X (mm)','Mid Y (mm)','Layer','Rotation (deg CCW)'],positions)
write('pad_net_map.csv',['Ref','Pin','Net','X_mm_top_left','Y_mm_top_left','Drill_mm'],[[f.GetReference(),a.GetNumber(),a.GetNetname(),f'{mm(a.GetPosition().x):.6f}',f'{mm(a.GetPosition().y):.6f}',f'{mm(a.GetDrillSize().x):.3f}'] for f in b.GetFootprints() for a in f.Pads()])
widths=collections.defaultdict(lambda:collections.Counter())
for t in b.GetTracks():
 if isinstance(t,p.PCB_VIA):continue
 widths[t.GetNetname()][f'{mm(t.GetWidth()):.3f}']+=round(mm(t.GetLength()),3)
(R/'routing_widths.json').write_text(json.dumps({net:dict(v) for net,v in widths.items()},indent=2))
summary={'pcb_manifest_pairs_checked':len(expected),'pcb_pin_net_match':True,'schematic_paths_match':True,'socket_row_spacing_mm':25.5,'board_mm':[100,90,1.6],'copper_layers':2,'tracks_and_vias':len(b.GetTracks()),'ground_stitching_added_mm':stitched,'placement_body_center_offset_mm':{'J3':[0,.45],'J9':[0,.45],'J6':[0,-.15]},'physical_tested':False,'pin1_assembly_preview_required':True,'source_router':'Freerouting 2.6.0; final KiCad DRC is authoritative'}
(R/'pcb_manifest_validation.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2),flush=True);os._exit(0)
