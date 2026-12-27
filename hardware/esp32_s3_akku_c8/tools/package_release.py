"""Package the final C8 CAD, selected JLC THT part, and verified fabrication data."""
from pathlib import Path
import json,zipfile,hashlib,csv
O=Path(__file__).resolve().parents[1];R=O/'release';v=json.loads((R/'validation.json').read_text());a=json.loads((R/'footprint_audit.json').read_text())
assert v['ERC_violations']==v['DRC_violations']==v['unconnected']==0 and v['schematic_and_PCB_match']
assert len(a['new_footprint_library_vs_embedded_board_checked'])==9
for path,digest in v['files_sha256'].items():assert hashlib.sha256((O/path).read_bytes()).hexdigest()==digest,path
with (R/'JLCPCB_CPL.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
assert len(rows)==92 and len({r['Designator'] for r in rows})==92
j=next(r for r in rows if r['Designator']=='J8');assert [float(j[k]) for k in ['Mid X','Mid Y']]==[61.56,3.62]
with (R/'Manual_THT_BOM.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
assert len(rows)==12 and not any(r['Designator']=='J8' for r in rows)
gerbers=sorted(p for p in (R/'gerbers').iterdir() if p.suffix.lower() in ['.gtl','.gbl','.gtp','.gto','.gbo','.gts','.gbs','.gm1','.gbrjob','.drl']);assert len(gerbers)==11
with zipfile.ZipFile(R/'Gerber_C8.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in gerbers:z.write(p,p.name)
files=[O/'README.md',O/'design.json',O/'BOM.csv']
files+=sorted(p for p in (O/'cad').iterdir() if p.suffix in ['.kicad_pcb','.kicad_sch','.kicad_pro','.kicad_sym','.dsn'] or p.name in ['release_v2.ses','fp-lib-table','sym-lib-table'])
files+=sorted((O/'cad/C8.pretty').glob('*.kicad_mod'))
tools=['prepare_c8.py','refine_supply_c8.py','route_sd_supply_c8.py','finish_board.py','clean_c8.py','export_board.py','audit_footprints.py','build_wired_schematic.py','build_documents.py','build_jlc_files.py','complete_c8_files.py','validate_release.py','validate_interfaces.py','validate_manufacturing.py','export_release.ps1','package_release.py']
files+=[O/'tools'/n for n in tools]
files+=sorted(p for p in R.iterdir() if p.is_file() and p.suffix in ['.pdf','.json','.csv','.ipc','.xml'])+[R/'Gerber_C8.zip']
files+=sorted((R/'gerbers').glob('*-drl_map.pdf'))
files+=[O/'references'/n for n in ['project_template.json','footprint_sources.json','footprint_library_LICENSE.md','SD_contact_keepouts_local.json']]
files+=sorted((O/'references/jlc').glob('*.json'))+sorted((O/'references/KF141R').glob('*'))+sorted((O/'firmware').glob('*'))
files=list(dict.fromkeys(files));assert all(p.is_file() for p in files)
sums=''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(O).as_posix()+'\n' for p in sorted(files));(O/'SHA256SUMS.txt').write_text(sums);files.append(O/'SHA256SUMS.txt')
archive=R/'ESP32_S3_Akku_Traeger_C8_Prototyp.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for p in files:z.write(p,'esp32_s3_akku_c8/'+p.relative_to(O).as_posix())
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 for line in sums.splitlines():
  digest,path=line.split('  ',1);assert hashlib.sha256(z.read('esp32_s3_akku_c8/'+path)).hexdigest()==digest
(R/'ARCHIVE_SHA256.txt').write_text(hashlib.sha256(archive.read_bytes()).hexdigest()+'  '+archive.name+'\n')
print('Checked C8 archive',archive.name,len(files),'files',archive.stat().st_size,'bytes')
