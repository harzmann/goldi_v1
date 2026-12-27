"""KiCad Python: give the PS-22F02LA flat contact terminals insertion clearance."""
from pathlib import Path
import sys,os,pcbnew as p
O=Path(sys.argv[1])
for name in ['seed.kicad_pcb','esp32_akku_c8.kicad_pcb']:
 path=O/'cad'/name;b=p.LoadBoard(str(path));count=0
 for f in b.GetFootprints():
  if f.GetReference()!='SW1':continue
  for a in f.Pads():
   if a.GetNumber() in ['1','2','3','4','5','6']:
    a.SetDrillSize(p.VECTOR2I(p.FromMM(1.3),p.FromMM(1.3)));count+=1
 assert count==6
 p.SaveBoard(str(path),b)
 print(name,': six contact drills now1.3mm; copper pad positions and sizes unchanged',flush=True)
os._exit(0)
