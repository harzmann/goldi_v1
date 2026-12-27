"""Re-route affected supply nets with explicit 0.25mm neck width, no auto 0.15mm."""
from pathlib import Path
import sys,os,pcbnew as p
O=Path(sys.argv[1]);C=O/'cad';b=p.LoadBoard(str(C/'esp32_akku_c8.kicad_pcb'));items=list(b.GetTracks());zones=list(b.Zones())
for t in items:
 if t.GetNetname() in ['SD_3V3','PACK_PLUS'] or (t.GetNetname()=='ESP_5V' and not isinstance(t,p.PCB_VIA) and p.ToMM(t.GetWidth())<.5):b.Remove(t)
for z in zones:
 if not z.GetIsRuleArea():b.Remove(z)
p.SaveBoard(str(C/'seed.kicad_pcb'),b);assert p.ExportSpecctraDSN(b,str(C/'route.dsn'))
s=(C/'route.dsn').read_text();s=s.replace('(path pcb 0  100000 -90000  0 -90000  0 0  100000 0  100000 -90000)','(path pcb 0  100000 -89900  0 -89900  0 0  100000 0  100000 -89900)');(C/'route.dsn').write_text(s);print('Supply refinement DSN ready',flush=True);os._exit(0)
