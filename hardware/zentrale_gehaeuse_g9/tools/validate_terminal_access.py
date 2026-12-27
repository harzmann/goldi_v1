"""Check front-face access against the exported native case parts."""
from pathlib import Path
import json,cadquery as cq
O=Path(__file__).resolve().parents[1];C=O.parent/'esp32_s3_akku_c8'
from functools import lru_cache
@lru_cache(maxsize=2)
def case(name):return cq.importers.importStep(str(O/'cad'/(name+'.step'))).val()

d=json.loads((C/'design.json').read_text());j=next(c for c in d['components'] if c['ref']=='J8')
x=3+j['x']-.95;y=10+j['y']+10.58
access=cq.Workplane('XY').box(33.02,115-y,11.0,centered=(False,False,False)).translate((x,y,9.6)).val()
result={'body_front_case_X_range_mm':[x,x+33.02],'body_front_Y_mm':y,'access_Z_range_mm':[9.6,20.6],'access_to_Y_mm':115,'collision_mm3':{},'nominal_ESP_horizontal_gap_mm':10.3,'physical_pass_tested':False}
for n in ['G9_Unterschale','G9_Oberteil_einteilig']:
 shape=case(n);v=round(shape.intersect(access).Volume(),6);result['collision_mm3'][n]=v;assert not v,(n,v)
# The entire rectangular aperture is free; the divider remains solid above
# and below the 0.2mm lid/base joint.
rectangle=cq.Workplane('XY').box(35.5,2.5,12.8,centered=(False,False,False)).translate((47,107.5,9.3)).val()
web=cq.Workplane('XY').box(10,2.5,12.8,centered=(False,False,False)).translate((37,107.5,9.3)).val()
result['rectangular_opening_mm']=[35.5,12.8];result['USB_divider_width_mm']=10.
result['rectangle_collision_mm3']={};web_volume=0
for n in ['G9_Unterschale','G9_Oberteil_einteilig']:
 shape=case(n)
 result['rectangle_collision_mm3'][n]=round(shape.intersect(rectangle).Volume(),6)
 web_volume+=shape.intersect(web).Volume()
assert not any(result['rectangle_collision_mm3'].values())
result['divider_material_volume_mm3']=round(web_volume,6)
assert abs(web_volume-315.0)<.001,web_volume
result['full_front_face_cable_and_tool_access']=True
# Nominal access envelopes, not a guarantee for every moulded USB plug.
def volume(x,y,z,w,l,h):return cq.Workplane('XY').box(w,l,h,centered=(False,False,False)).translate((x,y,z)).val()
envelopes={
 'upper_shared_rectangle':volume(39,0,7.1,36.5,2.5,13.8),
 'ESP_USB_rectangle':volume(9.5,107.5,18,27.5,2.5,10.4),
 'ESP_USB_plug_1':volume(10,89,19.89,13.5,26,8),
 'ESP_USB_plug_2':volume(23,89,19.89,13.5,26,8),
 'power_USB_plug':volume(61.275,-6,7.875,13.5,15.89,8),
 'SD_card_insert_path':volume(49.225,-8,10,11,19,1),
 'external_battery_cable_path':volume(41,-6,18.3,4.4,26,2),
 'external_NTC_cable_path':volume(48,-6,18.5,2,40,1),
}
result['upper_shared_opening_mm']=[36.5,13.8]
result['ESP_USB_service_opening_mm']=[27.5,10.4]
result['nominal_USB_plug_max_cross_section_mm']=[13.5,8]
result['access_envelopes_case_collision_mm3']={}
for name,env in envelopes.items():
 result['access_envelopes_case_collision_mm3'][name]={}
 for part in ['G9_Unterschale','G9_Oberteil_einteilig']:
  shape=case(part)
  vol=round(shape.intersect(env).Volume(),6);result['access_envelopes_case_collision_mm3'][name][part]=vol;assert not vol,(name,part,vol)
result['upper_SD_and_power_cable_paths_checked']=True
# Conservative straight tool approach. Feature heights are nominal because
# the KEFA drawing does not dimension the individual release-button centres.
result['screwdriver']={'blade_mm':[2.,.4],'blade_orientation':'2mm edge vertical','shaft_diameter_mm':3.,'shaft_length_mm':40.,'handle_diameter_mm':14.,'button_height_nominal_Z_mm':18.6,'centres_not_fully_dimensioned':True,'channels':[],'physical_operation_tested':False}
for i in range(12):
 cx=3+j['x']+i*2.54
 shaft=cq.Solid.makeCylinder(1.5,40,cq.Vector(cx,y,18.6),cq.Vector(0,1,0))
 handle=cq.Solid.makeCylinder(7.,35,cq.Vector(cx,y+40,18.6),cq.Vector(0,1,0))
 collisions={}
 for part in ['G9_Unterschale','G9_Oberteil_einteilig']:
  shape=case(part)
  vol=round(shape.intersect(shaft).Volume()+shape.intersect(handle).Volume(),6);collisions[part]=vol;assert not vol,(i+1,part,vol)
 result['screwdriver']['channels'].append({'pin':i+1,'nominal_X_mm':cx,'case_collision_mm3':collisions})
result['standard_cable_reference']={'model':'Same Sky CBL-UA-UC-1','source':'https://www.sameskydevices.com/product/resource/cbl-ua-uc-1.pdf','Type_C_overmold_max_cross_section_mm':[12.4,6.6],'overmold_length_mm':[30.5,31.5],'cable_max_OD_mm':5.65,'USB_metal_shell_protrusion_mm':[6.45,6.85],'source_sheet':2,'ESP_recess_from_outer_case_front_mm':21.,'overmold_plus_strain_relief_projection_nominal_mm':10.,'all_USB_C_cables_guaranteed':False,'clone_USB_geometry_measured':False}
result['standard_cable_reference']['case_collision_mm3']={}
for i,cx in enumerate([16.75,29.75],1):
 envelope=volume(cx-6.2,89,23.89-3.3,12.4,31.5,6.6)
 result['standard_cable_reference']['case_collision_mm3'][str(i)]={}
 for part in ['G9_Unterschale','G9_Oberteil_einteilig']:
  shape=case(part);vol=round(shape.intersect(envelope).Volume(),6);assert not vol,(i,part,vol)
  result['standard_cable_reference']['case_collision_mm3'][str(i)][part]=vol
result['upper_battery_cable_top_clearance_mm']=.6
(O/'terminal_access_validation.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
