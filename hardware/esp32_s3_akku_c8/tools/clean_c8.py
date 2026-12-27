"""Remove DRC-reported dangling segments and reposition the moved selector labels."""
from pathlib import Path
import json,sys,os
import pcbnew as p
O=Path(sys.argv[1]);C=O/'cad';b=p.LoadBoard(str(C/'esp32_akku_c8.kicad_pcb'))
d=json.loads((O/'release/drc.json').read_text());ids={a['uuid'] for v in d['violations'] if v['type']=='track_dangling' for a in v['items']}
from shapely.geometry import LineString,Point,box
items=list(b.GetTracks());footprints=list(b.GetFootprints());removed=0;trimmed=0
mm=p.ToMM
# Join router endpoints which differ only by <=2um rounding; pad/via anchors
# remain fixed. This preserves tiny connecting links before dangling cleanup.
records=[]
for f in footprints:
 for pad in f.Pads():
  for layer in [p.F_Cu,p.B_Cu]:
   if pad.GetNetCode()>0 and pad.IsOnLayer(layer):
    q=pad.GetPosition();records.append((pad.GetNetCode(),layer,q.x,q.y,0,None,None))
for t in items:
 if isinstance(t,p.PCB_VIA):
  q=t.GetPosition()
  for layer in [p.F_Cu,p.B_Cu]:records.append((t.GetNetCode(),layer,q.x,q.y,1,None,None))
 else:
  for end,q in [(0,t.GetStart()),(1,t.GetEnd())]:records.append((t.GetNetCode(),t.GetLayer(),q.x,q.y,2,t,end))
parents=list(range(len(records)));buckets={}
def root(i):
 while parents[i]!=i:parents[i]=parents[parents[i]];i=parents[i]
 return i
for i,r in enumerate(records):
 net,layer,x,y=r[:4];bx,by=x//2000,y//2000
 for dx in [-1,0,1]:
  for dy in [-1,0,1]:
   for j in buckets.get((net,layer,bx+dx,by+dy),[]):
    q=records[j]
    if (q[2]-x)**2+(q[3]-y)**2<=2000**2:parents[root(i)]=root(j)
 buckets.setdefault((net,layer,bx,by),[]).append(i)
groups={}
for i,r in enumerate(records):groups.setdefault(root(i),[]).append(i)
snapped=0
for group in groups.values():
 target=min((records[i] for i in group),key=lambda q:(q[4],q[2],q[3]));x,y=target[2:4]
 for i in group:
  r=records[i]
  if r[5] is not None and (r[2],r[3])!=(x,y):
   (r[5].SetStart if r[6]==0 else r[5].SetEnd)(p.VECTOR2I(x,y));snapped+=1
zero_removed=0
for t in items:
 if not isinstance(t,p.PCB_VIA) and t.GetStart()==t.GetEnd():b.Remove(t);zero_removed+=1
if snapped or zero_removed:
 assert p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(C/'esp32_akku_c8.kicad_pcb'),b)
 print('Endpoint normalization:',snapped,'snapped;',zero_removed,'zero-length removed',flush=True);os._exit(0)
for t in items:
 if t.m_Uuid.AsString() not in ids or isinstance(t,p.PCB_VIA):continue
 if t.m_Uuid.AsString()=='16e97ad6-08a4-40f4-aeb9-7f413f2f333f':
  # Redundant diagonal inside two overlapping 0.5mm ESP_5V branches.
  b.Remove(t);removed+=1;continue
 line=LineString([(mm(a.x),mm(a.y)) for a in [t.GetStart(),t.GetEnd()]]);positions=[]
 if t.GetNetname()=='ESP_5V' and line.length<.4 and 25.3<mm(t.GetStart().x)<26 and 65<mm(t.GetStart().y)<66:
  # Redundant diagonal inside overlapping 0.5mm supply branches.
  b.Remove(t);removed+=1;continue
 if line.length<.2:b.Remove(t);removed+=1;continue
 for u in items:
  if u==t or u.GetNetCode()!=t.GetNetCode():continue
  if isinstance(u,p.PCB_VIA):
   pt=Point(mm(u.GetPosition().x),mm(u.GetPosition().y))
   if pt.distance(line)<.001:positions.append(line.project(pt))
  elif u.GetLayer()==t.GetLayer():
   cross=line.intersection(LineString([(mm(a.x),mm(a.y)) for a in [u.GetStart(),u.GetEnd()]]))
   if cross.is_empty:continue
   geoms=list(cross.geoms) if hasattr(cross,'geoms') else [cross]
   for g in geoms:
    if g.geom_type=='Point':positions.append(line.project(g))
    elif g.geom_type=='LineString':positions.extend(line.project(Point(v)) for v in [g.coords[0],g.coords[-1]])
 for f in footprints:
  for pad in f.Pads():
   if pad.GetNetCode()!=t.GetNetCode() or not pad.IsOnLayer(t.GetLayer()):continue
   bb=pad.GetBoundingBox();shape=box(mm(bb.GetX()),mm(bb.GetY()),mm(bb.GetRight()),mm(bb.GetBottom()))
   if shape.intersects(line):positions.append(line.project(Point(mm(pad.GetPosition().x),mm(pad.GetPosition().y))))
 if len(positions)>=2 and max(positions)-min(positions)>.0005:
  lo,hi=min(positions),max(positions)
  t.SetStart(p.VECTOR2I(p.FromMM(line.interpolate(lo).x),p.FromMM(line.interpolate(lo).y)));t.SetEnd(p.VECTOR2I(p.FromMM(line.interpolate(hi).x),p.FromMM(line.interpolate(hi).y)));trimmed+=1
 else:b.Remove(t);removed+=1
# Remove only DRC-reported redundant vias and duplicated board legends.
via_ids={a['uuid'] for v in d['violations'] if v['type']=='via_dangling' for a in v['items']}
for t in items:
 if isinstance(t,p.PCB_VIA) and t.m_Uuid.AsString() in via_ids:b.Remove(t)
all_drawings=list(b.GetDrawings());seen=set()
for t in all_drawings:
 if not isinstance(t,p.PCB_TEXT):continue
 key=(t.GetText(),t.GetLayer(),t.GetPosition().x,t.GetPosition().y)
 if key in seen or t.GetText() in ['25.5mm / 2x22','ESP32-S3 AKKU C7','100/500','EXT + -']:b.Remove(t)
 else:seen.add(key)
drawings=list(b.GetDrawings())
for t in drawings:
 if not isinstance(t,p.PCB_TEXT):continue
 v=t.GetText();pos=t.GetPosition();x,y=p.ToMM(pos.x),p.ToMM(pos.y)
 if v in ['INT','EXT'] and 40<x<60:
  t.SetPosition(p.VECTOR2I(p.FromMM(54.5),p.FromMM(71.5 if v=='INT' else 76.58)));t.SetLayer(p.B_SilkS);t.SetMirrored(True)
 if v=='BAT JP3':t.SetPosition(p.VECTOR2I(p.FromMM(54.5),p.FromMM(78.0)))
# Revision and relocated charge-current selector legend in the free SD area.
texts=[t for t in drawings if isinstance(t,p.PCB_TEXT)]
if not any(t.GetText()=='C8 / GOLDI' for t in texts):
 t=p.PCB_TEXT(b);t.SetText('C8 / GOLDI');t.SetLayer(p.F_SilkS);t.SetPosition(p.VECTOR2I(p.FromMM(30),p.FromMM(83)));t.SetTextSize(p.VECTOR2I(p.FromMM(1),p.FromMM(1)));t.SetTextThickness(p.FromMM(.15));b.Add(t)
if not any(t.GetText()=='100/500' for t in texts):
 t=p.PCB_TEXT(b);t.SetText('100/500');t.SetLayer(p.B_SilkS);t.SetMirrored(True);t.SetPosition(p.VECTOR2I(p.FromMM(39),p.FromMM(29.4)));t.SetTextSize(p.VECTOR2I(p.FromMM(.7),p.FromMM(.7)));t.SetTextThickness(p.FromMM(.12));b.Add(t)
# Direct ground connection avoids a starved thermal at the unused jumper pad.
for f in footprints:
 if f.GetReference()=='JP2':
  for pad in f.Pads():
   if pad.GetNumber()=='5' and pad.GetNetname()=='GND':pad.SetLocalZoneConnection(p.ZONE_CONNECTION_FULL)
assert p.ZONE_FILLER(b).Fill(b.Zones())
p.SaveBoard(str(C/'esp32_akku_c8.kicad_pcb'),b)
print('Dangling cleanup:',removed,'removed,',trimmed,'trimmed',flush=True);os._exit(0)
