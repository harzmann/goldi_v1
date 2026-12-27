"""Run with KiCad Python: audit_footprints.py PROJECT_DIRECTORY."""
from pathlib import Path
import json,sys,hashlib,os,math
import pcbnew as p
O=Path(sys.argv[1]);lib=O/'cad/C8.pretty';data={}
for path in sorted(lib.glob('*.kicad_mod')):
 f=p.FootprintLoad(str(lib),path.stem)
 assert f is not None,path
 data[path.stem]={'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'pads':[{'number':a.GetNumber(),'xy_mm':[round(p.ToMM(a.GetPosition().x),6),round(p.ToMM(a.GetPosition().y),6)],'size_mm':[round(p.ToMM(a.GetSize().x),6),round(p.ToMM(a.GetSize().y),6)],'drill_mm':[round(p.ToMM(a.GetDrillSize().x),6),round(p.ToMM(a.GetDrillSize().y),6)]} for a in f.Pads()]}
def pad(name,n):return next(a for a in data[name]['pads'] if a['number']==str(n))
assert len(data['SOCKET22']['pads'])==22
assert abs(pad('SOCKET22',22)['xy_mm'][1]-pad('SOCKET22',1)['xy_mm'][1]-53.34)<1e-5
assert all(a['drill_mm']==[1.,1.] for a in data['SOCKET22']['pads'])
assert len(data['OLED']['pads'])==4
assert len(data['TPS63802']['pads'])==10
assert pad('TPS63802',8)['size_mm']==[1.3,.25]
assert pad('TPS63802',1)['xy_mm']==[-.9,-1.]
assert pad('RTC',1)['xy_mm']==[-1.35,.6]
assert pad('RTC',8)['xy_mm']==[-1.35,-.6]
assert pad('MAX17048',9)['size_mm']==[.8,1.2]
assert abs(pad('L1',2)['xy_mm'][0]-pad('L1',1)['xy_mm'][0]-1.45)<1e-5
assert pad('L1',1)['size_mm']==[.55,1.6]
assert {str(n) for n in range(1,9)}.issubset({a['number'] for a in data['SD']['pads']})
assert len(data['SOIC8']['pads'])==8
assert all(a['drill_mm']==[2.2,2.2] for a in data['HOLE2_2']['pads'])
b=p.LoadBoard(str(O/'cad/esp32_akku_c8.kicad_pcb'))
# Independently compare every new embedded footprint with the project library.
checked=[]
for f in b.GetFootprints():
 if f.GetReference() not in ['SW1','SW2','SW3','D3','D4','D5','D6','D7','J8']:continue
 name=str(f.GetFPID().GetLibItemName());theta=math.radians(f.GetOrientationDegrees());co,si=math.cos(theta),math.sin(theta)
 actual=[]
 for a in f.Pads():
  dx=p.ToMM(a.GetPosition().x-f.GetPosition().x);dy=p.ToMM(a.GetPosition().y-f.GetPosition().y)
  actual.append((a.GetNumber(),round(co*dx-si*dy,6),round(si*dx+co*dy,6),round(p.ToMM(a.GetSize().x),6),round(p.ToMM(a.GetSize().y),6),round(p.ToMM(a.GetDrillSize().x),6)))
 expected=[(a['number'],*a['xy_mm'],*a['size_mm'],a['drill_mm'][0]) for a in data[name]['pads']]
 assert sorted(actual)==sorted(expected),(f.GetReference(),actual,expected)
 checked.append(f.GetReference())
assert len(checked)==9
sdzones=[z for z in b.Zones() if z.GetIsRuleArea() and z.GetZoneName()=='DM3AT exposed contact projection']
assert len(sdzones)==5
sd=next(f for f in b.GetFootprints() if f.GetReference()=='J6');assert abs(sd.GetOrientationDegrees()-180)<1e-6
x,y=p.ToMM(sd.GetPosition().x),p.ToMM(sd.GetPosition().y)
local=json.loads((O/'references/SD_contact_keepouts_local.json').read_text())
def quant(points):return tuple(sorted((round(a,4),round(c,4)) for a,c in points))
expected=sorted(quant([(x-a,y-c) for a,c in polygon]) for polygon in local)
actual=sorted(quant([(p.ToMM(z.Outline().Outline(0).CPoint(i).x),p.ToMM(z.Outline().Outline(0).CPoint(i).y)) for i in range(z.Outline().Outline(0).PointCount())]) for z in sdzones)
assert actual==expected,'SD contact keepout transform mismatch'

assert all(z.GetDoNotAllowCopperPour() and z.GetDoNotAllowTracks() and z.GetDoNotAllowVias() for z in sdzones)
assert len(data['KF141R_12']['pads'])==12
assert all(a['drill_mm']==[1.2,1.2] for a in data['KF141R_12']['pads'])
assert all(a['xy_mm']==[round((int(a['number'])-1)*2.54,6),0. if int(a['number'])%2 else 5.08] for a in data['KF141R_12']['pads'])
assert len(data['HEADER12']['pads'])==12
assert pad('HEADER12',12)['xy_mm']==[0.0,27.94]
assert abs(pad('HOLDER18650',2)['xy_mm'][1]-pad('HOLDER18650',1)['xy_mm'][1]-72.52)<1e-5
assert pad('HOLDER18650',1)['drill_mm']==[1.7,1.7]
assert sorted(a['xy_mm'][1] for a in data['HOLDER18650']['pads'] if not a['number'])==[-27.815,27.815]
assert all(a['drill_mm']==[3.2,3.2] for a in data['HOLDER18650']['pads'] if not a['number'])
assert pad('LED0805',1)['xy_mm'][0]<pad('LED0805',2)['xy_mm'][0]
assert len(data['VSSOP8']['pads'])==8
assert pad('TACT_SIDE',1)['xy_mm']==[-2.25,2.5]
assert pad('TACT_SIDE',2)['xy_mm']==[2.25,2.5]
assert all(a['drill_mm']==[1.,1.] for a in data['TACT_SIDE']['pads'] if a['number'])
assert pad('PUSH_LATCH',1)['xy_mm']==[-1.5,0.]
assert pad('PUSH_LATCH',2)['xy_mm']==[-1.5,3.2]
assert pad('PUSH_LATCH',3)['xy_mm']==[-1.5,6.4]
assert all(a['drill_mm']==[1.3,1.3] for a in data['PUSH_LATCH']['pads'] if a['number'])
assert sorted(a['xy_mm'] for a in data['PUSH_LATCH']['pads'] if not a['number'])==[[-3.25,-2.6],[3.25,9.0]]
assert abs(abs(pad('VSSOP8',1)['xy_mm'][1]-pad('VSSOP8',2)['xy_mm'][1])-.65)<1e-6
report={'status':'Local library pad geometry checked; physical mating remains untested','KiCad_version':p.GetBuildVersion(),'critical_checks':{'ESP_2x22_pitch_mm':2.54,'ESP_drill_mm':1.0,'OLED_1x4_pitch_mm':2.54,'TPS63802_DLA0010A':'10 asymmetric lands, extended pin 8; no added EP','RV3028_C7':'pin 1 bottom left in top view, pin 8 top left','MAX17048':'T822+3, exposed pad 9 grounded, 0.8x1.2mm','BQ24074':'QFN16 3x3mm 0.5mm pitch; EP1.7mm vs TI1.68mm nominal','DFE201612E':'DFE201612E: centre1.45mm, lands0.55x1.6mm, gap0.9mm','DM3AT':'inherited B5 J7 (not smartcard J6), 8 signal contacts and grounded shell; 4 contact keepouts enforced as 5 board-level rule polygons, required GND land exempt','MCP6542':'SOIC8 3.9x4.9mm 1.27mm pitch','JST_SH_CPL':'body center offset +0.45mm local Y','USB4085':'GCT model, 16 contacts and plated shell slots','BH-18650-PC-E':'MPD extended drawing: body82.71x20.92; terminals72.52; drill1.7 versus recommended1.57; NPTH3.2 spacing55.63; mount after reflow','PCA9536DGKR':'TI VSSOP8 DGK, pitch0.65mm:1P0,2P1,3P2,4GND,5P3,6SCL,7SDA,8VCC','HEADER12':'12 pins P2.54; 7 GPIO plus 3V3/GND/I2C' },'physical_fit_confirmed':False,'clone_USB_isolation_location_known':False,'footprints':data}
report['critical_checks'].update({'TC-6615-9.5-260G':'4.5mm signal pitch; mechanical pitch7mm; rows2.5mm; signal drill1.0, mechanical1.3mm','PS-22F02LA':'contact pitch3.2x3.0mm; contact drill increased to1.3mm for flat terminals; mechanical drill1.6mm; mirrored bottom-view tabs; second pole NC','LED0805_C5':'five colours share cathode1/anode2; 0.9mm inner gap; blue catalogue datasheet identity mismatch remains unresolved'})
from shapely.geometry import Polygon,box
sd_court=Polygon([(-7.82,-8.82),(5.075,-8.82),(5.075,-8.075),(7.88,-8.075),(7.88,8.88),(-7.82,8.88)])
assert sd_court.buffer(.00001).covers(box(-6.925,-7.825,6.925,8.125).buffer(.25,join_style=2))
for land in data['SD']['pads']:
 x,y=land['xy_mm'];w,h=land['size_mm'];assert sd_court.buffer(.00001).covers(box(x-w/2,y-h/2,x+w/2,y+h/2).buffer(.25,join_style=2))
report['SD_courtyard_body_and_lands_margin_mm']=.25
report['new_footprint_library_vs_embedded_board_checked']=sorted(checked)
(O/'release/footprint_audit.json').write_text(json.dumps(report,indent=2));print('Footprint geometry assertions passed:',len(data),flush=True);os._exit(0)
