"""Join the SD switch output to its existing supply branch; final DRC required."""
from pathlib import Path
import sys,os,pcbnew as p
O=Path(sys.argv[1]);C=O/'cad';b=p.LoadBoard(str(C/'esp32_akku_c8.kicad_pcb'))
t=p.PCB_TRACK(b);t.SetLayer(p.F_Cu);t.SetNet(b.FindNet('SD_3V3'));t.SetWidth(p.FromMM(.25));t.SetStart(p.VECTOR2I(p.FromMM(50.2233),p.FromMM(45)));t.SetEnd(p.VECTOR2I(p.FromMM(50.95),p.FromMM(45)));b.Add(t)
assert p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(C/'esp32_akku_c8.kicad_pcb'),b);print('Added SD output join 0.25mm x0.7267mm',flush=True);os._exit(0)
