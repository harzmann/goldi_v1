"""KiCad Python: audited manufacturer dimensions, component side view."""
from pathlib import Path
import sys,os,pcbnew as p
O=Path(sys.argv[1]);L=O/'cad/C8.pretty';b=p.BOARD();V=lambda x,y:p.VECTOR2I(p.FromMM(x),p.FromMM(y))
def new(name):
 f=p.FOOTPRINT(b);f.SetFPID(p.LIB_ID('C6',name));f.SetAttributes(p.FP_THROUGH_HOLE);return f
def pad(f,n,x,y,d,dr):
 a=p.PAD(f);a.SetNumber(n);a.SetAttribute(p.PAD_ATTRIB_PTH);a.SetShape(p.PAD_SHAPE_RECT if n=='1' else p.PAD_SHAPE_CIRCLE);a.SetPosition(V(x,y));a.SetSize(V(d,d));a.SetDrillSize(V(dr,dr));ls=p.LSET.AllCuMask();ls.AddLayer(p.F_Mask);ls.AddLayer(p.B_Mask);a.SetLayerSet(ls);f.Add(a)
def rect(f,x0,y0,x1,y1,layer):
 for u,v in [((x0,y0),(x1,y0)),((x1,y0),(x1,y1)),((x1,y1),(x0,y1)),((x0,y1),(x0,y0))]:
  a=p.PCB_SHAPE(f);a.SetShape(p.SHAPE_T_SEGMENT);a.SetStart(V(*u));a.SetEnd(V(*v));a.SetWidth(p.FromMM(.05 if layer==p.F_CrtYd else .1));a.SetLayer(layer);f.Add(a)
def save(f,name):
 f.SetValue(name);f.SetReference('REF**');p.PCB_IO_MGR.PluginFind(p.PCB_IO_MGR.KICAD_SEXP).FootprintSave(str(L),f)
f=new('TACT_SIDE')
for n,x,y,d,dr in [('1',-2.25,2.5,1.9,1.),('2',2.25,2.5,1.9,1.),('',-3.5,0,2.2,1.3),('',3.5,0,2.2,1.3)]:pad(f,n,x,y,d,dr)
rect(f,-3.75,.15,3.75,3.65,p.F_Fab);rect(f,-1.75,-5.85,1.75,.15,p.F_Fab);rect(f,-4.75,-6.1,4.75,3.9,p.F_CrtYd);save(f,'TACT_SIDE')
f=new('PUSH_LATCH')
for n,x,y in [('1',-1.5,0),('2',-1.5,3.2),('3',-1.5,6.4),('4',1.5,0),('5',1.5,3.2),('6',1.5,6.4)]:pad(f,n,x,y,1.8,1.3)
for x,y in [(-3.25,-2.6),(3.25,9.)]:pad(f,'',x,y,2.5,1.6)
rect(f,-3.85,-2.9,3.85,9.3,p.F_Fab);rect(f,-1.65,-15.8,1.65,-2.9,p.F_Fab);rect(f,-4.75,-16.05,4.75,10.5,p.F_CrtYd);save(f,'PUSH_LATCH')
f=new('LED3_LONG');pad(f,'1',-1.27,0,1.8,.9);pad(f,'2',1.27,0,1.8,.9)
rect(f,-2.4,-2.4,2.4,2.4,p.F_CrtYd)
a=p.PCB_SHAPE(f);a.SetShape(p.SHAPE_T_CIRCLE);a.SetCenter(V(0,0));a.SetEnd(V(2,0));a.SetLayer(p.F_Fab);a.SetWidth(p.FromMM(.1));f.Add(a);save(f,'LED3_LONG')
print('Created C5 direct-control footprints',flush=True);os._exit(0)
