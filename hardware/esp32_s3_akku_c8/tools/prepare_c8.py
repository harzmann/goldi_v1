"""C8: rotate microSD toward upper/rear edge; keep the C7 terminal layout."""
from pathlib import Path
import json,sys,os,gc
gc.disable()
import pcbnew as p
from shapely.geometry import LineString,Point,box
O=Path(sys.argv[1]);C=O/'cad';D=json.loads((O/'design.json').read_text());by={x['ref']:x for x in D['components']}
V=lambda x,y:p.VECTOR2I(p.FromMM(x),p.FromMM(y));mm=p.ToMM
b=p.LoadBoard(str(C/'esp32_akku_c8.kicad_pcb'));fs={f.GetReference():f for f in b.GetFootprints()}
old=fs['J6'].GetPosition();oldpos=V(mm(old.x),mm(old.y));oldangle=fs['J6'].GetOrientationDegrees()
new=by['J6'];delta=V(new['x']-mm(old.x),new['y']-mm(old.y));turn=new['angle']-oldangle
zones=list(b.Zones())
for z in zones:
 if z.GetIsRuleArea() and z.GetZoneName()=='DM3AT exposed contact projection':
  z.Rotate(oldpos,p.EDA_ANGLE(turn,p.DEGREES_T));z.Move(delta)
changed=['J6','J2','J3','JP1','R12','R13','R6','D1']
for ref in changed:
 c=by[ref];f=fs[ref];f.SetOrientationDegrees(c['angle']);f.SetPosition(V(c['x'],c['y']))
 f.Reference().SetPosition(V(c['x'],c['y']));f.Reference().SetLayer(p.F_Fab)
area=box(37,0,74,28).union(box(18,70,37,90));items=list(b.GetTracks());removed=0
for t in items:
 if isinstance(t,p.PCB_VIA):g=Point(mm(t.GetPosition().x),mm(t.GetPosition().y)).buffer(mm(t.GetWidth(p.F_Cu))/2)
 else:g=LineString([(mm(a.x),mm(a.y)) for a in [t.GetStart(),t.GetEnd()]]).buffer(mm(t.GetWidth())/2)
 if t.GetNetname().startswith('SD_') or t.GetNetname() in ['EXT_BAT_PLUS','EXT_TEMP'] or area.intersects(g):b.Remove(t);removed+=1
for z in zones:
 if not z.GetIsRuleArea():b.Remove(z)
b.GetTitleBlock().SetRevision('C8');p.SaveBoard(str(C/'seed.kicad_pcb'),b)
assert p.ExportSpecctraDSN(b,str(C/'route.dsn'))
dsn=(C/'route.dsn').read_text();dsn=dsn.replace('(path pcb 0  100000 -90000  0 -90000  0 0  100000 0  100000 -90000)','(path pcb 0  100000 -89900  0 -89900  0 0  100000 0  100000 -89900)');(C/'route.dsn').write_text(dsn)
(O/'release/connection_revision.json').write_text(json.dumps({'revision':'C8','moved_components':{r:[by[r]['x'],by[r]['y'],by[r]['angle']] for r in changed},'SD_contact_keepout_rotation_deg':turn,'SD_contact_keepout_translation_mm':[mm(delta.x),mm(delta.y)],'removed_routing_items':removed,'terminal_and_holder_unchanged_from_C7':True,'OLED_mounting_holes_added':False,'pin_order_unchanged':True},indent=2))
print('C8 seed ready;',removed,'routing items removed; SD rotation',turn,flush=True);os._exit(0)
