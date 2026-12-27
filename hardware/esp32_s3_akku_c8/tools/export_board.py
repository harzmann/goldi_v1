from pathlib import Path
import sys,json,csv,math,os,collections
import pcbnew as p
O=Path(sys.argv[1]);C=O/'cad';d=json.loads((O/'design.json').read_text());cs=d['components'];b=p.LoadBoard(str(C/'esp32_akku_c8.kicad_pcb'));mm=p.ToMM;stitched=[]
fs={f.GetReference():f for f in b.GetFootprints()}
expected={(c['ref'],pin):net for c in cs for pin,net in c['pins'].items() if net is not None}
actual={(f.GetReference(),a.GetNumber()):a.GetNetname() for f in b.GetFootprints() for a in f.Pads() if a.GetNumber() and a.GetNetname() and not a.GetNetname().startswith('unconnected-')}
assert actual==expected,('PCB-manifest mismatch',set(actual.items())^set(expected.items()))
for c in cs:
 f=fs[c['ref']];assert f.GetPath().AsString()==c['schematic_path'],c['ref']
 assert abs(mm(f.GetPosition().x)-c['x'])<1e-6 and abs(mm(f.GetPosition().y)-c['y'])<1e-6,('Placement mismatch',c['ref'])
 assert abs((f.GetOrientationDegrees()-c['angle'])%360)<1e-6,('Rotation mismatch',c['ref'])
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
