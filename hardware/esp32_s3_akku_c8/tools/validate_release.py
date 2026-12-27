"""Validate exported final engineering data; no electrical hardware test implied."""
from pathlib import Path
import json,csv,math,itertools,xml.etree.ElementTree as ET,hashlib
import pymupdf as fitz
O=Path(__file__).resolve().parents[1];R=O/'release'
d=json.loads((O/'design.json').read_text(encoding='utf-8'))
expected={(c['ref'],str(p)):n for c in d['components'] for p,n in c['pins'].items() if n is not None}
nc={(c['ref'],str(p)) for c in d['components'] for p,n in c['pins'].items() if n is None}
root=ET.parse(R/'schematic.net.xml').getroot();sch={};sch_nc={}
for net in root.findall('./nets/net'):
 for node in net.findall('node'):
  key=(node.attrib['ref'],node.attrib['pin']);name=net.attrib['name']
  (sch_nc if name.startswith('unconnected-') else sch)[key]=name
assert sch==expected,('Schematic net mismatch',set(sch.items())^set(expected.items()))
with (R/'pad_net_map.csv').open(encoding='utf-8-sig',newline='') as f: pads=list(csv.DictReader(f))
pcb={(r['Ref'],r['Pin']):r['Net'] for r in pads if r['Pin'] and r['Net'] and not r['Net'].startswith('unconnected-')}
assert pcb==expected,'PCB net mismatch'
for key in nc:
 assert key not in pcb and key not in sch,key
 assert any((p['Ref'],p['Pin'])==key for p in pads),('Missing NC pad',key)
erc=json.loads((R/'erc.json').read_text());drc=json.loads((R/'drc.json').read_text())
assert not any(s['violations'] for s in erc['sheets'])
assert not any(drc[k] for k in ['violations','unconnected_items','schematic_parity'])
for a,b in [('J4','J5')]:
 pa=[p for p in pads if p['Ref']==a];pb=[p for p in pads if p['Ref']==b]
 assert len(pa)==len(pb)==22
 assert all(abs(float(p['X_mm_top_left'])-float(q['X_mm_top_left'])+25.5)<1e-5 for p in pa for q in pb)
 ys=sorted(float(p['Y_mm_top_left']) for p in pa)
 assert all(abs(b-a-2.54)<1e-5 for a,b in zip(ys,ys[1:]))
with fitz.open(R/'stromlaufplan_A3.pdf') as pdf:
 assert len(pdf)==1
 dims=[round(v*25.4/72,2) for v in [pdf[0].rect.width,pdf[0].rect.height]]
 assert all(abs(a-b)<.05 for a,b in zip(dims,[420.0,297.0])),dims
counts={}
for name,n in [('Standard_USB',len(d['components']))]:
 with (R/(name+'_BOM.csv')).open(encoding='utf-8-sig',newline='') as f:parts=list(csv.DictReader(f))
 with (R/(name+'_CPL_SMT.csv')).open(encoding='utf-8-sig',newline='') as f:positions=list(csv.DictReader(f))
 assert len(parts)==n
 sd=next(r for r in positions if r['Designator']=='J6');assert abs(float(sd['Mid Y (mm)'])-81.15)<1e-5 and float(sd['Rotation (deg CCW)'])==180
 assert {r['Designator'] for r in positions}=={r['Designator'] for r in parts if r['Assembly']=='SMT'}
 j3=next(r for r in positions if r['Designator']=='J3');assert abs(float(j3['Mid Y (mm)'])-(90-next(c['y'] for c in d['components'] if c['ref']=='J3')-.45))<1e-5
 counts[name]={'total':n,'SMT':len(positions),'THT':n-len(positions)}
# Engineering B-model corner calculation, not calibrated sensor characterization.
# 1% all resistors, NTC R25 and B; +/-9mV comparator allowance
# (7mV offset plus 2mV hysteresis allowance), 4.75..5.25V USB.
def temperature(r,b=3435,r25=10000):return 1/(1/298.15+math.log(r/r25)/b)-273.15
windows={}
for name,rt,rb in [('cold',22000,10000),('hot',24000,39000)]:
 nominal=temperature(10000*((rt+rb)/rb-1))
 vals=[]
 for t1,t2,t3,t4,t5,offset,v in itertools.product([.99,1.01],[.99,1.01],[.99,1.01],[.99,1.01],[.99,1.01],[-.009,.009],[4.75,5.25]):
  ratio=rb*t2/(rt*t1+rb*t2)+offset/v
  vals.append(temperature(10000*t3*(1/ratio-1),3435*t5,10000*t4))
 windows[name]={'nominal_C':round(nominal,2),'corner_min_C':round(min(vals),2),'corner_max_C':round(max(vals),2),'additional_model_margin_C':1.0}
assert windows['cold']['corner_min_C']-1>0
assert windows['hot']['corner_max_C']+1<45
widths=json.loads((R/'routing_widths.json').read_text())
for rail in ['ESP_5V','SD_3V3','PACK_PLUS','3V3','OLED_3V3','OLED_PWR1','OLED_PWR2']:assert min(float(w) for w in widths[rail])>=.25,rail
summary={'status':'CAD checks passed; untested prototype','kicad_version':erc['kicad_version'],'ERC_violations':0,'DRC_violations':0,'unconnected':0,'connected_pin_net_pairs':len(expected),'intentionally_unconnected_pins':len(nc),'schematic_and_PCB_match':True,'NC_pads_present_and_unconnected':True,'schematic_page_mm':dims,'board_mm':[100,90,1.6],'ESP_socket_spacing_mm':25.5,'ESP_header_pitch_mm':2.54,'variants':counts,'NTC_B_model_window':windows,'NTC_model_assumptions':'1% resistors, R25 and beta; +/-9mV comparator; USB 4.75..5.25V; external floating 103AT-2; no hardware measurement','physical_tests_performed':False,'files_sha256':{str(p.relative_to(O)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in [O/'design.json',O/'cad/esp32_akku_c8.kicad_pcb',O/'cad/esp32_akku_c8.kicad_sch',O/'cad/esp32_akku_c8.kicad_pro',R/'stromlaufplan_A3.pdf',R/'erc.json',R/'drc.json']}}
(R/'validation.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary,indent=2))
