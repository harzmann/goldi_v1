"""Route the remaining SD supply at 0.5mm using a checked two-layer grid."""
from pathlib import Path
import sys,os,math,heapq,json
import pcbnew as p
import numpy as np
from shapely.geometry import Point,LineString,box,Polygon
from shapely.ops import unary_union
from shapely import contains_xy
O=Path(sys.argv[1]);C=O/'cad';b=p.LoadBoard(str(C/'esp32_akku_c8.kicad_pcb'));mm=p.ToMM;V=lambda x,y:p.VECTOR2I(p.FromMM(x),p.FromMM(y));net=b.FindNet('SD_3V3').GetNetCode()
def reuse_target_via():
 target=(50.6141,47.3835);all_items=list(b.GetTracks());near=[]
 for v in all_items:
  if not isinstance(v,p.PCB_VIA) or v.GetNetCode()!=net:continue
  q=v.GetPosition();xy=(mm(q.x),mm(q.y))
  if 1e-5<math.dist(xy,target)<.5:near.append((v,q))
 for v,q in near:
  for t in all_items:
   if isinstance(t,p.PCB_VIA):continue
   if t.GetStart()==q:t.SetStart(V(*target))
   if t.GetEnd()==q:t.SetEnd(V(*target))
  b.Remove(v)
 return all_items
if '--reuse-only' in sys.argv:
 held=reuse_target_via();assert p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(C/'esp32_akku_c8.kicad_pcb'),b);print('Reused existing SD supply via',flush=True);os._exit(0)
tracks=list(b.GetTracks());footprints=list(b.GetFootprints());zones=list(b.Zones())
# Remove the redundant trial overlay; retain the existing 0.5mm branch.
for t in tracks:
 if not isinstance(t,p.PCB_VIA) and t.GetNetCode()==net and abs(mm(t.GetWidth())-.25)<1e-6:
  a,z=t.GetStart(),t.GetEnd()
  if abs(mm(a.y)-45)<1e-6 and abs(mm(z.y)-45)<1e-6 and abs(mm(a.x-z.x))<.8:b.Remove(t)
width=.5;clearance=.16;via_r=.325;step=.1;x0,y0=38.,15.;xs=np.arange(x0,73.01,step);ys=np.arange(y0,52.01,step);xx,yy=np.meshgrid(xs,ys);ny,nx=xx.shape
obstacles=[[],[]];via_obstacles=[]
for t in tracks:
 if t.GetNetCode()==net:continue
 if isinstance(t,p.PCB_VIA):
  q=t.GetPosition();g=Point(mm(q.x),mm(q.y));r=mm(t.GetWidth(p.F_Cu))/2
  for layer in [0,1]:obstacles[layer].append(g.buffer(r+width/2+clearance))
  via_obstacles.append(g.buffer(r+via_r+clearance))
 else:
  g=LineString([(mm(a.x),mm(a.y)) for a in [t.GetStart(),t.GetEnd()]]);r=mm(t.GetWidth())/2;layer=0 if t.GetLayer()==p.F_Cu else 1
  obstacles[layer].append(g.buffer(r+width/2+clearance));via_obstacles.append(g.buffer(r+via_r+clearance))
for f in footprints:
 for pad in f.Pads():
  bb=pad.GetBoundingBox();g=box(mm(bb.GetX()),mm(bb.GetY()),mm(bb.GetRight()),mm(bb.GetBottom()))
  if pad.GetAttribute()==p.PAD_ATTRIB_SMD:via_obstacles.append(g.buffer(.17))
  if pad.GetNetCode()==net:continue
  for i,layer in enumerate([p.F_Cu,p.B_Cu]):
   if pad.IsOnLayer(layer):obstacles[i].append(g.buffer(width/2+clearance))
  via_obstacles.append(g.buffer(via_r+clearance))
for z in zones:
 if not z.GetIsRuleArea():continue
 outline=z.Outline().Outline(0);g=Polygon([(mm(outline.CPoint(i).x),mm(outline.CPoint(i).y)) for i in range(outline.PointCount())])
 for i,layer in enumerate([p.F_Cu,p.B_Cu]):
  if z.IsOnLayer(layer) and z.GetDoNotAllowTracks():obstacles[i].append(g.buffer(width/2+.03))
 if z.GetDoNotAllowVias():via_obstacles.append(g.buffer(via_r+.03))
blocked=[contains_xy(unary_union(q),xx,yy) for q in obstacles];via_block=contains_xy(unary_union(via_obstacles),xx,yy)
start_xy=(52.325,16.725);goal_xy=(50.6141,47.3835)
def index(pt,layer):return (layer,int(round((pt[1]-y0)/step)),int(round((pt[0]-x0)/step)))
start=index(start_xy,0);goal=index(goal_xy,1)
assert not blocked[start[0]][start[1],start[2]],'Start blocked';assert not blocked[goal[0]][goal[1],goal[2]],'Goal blocked'
def heuristic(s):return math.hypot(s[1]-goal[1],s[2]-goal[2])*step+(0 if s[0]==goal[0] else 2)
cost={start:0};parent={};queue=[(heuristic(start),0,start)];found=False
while queue:
 _,g,s=heapq.heappop(queue)
 if g!=cost.get(s):continue
 if s==goal:found=True;break
 layer,y,x=s
 for dy,dx in [(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(-1,1),(1,-1),(1,1)]:
  a,c=y+dy,x+dx
  if not (0<=a<ny and 0<=c<nx) or blocked[layer][a,c]:continue
  if dx and dy and (blocked[layer][y,c] or blocked[layer][a,x]):continue
  n=(layer,a,c);ng=g+math.hypot(dx,dy)*step
  if ng<cost.get(n,float('inf')):cost[n]=ng;parent[n]=s;heapq.heappush(queue,(ng+heuristic(n),ng,n))
 if not via_block[y,x] and not blocked[1-layer][y,x]:
  n=(1-layer,y,x);ng=g+5
  if ng<cost.get(n,float('inf')):cost[n]=ng;parent[n]=s;heapq.heappush(queue,(ng+heuristic(n),ng,n))
print('Search diagnostics',len(cost),'states',[(layer,sum(k[0]==layer for k in cost)) for layer in [0,1]],'start',start,'goal',goal,flush=True)
assert found,'No 0.5mm SD supply path found'
path=[goal]
while path[-1]!=start:path.append(parent[path[-1]])
path.reverse()
def pos(s):return (round(float(xs[s[2]]),6),round(float(ys[s[1]]),6))
def add(a,z,layer):
 if a==z:return
 t=p.PCB_TRACK(b);t.SetLayer(p.F_Cu if layer==0 else p.B_Cu);t.SetNetCode(net);t.SetWidth(p.FromMM(width));t.SetStart(V(*a));t.SetEnd(V(*z));b.Add(t)
add(start_xy,pos(start),0);add(pos(goal),goal_xy,1)
run=path[0];last=run;direction=None;vias=[]
for s in path[1:]:
 if s[0]!=last[0]:
  add(pos(run),pos(last),last[0]);x,y=pos(s);v=p.PCB_VIA(b);v.SetPosition(V(x,y));v.SetWidth(p.FromMM(.65));v.SetDrill(p.FromMM(.3));v.SetViaType(p.VIATYPE_THROUGH);v.SetLayerPair(p.F_Cu,p.B_Cu);v.SetNetCode(net);v.SetFrontTentingMode(p.TENTING_MODE_TENTED);v.SetBackTentingMode(p.TENTING_MODE_TENTED);b.Add(v);vias.append([x,y]);run=s;direction=None
 else:
  new=(s[1]-last[1],s[2]-last[2])
  if direction is not None and new!=direction:add(pos(run),pos(last),last[0]);run=last
  direction=new
 last=s
add(pos(run),pos(last),last[0]);held=reuse_target_via();assert p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(C/'esp32_akku_c8.kicad_pcb'),b)
(O/'release/SD_supply_route.json').write_text(json.dumps({'width_mm':width,'clearance_search_mm':clearance,'grid_mm':step,'length_cost_mm':cost[goal],'vias':[q for q in vias if math.dist(q,goal_xy)>=.5],'reused_existing_target_via':True,'source_pad':'J6.4','target':'existing SD_3V3 via','physical_tested':False,'authoritative_check':'KiCad DRC'},indent=2));print('SD supply path:',len(path),'nodes;',len(vias),'vias;',cost[goal],'cost mm',flush=True);os._exit(0)
