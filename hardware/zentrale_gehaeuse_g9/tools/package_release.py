"""Package the two-part G9 enclosure and its validated C8 prototype fabrication data."""
from pathlib import Path
import json,hashlib,zipfile
O=Path(__file__).resolve().parents[1];R=O/'release';C=O.parent/'esp32_s3_akku_c8'
v=json.loads((O/'validation.json').read_text());a=json.loads((O/'print_layer_audit.json').read_text());w=json.loads((O/'viewer_validation.json').read_text());pcb=json.loads((C/'release/validation.json').read_text())
assert pcb['DRC_violations']==pcb['ERC_violations']==pcb['unconnected']==0
assert v['printed_part_types']==2 and not v['separate_printed_small_parts'] and not v['display_cover']
assert v['PCB_design_sha256']==hashlib.sha256((C/'design.json').read_bytes()).hexdigest()
assert v['PCB_native_sha256']==hashlib.sha256((C/'cad/esp32_akku_c8.kicad_pcb').read_bytes()).hexdigest()
assert all(p['watertight'] and p['CAD_valid'] and p['solids']==1 for p in v['printed_parts'].values())
assert not v['case_parts_collision_mm3'] and not any(v['case_to_electronics_collision_mm3'].values())
assert v['wall_mount']['pattern_mm']==[75,75] and v['wall_mount']['centred'] and v['wall_mount']['PCB_can_remain_installed']
assert all(not q[k] for q in v['wall_mount']['head_and_tool_envelopes'].values() for k in q if k.endswith('_mm3'))
assert v['wall_mount']['head_to_tail_vertical_clearance_mm']>=.9
mesh=json.loads((O/'mesh_validation.json').read_text());q=json.loads((R/'JLC3DP_Angebote.json').read_text());access=json.loads((O/'terminal_access_validation.json').read_text())
assert v['wall_and_roof_mm']==2.5 and v['centring_guide_thickness_mm']==2.0
assert v['final_STL_supplier_thin_wall_warnings']==0 and not q['order_placed'] and not q['supplier_risk_accepted']
assert all(x['watertight'] and x['winding_consistent'] and x['relative_volume_error']<.001 for x in mesh.values())
assert access['upper_shared_opening_mm']==[36.5,13.8]
assert len(access['screwdriver']['channels'])==12
assert access['upper_SD_and_power_cable_paths_checked']
assert access['ESP_USB_service_opening_mm']==[27.5,10.4]
assert access['USB_divider_width_mm']==10 and not any(access['rectangle_collision_mm3'].values())
assert not v['OLED_mounting_holes_added']
assert not any(v['component_pair_collision_mm3'].values())
assert access['full_front_face_cable_and_tool_access'] and not any(access['collision_mm3'].values())
for path,digest in q['file_hashes'].items():assert hashlib.sha256((O/path).read_bytes()).hexdigest()==digest
assert all(not x['supplier_thin_wall_warning'] and x['quantity_base']==x['quantity_lid']==5 for x in q['quotes'])
assert not w['page_errors'] and w['explosion_slider_checked'] and w['part_selection_checked']
assert set(a['parts'])=={'G9_Oberteil_einteilig','G9_Unterschale'}
for name,p in a['parts'].items():
 assert not p['floating_islands']
 for q in p['beyond_45deg_regions']:
  if name=='G9_Oberteil_einteilig':
   assert q['z_mm']==.5 and q['area_mm2']<.5 and q['short_extent_mm']<3.2
  else:
   assert q['z_mm']==14.7 and q['bbox_mm'][0]==0 and q['bbox_mm'][2]==2.5
   assert q['area_mm2']<8.1 and q['bbox_mm'][3]-q['bbox_mm'][1]<3.61
stls=sorted((O/'stl').glob('*.stl'));assert len(stls)==2
with zipfile.ZipFile(R/'G9_STL_Druckdateien.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in stls+[O/'README.md',O/'Druckeinstellungen.json',R/'G9_VESA75_Bohrplan_1zu1.pdf']:z.write(p,p.name)
files=stls+[O/'README.md',O/'Druckeinstellungen.json',O/'parameters.json',O/'validation.json',O/'print_layer_audit.json',O/'viewer_validation.json',O/'mesh_validation.json',O/'terminal_access_validation.json']
with zipfile.ZipFile(R/'G9_STEP_Einzelteile.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted((O/'cad').glob('G9_*.step')):z.write(p,p.name)
files+=sorted((O/'cad').glob('*.step'))+sorted((O/'tools').glob('*.py'))
files+=sorted(p for p in (O/'viewer').iterdir() if p.is_file())
files+=sorted(p for p in R.iterdir() if p.suffix.lower() in ['.pdf','.html','.csv','.png','.md','.json'])
files+=sorted(p for p in (R/'JLC3DP_Nachweise').iterdir() if p.is_file())

files+=[R/'G9_STL_Druckdateien.zip',R/'G9_STEP_Einzelteile.zip']
files=list(dict.fromkeys(files))
sums=''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(O).as_posix()+'\n' for p in sorted(files))
(O/'SHA256SUMS.txt').write_text(sums,encoding='utf-8');files.append(O/'SHA256SUMS.txt')
pcbzip=C/'release/ESP32_S3_Akku_Traeger_C8_Prototyp.zip';assert pcbzip.is_file()
archive=R/'GOLDI_Zentrale_G9_Prototyp.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for p in files:z.write(p,'zentrale_gehaeuse_g9/'+p.relative_to(O).as_posix())
 z.write(pcbzip,pcbzip.name)
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 for line in sums.splitlines():
  digest,path=line.split('  ',1);assert hashlib.sha256(z.read('zentrale_gehaeuse_g9/'+path)).hexdigest()==digest
(R/'ARCHIVE_SHA256.txt').write_text(hashlib.sha256(archive.read_bytes()).hexdigest()+'  '+archive.name+'\n')
print('Checked G9 package:',archive,'files:',len(files)+1,'bytes:',archive.stat().st_size)
