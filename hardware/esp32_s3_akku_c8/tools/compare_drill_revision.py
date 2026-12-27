"""KiCad Python: compare the previous released PCB with the corrected drill revision."""
from pathlib import Path
import json,sys,os,hashlib,pcbnew as p
O=Path(sys.argv[1]);old=Path(sys.argv[2]);new=O/'cad/esp32_akku_c8.kicad_pcb'
def tracks(b):
 out=[]
 for t in b.GetTracks():
  if isinstance(t,p.PCB_VIA):out.append(('via',t.GetNetname(),t.GetPosition().x,t.GetPosition().y,t.GetWidth(p.F_Cu),t.GetDrill()))
  else:out.append(('track',t.GetNetname(),t.GetLayer(),t.GetStart().x,t.GetStart().y,t.GetEnd().x,t.GetEnd().y,t.GetWidth()))
 return sorted(out)
def pads(b):return {(f.GetReference(),a.GetNumber(),a.GetPosition().x,a.GetPosition().y):(a.GetSize().x,a.GetSize().y,a.GetDrillSize().x,a.GetDrillSize().y,a.GetNetname()) for f in b.GetFootprints() for a in f.Pads()}
a=p.LoadBoard(str(old));b=p.LoadBoard(str(new));assert tracks(a)==tracks(b)
ap,bp=pads(a),pads(b);assert ap.keys()==bp.keys();changed=[]
for key,val in ap.items():
 if val==bp[key]:continue
 assert key[0]=='SW1' and key[1] in list('123456')
 assert val[:2]==bp[key][:2] and val[4]==bp[key][4]
 assert val[2:4]==(p.FromMM(1),p.FromMM(1)) and bp[key][2:4]==(p.FromMM(1.3),p.FromMM(1.3))
 changed.append(key[1])
assert len(changed)==6
out={'old_PCB_sha256':hashlib.sha256(old.read_bytes()).hexdigest(),'new_PCB_sha256':hashlib.sha256(new.read_bytes()).hexdigest(),'track_and_via_geometry_unchanged':True,'all_pad_positions_sizes_and_nets_unchanged':True,'only_drill_changes':['SW1.'+s for s in sorted(changed)],'old_contact_drill_mm':1.0,'new_contact_drill_mm':1.3}
(O/'release/drill_revision_comparison.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2),flush=True);os._exit(0)
