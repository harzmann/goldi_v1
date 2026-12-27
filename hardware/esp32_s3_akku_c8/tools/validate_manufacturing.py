"""Manufacturing checks beyond net connectivity: top assembly and no SMD via holes."""
from pathlib import Path
import pcbnew as p,json,sys,os
O=Path(sys.argv[1]);b=p.LoadBoard(str(O/'cad/esp32_akku_c8.kicad_pcb'));bad=[]
for v in b.GetTracks():
 if not isinstance(v,p.PCB_VIA):continue
 x,y=v.GetPosition().x,v.GetPosition().y;r=v.GetDrill()/2
 for f in b.GetFootprints():
  for a in f.Pads():
   if a.GetAttribute()!=p.PAD_ATTRIB_SMD:continue
   bb=a.GetBoundingBox();dx=max(bb.GetX()-x,0,x-bb.GetRight());dy=max(bb.GetY()-y,0,y-bb.GetBottom())
   if (dx*dx+dy*dy)**.5<r:bad.append([f.GetReference(),a.GetNumber(),p.ToMM(x),p.ToMM(y)])
assert not bad,('Via drill intersects SMD land bounding box',bad)
assert all(f.GetLayer()==p.F_Cu for f in b.GetFootprints())
assert b.GetCopperLayerCount()==2
out={'SMD_pad_bounding_boxes_intersected_by_via_drills':0,'all_components_on_top':True,'copper_layers':2,'filled_or_capped_vias_required':False,'routing_option':'--router.autorouter.via_touching_pad=false','physical_validation':False}
(O/'release/manufacturing_validation.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2),flush=True);os._exit(0)
